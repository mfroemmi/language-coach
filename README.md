# Language Coach

Lokale Webanwendung zum Englischlernen.

## Architektur
- Frontend: React + TypeScript + Vite
- Backend: Python + FastAPI
- Datenbank: SQLite unter `data/database/language_coach.db`
- KI: austauschbare Provider-Schnittstelle (Ollama als Standard, Anthropic-Grundintegration, Mock)
- Backup: ZIP-Export und ZIP-Import

Gesprächs- und Lerndaten bleiben lokal. Bei Nutzung eines Cloud-KI-Providers werden die für die Anfrage benötigten Gesprächsinhalte an den Anbieter übertragen.

## Voraussetzungen
- Python 3.11+
- Node.js 20+
- npm
- [Ollama](https://ollama.com) mit einem Modell, z. B. `ollama pull gemma3:12b` (nur für `AI_PROVIDER=ollama`)

## Start
1. Windows: `start.bat` doppelklicken; macOS/Linux: `bash start.sh`.
2. Der Browser öffnet sich, sobald die Anwendung bereit ist: http://localhost:5173
3. API-Dokumentation: http://127.0.0.1:8000/docs (nur auf dem PC)

Beim Start passiert automatisch:
- **Update:** Neue Versionen von GitHub werden installiert, wenn der Branch `main` aktiv ist und es keine uncommitteten Änderungen oder eigenen Commits gibt. Sonst erscheint ein Hinweis, und der vorhandene Stand startet. Ohne Internet startet die Anwendung nach kurzer Wartezeit ebenfalls. Alles, was auf `main` gepusht wird, läuft also beim nächsten Start auf jedem Rechner.
- **Pakete:** werden nur nach einer Änderung installiert, beim ersten Start dauert das etwas länger.
- **Konfiguration:** `.env` wird aus `.env.example` angelegt, falls sie fehlt.
- **Ollama:** wird gestartet, falls es nicht läuft. Fehlt das eingestellte Modell, erscheint der passende Befehl.

Läuft die Anwendung schon, öffnet `start.bat` nur den Browser. Ein Update wird dann nicht installiert. Das Startprogramm liegt in `scripts/launcher.py`.

## Konfiguration (`.env`)
- `AI_PROVIDER`: `ollama` (Standard), `anthropic` oder `mock` (Demo-Antworten ohne KI). Andere Werte führen beim Senden zu einer Fehlermeldung.
- `AI_CONTEXT_MESSAGES`: Anzahl früherer Nachrichten, die als Kontext an die KI gehen.
- `OLLAMA_BASE_URL`, `OLLAMA_MODEL`: Adresse und Modell. Das Modell muss mit `ollama pull` installiert sein.
- `OLLAMA_TIMEOUT`: maximale Wartezeit in Sekunden. Die erste Antwort dauert länger, weil das Modell geladen wird.
- `OLLAMA_NUM_CTX`: Kontextgröße in Tokens. Größere Werte brauchen mehr Grafikspeicher.
- `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`: nur für den Anthropic-Provider.
- `ANKI_AUTO_SYNC`: `true` überträgt neue Wörter automatisch an Anki (siehe unten). Standard ist `false`.
- `ANKI_CONNECT_URL`: Adresse der Anki-Erweiterung AnkiConnect.
- `DATABASE_PATH`: relativ zum Projektverzeichnis oder absolut.

Nach Änderungen an `.env` das Backend neu starten.

## Zugriff vom Handy
Das Frontend ist immer auch im lokalen Netz erreichbar: `http://<IP-Adresse des PCs>:5173`. Die Adresse steht beim Start unter „Network“. Backend und Ollama bleiben nur auf dem PC erreichbar, das Frontend leitet Anfragen unter `/api` weiter.

Unter Windows einmalig in PowerShell als Administrator ausführen, nur im eigenen Heimnetz:

    Set-NetConnectionProfile -InterfaceAlias "WLAN" -NetworkCategory Private
    New-NetFirewallRule -DisplayName "Language Coach" -Direction Inbound -Protocol TCP -LocalPort 5173 -Profile Private -RemoteAddress LocalSubnet -Action Allow

Es gibt keinen Passwortschutz: Wer die Adresse im Netz erreicht, kann alle Daten lesen, exportieren und ersetzen. Deshalb nicht in fremden Netzen freigeben und keine Portweiterleitung im Router einrichten.

## Backup
Der ZIP-Export enthält die lokale Datenbank, aber weder `.env` noch API-Schlüssel. Eine Kopie bleibt in `data/exports/`.

Der Import läuft im Betrieb, ein Neustart ist nicht nötig. Das ZIP wird zuerst geprüft, dann werden die bisherigen Daten nach `data/backups/` gesichert und ersetzt. Zum Rückgängigmachen die Datei `before-import-*.zip` importieren.

## Tests
Windows, im Ordner `backend`:

    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python -m pytest

Frontend mit Typprüfung bauen, im Ordner `frontend`: `npm run build`

## Funktionen
- **Conversation:** Der Coach führt das Gespräch. Unter jeder eigenen Nachricht erscheint getrennt davon die Korrektur mit Fehlern, Erklärung (deutsch), Regel, natürlicheren Alternativen und Lob. Stilvorschläge zählen nicht als Fehler. Gespräche werden automatisch nach ihrem Thema benannt und lassen sich umbenennen.
- **Vocabulary:** Deutsche Wörter aus dem Chat, erfragte und falsch verwendete englische Wörter werden automatisch gespeichert. Wörter lassen sich auch selbst anlegen, bearbeiten und löschen.
- **Nachschlagen:** Ein Wort in einer Nachricht des Coaches antippen (oder mehrere Wörter markieren und anklicken) zeigt Übersetzung, Beschreibung und Beispiel passend zum Satz. Mit „Add to vocabulary“ wird es gespeichert. Unter „Add word“ genügt das englische Wort, der Rest wird automatisch ausgefüllt.
- **Wiederholung:** Abstände von 1, 3, 7, 16, 35 und 90 Tagen. „Good“ rückt eine Stufe vor, „Easy“ zwei, „Hard“ bleibt, „Forgot it“ beginnt von vorn (erneut nach 10 Minuten). Ab 16 Tagen gilt ein Wort als bekannt.
- **Anki-Export:** „Export to Anki“ lädt alle Vokabeln als Kartenstapel herunter (siehe unten).
- **Corrections:** Übersicht der letzten 100 Korrekturen.

Korrekturen stammen von einem KI-Modell und können Fehler enthalten oder übersehen.

## Vokabeln offline lernen mit Anki
1. Anki installieren: [AnkiDroid](https://play.google.com/store/apps/details?id=com.ichi2.anki) (Android, kostenlos), „AnkiMobile Flashcards“ (iPhone, kostenpflichtig) oder [Anki für den PC](https://apps.ankiweb.net).
2. Auf dem Handy unter „Vocabulary“ auf „Export to Anki“ tippen und die Datei `language-coach.apkg` mit Anki öffnen. Falls der Browser vor einem unsicheren Download warnt, liegt das an der Verbindung ohne HTTPS im Heimnetz.

Jedes Wort ergibt zwei Karten: Englisch → Deutsch und Deutsch → Englisch. Für neue oder geänderte Wörter erneut exportieren und importieren, der Lernstand in Anki bleibt dabei erhalten. In Anki selbst bearbeitete Karten können dabei überschrieben werden. Im Coach gelöschte Wörter müssen in Anki von Hand gelöscht werden. Der Lernstand in Anki und die Wiederholung im Coach sind voneinander unabhängig.

### Automatisch übertragen (Windows, optional)
Neue und geänderte Wörter gehen ohne Export an Anki auf dem PC und von dort über das kostenlose AnkiWeb an die Handys. Dabei werden die Vokabeln samt Beschreibung und Beispielsatz an AnkiWeb übertragen, Gespräche und Korrekturen nicht.

1. In Anki auf dem PC unter „Extras → Erweiterungen“ die Erweiterung AnkiConnect mit dem Code `2055492159` installieren und Anki neu starten.
2. Auf PC und Handys mit demselben AnkiWeb-Konto anmelden und **einmal von Hand synchronisieren**. Zuerst das Gerät mit dem richtigen Lernstand („Hochladen“), danach die anderen („Herunterladen“, das ersetzt dort alles).
3. In `.env` `ANKI_AUTO_SYNC=true` setzen und den Coach neu starten.

Solange Anki geöffnet ist, werden Änderungen etwa alle 30 Sekunden übertragen. Sonst warten sie, bis Anki wieder läuft. `start.bat` öffnet Anki mit. Der Stand steht auf der Seite „Vocabulary“. Nur auf einem Rechner einschalten: Zwei Coaches mit eigenen Datenbanken würden gleiche Wörter doppelt anlegen. Um alle Wörter erneut zu übertragen, `data/anki/sent.json` löschen.

## Datenbankänderungen
Migrationen (Alembic) laufen beim Start automatisch. Vorhandene Daten werden vorher als `data/backups/before-update-*.zip` gesichert. Ältere ZIP-Backups werden beim Import aktualisiert.

Neue Migration nach einer Änderung in `models.py`, im Ordner `backend`: `.venv\Scripts\python -m alembic revision --autogenerate -m "Beschreibung"`

## Status
Fertig: Chat mit Ollama, strukturierte Korrekturen, Vokabeln mit Wiederholung, ZIP-Import/-Export. Es fehlen noch CEFR-Einschätzung, Lernstatistiken und Dashboard.
