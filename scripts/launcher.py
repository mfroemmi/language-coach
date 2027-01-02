"""Starts Language Coach: update, packages, Ollama, backend, frontend and browser.

Called by start.bat and start.sh with the Python of backend/.venv. Uses only the standard library,
because the packages may not be installed yet.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

PROJECT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"
BROWSER_URL = "http://localhost:5173"
FETCH_TIMEOUT = 15
ANKI_CONNECT = "2055492159"  # Number of the add-on on ankiweb.net
SKIP_UPDATE = "--skip-update"


class StartError(Exception):
    """A problem the user has to solve before the app can start."""


def say(text: str) -> None:
    print(text, flush=True)


# --- Update -----------------------------------------------------------------

def git(project: Path, *args: str) -> str | None:
    """Return the output of a local git command, or None if it failed."""
    result = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return result.stdout.strip() if result.returncode == 0 else None


def fetch(project: Path) -> bool:
    # Never ask for a login here: without access the app simply starts as it is.
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        # The output is not captured: a hanging helper process would keep the pipe open after the timeout.
        return subprocess.run(["git", "fetch", "--quiet"], cwd=project, env=env, timeout=FETCH_TIMEOUT,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def update(project: Path) -> bool:
    """Install the newest version from GitHub if that is safe. Return True if files were changed."""
    if not shutil.which("git") or git(project, "rev-parse", "--git-dir") is None:
        say("Update check skipped: Git is not available for this folder.")
        return False
    if git(project, "rev-parse", "--abbrev-ref", "HEAD") != "main" or git(project, "rev-parse", "@{u}") is None:
        say("Update check skipped: the branch 'main' with a connection to GitHub is not active.")
        return False
    say("Checking for updates...")
    if not fetch(project):
        say("Update check skipped: GitHub is not reachable.")
        return False
    if git(project, "rev-list", "--count", "HEAD..@{u}") == "0":
        say("Language Coach is up to date.")
        return False
    if git(project, "status", "--porcelain", "--untracked-files=no") != "":
        say("An update is available, but not installed: there are changes that are not committed.")
        return False
    if git(project, "rev-list", "--count", "@{u}..HEAD") != "0":
        say("An update is available, but not installed: there are local commits. Please run 'git pull' yourself.")
        return False
    if git(project, "merge", "--ff-only", "@{u}") is None:
        say("An update is available, but could not be installed. Please run 'git pull' to see the reason.")
        return False
    say("Update installed: " + (git(project, "log", "-1", "--format=%s") or ""))
    return True


# --- Packages ---------------------------------------------------------------

def install_if_changed(name: str, sources: list[Path], stamp: Path, command: list[str], cwd: Path) -> None:
    """Run the installation only if the package list changed since the last successful one."""
    digest = hashlib.sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    if stamp.exists() and stamp.read_text() == digest:
        return
    say(f"Installing {name} packages...")
    if subprocess.run(command, cwd=cwd).returncode != 0:
        raise StartError(f"The {name} packages could not be installed. Please check your internet connection.")
    stamp.write_text(digest)


def install_packages(project: Path, npm: str) -> None:
    requirements = project / "backend" / "requirements.txt"
    install_if_changed("backend", [requirements], Path(sys.prefix) / ".language-coach-installed",
                       [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                        str(requirements)], project)
    frontend = project / "frontend"
    # --no-save keeps package-lock.json unchanged. A changed file would block the next update.
    install_if_changed("frontend", [frontend / "package.json", frontend / "package-lock.json"],
                       frontend / "node_modules" / ".language-coach-installed",
                       [npm, "install", "--no-save", "--no-audit", "--no-fund"], frontend)


# --- Ollama -----------------------------------------------------------------

def read(url: str, timeout: float = 2) -> str | None:
    """Return the text at a local address, or None if nothing answers. Ignores any configured proxy."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return None


def read_settings(project: Path) -> dict:
    """Ask the backend for its settings, so that .env is understood in exactly one place."""
    code = ("import json; from app.config import settings as s; "
            "print(json.dumps([s.ai_provider, s.ollama_base_url, s.ollama_model, s.anki_auto_sync, s.anki_connect_url]))")
    result = subprocess.run([sys.executable, "-c", code], cwd=project / "backend", capture_output=True, text=True)
    if result.returncode != 0:
        raise StartError("The settings in .env are not valid:\n" + result.stderr.strip()[-500:])
    return dict(zip(("provider", "url", "model", "anki", "anki_url"), json.loads(result.stdout)))


def start_ollama() -> bool:
    """Start the Ollama app in the background. Return False if it was not found."""
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if WINDOWS:
        folders = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama"]
        if command := shutil.which("ollama"):
            folders.insert(0, Path(command).parent)
        app = next((folder / "ollama app.exe" for folder in folders if (folder / "ollama app.exe").exists()), None)
        if not app:
            return False
        # "hidden" shows only the tray icon. Detached, so that Ollama keeps running when this window is closed.
        subprocess.Popen([str(app), "hidden"], cwd=app.parent, **options,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        return True
    if sys.platform == "darwin":
        return subprocess.run(["open", "-g", "-a", "Ollama"], **options).returncode == 0
    if not (command := shutil.which("ollama")):
        return False
    subprocess.Popen([command, "serve"], start_new_session=True, **options)
    return True


def check_ollama(url: str, model: str, wait: float = 20) -> None:
    """Make sure Ollama is ready. Problems are only reported: everything except the AI works without it."""
    tags_url = url.rstrip("/") + "/api/tags"
    tags = read(tags_url)
    if tags is None and urlsplit(url).hostname in ("localhost", "127.0.0.1"):
        say("Starting Ollama...")
        if not start_ollama():
            say("NOTE: Ollama was not found. Install it from https://ollama.com to chat with the coach.")
            return
        end = time.monotonic() + wait
        while tags is None and time.monotonic() < end:
            time.sleep(0.5)
            tags = read(tags_url)
    if tags is None:
        say(f"NOTE: Ollama does not answer at {url}. Please start it to chat with the coach.")
        return
    try:
        names = {entry["name"] for entry in json.loads(tags)["models"]}
    except (ValueError, KeyError, TypeError):
        say(f"NOTE: The program at {url} does not seem to be Ollama.")
        return
    if not {model, f"{model}:latest"} & names:
        say(f"NOTE: The model '{model}' is not installed. Install it with: ollama pull {model}")


# --- Anki -------------------------------------------------------------------

def check_anki(url: str) -> None:
    """Open Anki, so that new words can be sent to it. Everything else works without it."""
    if read(url) is not None:
        return
    if not WINDOWS:
        say("NOTE: Please open Anki with the AnkiConnect add-on to send new words to your phone.")
        return
    addon = Path(os.environ.get("APPDATA", "")) / "Anki2" / "addons21" / ANKI_CONNECT
    if not addon.exists():
        say(f"NOTE: The Anki add-on AnkiConnect is missing. In Anki: Tools > Add-ons > Get Add-ons, code {ANKI_CONNECT}.")
        return
    folders = [Path(os.environ.get(name, "")) for name in ("LOCALAPPDATA", "PROGRAMFILES")]
    app = next((path for path in (folders[0] / "Programs" / "Anki" / "anki.exe", folders[1] / "Anki" / "anki.exe")
                if path.exists()), None)
    if not app:
        say("NOTE: Anki was not found. Please open it yourself to send new words to your phone.")
        return
    say("Starting Anki...")
    subprocess.Popen([str(app)], cwd=app.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)


# --- App --------------------------------------------------------------------

def prepare_services(project: Path) -> None:
    settings = read_settings(project)
    if settings["anki"]:
        check_anki(settings["anki_url"])
    if settings["provider"] == "ollama":
        check_ollama(settings["url"], settings["model"])


def backend_runs() -> bool:
    return '"provider"' in (read(BACKEND_URL + "/api/health") or "")


def frontend_runs() -> bool:
    return "<title>Language Coach</title>" in (read(FRONTEND_URL) or "")


def running_parts() -> tuple[bool, bool]:
    """Check both servers at once: Windows needs about two seconds to report a closed port."""
    with ThreadPoolExecutor() as pool:
        backend, frontend = pool.submit(backend_runs), pool.submit(frontend_runs)
        return backend.result(), frontend.result()


def open_browser_when_ready(wait: float = 60) -> None:
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if all(running_parts()):
            webbrowser.open(BROWSER_URL)
            return
        time.sleep(0.5)
    say("NOTE: The backend did not start. Please look at the window 'Language Coach API' for the reason."
        if WINDOWS else "NOTE: The backend did not start. Please look at the messages above.")


def start_backend(project: Path) -> subprocess.Popen:
    args = ["-m", "uvicorn", "app.main:app", "--reload", "--reload-dir", "app", "--host", "127.0.0.1", "--port", "8000"]
    if WINDOWS:
        # Its own window, which stays open after an error so that the message can be read.
        command = r"cmd /k title Language Coach API& .venv\Scripts\python.exe " + " ".join(args)
        return subprocess.Popen(command, cwd=project / "backend", creationflags=subprocess.CREATE_NEW_CONSOLE)
    return subprocess.Popen([sys.executable, *args], cwd=project / "backend")


def run(project: Path, skip_update: bool) -> int:
    backend_up, frontend_up = running_parts()
    if backend_up and frontend_up:
        say("Language Coach is already running.")
        prepare_services(project)
        webbrowser.open(BROWSER_URL)
        return 0
    # Never change the files of a running app.
    if not skip_update and not backend_up and not frontend_up and update(project):
        # Continue with the new version of this script.
        return subprocess.run([sys.executable, __file__, SKIP_UPDATE]).returncode

    npm = shutil.which("npm")
    if not npm:
        raise StartError("Node.js 20+ was not found. Install it from https://nodejs.org and open a new terminal.")
    if not (project / ".env").exists():
        shutil.copyfile(project / ".env.example", project / ".env")
    install_packages(project, npm)
    prepare_services(project)

    backend = None if backend_up else start_backend(project)
    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    try:
        if frontend_up:
            return backend.wait()
        return subprocess.run([npm, "run", "dev"], cwd=project / "frontend").returncode
    finally:
        if backend and not WINDOWS:
            backend.terminate()


def main() -> int:
    try:
        return run(PROJECT, SKIP_UPDATE in sys.argv[1:])
    except StartError as exc:
        say(str(exc))
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
