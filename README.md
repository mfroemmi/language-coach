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
1. `.env` wird beim ersten Start automatisch aus `.env.example` angelegt.
2. Ollama starten. Alternativ in `.env` einen anderen Provider wählen (siehe Konfiguration).
3. Windows: `start.bat`; macOS/Linux: `./start.sh`.
4. Frontend: http://localhost:5173
5. API-Dokumentation: http://127.0.0.1:8000/docs

## Konfiguration (`.env`)
- `AI_PROVIDER`: `ollama` (Standard), `anthropic` oder `mock` (Demo-Antworten ohne KI). Andere Werte führen beim Senden zu einer Fehlermeldung.
- `AI_CONTEXT_MESSAGES`: Anzahl früherer Nachrichten, die als Kontext an die KI gehen.
- `OLLAMA_BASE_URL`, `OLLAMA_MODEL`: Adresse und Modell. Das Modell muss mit `ollama pull` installiert sein.
- `OLLAMA_TIMEOUT`: maximale Wartezeit in Sekunden. Die erste Antwort dauert länger, weil das Modell geladen wird.
- `OLLAMA_NUM_CTX`: Kontextgröße in Tokens. Größere Werte brauchen mehr Grafikspeicher.
- `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`: nur für den Anthropic-Provider.
- `DATABASE_PATH`: relativ zum Projektverzeichnis oder absolut.

Nach Änderungen an `.env` das Backend neu starten.

## Backup
Der ZIP-Export enthält die lokale Datenbank, aber weder `.env` noch API-Schlüssel. Eine Kopie bleibt in `data/exports/`.

Der Import läuft im Betrieb, ein Neustart ist nicht nötig. Das ZIP wird zuerst geprüft, dann werden die bisherigen Daten nach `data/backups/` gesichert und ersetzt. Zum Rückgängigmachen die Datei `before-import-*.zip` importieren.

## Tests
Windows, im Ordner `backend`:

    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python -m pytest

Frontend mit Typprüfung bauen, im Ordner `frontend`: `npm run build`

## Status
Das Gerüst enthält Chat, lokale Datenbank, Provider-Schnittstelle sowie ZIP-Import/-Export. Strukturierte Fehleranalyse, Vokabelverwaltung, CEFR-Bewertung und Lernstatistiken sind die nächsten Ausbauschritte.
