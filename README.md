# Language Coach

Lokale Webanwendung zum Englischlernen.

## Architektur
- Frontend: React + TypeScript + Vite
- Backend: Python + FastAPI
- Datenbank: SQLite unter `data/database/language_coach.db`
- KI: austauschbare Provider-Schnittstelle (Mock und Anthropic-Grundintegration)
- Backup: ZIP-Export und ZIP-Import

Gesprächs- und Lerndaten bleiben lokal. Bei Nutzung eines Cloud-KI-Providers werden die für die Anfrage benötigten Gesprächsinhalte an den Anbieter übertragen.

## Voraussetzungen
- Python 3.11+
- Node.js 20+
- npm

## Start
1. `.env.example` nach `.env` kopieren.
2. Optional `ANTHROPIC_API_KEY` eintragen und `AI_PROVIDER=anthropic` setzen. Ohne API-Key läuft der Mock-Modus.
3. Windows: `start.bat`; macOS/Linux: `./start.sh`.
4. Frontend: http://localhost:5173
5. API-Dokumentation: http://127.0.0.1:8000/docs

## Backup
ZIP-Export enthält die lokale Datenbank. API-Schlüssel und `.env` werden nicht exportiert. Vor dem Import Anwendung beenden und aktuelle Daten sichern. Der Import ersetzt die lokale Datenbank.

## Status
Das Gerüst enthält Chat, lokale Datenbank, Provider-Schnittstelle sowie ZIP-Import/-Export. Strukturierte Fehleranalyse, Vokabelverwaltung, CEFR-Bewertung und Lernstatistiken sind die nächsten Ausbauschritte.
