import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "launcher.py"
spec = importlib.util.spec_from_file_location("launcher", SCRIPT)
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def git(folder, *args):
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=folder, check=True, capture_output=True)


def commit(folder, name, text):
    (folder / name).write_text(text)
    git(folder, "add", name)
    git(folder, "commit", "-m", f"Change {name}")


@pytest.fixture
def repos(tmp_path):
    """The user's copy, and a second copy that publishes changes."""
    other, mine = tmp_path / "other", tmp_path / "mine"
    git(tmp_path, "init", "--bare", "-b", "main", "remote.git")
    git(tmp_path, "clone", "remote.git", "other")
    git(other, "checkout", "-B", "main")
    commit(other, "app.txt", "1")
    git(other, "push", "-u", "origin", "main")
    git(tmp_path, "clone", "remote.git", "mine")

    def publish(name="app.txt", text="2"):
        commit(other, name, text)
        git(other, "push")
    return mine, publish


def test_update_installs_new_version_once(repos, capsys):
    mine, publish = repos
    assert launcher.update(mine) is False
    assert "up to date" in capsys.readouterr().out
    publish()
    assert launcher.update(mine) is True
    assert (mine / "app.txt").read_text() == "2"
    assert "Update installed: Change app.txt" in capsys.readouterr().out
    assert launcher.update(mine) is False


def test_update_keeps_uncommitted_changes(repos, capsys):
    mine, publish = repos
    publish()
    (mine / "app.txt").write_text("my work")
    assert launcher.update(mine) is False
    assert (mine / "app.txt").read_text() == "my work"
    assert "not committed" in capsys.readouterr().out


def test_update_keeps_local_commits(repos, capsys):
    mine, publish = repos
    publish()
    commit(mine, "mine.txt", "x")
    assert launcher.update(mine) is False
    assert (mine / "app.txt").read_text() == "1"
    assert "local commits" in capsys.readouterr().out


def test_update_never_overwrites_a_new_file(repos, capsys):
    mine, publish = repos
    publish("notes.txt", "theirs")
    (mine / "notes.txt").write_text("mine")
    assert launcher.update(mine) is False
    assert (mine / "notes.txt").read_text() == "mine"
    assert "could not be installed" in capsys.readouterr().out


def test_update_is_skipped_on_other_branch_and_without_connection(repos, tmp_path, capsys):
    mine, publish = repos
    publish()
    git(mine, "checkout", "-b", "feature")
    assert launcher.update(mine) is False
    assert "'main'" in capsys.readouterr().out
    git(mine, "checkout", "main")
    (tmp_path / "remote.git").rename(tmp_path / "gone.git")
    assert launcher.update(mine) is False
    assert "not reachable" in capsys.readouterr().out


def test_fetch_gives_up_after_the_timeout(monkeypatch, tmp_path):
    def hang(*args, timeout, **kwargs):
        raise subprocess.TimeoutExpired("git", timeout)
    monkeypatch.setattr(launcher.subprocess, "run", hang)
    assert launcher.fetch(tmp_path) is False


def test_packages_are_installed_only_after_a_change(tmp_path):
    source, stamp, log = tmp_path / "packages.txt", tmp_path / "stamp", tmp_path / "log"
    log.write_text("")

    def install(exit_code=0):
        code = f"import sys; open('log', 'a').write('x'); sys.exit({exit_code})"
        launcher.install_if_changed("test", [source], stamp, [sys.executable, "-c", code], tmp_path)
        return len(log.read_text())
    source.write_text("a")
    with pytest.raises(launcher.StartError):
        install(exit_code=1)
    assert [install(), install()] == [2, 2]
    source.write_text("b")
    assert install() == 3


@pytest.mark.parametrize("model, missing", [("gemma3:12b", False), ("mistral", False), ("gemma3:4b", True)])
def test_missing_model_is_reported(monkeypatch, capsys, model, missing):
    tags = json.dumps({"models": [{"name": "gemma3:12b"}, {"name": "mistral:latest"}]})
    monkeypatch.setattr(launcher, "read", lambda url: tags)
    launcher.check_ollama("http://localhost:11434", model)
    assert (f"ollama pull {model}" in capsys.readouterr().out) is missing


def test_ollama_is_started_only_on_this_computer(monkeypatch, capsys):
    started = []
    monkeypatch.setattr(launcher, "start_ollama", lambda: started.append(1) or True)
    monkeypatch.setattr(launcher, "read", lambda url: '{"models": [{"name": "m:latest"}]}' if started else None)
    launcher.check_ollama("http://192.168.0.5:11434", "m")
    assert not started and "does not answer" in capsys.readouterr().out
    launcher.check_ollama("http://localhost:11434/", "m")
    assert started and "NOTE" not in capsys.readouterr().out


def test_running_app_only_checks_the_ai_and_opens_the_browser(monkeypatch, tmp_path):
    opened, checked = [], []
    monkeypatch.setattr(launcher, "prepare_services", checked.append)
    monkeypatch.setattr(launcher, "backend_runs", lambda: True)
    monkeypatch.setattr(launcher, "frontend_runs", lambda: True)
    monkeypatch.setattr(launcher, "update", lambda project: pytest.fail("must not update a running app"))
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    assert launcher.run(tmp_path, skip_update=False) == 0
    assert (checked, opened) == ([tmp_path], ["http://localhost:5173"])


@pytest.mark.skipif(not launcher.WINDOWS, reason="Windows only")
def test_windows_starts_the_ollama_app(monkeypatch, tmp_path):
    """'ollama list' does not start the server, only the app does."""
    started = []
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: None)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda command, **options: started.append(command))
    assert launcher.start_ollama() is False
    app = tmp_path / "Programs" / "Ollama" / "ollama app.exe"
    app.parent.mkdir(parents=True)
    app.touch()
    assert launcher.start_ollama() is True
    assert started == [[str(app), "hidden"]]


@pytest.mark.skipif(not launcher.WINDOWS, reason="Windows only")
def test_anki_is_only_started_if_it_can_receive_words(monkeypatch, tmp_path, capsys):
    started = []
    for name in ("APPDATA", "LOCALAPPDATA", "PROGRAMFILES"):
        monkeypatch.setenv(name, str(tmp_path / name))
    monkeypatch.setattr(launcher, "read", lambda url: None)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda command, **options: started.append(command))
    app = tmp_path / "LOCALAPPDATA" / "Programs" / "Anki" / "anki.exe"
    app.parent.mkdir(parents=True)
    app.touch()
    launcher.check_anki("http://127.0.0.1:8765")
    assert not started and "add-on AnkiConnect is missing" in capsys.readouterr().out
    (tmp_path / "APPDATA" / "Anki2" / "addons21" / launcher.ANKI_CONNECT).mkdir(parents=True)
    launcher.check_anki("http://127.0.0.1:8765")
    assert started == [[str(app)]]
    monkeypatch.setattr(launcher, "read", lambda url: "AnkiConnect")
    launcher.check_anki("http://127.0.0.1:8765")
    assert len(started) == 1
