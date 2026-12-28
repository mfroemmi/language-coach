\# CLAUDE.md – English Learning Coach



\## 1. Projektziel



Entwickle eine lokale, KI-gestützte Webanwendung zum Erlernen und Verbessern der englischen Sprache.



Die Anwendung soll als persönlicher Englischtrainer funktionieren. Nutzer können freie englische Gespräche führen, erhalten ausführliche Korrekturen und bauen systematisch ihren Wortschatz und ihre Sprachkenntnisse aus.



Die Anwendung ist zunächst ausschließlich textbasiert. Sprachfunktionen können später ergänzt werden.



Die Benutzeroberfläche und die Lerninhalte sollen auf Englisch ausgerichtet sein. Deutsche Erklärungen sind insbesondere bei Korrekturen und unbekannten Vokabeln erlaubt.



\## 2. Grundlegende Anforderungen



\- Ausschließlich Englisch als Lernsprache.

\- Freie Gespräche zu unterschiedlichen Interessengebieten.

\- Automatische Einschätzung des Englischniveaus.

\- Korrektur jeder Nutzernachricht.

\- Ausführliche Erklärungen zu Grammatik- und Ausdrucksfehlern.

\- Deutsche Wörter und Passagen automatisch erkennen.

\- Erkannte deutsche Wörter als unbekannte Vokabeln speichern.

\- Vokabelverwaltung mit deutscher Übersetzung und englischen Beispielen.

\- Bewertung der Englischkenntnisse.

\- Gesprächsverläufe dauerhaft speichern.

\- Statistiken über den individuellen Lernfortschritt.

\- Lokale Datenbank.

\- Vollständiger ZIP-Export und ZIP-Import des Lernprojekts.

\- KI-Modell jederzeit austauschbar.



\## 3. Technische Architektur



\### Frontend

\- React

\- TypeScript

\- Vite

\- Responsive Webdesign



\### Backend

\- Python

\- FastAPI

\- REST API

\- Pydantic

\- SQLAlchemy



\### Datenbank

\- SQLite

\- Speicherung sämtlicher Lern- und Gesprächsdaten lokal.



\### KI-Anbindung



Die KI-Anbindung muss modular aufgebaut sein.



Unterstützte Provider:



1\. Ollama – lokale KI als Standard.

2\. Anthropic Claude API – optionaler Cloud-Provider.

3\. Mock Provider – für Tests ohne KI-Verbindung.



Die Provider dürfen nicht direkt mit der Geschäftslogik gekoppelt sein.



Empfohlene Struktur:



backend/app/ai/

\- base.py

\- factory.py

\- ollama\_provider.py

\- anthropic\_provider.py

\- mock\_provider.py



Die Provider sollen eine gemeinsame Schnittstelle implementieren.



Der aktive Provider wird über die Konfiguration ausgewählt.



Beispiel:



AI\_PROVIDER=ollama



oder:



AI\_PROVIDER=anthropic



Ollama soll über die lokale Schnittstelle erreichbar sein.



Standardadresse:



http://localhost:11434



Modelle müssen konfigurierbar sein. Keine Modellnamen unnötig fest im Quellcode hinterlegen.



\## 4. Datenschutz und Sicherheit



\- Alle Lerndaten werden lokal gespeichert.

\- Keine Übertragung von Lernhistorien an externe Dienste ohne notwendige KI-Anfrage.

\- API-Schlüssel ausschließlich in der lokalen .env-Datei speichern.

\- .env darf niemals exportiert oder in Git eingecheckt werden.

\- .env.example enthält nur Platzhalter.

\- ZIP-Backups dürfen keine API-Schlüssel enthalten.

\- ZIP-Import muss gegen manipulierte Pfade (Zip Slip) abgesichert sein.

\- Datenbankimporte müssen transaktionssicher und robust erfolgen.

\- Keine unnötige Übertragung kompletter Gesprächsverläufe an die KI.

\- Nur benötigten Gesprächskontext übertragen.



Wichtig: Bei Verwendung eines Cloud-Providers werden die jeweils übermittelten Inhalte an diesen Anbieter übertragen.



\## 5. KI-Lernfunktionen



\### 5.1 Conversation Coach



Der Conversation Coach führt natürliche englische Gespräche.



Anforderungen:

\- Natürlich und abwechslungsreich kommunizieren.

\- Auf Interessen und vorherige Aussagen eingehen.

\- Fragen stellen und Gespräche weiterführen.

\- Das aktuelle Sprachniveau berücksichtigen.

\- Nicht jede Unterhaltung in eine Grammatiklektion verwandeln.



\### 5.2 Correction Engine



Nach jeder Nutzernachricht werden Korrekturen erstellt.



Die Rückmeldung soll enthalten:



\- Originaltext.

\- Korrigierte Version.

\- Erklärung der Fehler.

\- Grammatikregeln.

\- Natürlichere Alternativformulierungen.

\- Positive Aspekte der Formulierung.



Unterscheide unbedingt zwischen tatsächlichen Fehlern und lediglich stilistischen Verbesserungen.



\### 5.3 Vocabulary Manager



Erkenne:

\- Deutsche Wörter innerhalb englischer Sätze.

\- Unbekannte englische Wörter.

\- Neue Redewendungen.

\- Häufige Wortschatzfehler.



Speichere:

\- Englisches Wort.

\- Deutsche Übersetzung.

\- Beispielsatz.

\- Wortart.

\- Erfassungsdatum.

\- Wiederholungsstatus.

\- Kenntnisstand.



Implementiere später ein Wiederholungssystem mit geeigneten Intervallen.



\### 5.4 Level Assessor



Verwende den europäischen Referenzrahmen:



\- A1

\- A2

\- B1

\- B2

\- C1

\- C2



Die Einschätzung soll sich aus mehreren Gesprächsproben ergeben.



Bewerte getrennt:

\- Grammatik.

\- Wortschatz.

\- Satzbau.

\- Ausdruck.

\- Verständlichkeit.



Eine einzelne Nachricht darf nicht zu einer endgültigen Einstufung führen.



\### 5.5 Learning Analyst



Analysiere regelmäßig:

\- Häufigste Grammatikfehler.

\- Wiederkehrende Formulierungsprobleme.

\- Wortschatzentwicklung.

\- Gesprächsaktivität.

\- Entwicklung der Sprachkompetenz.

\- Individuelle Lernschwerpunkte.



Erstelle daraus verständliche Statistiken.



\## 6. Datenbank



Mindestens folgende Datenbereiche vorsehen:



\- conversations

\- messages

\- corrections

\- vocabulary

\- vocabulary\_reviews

\- assessments

\- learning\_statistics

\- settings



Die Datenbank muss migrationsfähig aufgebaut werden.



Datenbankdatei:



data/database/language\_coach.db



Der Datenbankpfad muss zuverlässig relativ zum Projektverzeichnis aufgelöst werden.



\## 7. ZIP-Import und ZIP-Export



Die Anwendung benötigt eine Backup-Funktion.



Export:

\- SQLite-Datenbank.

\- Gesprächsverläufe.

\- Vokabeln.

\- Korrekturen.

\- Bewertungen.

\- Lernstatistiken.

\- Weitere notwendige Lerndaten.



Nicht exportieren:

\- .env

\- API-Schlüssel

\- Zugangsdaten

\- temporäre Dateien



Import:

\- ZIP-Datei validieren.

\- Archiv gegen manipulierte Pfade absichern.

\- Datenbank prüfen.

\- Vorherige Daten sichern.

\- Import sicher durchführen.

\- Fehler verständlich melden.



\## 8. Benutzeroberfläche



Die Anwendung soll modern, übersichtlich und responsiv sein.



Geplante Bereiche:



1\. Dashboard

2\. Conversation

3\. Vocabulary

4\. Corrections

5\. Learning Statistics

6\. Settings



Im Dashboard sollen folgende Informationen erscheinen:



\- Aktuelles geschätztes Sprachniveau.

\- Anzahl der Gespräche.

\- Neue Vokabeln.

\- Häufigste Fehler.

\- Lernaktivität.

\- Entwicklung des Lernfortschritts.



Im Chat sollen englische Antworten und Korrekturen klar voneinander unterscheidbar sein.



\## 9. Entwicklungsvorgaben



Arbeite modular und nachvollziehbar.



\- Keine unnötig komplexen Agentensysteme.

\- Zunächst klar definierte Backend-Services verwenden.

\- KI-Funktionen voneinander trennen.

\- Geschäftslogik nicht in React-Komponenten unterbringen.

\- Typisierte API-Schnittstellen verwenden.

\- Fehler sauber behandeln.

\- Logging integrieren.

\- Automatisierte Tests schreiben.

\- Keine Zugangsdaten oder Geheimnisse in den Quellcode schreiben.



n8n und autonome Agenten sind zunächst nicht erforderlich. Die Architektur soll spätere Erweiterungen ermöglichen.



\## 10. Bekannte Aufgaben am vorhandenen Projekt



Vor der Erweiterung zunächst den gesamten vorhandenen Projektcode untersuchen.



Insbesondere prüfen:



1\. Datenbankpfad in .env.example und backend/app/config.py.

2\. Datenbankpfad muss data/database/language\_coach.db sein.

3\. ZIP-Import muss offene Datenbankverbindungen korrekt behandeln.

4\. Datenbankexport muss konsistent sein.

5\. Frontend und Backend müssen sauber miteinander kommunizieren.

6\. Startskripte müssen unter Windows funktionieren.

7\. Konfiguration und Umgebungsvariablen müssen einheitlich verwendet werden.



Keine bestehenden Funktionen ohne Grund entfernen.



\## 11. Entwicklungsreihenfolge



Arbeite in diesen Phasen:



\### Phase 1

Vorhandenes Projekt analysieren, Fehler beheben und Startfähigkeit sicherstellen.



\### Phase 2

Ollama Provider vollständig integrieren und lokal testen.



\### Phase 3

Anthropic Provider ergänzen und Provider-Wechsel ermöglichen.



\### Phase 4

Conversation Coach und strukturierte KI-Korrekturen implementieren.



\### Phase 5

Vocabulary Manager und Wiederholungssystem implementieren.



\### Phase 6

Niveaueinschätzung und Bewertungssystem ergänzen.



\### Phase 7

Lernstatistiken und Dashboard entwickeln.



\### Phase 8

ZIP-Import und Export vollständig testen und absichern.



\### Phase 9

Gesamtsystem testen, Dokumentation aktualisieren und Installation vereinfachen.



\## 12. Arbeitsweise für Claude Code



Beginne nicht damit, das gesamte Projekt auf einmal umzubauen.



Arbeite schrittweise.



Vor jeder größeren Änderung:



1\. Bestehende Dateien untersuchen.

2\. Auswirkungen der Änderung erklären.

3\. Umsetzung planen.

4\. Änderungen durchführen.

5\. Tests ausführen.

6\. Ergebnisse dokumentieren.



Nach jeder Phase:

\- Geänderte Dateien nennen.

\- Implementierte Funktionen beschreiben.

\- Ausgeführte Tests nennen.

\- Offene Probleme dokumentieren.

\- Nächste Phase vorschlagen.



Keine Funktionen als fertig melden, wenn sie nicht implementiert und getestet wurden.



\## 13. Erstes Arbeitsziel



Beginne mit Phase 1.



Analysiere das vorhandene Projekt vollständig.



Erstelle zuerst einen kurzen technischen Bericht über:

\- Projektstruktur.

\- Bestehende Funktionen.

\- Fehler und Risiken.

\- Fehlende Komponenten.

\- Konkrete Korrekturen.



Anschließend behebe die bekannten Fehler und stelle sicher, dass Frontend und Backend lokal startfähig sind.



Warte mit neuen Lernfunktionen, bis die technische Grundlage zuverlässig funktioniert.



