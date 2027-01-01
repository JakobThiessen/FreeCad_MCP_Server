# Mehrere Agenten

[English](MULTI_AGENT.md) | **Deutsch**


## Mehrere Agenten gleichzeitig (eine FreeCAD-Instanz je Agent)

Alle Agenten teilen den Zustand der FreeCAD-Instanz, mit der sie sprechen: aktives Dokument, Undo-Verlauf, Auswahl und Jobs; die
Bridge arbeitet Anfragen nacheinander ab. Zwei Agenten auf einer Instanz können sich daher Dokumente umschalten oder gegenseitig
rückgängig machen. Sicher ist **eine FreeCAD-Instanz pro Agent, jede auf eigenem Port**:

1. Jede FreeCAD-Instanz mit eigenem Port starten: `FREECAD_MCP_PORT=9875` für die erste, `FREECAD_MCP_PORT=9876` für die zweite
   (Variable vor dem Start von FreeCAD setzen; sie überschreibt die gespeicherte Port-Einstellung; `FREECAD_MCP_HOST` ebenso, nur Loopback).
   Bei Start von der Kommandozeile je Instanz ein eigenes Profil verwenden (`freecad -u user2.cfg -s system2.cfg`).
2. Den MCP-Server jedes Agenten mit derselben Variable starten, z. B. im `env`-Block seiner MCP-Konfiguration
   (`"env": {"FREECAD_MCP_PORT": "9876"}`), dann `connect` ohne Argumente aufrufen; unveränderte Standardwerte folgen der Variable.
3. Dokumente dürfen in verschiedenen Instanzen sogar gleich heißen; nichts wird geteilt. Ein ungültiger `FREECAD_MCP_PORT` ist ein
   Fehler und kein stiller Rückfall. Ist ein Port belegt, meldet die FreeCAD-Konsole das und nennt die Variable.

Geprüft durch `tests/live_agents_instances.py` (zwei Instanzen, zwei MCP-Server, gleichzeitige Änderungen, Undo/Löschen in einer
Instanz lässt die andere unberührt): FreeCAD 1.1.4 und 26.3.0 unter Windows und Linux/WSL2. Eine Instanz von mehreren Agenten zu
teilen bleibt möglich, ist aber ohne die opt-in Dokumentsperren unten nicht isoliert.

## Mehrere Agenten auf einer FreeCAD-Instanz (opt-in Dokumentsperren)

Müssen sich zwei Agenten eine Instanz teilen (z. B. einer baut, einer prüft), FreeCAD mit `FREECAD_MCP_LOCKS=1` und die MCP-Server mit
`FREECAD_MCP_TOOLSETS=all,coordination` starten (4 weitere Tools: `claim_document`, `release_document`, `get_document_locks`, `get_activity_log`; 237
insgesamt). Jeder MCP-Server nennt sich über `FREECAD_MCP_AGENT_ID` (1..64 Zeichen aus Buchstaben, Ziffern, `.`, `_`, `-`; Standard: eine
zufällige `agent-...`-ID je Serverprozess).

- Ein Agent **beansprucht** ein Dokument (`claim_document`, Standard 15 Minuten, höchstens 4 Stunden; erneuter Aufruf verlängert).
  **Lesen** dürfen weiterhin alle; jede **Änderung** eines anderen Agenten (einzelnes Tool, `execute_batch`, `start_batch_job`,
  Undo/Redo, Speichern, Schließen, Löschen) endet mit `document_locked`. Der Fehler nennt Eigentümer, `since` und `expires_at` in
  `diagnostics`; das Modell bleibt unverändert.
- Nicht beanspruchte Dokumente bleiben für alle schreibbar, bestehende Abläufe blockieren also nicht plötzlich. `create_document`,
  `open_document`, `activate_document` und Ansichtsänderungen sind immer erlaubt; jedes Modellier-Tool nennt sein Dokument mit
  `doc_name`, das Aktivieren eines Dokuments lenkt Schreibzugriffe anderer Agenten also nicht um.
- Es gibt keinen Heartbeat: Ein verschwundener Agent hält seine Sperre bis `expires_at`. Ein Neustart von FreeCAD löscht alle Sperren.
  Früh freigeben mit `release_document`.
- Seit 2.0.0 nennt jeder ändernde Aufruf sein Dokument und lässt sich damit immer gegen die Sperren prüfen; ein Aufruf ohne Dokument wird mit `document_required` abgewiesen.
- Die Granularität ist das **Dokument**, nicht Objekt oder Body (Undo, Recompute und Transaktionen gelten in FreeCAD je Dokument).
  Sollen zwei Agenten gleichzeitig ein Produkt bauen, bekommt jedes Teil ein eigenes Dokument; zusammengefügt wird in einer Assembly.
- Sperren sind **Schutz vor Versehen, keine Sicherheit**: Die Agenten-ID ist ein Etikett, die Bridge hat keine Authentifizierung
  (siehe Sicherheit), und der reine Entwicklerpfad `execute` ist nicht abgedeckt. Ohne `FREECAD_MCP_LOCKS=1` meldet `claim_document`
  `locks_disabled` und nichts wird blockiert; `get_capabilities` zeigt `document_locks.enabled`.

**Wer hat was geändert (`get_activity_log`):** Die Bridge hält die letzten 500 ändernden Aufrufe im Speicher (Zeit, Agenten-ID, Operation wie `part_ops.make_box`, Dokumente, Status `ok`, ein Fehlercode wie `document_locked` oder `queued` mit `job_id` bei Batch-Jobs). Lesende Aufrufe werden nicht protokolliert, Argumente nicht gespeichert. Filter mit `agent`. Job-Einträge (`get_job`) tragen `submitted_by`. Ein abgewiesener Schreibzugriff nennt den Anfragenden in `diagnostics.requested_by`. Das Protokoll geht beim Neustart verloren; Agenten-IDs sind Etiketten, kein Beweis.

Geprüft durch `tests/live_agents_locks.py` (eine gesperrte und eine normale Instanz, zwei MCP-Server mit verschiedenen Agenten-IDs:
Beanspruchen, fremder Schreibzugriff/Batch/Job abgewiesen, Eigentümer und freie Dokumente schreibbar, Freigabe, Ablauf,
`locks_disabled`) und `tests/test_locks.py` (Host: Regeln, Ablauf, Einstufung jeder Bridge-Operation als lesend, Sitzung oder schreibend mit `doc_name`).
