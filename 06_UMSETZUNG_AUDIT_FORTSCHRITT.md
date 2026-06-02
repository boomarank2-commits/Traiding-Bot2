# 06_UMSETZUNG_AUDIT_FORTSCHRITT.md

## Zweck

Diese Datei dokumentiert die Umsetzung der README-Wahrheit aus `00` bis `05`.
Sie ist kein Ersatz fuer die fachlichen READMEs.
Sie haelt fest:
- was am bestehenden Bot geprueft wurde
- welche Ist/Soll-Luecken gefunden wurden
- welche Entscheidungen fuer die Umsetzung getroffen wurden
- welche Aenderungen erledigt sind
- welche offenen Punkte als naechstes bearbeitet werden

## Arbeitsregel

Der bestehende Bot wird erweitert und korrigiert.
Es wird keine parallele zweite Architektur aufgebaut.
Vor neuen Komponenten wird geprueft, ob vorhandene Dateien erweitert werden koennen.

## Start-Audit 2026-05-31

Gepruefte Hauptstruktur:
- `backtest/`: Runner, Optimizer, Candidate Builder, Progress Writer, Reports existieren.
- `core/`: Engine, Portfolio, Position, Risk, Execution, Fees, Slippage und Binance-Regeln existieren.
- `ui/`: App, API, State und UI-Modelle existieren.
- `configs/`: `default_config.json`, `runtime_config.json`, `candidate_config.json`, `active_config.json` existieren.
- `strategies/`: mehrere Strategiefamilien-Dateien existieren.
- `data_pipeline/`: Downloader, Updater, Validator, Feature Builder, Data Catalog existieren.
- `live/` und `paper/`: Runner/Adapter existieren.
- `tests/`: vorhandene Tests fuer Engine, Long-only, Kapital, Reports, Datenvalidierung und Kommunikationsregeln existieren.

Erste Bewertung:
- Die Grundstruktur passt zum README-Ziel und soll erweitert werden.
- Die erste technische Prioritaet ist die Single Source of Truth fuer Runs.
- Danach folgen Router-/Situation-Setup-Reports, UI-Anzeige und Sperrlogik.

## Offene Pruefpunkte

1. `configs/runtime_config.json` gegen README-Schema pruefen.
2. `backtest/progress_writer.py`, `backtest/runner.py`, `run_backtest_worker.py` und `ui/api.py` auf aktive `run_id`-Wahrheit pruefen.
3. Klaeren, ob alte `progress.json`, `summary.json` oder `candidate_config.json` als aktuelle Wahrheit gelesen werden koennen.
4. Tests fuer inkonsistente Runtime-Zustaende ergaenzen.
5. Danach Situation-Cluster-/Router-Artefakte gegen README 01/02/04 pruefen.

## Umsetzung 2026-05-31 - Runtime-Wahrheit

Geaendert:
- `ui/api.py`
- `backtest/runner.py`
- `tests/test_file_communication_rules.py`

Erledigt:
- UI/API liest alte `progress.json`, `summary.json` und `optimizer_report.json` nicht mehr automatisch als aktuelle Wahrheit, wenn keine `active_run_id` gesetzt ist.
- `runtime_config.json` fuehrt jetzt aktive Pfade: `active_report_dir`, `active_progress_path`, `final_summary_path`.
- `runtime_config.json` fuehrt `runtime_consistency_status` und `runtime_consistency_errors`.
- Kandidatenuebernahme wird blockiert, wenn Runtime-Zustand inkonsistent ist oder `candidate_config.json` nicht zur aktuellen `active_run_id` gehoert.
- Testtrade wird bei inkonsistentem Runtime-Zustand blockiert.
- Runtime-Konflikte werden in `logs/errors.log` dokumentiert.
- Tests verhindern Rueckfall auf alte Progress-Daten ohne aktive `run_id`.

Verifikation:
- `python -m pytest`
- Ergebnis: 26 Tests bestanden.

Naechster Schwerpunkt:
- Report- und Router-Artefakte an README 01/02/04 angleichen: `situation_id`, `setup_id`, Strategiefamilie, Strategievariante und Router-Entscheidung muessen durchgaengig sichtbar sein.

## Umsetzung 2026-05-31 - Report-/Router-Sichtbarkeit

Geaendert:
- `backtest/reports.py`
- `backtest/runner.py`
- `ui/app.py`
- `tests/test_reports_schema.py`
- `tests/test_file_communication_rules.py`

Erledigt:
- CSV-Schemas enthalten jetzt durchgaengig `situation_id`, `situation_name`, `setup_id`, `router_key`, `strategy_family` und `strategy_variant`.
- Trades, Marktphasen, Strategie-Wechsel, Kandidaten, Rohsignaldiagnosen, Exit-Diagnosen und Setup-Performance erhalten die gleiche Setup-Identitaet.
- Router-Setups enthalten explizit Strategiefamilie, Strategievariante und Setup-ID.
- UI-Panel wurde von grober Phase-/Strategie-Sicht auf Situation-/Router-Setup-Sicht geschaerft.
- UI zeigt Runtime-Konsistenzstatus und Runtime-Konflikte sichtbar an.
- Benutzer-Startpfad wurde abgesichert: `Start_Bot_UI.bat` muss in den Projektordner wechseln und `python -m ui.app` starten.
- UI-Backtest-Start muss `run_backtest_worker.py` mit `cwd` auf dem Projektroot starten.

Verifikation:
- `python -m compileall backtest ui tests`
- `python -m pytest`
- Ergebnis: 31 Tests bestanden.

Offene technische Luecken:
- Die bestehende Trainingslogik nutzt bereits dynamische Cluster und Kandidaten, muss aber weiter gegen das README-Ziel geprueft werden: keine globale Strategie-Interpretation, keine feste Kataloglogik als Endzustand.

## Umsetzung 2026-05-31 - Strikte Situation-Router-Regel

Geaendert:
- `backtest/runner.py`
- `tests/test_router_routing_rules.py`

Erledigt:
- Wenn im Blindtest eine `situation_id` erkannt wird, muss der Router exakt fuer diese `situation_id` ein Setup haben.
- Ein unbekanntes `situation_id` darf nicht mehr still auf ein groberes `phase_id`-Setup ausweichen.
- Legacy-Fallback auf `phase_id` bleibt nur fuer alte/diagnostische Records ohne `situation_id` erhalten.
- `router/router.json` dokumentiert die strengere Routing-Policy.

Verifikation:
- `python -m compileall backtest ui tests`
- `python -m pytest`
- Ergebnis: 33 Tests bestanden.

Naechster Schwerpunkt:
- Candidate-/Active-Config muessen die Router- und Situation-Setup-Identitaet vollstaendig erhalten.
- UI-Sperren fuer Paper/Live/Testtrade muessen weiter gegen README 03/04 geprueft werden.

## Umsetzung 2026-05-31 - Paper/Live/Testtrade-Sperren

Geaendert:
- `core/runtime_guard.py`
- `paper/paper_runner.py`
- `live/live_runner.py`
- `tests/test_runtime_trading_guard.py`
- `tests/test_backtest_paper_parity.py`

Erledigt:
- Gemeinsamer Runtime-Guard blockiert Trading ohne bewusst uebernommene `active_config.json`.
- Gemeinsamer Runtime-Guard blockiert Trading bei `inconsistent_runtime_state` oder vorhandenen Runtime-Konflikten.
- Gemeinsamer Runtime-Guard blockiert Trading waehrend Backtest-/Download-/Validierungs-/Optimierungsprozessen.
- `PaperRunner` verarbeitet Signale nicht mehr, wenn die README-Sperren greifen.
- `LiveRunner.status()` meldet blockierende Runtime-Gruende statt nur pauschal `ready`.
- Alter Paper-Parity-Test wurde an die README-Wahrheit angepasst: Paper darf dieselbe Engine nutzen, aber nur mit aktiver uebernommener Config und konsistenter Runtime.

Verifikation:
- `python -m compileall backtest core live paper ui tests`
- `python -m pytest`
- Ergebnis: 38 Tests bestanden.

Offene technische Luecken:
- Der echte Startpfad `Start_Bot_UI.bat` wurde als Smoke-Test ausgefuehrt. Ergebnis: ein `python -m ui.app`-Prozess wurde gestartet und kontrolliert wieder beendet.
- Die echte Backtest-Ausfuehrung ueber den UI-Klick ist noch nicht mit einem vollstaendigen langen Lauf verifiziert; dafuer muessen Datenstand und Laufzeitbudget bewusst bewertet werden.
- Die Trainingslogik muss weiter fachlich geprueft werden: dynamische Situation-Cluster existieren, aber die Qualitaet/Abdeckung bis zum finalen README-Ziel ist noch nicht abschliessend bewiesen.

## Umsetzung 2026-05-31 - Worker-Startwahrheit

Geaendert:
- `ui/api.py`
- `tests/test_file_communication_rules.py`

Gefunden:
- Ein direkter Start von `run_backtest_worker.py` konnte vor dem eigentlichen Runner-Start noch eine alte `active_run_id` in `runtime_config.json` stehen lassen.
- Ueber den normalen UI-Button wurde die Runtime vorher bereits bereinigt, aber der Worker selbst war nicht defensiv genug.

Erledigt:
- `_backtest_worker()` setzt beim Start jetzt selbst `active_run_id`, `active_report_dir`, `active_progress_path` und `final_summary_path` auf `None`.
- Runtime-Konsistenz wird beim Worker-Start explizit auf `consistent` ohne Fehler gesetzt.
- Regressionstest verhindert, dass ein Worker mit alter Run-Wahrheit in die Datenphase geht.

Verifikation:
- `python -m compileall backtest core live paper ui tests`
- `python -m pytest`
- Ergebnis: 39 Tests bestanden.

End-to-End-Hinweis:
- Ein kurzer direkter Worker-Smoke-Test mit 1-Minuten-Budget lief laenger als das 5-Minuten-Tool-Timeout und wurde kontrolliert beendet.
- Dabei wurde kein fertiger neuer Report erzeugt; die Beobachtung ist als Performance-/E2E-Pruefpunkt offen, nicht als fachlicher Erfolg.

## Umsetzung 2026-05-31 - Vor-Backtest-Datenregel geschaerft

Geaendert:
- `01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md`
- `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`
- `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`
- `05_FINAL_BOT_ZIEL.md`
- `data_pipeline/updater.py`
- `ui/api.py`
- `tests/test_backtest_data_refresh.py`
- `tests/test_file_communication_rules.py`

Erledigt:
- READMEs dokumentieren jetzt verbindlich: Vor jedem Backtest werden alle Datenarten aus dem Datenkatalog geprueft.
- Fehlende ladbare Daten muessen heruntergeladen werden.
- Vorhandene Daten werden auf Vollstaendigkeit, Validitaet und Alter geprueft.
- Daten aelter als der Aktualitaetsgrenzwert, Standard `7 Tage`, werden aktualisiert.
- Backtest startet erst, wenn Pflichtdaten nicht blockierend sind.
- Live-Daten sammeln weiter, sobald der Bot an ist, unabhaengig vom Backtest.
- Alle vorhandenen, validierten, aktuellen und fachlich sinnvollen Daten sollen fuer das bestmoegliche realistische Ergebnis verwendet werden.
- Unreife Live-/Snapshot-Daten, z. B. 10 Tage BookTicker oder Orderbuch, duerfen `diagnostic_only` oder `not_included` bleiben und keinen positiven Uebernahmevorteil erzeugen.
- Die kurzzeitig eingefuehrte Backtest-Abkuerzung, optionale Live-Daten beim Backtest-Start nicht zu aktualisieren, wurde zurueckgenommen, weil sie nicht zur neuen README-Regel passt.
- `refresh_backtest_data(..., refresh_optional_live=False)` bleibt nur als technische Option/testbarer Sonderfall erhalten, wird vom normalen UI-Backtest aber nicht genutzt.

Verifikation:
- `python -m compileall data_pipeline ui tests`
- `python -m pytest`
- Ergebnis: 41 Tests bestanden.

Aktueller E2E-Stand:
- Direkter Worker-Smoke-Test mit 1-Minuten-Budget lief 10 Minuten und blieb in der Datenaktualisierung.
- Prozess wurde kontrolliert beendet.
- `runtime_config.json` wurde auf `failed`, ohne aktive `run_id`, ohne aktive Pfade und mit `runtime_consistency_status=consistent` gesetzt.
- Kein Python-Prozess laeuft danach weiter.

Offener Punkt:
- Der Vor-Backtest-Datenrefresh kann real laenger dauern als ein kurzer Tool-Smoke-Test. Das ist fachlich korrekt, muss aber fuer UI/Progress/Timeouts weiter benutzerfreundlich gemacht werden.

## Umsetzung 2026-05-31 - UI-E2E-Backtest-Start und AggTrades-Fehler

Geaendert:
- `data_pipeline/updater.py`
- `ui/api.py`
- `backtest/runner.py`
- `backtest/progress_writer.py`
- `tests/test_backtest_data_refresh.py`

Gefundene Ursache AggTrades:
- `data/raw/binance/ETHUSDC/agg_trades/ETHUSDC_agg_trades.csv` war vorhanden und enthielt ca. 461000 Zeilen.
- Im selben Ordner lag auch `download_manifest.json`.
- `_refresh_agg_trades()` verwendete vorher den allgemein neuesten Dateipfad aus dem Ordner.
- Dadurch konnte `download_manifest.json` statt der CSV als neueste Datei gelesen werden.
- `_csv_available_days(..., "T")` fand in der JSON-Datei keine Trade-Zeitstempel und meldete `available_days=0`.
- Ergebnis: AggTrades wurde faelschlich als `missing`/`Mindesthistorie nicht erreicht` markiert, obwohl die CSV ausreichend Historie hatte.

Gefundene Ursache schneller `failed`-Status:
- Der Worker blockierte korrekt auf Pflichtdaten, aber die Pflichtdatenbewertung war wegen der falschen AggTrades-Dateiauswahl falsch.
- `refresh_backtest_data()` schrieb `blocking_backtest=true`, danach brach `_backtest_worker()` ab.
- Die Meldung war zu grob und zeigte dem Nutzer nicht konkret genug, welcher Datensatz blockierte.

Erledigt:
- `_refresh_agg_trades()` nutzt jetzt gezielt `ETHUSDC_agg_trades.csv` und nie mehr zufaellig `download_manifest.json` fuer Readiness.
- Ein vorheriger `missing`-Status erzwingt keinen erneuten Download mehr, wenn die CSV aktuell und ausreichend ist.
- Blockierende Download-/Datenbereitschaftsfehler schreiben jetzt konkrete Details in `runtime_config.json`: Datentyp, Pfad, Status und Grund.
- Fehlerpfad `_failed_download_payload()` korrigiert: kein undefinierter `request`-Zugriff mehr.
- `BacktestRunner` schreibt zusaetzliche sichtbare Phasen: `loading_klines`, `selecting_windows`, `loading_context`, `feature_build`, `phase_discovery`.
- `backtest/progress_writer.py` spiegelt Progress des aktiven Runs in `runtime_config.json`, wenn `active_run_id` passt.

UI-naher E2E-Smoke:
- UI wurde ueber `Start_Bot_UI.bat` gestartet.
- Da hier keine stabile GUI-Klickautomation verfuegbar war, wurde der vorhandene UI-Autostart-Mechanismus (`auto_start_backtest=true`) genutzt. Dadurch ruft die echte UI beim Start denselben `TradingBotApi.start_backtest()`-Pfad auf wie der Button.
- Beobachteter Run: `run_20260531_141141`.
- `download_status.json`: `overall_status=current`, `blocking_backtest=false`.
- AggTrades: `status=current`, `progress_pct=100`, `available_days=15`, `required_min_days=7`, `included_in_backtest=true`.
- Runtime: `active_run_id=run_20260531_141141`, `active_report_dir` und `active_progress_path` passend zur Run-ID, `runtime_consistency_status=consistent`.
- Der Lauf ging nicht schnell auf `failed`, sondern erreichte sichtbar `feature_build`.
- Der Smoke wurde danach bewusst beendet, damit keine von Codex gestarteten UI-/Worker-Prozesse offen bleiben.

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 42 Tests bestanden.

Bewusst offen:
- Ein kompletter 60-Minuten-UI-Lauf bis finalem `summary.json` wurde in diesem Schritt nicht abgewartet.
- Der Feature-Aufbau kann weiterhin laenger dauern; die Phase ist jetzt sichtbar, aber innerhalb des rechenintensiven Funktionsaufrufs gibt es noch keine feingranulare Prozentanzeige.

## Umsetzung 2026-05-31 - UI-naher Voll-Lauf bis `summary.json`

Geaendert:
- `backtest/runner.py`
- `backtest/progress_writer.py`

Warum geaendert:
- Beim vorherigen UI-nahen Smoke war `feature_build` zwar erreicht, wirkte aber waehrend des rechenintensiven Feature-Aufbaus zu lange statisch.
- Fuer den Voll-Lauf musste sichtbar sein, dass der Bot in `feature_build` weiterarbeitet und nicht eingefroren ist.

Erledigt:
- `feature_build` schreibt jetzt zusaetzliche Heartbeat-Felder:
  - `current_step`
  - `processed_rows`
  - `processed_feature_group`
- Diese Felder werden fuer den aktiven Run auch nach `configs/runtime_config.json` gespiegelt.
- Der UI-nahe Startpfad wurde wieder ueber `Start_Bot_UI.bat` mit `auto_start_backtest=true` ausgefuehrt. Damit nutzt der Lauf denselben `TradingBotApi.start_backtest()`-Pfad wie der normale UI-Button.

Zwischenfehler und Reparatur:
- Erster Reparatur-Run: `run_20260531_141905`.
- Ursache: `_progress()` akzeptierte die neuen Heartbeat-Felder noch nicht und brach mit `unexpected keyword argument 'current_step'` ab.
- Reparatur: `_progress()` wurde um `current_step`, `processed_rows` und `processed_feature_group` erweitert.
- Danach:
  - `python -m compileall backtest core data_pipeline live paper ui tests`
  - gezielte Regressionstests
  - Ergebnis: erfolgreich.

Finaler UI-naher Voll-Lauf:
- Run-ID: `run_20260531_142140`
- Finaler Status: `completed_with_non_adoptable_best_candidate`
- `summary.json`: vorhanden
- `progress.json`: final, `progress_pct=100`
- Runtime-Wahrheit: konsistent
- `active_run_id`, `active_report_dir`, `active_progress_path` und `final_summary_path` zeigen alle auf `run_20260531_142140`.
- Keine alten Run-Daten wurden als aktuelle Wahrheit angezeigt.
- Nach Abschluss wurde die von Codex gestartete UI-Instanz beendet; danach lief kein Python-Prozess mehr.

Beobachteter Ablauf:
- Datenpruefung abgeschlossen: `download_status.json` war `overall_status=current`, `blocking_backtest=false`.
- AggTrades: `status=current`, `available_days=15`, `required_min_days=7`, `included_in_backtest=true`.
- `feature_build` abgeschlossen.
- `training_optimization` gestartet und abgeschlossen.
- `blindtest` gestartet und abgeschlossen.
- Reports wurden vollstaendig geschrieben.

Finale Kennzahlen aus `summary.json`:
- `readme_compliant_backtest=true`
- `real_training_backtest_completed=true`
- `phase_discovery_done=true`
- `situation_clustering_done=true`
- `per_cluster_optimization_done=true`
- `router_artifact_written=true`
- `frozen_router_blindtest_done=true`
- `tested_candidates=11856`
- `valid_candidates=0`
- Bester Kandidat: `strong_breakout`, `cluster_21`, nur diagnostisch
- Ablehnungsgrund: `recent_training_segment_not_profitable`
- Empfehlung: `best_candidate_not_adoptable: recent_training_segment_not_profitable`

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 42 Tests bestanden.

Bewusst offene Luecken:
- `phase_discovery` hat noch keinen eigenen feingranularen Heartbeat; im Voll-Lauf war sie nicht kaputt, kann aber waehrend laengerer Phasen statisch wirken.
- In `data_inputs.json` zeigt der AggTrades-Eintrag als Pfad noch `download_manifest.json`, obwohl die Readiness/Feature-Nutzung auf der CSV basiert. Das ist kein Laufblocker, sollte aber fuer Report-Eindeutigkeit korrigiert werden.
- Tradeflow-/Taker-Features wurden genutzt, enthalten aber noch sehr viele fehlende Minuten (`missing_pct` ca. 98.76%). Das wird korrekt als Datenreife-Thema sichtbar und darf keinen Kandidaten positiv uebernehmbar machen.

## Umsetzung 2026-05-31 - README-konforme Cluster-Obergrenze

README-Anforderung:
- README 01/02/05 erlauben bis zu 100 gelernte Phasen/Situationen pro Backtest-Lauf, ohne diesen Wert zu erzwingen.
- Die Anzahl muss aus dem Trainingsfenster entstehen.
- Der Bot darf nicht hart auf wenige grobe Phasen begrenzt werden.

Gefundene Ist-Abweichung:
- `backtest/runner.py` begrenzte `_discover_phase_clusters()` hart auf maximal 24 Cluster:
  `min(24, ...)`.
- Dadurch waren bis zu 100 Situationen technisch nicht erreichbar.

Geaendert:
- `backtest/runner.py`
- `tests/test_readme_cluster_discovery.py`

Erledigt:
- Die alte harte 24er-Obergrenze wurde entfernt.
- `_select_situation_cluster_count()` waehlt die Clusteranzahl jetzt datengetrieben anhand der Trainingsvektor-Dichte.
- Die README-Obergrenze ist jetzt `100`.
- Das Risiko-/Aggressionsprofil kann die Granularitaet konservativer oder aggressiver machen, ohne die README-Obergrenze zu ueberschreiten.
- `cluster_selection` wird in der Phase-Discovery-Struktur reportbar hinterlegt:
  - `selected_cluster_count`
  - `readme_allowed_max_cluster_count`
  - `selection_reason`
  - `training_vector_count`
  - `risk_profile`
  - `legacy_hard_cap_24_active=false`

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 44 Tests bestanden.

Bewusst offen:
- Die Strategiefamilien-Zuordnung je Cluster ist weiterhin teilweise regelbasiert ueber Cluster-Zentroiden.
- Der Kandidaten-/Parameterraum ist weiterhin begrenzt und noch nicht voll README-konform frei datengetrieben.
- Ein neuer langer UI-Backtest wurde fuer diese eng begrenzte Code-Korrektur nicht gestartet.

## Umsetzung 2026-05-31 - Tradeflow-Reife und Router-Entscheidungen

README-Anforderung:
- Unreife Tradeflow-/Taker-Daten duerfen nicht positiv zur Kandidatenuebernahme beitragen.
- Reports muessen klar zeigen, ob Microstructure-Daten `diagnostic_only`, `not_included` oder wirklich verwendbar waren.
- Der eingefrorene Router muss im Blindtest nachvollziehbar machen, welche Situation erkannt wurde und ob `trade`, `no_trade` oder `hold` entschieden wurde.

Gefundene Ist-Abweichung:
- Tradeflow-Reports konnten trotz sehr niedriger Abdeckung als nicht-diagnostisch erscheinen.
- Merge-Features konnten positive Tradeflow-Werte in das Feature-Set schreiben, obwohl die Abdeckung fuer positive Nutzung nicht reif war.
- `router/router.json` dokumentierte die Tradeflow-Reife nicht vollstaendig.
- `router/router_decisions.csv` fehlte als expliziter Nachweis der Blindtest-Entscheidungen.
- `data_inputs.json` konnte fuer AggTrades den `download_manifest.json`-Pfad statt der fachlich verwendeten `ETHUSDC_agg_trades.csv` anzeigen.

Geaendert:
- `data_pipeline/tradeflow_features.py`
- `backtest/runner.py`
- `backtest/reports.py`
- `tests/test_tradeflow_readme_rules.py`
- `tests/test_reports_schema.py`
- `tests/test_data_input_paths.py`

Erledigt:
- Tradeflow hat jetzt eine positive Nutzungsgrenze: unter 80 Prozent Abdeckung bleibt es `diagnostic_only`.
- Bei diagnostischem Tradeflow werden positive Signalwerte beim Feature-Merge auf neutrale Werte gesetzt.
- `download_status.json`, `data_inputs.json`, `feature_build_report.json` und `router/router.json` fuehren jetzt Coverage, Diagnostic-Status und positive Nutzbarkeit sichtbar.
- `router/router_decisions.csv` wird im Blindtest geschrieben und enthaelt pro Entscheidung Situation, Setup, Strategievariante, Entscheidung, Grund und Lookahead-Sicherheit.
- AggTrades-Reportpfade zeigen gezielt auf `ETHUSDC_agg_trades.csv` und nicht mehr auf `download_manifest.json`.

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 50 Tests bestanden.

## Umsetzung 2026-05-31 - Phase-Discovery-Heartbeat

README-/UI-Anforderung:
- Waehrend langer Backtest-Phasen darf die UI nicht statisch wirken.
- `phase_discovery` muss sichtbar machen, woran der Bot arbeitet.

Gefundene Ist-Abweichung:
- `phase_discovery` war ein langer Funktionsaufruf ohne feingranularen Fortschritt.
- Die UI konnte laengere Zeit bei `5%` stehen bleiben, obwohl CPU-lastig weitergerechnet wurde.

Geaendert:
- `backtest/runner.py`
- `backtest/progress_writer.py`
- `tests/test_readme_cluster_discovery.py`

Erledigt:
- `_discover_phase_clusters()` akzeptiert jetzt einen optionalen Progress-Callback.
- `phase_discovery` schreibt Fortschritt fuer:
  - `sampling_training_vectors`
  - `building_feature_vectors`
  - `normalizing_feature_vectors`
  - `running_kmeans`
  - `assigning_training_vectors`
  - `building_cluster_profiles`
  - `phase_discovery_completed`
- Neue Felder werden in `progress.json` und `runtime_config.json` gespiegelt:
  - `current_phase_discovery_step`
  - `processed_vectors`
  - `total_vectors`
  - `current_cluster_count`
  - `tested_cluster_count`
  - `current_feature_group`

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 52 Tests bestanden.
- Gezielter Smoke: `python -m pytest tests\test_readme_cluster_discovery.py`
- Ergebnis: 4 Tests bestanden.

Bewusst offen:
- Dieser Schritt verbessert nur Sichtbarkeit/Heartbeat.
- Keine Strategie-, Profit-, Router- oder Optimierungslogik wurde fachlich erweitert.

## Umsetzung 2026-05-31 - Training-PnL/Gross-Profit-Bug

Gefundener Fehler:
- In `backtest/runner.py`, Funktion `_simulate_training_setup()`, wurde `gross_profit_usdc` zuerst korrekt als Summe aller Training-Trades berechnet.
- Danach wurde dieselbe Variable im Segment-/Positionsloop erneut fuer den Brutto-Gewinn einer einzelnen Position verwendet.
- Dadurch konnte der aggregierte Gross Profit durch den letzten Positionswert ueberschrieben werden.

Auswirkung auf `run_20260531_181647`:
- Die Aussage `0 trade_allowed` / `0 echte Edge` war fachlich nicht endgueltig belastbar.
- Beispiel: `cluster_29` zeigte `net_profit_usdc=48.2579`, aber `gross_profit_usdc=-4.4823`.
- Blocker wie `gross_profit_not_positive` und `friction_to_move_not_acceptable` konnten dadurch falsch ausgelöst werden.
- Kandidatenranking, `no_trade_reason`, Adoption-Blocker und `trade_allowed`-Bewertung konnten verfälscht sein.

Geaendert:
- `backtest/runner.py`
- `tests/test_training_pnl_metrics.py`

Erledigt:
- Der Segmentloop verwendet jetzt die eigene lokale Variable `position_gross_profit_usdc`.
- Das aggregierte `gross_profit_usdc` bleibt die Summe aus `training_trades`.
- Regressionstests verhindern, dass diese Variable wieder durch einen Einzelpositionswert ueberschrieben wird.
- Tests pruefen zusaetzlich, dass positiver aggregierter Gross Profit nicht als `gross_profit_not_positive` blockiert wird und negativer aggregierter Gross Profit weiterhin korrekt blockiert.

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest tests\test_training_pnl_metrics.py`
- `python -m pytest`
- Ergebnis: 55 Tests bestanden.

Naechster Pruefpunkt:
- Ein neuer 1h-UI-Backtest ist empfohlen, weil die vorherige lokale Setup-Bewertung durch den PnL-Bug nicht belastbar war.
- Danach muessen `gross_profit_not_positive`, `friction_to_move_not_acceptable`, `trade_allowed` und die besten Kandidaten erneut ausgewertet werden.

Bewusst offen:
- Die eigentliche Strategiefamilien-Zuordnung je Cluster ist weiterhin teilweise heuristisch aus Zentroiden abgeleitet.
- Der lokale Kandidaten-/Parameterraum ist erweitert, aber noch nicht voll README-konform frei lernend.
- Der naechste sinnvolle Schritt ist ein UI-Backtest-Start, um die neuen Artefakte im echten Nutzerpfad zu pruefen.

## UI-Lauf 2026-05-31 - Budget/Blindtest-Luecke gefunden und repariert

Gepruefter Lauf:
- UI-Start ueber `Start_Bot_UI.bat`
- Auto-Start ueber denselben `TradingBotApi.start_backtest()`-Pfad wie der UI-Button
- Run-ID: `run_20260531_160503`

Ergebnis:
- Lauf finalisierte mit `completed_with_time_budget_too_short_for_adoption`.
- Runtime-Wahrheit war final konsistent.
- UI-Prozess blieb offen.
- Worker-Prozess wurde nach Abschluss beendet.

Gefundene Ist-Abweichung:
- Der Optimizer erreichte das 60-Minuten-Zeitbudget.
- Danach wurde `frozen_router_blindtest_done=true` gemeldet.
- `router/router_decisions.csv` enthielt aber nur den Header.
- Ursache: In der Blindtest-Schleife wurde weiterhin gegen `budget_deadline` geprueft und bei abgelaufenem Optimizer-Zeitbudget direkt abgebrochen.
- Dadurch konnte der Report so wirken, als sei der eingefrorene Router im Blindtest ausgefuehrt worden, obwohl keine Blindtest-Entscheidungen geschrieben wurden.

README-Verletzung:
- README 02/05 fordern, dass der Blindtest den eingefrorenen Router ausfuehrt und dokumentiert.
- Ein leerer `router_decisions.csv` bei gleichzeitig `frozen_router_blindtest_done=true` ist widerspruechlich.

Geaendert:
- `backtest/runner.py`

Erledigt:
- Die Blindtest-Schleife bricht nicht mehr wegen des Optimizer-Zeitbudgets ab.
- Das Zeitbudget begrenzt weiterhin Training/Optimierung.
- Der eingefrorene Router wird danach trotzdem ueber den Blindtest ausgefuehrt.
- `frozen_router_blindtest_done` wird nur noch wahr, wenn Blindtest-Zeilen tatsaechlich evaluiert wurden.

Noch zu pruefen:
- Ein neuer UI-Backtest muss bestaetigen, dass `router/router_decisions.csv` nach Zeitbudget-Ablauf echte Blindtest-Entscheidungen enthaelt.

## UI-Kontrolllauf 2026-05-31 - Router-Blindtest nach Budget-Ende bestaetigt

Gepruefter Lauf:
- UI-naher Start ueber `Start_Bot_UI.bat`
- Auto-Start ueber denselben `TradingBotApi.start_backtest()`-Pfad wie der UI-Button
- Run-ID: `run_20260531_173101`
- Zeitbudget: 1 Minute, bewusst als Smoke/Kontrolllauf

Ergebnis:
- Finaler Status: `completed_with_time_budget_too_short_for_adoption`
- `optimizer_depth_level`: `smoke`
- `time_budget_reached`: true
- `summary.json`: geschrieben
- Runtime-Wahrheit: konsistent
- UI-Prozess blieb offen
- Kein Backtest-Worker blieb nach Abschluss haengen

Router-Blindtest-Nachweis:
- `frozen_router_blindtest_done`: true
- `router/router_decisions.csv`: vorhanden
- Datei enthaelt 525601 Zeilen inklusive Header, also 525600 echte Blindtest-Entscheidungen.
- Erste Entscheidung: `2025-05-31T00:00:00+00:00`
- Letzte Entscheidung: `2026-05-30T23:59:00+00:00`
- Der komplette 365-Tage-Blindtestzeitraum wurde minutengenau abgedeckt.
- Entscheidungen waren im Smoke-Lauf no_trade, mit nachvollziehbarem Grund `router_no_setup_for_detected_situation`.

Bewertung:
- Der Fix ist fuer den konkreten Fehler bestaetigt: Das Optimizer-Zeitbudget beendet nicht mehr den eingefrorenen Router-Blindtest.
- Dieser Lauf ist als README-Nachweis fuer die technische Router-Blindtest-Ausfuehrung gueltig.
- Er ist kein fachlicher Profit-/Adoptionsnachweis, weil `optimizer_depth_level=smoke` und praktisch kein vollwertiges Training stattgefunden hat.

Verifikation:
- `python -m compileall backtest core data_pipeline live paper ui tests`
- `python -m pytest`
- Ergebnis: 50 Tests bestanden.

## Unterbrechungsstand 2026-05-31 - Neuer 1h-UI-Lauf nach PnL-Fix gestartet

Ausloeser:
- Nach dem Fix des Training-PnL/Gross-Profit-Bugs wurde ein neuer 1h-UI-naher Backtest gestartet.
- Ziel war nicht Profitjagd, sondern die fachliche Neubewertung der 100 Situationen nach korrigierter `gross_profit_usdc`-Logik.

Gestarteter Lauf:
- Normaler UI-Pfad ueber `Start_Bot_UI.bat`
- Auto-Start ueber denselben `TradingBotApi.start_backtest()`-Pfad wie der UI-Button
- Run-ID: `run_20260531_204751`
- Zeitbudget: 60 Minuten
- Risiko-Profil: `mittel`

Zwischenstand vor geplantem PC-Ausschalten:
- `configs/runtime_config.json` zeigte `active_run_id=run_20260531_204751`.
- Runtime-Wahrheit war `runtime_consistency_status=consistent`.
- Zwei Python-Prozesse waren sichtbar und erwartbar: UI-Prozess und Backtest-Worker.
- Der Lauf war aus Runtime-Sicht im Bereich Training/Optimierung bzw. bereits mit Artefakt-Feldern wie `time_budget_reached=true`, `router_artifact_written=true` und `frozen_router_blindtest_done=true` gespiegelt.
- `progress.json` war zum Kontrollzeitpunkt jedoch noch nicht final aktualisiert und zeigte weiterhin `status=running`, `phase=training_optimization`, `progress_pct=5`.

Wichtige Einordnung:
- Dieser Lauf wurde wegen geplantem Ausschalten nicht final ausgewertet.
- Wenn der PC ausgeschaltet wird, ist der Lauf wahrscheinlich abgebrochen oder unvollstaendig.
- Morgen nicht davon ausgehen, dass `run_20260531_204751` ein belastbarer Abschlusslauf ist.
- Zuerst pruefen, ob `summary.json`, `optimizer_report.json`, `router/router_decisions.csv` und finalisierte `progress.json` tatsaechlich existieren und konsistent sind.
- Wenn keine saubere finale Summary existiert, muss der Bot neu gestartet und ein neuer 1h-UI-Backtest gestartet werden.

Naechster Startpunkt morgen:
- UI normal starten.
- Runtime auf alte aktive Run-ID oder inkonsistenten Zustand pruefen.
- Falls `run_20260531_204751` nicht sauber finalisiert ist: als historischen/abgebrochenen Lauf behandeln, keine Daten daraus als aktuelle Wahrheit verwenden.
- Danach neuen 1h-UI-Backtest nach PnL-Fix starten.
- Nach Abschluss auswerten: `trade_allowed_count`, `no_trade_count`, profitable Trainingssituationen, positive Recent-Segmente, Blindtest-Wiedererkennung, `gross_profit_usdc`-Plausibilitaet und ob `net_profit_usdc > 0` zusammen mit negativem `gross_profit_usdc` noch vorkommt.

Bewusst offen:
- Noch keine belastbare Aussage, ob der PnL-Fix im 1h-UI-Lauf zu trade_allowed Setups fuehrt.
- Noch keine finale Auswertung von `run_20260531_204751`.
- Nach Neustart muss der UI-Pfad erneut aus Benutzersicht geprueft werden.

## Fortsetzung 2026-06-01 - Shutdown-Run geprueft und bereinigt

Gepruefter Lauf:
- Run-ID: `run_20260531_204751`
- Gestern gestartet ueber normalen UI-Pfad / `Start_Bot_UI.bat`
- Zeitbudget: 60 Minuten
- Risiko-Profil: `mittel`

Pruefergebnis nach PC-Neustart:
- `reports/backtests/run_20260531_204751/summary.json`: fehlt.
- `reports/backtests/run_20260531_204751/optimizer_report.json`: fehlt.
- `reports/backtests/run_20260531_204751/router/router_decisions.csv`: fehlt, Router-Ordner fehlt.
- `progress.json` war nicht final und hing auf `status=running`, `phase=training_optimization`, `progress_pct=12`.
- `configs/runtime_config.json` hing noch auf `active_run_id=run_20260531_204751`, obwohl kein Python-Worker mehr lief.
- `candidate_config.json` und `active_config.json` waren leer.

Bewertung:
- Der Lauf ist durch den PC-Shutdown unvollstaendig.
- Der Lauf ist kein verwertbarer Abschluss und darf nicht als aktuelle Wahrheit, Kandidatenbeweis oder README-konformer Blindtest gewertet werden.
- Die in `runtime_config.json` gespiegelten Kandidaten-/Router-Felder waren ohne finale Run-Artefakte nicht belastbar.

Bereinigung:
- `progress.json` fuer `run_20260531_204751` wurde auf `status=aborted` und `finalization_status=incomplete_no_summary_no_router_artifacts` gesetzt.
- `reports/backtests/run_20260531_204751/errors.log` dokumentiert den unvollstaendigen Shutdown-Abbruch.
- `configs/runtime_config.json` wurde auf `mode=idle`, ohne `active_run_id`, ohne aktive Report-/Progress-/Summary-Pfade und ohne diagnostischen Bestkandidaten bereinigt.
- Keine alten Run-Daten werden dadurch als aktuelle Wahrheit angezeigt.

Naechster Schritt:
- Neuer 1h-UI-Backtest nach PnL-Fix starten.
- Danach auswerten: Clusteranzahl, gelernte Phasen/Situationen, Kandidaten, `trade_allowed`, `no_trade`, profitable Trainingssituationen, Blindtest-Wiedererkennung, Trades, USDC/Tag und Plausibilitaet von `gross_profit_usdc`.

## Auswertung 2026-06-01 - Neuer 1h-UI-Lauf nach PnL-Fix

Gepruefter Lauf:
- Run-ID: `run_20260601_151742`
- Start ueber normalen UI-Pfad / `Start_Bot_UI.bat`
- Zeitbudget: 60 Minuten
- Risiko-Profil: `mittel`

Finaler Status:
- `summary.json`: vorhanden.
- `progress.json`: final, `status=completed_with_non_adoptable_best_candidate`, `progress_pct=100`.
- Runtime-Wahrheit: konsistent.
- Worker-Prozess nach Abschluss beendet.
- `candidate_config.json`: leer.
- `active_config.json`: leer.

README-/Artefakt-Nachweise:
- `run_classification=readme_compliant_backtest_completed`
- `real_training_backtest_completed=true`
- `readme_compliant_backtest=true`
- `phase_discovery_done=true`
- `situation_clustering_done=true`
- `per_cluster_optimization_done=true`
- `router_artifact_written=true`
- `frozen_router_blindtest_done=true`
- `router/router_decisions.csv`: vorhanden.
- Router-Entscheidungen im Blindtest: 525600 echte Zeilen, keine Lookahead-Verletzung.

Zentrale Kennzahlen:
- `cluster_count`: 100.
- Gelernte Situationen/Cluster: 100.
- Router-Setup-Anzahl: 101, weil zusaetzlich ein Default-/Fallback-No-Trade-Setup im Router-Artefakt enthalten ist.
- `tested_candidates`: 46944.
- `valid_candidates`: 109.
- Kandidaten mit `gross_profit_usdc > 0` und `net_profit_usdc > 0`: 3027.
- Kandidaten mit `candidate_eligible_for_adoption=true`: 0 in `all_training_candidates.csv`.
- `trade_allowed` Setups im finalen Router: 1.
- `no_trade` Setups im finalen Router: 100.
- Profitable Trainingssituationen im finalen `phase_setups.json`: 1.
- Trainingssituationen mit Training-Trades im finalen `phase_setups.json`: 1.
- Blindtest wiedergefundene Situationen: 100 von 100.
- Blindtest-Zeilen mit `trade_allowed=true`: 666.
- Blindtest-Trade-Situationen: `cluster_43`.
- Trades im Blindtest: 1 Trade.
- Gesamtprofit: `-0.902850135 USDC`.
- USDC/Tag: `-0.0024735620136986532`.
- Trades/Tag: `0.0027397260273972603`.

Wichtigstes `trade_allowed` Setup:
- Situation: `cluster_43`.
- Strategie: `strong_breakout`.
- Training-Trades: 18.
- Training-USDC/Tag: `0.010246182830136976`.
- Training-Gross-Profit: `11.081933999999992 USDC`.
- Training-Net-Profit: `7.479713465999993 USDC`.
- Blindtest-Trades: 1.
- Blindtest-USDC/Tag: `-0.002473562013698624`.
- Blindtest-Ergebnis: nicht robust, ein Verlusttrade.

Diagnostischer Bestkandidat:
- Situation: `cluster_29`.
- Strategie: `strong_breakout`.
- Training-Trades: 57.
- `gross_profit_usdc`: `59.69312699999994`.
- `net_profit_usdc`: `48.257959562999936`.
- Blocker: `recent_training_segment_not_profitable`.
- Status: diagnostisch, nicht handelbar.

PnL-Fix-Bewertung:
- Der vorherige Widerspruch `net_profit_usdc > 0` bei negativem `gross_profit_usdc` ist fuer den Bestkandidaten beseitigt.
- Vollstaendige Pruefung von `all_training_candidates.csv`: keine Kandidaten mit `net_profit_usdc > 0` und `gross_profit_usdc <= 0` gefunden.
- `gross_profit_usdc` ist nach dem Fix plausibel und wird nicht mehr durch den letzten Positionswert ueberschrieben.
- Die alte konkrete Aussage `0 trade_allowed` war durch den Bug bzw. die alte Bewertung verfälscht: Im neuen Lauf entsteht genau 1 `trade_allowed` Setup.
- Die grobe 0-Edge-Aussage bleibt in der Endbewertung trotzdem bestehen: Es gibt keine uebernehmbare robuste Edge, weil das einzige handelbare Setup im Blindtest verliert und der beste Trainingskandidat am Recent-Segment scheitert.

Wichtigste Blocker:
- `training_net_profit_not_positive`: 33477 Kandidaten.
- `training_activity_floor_not_met`: 11704 Kandidaten.
- `recent_training_segment_not_profitable`: 1262 Kandidaten.
- `friction_to_move_not_acceptable`: 392 Kandidaten.
- Blindtest-Router-No-Trade-Gruende:
  - `training_net_profit_not_positive`: 286557 Zeilen.
  - `training_activity_floor_not_met`: 162208 Zeilen.
  - `Kein belastbarer Edge erkannt`: 47331 Zeilen.
  - `recent_training_segment_not_profitable`: 15712 Zeilen.
  - `friction_to_move_not_acceptable`: 12238 Zeilen.

Bewertung:
- Der PnL-Fix ist im echten 1h-UI-Pfad bestaetigt.
- Die 100 Situationen werden technisch erzeugt, trainiert, eingefroren und im Blindtest wiedergefunden.
- Der Bot erzeugt nach dem Fix ein fair bewertetes `trade_allowed` Setup, aber keinen uebernehmbaren Kandidaten.
- `candidate_config.json` bleibt korrekt leer; keine alten oder nicht robusten Daten werden als aktuelle uebernehmbare Wahrheit angezeigt.

Bewusst offene fachliche Luecke:
- Es gibt eine Unterscheidung zwischen lokalem Trainings-`trade_allowed/adoption_allowed` in `phase_setups.json` und der globalen Run-Entscheidung `completed_with_non_adoptable_best_candidate`.
- Das ist fuer diesen Lauf fachlich nachvollziehbar, weil der Blindtest negativ ist, sollte aber in der UI/Report-Sprache spaeter klarer benannt werden: `trade_allowed` im Router ist nicht automatisch gleichbedeutend mit globaler Kandidatenuebernahme.

## Diagnose 2026-06-01 - Warum 100 Cluster noch nicht README-Zielzustand sind

Ausloeser:
- Der Lauf `run_20260601_151742` erzeugte zwar 100 Cluster und einen vollstaendigen Blindtest, aber nur 1 `trade_allowed` Setup und nur 1 Blindtest-Trade.
- Das ist fachlich nicht automatisch README-konform, weil 100 Cluster nicht nur mathematische Gruppen sein sollen, sondern wiederkehrende Situation-Setups mit gelernter Reaktion.

Wichtige Ist-Auswertung:
- Blindtest-Wiedererkennung ist nicht der Hauptfehler:
  - 100 von 100 Situationen wurden im Blindtest wiedergefunden.
  - 90 Situationen kamen mindestens 1000 Minuten im Blindtest vor.
  - 16 Situationen kamen mindestens 10000 Minuten im Blindtest vor.
- Training:
  - 92 Cluster wurden mit Kandidaten getestet.
  - 8 Cluster hatten keine zugelassenen Strategiefamilien.
  - 91 Cluster erzeugten mindestens einen Training-Trade.
  - 39 Cluster hatten positiven `gross_profit_usdc`.
  - 14 Cluster hatten positiven `net_profit_usdc`.
  - 1 Cluster hatte valide/adoptierbare lokale Trainingskandidaten.
- Theoretischer Block:
  - 13 positive Netto-Trainingscluster wurden im Blindtest wiedergefunden, aber durch Blocker nicht als handelbares Router-Setup freigegeben.
  - Diese 13 Cluster entsprachen 71004 Blindtest-Minuten.
  - Alle positiven Netto-Trainingscluster zusammen entsprachen 71670 Blindtest-Minuten.
  - Positive Brutto-Trainingscluster entsprachen 202554 Blindtest-Minuten.
- Das einzige `trade_allowed` Setup war `cluster_43`.
  - Blindtest-Wiedererkennungen fuer `cluster_43`: 666.
  - Davon `trade`: 1.
  - Davon `hold`: 1.
  - Davon blockiert durch `timeframe_or_strategy_filter`: 659.
  - Davon blockiert durch `cooldown_active`: 5.

Blocker-Auswertung:
- Pro Cluster in `phase_learning_summary.csv`:
  - `training_net_profit_not_positive`: 58 Cluster.
  - `training_activity_floor_not_met`: 25 Cluster.
  - `recent_training_segment_not_profitable`: 4 Cluster.
  - `friction_to_move_not_acceptable`: 3 Cluster.
  - ohne lokalen Blocker: 10 Cluster, davon nur 1 wirklich `adoption_allowed`.
- `all_training_candidates.csv`:
  - 109 lokal valide Kandidaten, alle in `cluster_43`.
  - Positive Netto-Kandidaten existieren in 14 Clustern, aber nur `cluster_43` ueberlebt alle lokalen Quality-Gates.

Gefundene technische Abweichungen:
- `backtest/runner.py`, Funktion `_cluster_profile_from_centroid()`:
  - Die Strategie-Familien-Zuordnung war noch zu heuristisch aus dem Cluster-Zentroid abgeleitet.
  - Obwohl `ret_1d` und `ret_7d` im Cluster-Feature-Schema enthalten sind, wurden sie fuer die Strategiefamilien-Auswahl nicht genutzt.
  - Dadurch wurden im Lauf keine `weekly_momentum`- und keine `daily_trend`-Kandidaten getestet.
  - Das verletzt README 01/02/05 teilweise, weil Tages-/Wochenkontext Teil des Situation-Setups sein muss und die Mindestfamilien sinnvoll getestet werden muessen.
- `backtest/runner.py`, Funktion `_strategy_entry_trigger()`:
  - Beim einzigen handelbaren Setup `cluster_43` war der konkrete Entry-Trigger fuer `strong_breakout` so eng, dass 659 von 666 Blindtest-Wiedererkennungen trotz Router-Freigabe nicht handelten.
  - Das ist kein Beweis fuer einen einzelnen Bug, aber der naechste fachliche Engpass: Router erkennt die Situation, aber Entry-Logik uebersetzt die Situation kaum in handelbare Momente.
- `backtest/runner.py`, Funktion `_optimizer_report()`:
  - `valid_candidates_found` wurde im Optimizer-Report vorher aus der globalen Run-Adoption abgeleitet.
  - Dadurch meldete `optimizer_report.json` `valid_candidates_found=0`, obwohl Training/Progress/Summary 109 lokale valide Kandidaten zeigten.
  - Das war ein Reporting-Fehler und erschwerte die Ursachenanalyse.
- `backtest/runner.py`, Funktion `_candidate_record()`:
  - Lokal valide Trainingskandidaten wurden in `all_training_candidates.csv` nicht als `candidate_eligible_for_adoption=true` markiert, obwohl sie keinen lokalen Reject-Reason hatten.
  - Auch das war eine Report-/Diagnostik-Luecke zwischen lokaler Trainingsvaliditaet und globaler Kandidatenuebernahme.

Kleiner umgesetzter Fix:
- `_cluster_profile_from_centroid()` nutzt jetzt Tages-/Wochenmomentum fuer die Strategiefamilien-Auswahl:
  - Wochen-/Tagesmomentum kann `weekly_momentum`, `daily_trend`, `momentum_breakout` und `trend_follow` freigeben.
  - Tageskontext-Breakout kann `daily_trend`, `strong_breakout`, `momentum_breakout` und `trend_follow` freigeben.
- `_optimizer_report()` bewahrt jetzt die echte lokale Anzahl `optimizer_stats["valid_candidates_found"]`, auch wenn der Gesamtlauf global nicht adoptierbar ist.
- `_candidate_record()` markiert lokal valide Kandidaten als `candidate_eligible_for_adoption=true`, wenn kein lokaler Reject-Reason vorliegt.

Verifikation:
- `python -m compileall backtest tests`
- `python -m pytest tests\test_readme_cluster_discovery.py tests\test_reports_schema.py`
- `python -m pytest`
- Ergebnis: 58 Tests bestanden.

Bewertung README-Erfuellung:
- README 01/02/05 aktuell: teilweise erfuellt.
- Erfuellt:
  - 100 Situationen werden datengetrieben erzeugt.
  - Alle 100 Situationen werden im Blindtest wiedererkannt.
  - Router-Freeze und Blindtest-Artefakte existieren.
- Nicht ausreichend erfuellt:
  - Strategiefamilien-Auswahl war noch zu heuristisch und hatte Tages-/Wochenfamilien nicht aktiv im Suchraum.
  - `trade_allowed` im Router fuehrte nur zu minimaler Handelsaktivitaet, weil Entry-Trigger und lokale Quality-Gates zu wenige wiederkehrende handelbare Momente freigeben.
  - Report-Sprache trennte lokale Trainingsvaliditaet und globale Kandidatenuebernahme noch nicht sauber genug.

Naechster sinnvoller Fix:
- Nach dem Tages-/Wochenfamilien-Fix ist ein neuer 1h-Backtest noetig.
- Danach muss besonders geprueft werden:
  - ob `tested_strategy_families` jetzt `weekly_momentum` und `daily_trend` enthaelt,
  - ob mehr als 1 Cluster lokale valide Kandidaten bekommt,
  - ob mehr `trade_allowed` Setups entstehen,
  - ob `timeframe_or_strategy_filter` beim einzigen/bei mehreren handelbaren Setups weiter der Hauptblocker bleibt.
- Wenn danach weiter nur wenige Trades entstehen, ist der naechste konkrete Codepunkt `_strategy_entry_trigger()`:
  - Entry-Trigger muessen pro gelerntem Situation-Cluster parameterisiert und optimiert werden, statt als feste globale Strategiebedingungen zu laufen.

## Unterbrechungsstand 2026-06-01 - Neuer 1h-UI-Backtest nach README-/Strategiefamilien-Klarstellung

Ausloeser:
- Nach der README-Klarstellung zu Laufzeitbudgets und nach dem kleinen Fix der Strategiefamilien-Zuordnung wurde ein neuer 1h-UI-Backtest gestartet.
- Ziel: pruefen, ob der Backtest jetzt mit vollem fachlichem Anspruch weiterlaeuft und ob durch Tages-/Wochenfamilien mehr lokale Kandidaten entstehen.

Vorheriger Fehlversuch:
- Run-ID: `run_20260601_194237`
- Status: `failed`
- Ursache: Codefehler `name 'rejected_reason' is not defined`.
- Bewertung: nicht verwertbar, keine `summary.json`, kein Router-/Blindtest-Ergebnis.
- Reparatur:
  - Falsch gesetztes `candidate_eligible_for_adoption = rejected_reason is None` in der falschen Hilfsfunktion wurde korrigiert.
  - Korrekte lokale Kandidatenmarkierung in `_candidate_record()` bleibt bestehen.
  - Verifikation: `python -m compileall backtest tests`, gezielte Tests, komplette Testsuite.
  - Ergebnis: 58 Tests bestanden.

Aktuell laufender Run:
- Run-ID: `run_20260601_204044`
- Start: normaler UI-Pfad, Worker `run_backtest_worker.py 100.0 60 mittel`
- Zeitbudget: 60 Minuten
- Risiko-Profil: `mittel`
- Runtime-Wahrheit: `runtime_consistency_status=consistent`
- Sichtbare Prozesse:
  - UI: `python -m ui.app`
  - Worker: `run_backtest_worker.py 100.0 60 mittel`

Letzter beobachteter Stand vor geplantem PC-Ausschalten:
- `configs/runtime_config.json`:
  - `active_run_id=run_20260601_204044`
  - `status=running`
  - `phase/status_message`: Training/Optimierung
  - `progress_pct=35`
  - `checked_candidates=6822`
  - `valid_candidates_found` in Progress: 1105
  - `time_budget_reached=false`
  - `final_summary_path=null`
- `reports/backtests/run_20260601_204044/progress.json`:
  - `status=running`
  - `phase=training_optimization`
  - `progress_pct=35`
  - `checked_candidates=6822`
  - `total_candidates_estimated=6822`
  - `valid_candidates_found=1105`
  - `last_error=null`
- Run-Ordner enthaelt bisher nur `progress.json`.
- Noch keine `summary.json`.
- Noch kein `optimizer_report.json`.
- Noch kein `router/router_decisions.csv`.

Wichtige Einordnung:
- Der Run lief zum letzten Kontrollzeitpunkt wirklich weiter und hatte das Training erreicht.
- Er war nicht bei 4/5 Prozent eingefroren; Feature-Build und Phase-Discovery wurden passiert.
- Der Lauf ist aber noch nicht final und noch nicht auswertbar.
- Wenn der PC ausgeschaltet wird, wird der Worker-Prozess beendet.
- Der Backtest laeuft morgen nach PC-Neustart nicht automatisch an derselben Stelle weiter.

Startpunkt morgen:
1. Zuerst nicht direkt neu starten.
2. Pruefen, ob `run_20260601_204044` trotz PC-Aus noch finalisierte Artefakte hat:
   - `reports/backtests/run_20260601_204044/summary.json`
   - `reports/backtests/run_20260601_204044/optimizer_report.json`
   - `reports/backtests/run_20260601_204044/router/router_decisions.csv`
   - finalisierte `progress.json`
3. Pruefen, ob `configs/runtime_config.json` noch `active_run_id=run_20260601_204044` zeigt.
4. Wenn keine saubere Summary/Router-Artefakte existieren:
   - Run als unvollstaendig/aborted dokumentieren.
   - Runtime bereinigen.
   - Danach neuen 1h-UI-Backtest starten.
5. Wenn der Run sauber final ist:
   - auswerten gegen README 01/02/05:
     - `time_budget_reached`
     - `tested_strategy_families`, besonders `weekly_momentum` und `daily_trend`
     - `cluster_count`
     - `tested_candidates`
     - `valid_candidates`
     - `trade_allowed_count`
     - `router_decisions.csv` mit echten Blindtest-Zeilen
     - ob mehr als ein handelbares Setup entsteht
     - ob `timeframe_or_strategy_filter` weiter Hauptblocker ist.

## Umsetzung 2026-06-02 - Cluster-Aktivitaetsmetriken und Engine-Ausfuehrung

Ausloeser:
- Auswertung von `run_20260602_121520` zeigte 45 Router-Setups, aber missverstaendliche Cluster-Performance ueber globale Trainingstage.
- Der gleiche Lauf zeigte viele Router-Trade-Signale, aber nur einen echten Trade in `trades.csv`.

Geaendert:
- `backtest/reports.py`
- `backtest/runner.py`
- `core/engine.py`
- `tests/test_reports_schema.py`
- `tests/test_backtest_paper_parity.py`

Erledigt:
- Cluster-Performance wird in bestehenden Reports nicht mehr nur als global geglaetteter Tageswert sichtbar.
- Ergaenzte Felder in `phase_setup_performance.csv`, `phase_performance.csv`, `phase_learning_summary.csv`, `top_training_candidates.csv` und `top_blindtest_candidates.csv`:
  - `training_usdc_per_total_day`
  - `training_active_cluster_days`
  - `training_active_trade_days`
  - `training_usdc_per_active_cluster_day`
  - `training_usdc_per_trade`
  - `blind_usdc_per_total_day`
  - `blind_active_cluster_days`
  - `blind_active_trade_days`
  - `blind_usdc_per_active_cluster_day`
  - `blind_usdc_per_trade`
- `optimizer_report.json`, `summary.json`, `cluster_quality_report.json` und `router/manifest.json` dokumentieren die Metrikbasis.
- `router_decisions.csv` trennt jetzt:
  - `router_signal`
  - `engine_entry_attempted`
  - `engine_entry_executed`
  - `engine_entry_rejected`
  - `rejection_reason`
- `core/engine.py` behandelt `stake` als Maximal-Stake und begrenzt Entry-Stake auf verfuegbares Cash. Dadurch blockiert ein 100-USDC-Run nach kleinem Verlust nicht automatisch alle spaeteren Signale, ohne Kapitalgrenzen zu lockern.

Verifikation:
- `python -m compileall backtest core tests`
- `python -m pytest`
- Ergebnis: 60 Tests bestanden.

Naechster Pruefpunkt:
- Neuer 1h-UI-Backtest empfohlen, um zu pruefen, ob `router_decisions.csv` jetzt Engine-Rejections/Executions sauber ausweist und ob Cluster-Performance auf aktiven Situationstagen nachvollziehbar ist.

## Fehler 2026-06-02 - Report-Schema nach Aktivitaetsmetriken

Betroffener Run:
- `run_20260602_163105`

Problem:
- Der Run erreichte Blindtest/Reporting, scheiterte aber beim Schreiben von `phase_performance.csv`.
- Ursache: neue Blindtest-Aktivitaetsfelder wurden in den Zeilen erzeugt, aber in `PHASE_PERFORMANCE_FIELDS` fehlten:
  - `blind_usdc_per_total_day`
  - `blind_active_cluster_days`
  - `blind_active_trade_days`
  - `blind_usdc_per_active_cluster_day`
  - `blind_usdc_per_trade`

Einordnung:
- Der Run ist trotz vorhandener `summary.json` nicht als vollstaendig gueltige Wahrheit zu werten, weil weitere Abschlussartefakte nach dem Fehler fehlen.
- Die teilweise Summary ist diagnostisch interessant, aber nicht adoptierbar und nicht final.

Fix:
- `backtest/reports.py`: `PHASE_PERFORMANCE_FIELDS` um die fehlenden Blindtest-Aktivitaetsfelder erweitert.

Verifikation:
- `python -m compileall backtest core tests`
- `python -m pytest tests\test_reports_schema.py`
- `python -m pytest`
- Ergebnis: 60 Tests bestanden.

## Umsetzung 2026-06-02 - Datenstatus und unvollstaendige Run-Wahrheit bereinigt

Ausloeser:
- Vor dem naechsten Backtest wurde `reports/data_quality/download_status.json` geprueft.
- Pflichtdaten waren aktuell und nicht blockierend, aber zwei Statuspunkte waren missverstaendlich:
  - `derived_timeframes` stand auf `optional_missing`, hatte aber noch `included_in_backtest=true` aus einem alten Status.
  - `market_context_features` fehlte als persistiertes Feature-Artefakt, obwohl die Roh-Kontextdaten `BTCUSDC` und `ETHBTC` korrekt vorhanden und backtestfaehig waren.
- Der fehlgeschlagene Run `run_20260602_163105` hatte noch eine teilweise `summary.json`, die ohne weitere Bereinigung wie eine finale Wahrheit wirken konnte.

Geaendert:
- `data_pipeline/updater.py`
- `tests/test_backtest_data_refresh.py`
- `reports/data_quality/download_status.json`
- `reports/backtests/run_20260602_163105/progress.json`
- `reports/backtests/run_20260602_163105/summary.json`
- `configs/runtime_config.json`
- `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`
- `06_UMSETZUNG_AUDIT_FORTSCHRITT.md`

Erledigt:
- Passive/abgeleitete Feature-Eintraege erben `included_in_backtest=true` nicht mehr, wenn der konkrete Pfad fehlt.
- Wenn ein vorhandenes optionales Feature backtestfaehig ist, aber der alte Status noch `optional_missing` meldet, wird die Readiness beim naechsten Datencheck repariert.
- `download_status.json` wurde neu bewertet:
  - Pflichtdaten bleiben `current`.
  - `blocking_backtest=false`.
  - `derived_timeframes` und `market_context_features` sind nicht mehr als backtestverwendet markiert, solange keine konkreten Artefakte existieren.
  - `book_ticker` und `orderbook_snapshots` bleiben korrekt `optional_missing`, `live_collected=true`, `included_in_backtest=false`.
- `run_20260602_163105` wurde als `failed_incomplete` markiert.
- `configs/runtime_config.json` wurde auf `idle` zurueckgesetzt, ohne aktive `run_id`, ohne aktive Reportpfade und ohne alte Kandidatenwerte.
- README 04 dokumentiert jetzt explizit, wann `included_in_backtest=true` erlaubt ist und wie Diagnose-Features mit niedriger Abdeckung zu behandeln sind.

Verifikation:
- Datenstatuslauf: `refresh_backtest_data(..., max_age_days=7, refresh_optional_live=False)`.
- Ergebnis betroffene Daten:
  - `book_ticker`: `optional_missing`, 4/30 Tage, nicht im Backtest.
  - `orderbook_snapshots`: `optional_missing`, 4/30 Tage, nicht im Backtest.
  - `derived_timeframes`: `optional_missing`, nicht im Backtest.
  - `market_context_features`: `optional_missing`, nicht im Backtest.
- `python -m compileall data_pipeline backtest core ui tests`
- `python -m pytest tests\test_backtest_data_refresh.py`
- `python -m pytest`
- Ergebnis: 62 Tests bestanden.

Naechster Schritt:
- Vor einem neuen 1h-UI-Backtest ist die Runtime wieder idle. Der naechste Start muss weiterhin ueber `Start_Bot_UI.bat` bzw. den normalen UI-Pfad erfolgen.

## Umsetzung 2026-06-02 - Maximaldatenregel und Feature-Artefakte

Ausloeser:
- Ziel: Alles technisch ladbare und fachlich sinnvolle Material soll vor Backtests automatisch aktualisiert, erzeugt und verwendet werden.
- Live-only Daten sollen weiter gesammelt werden, aber nicht mit kurzer/unvollstaendiger Historie in Training oder Blindtest wirken.
- Abgeleitete Features sollen nicht nur im Speicher entstehen, sondern als verwendete Datenbasis nachvollziehbar dokumentiert werden.

Geaendert:
- `data_pipeline/feature_builder.py`
- `backtest/runner.py`
- `tests/test_feature_artifacts.py`
- `01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md`
- `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`
- `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`
- `06_UMSETZUNG_AUDIT_FORTSCHRITT.md`

Erledigt:
- `write_feature_artifacts()` erzeugt kompakte Qualitaetsartefakte fuer im Backtest gebaute Features:
  - `data/features/ETHUSDC/final_feature_matrix/ETHUSDC_final_feature_matrix_quality.json`
  - `data/features/market_context/context_quality/ETHUSDC_market_context_features_quality.json`
- Diese Artefakte dokumentieren Zeitraum, Zeilen, Feature-Spalten, Abdeckung, Lookahead-Sicherheit und Verwendung.
- `download_status.json` wird nach Feature-Erzeugung fuer `derived_timeframes` und `market_context_features` aktualisiert.
- `BacktestRunner` schreibt diese Artefakte bei jedem normalen Feature-Build und nimmt sie in `data_inputs.json` auf.
- Keine grossen doppelten Feature-Matrix-Kopien werden erzwungen; der Backtest nutzt die erzeugten Features im Speicher und dokumentiert sie reproduzierbar ueber Qualitaetsartefakte.
- README 01/02/04 definieren jetzt explizit:
  - alles technisch Ladbare wird nach 7-Tage-Regel aktualisiert
  - Live-only Daten werden gesammelt, aber erst ab Mindesthistorie verwendet
  - erzeugbare Features werden gebaut und dokumentiert
  - unreife/diagnostische Daten duerfen keine positive Kandidatenbestaetigung erzeugen

Einmaliger Daten-/Feature-Stand nach Umsetzung:
- Datenrefresh: `refreshed=false`, Grund `fresh_enough`.
- `blocking_backtest=false`.
- `derived_timeframes`: `current`, 1095/1095 Tage, `included_in_backtest=true`.
- `market_context_features`: `current`, 1095/1095 Tage, `included_in_backtest=true`.
- `book_ticker`: `optional_missing`, 4/30 Tage, `included_in_backtest=false`.
- `orderbook_snapshots`: `optional_missing`, 4/30 Tage, `included_in_backtest=false`.

Verifikation:
- `python -m compileall data_pipeline backtest core ui tests`
- `python -m pytest`
- Ergebnis: 64 Tests bestanden.

## Auswertung 2026-06-02 - Neuer 1h-UI-Lauf nach Maximaldatenregel

Gepruefter Lauf:
- Run-ID: `run_20260602_191511`
- Start: normaler UI-Pfad / `Start_Bot_UI.bat`
- Zeitbudget: 60 Minuten
- Risiko-Profil: `mittel`

Finaler Status:
- `summary.json`: vorhanden.
- `progress.json`: final.
- Runtime-Wahrheit: konsistent.
- `final_summary_path` zeigt auf `run_20260602_191511`.
- `data_inputs.json` zeigt die aktuellen verwendeten Datenquellen.

Datenverwendung:
- Verwendet: `klines`, `agg_trades`, `trades`, `exchange_info`, `fee_reference`, `btc_usdc`, `ethbtc`, `derived_timeframes`, `market_context_features`, `microstructure_features`, `tradeflow_features`, `taker_pressure_features`.
- Nicht positiv verwendet: kurze Live-only Daten wie `book_ticker` und `orderbook_snapshots`, weil die Historie noch zu kurz ist.
- Tradeflow/Taker-Daten bleiben bei niedriger Abdeckung diagnostisch und duerfen keine positive Kandidatenuebernahme erzeugen.

Zentrale Kennzahlen:
- `status=completed_with_time_budget_exhausted`.
- `readme_compliant_backtest=true` technisch.
- `tested_candidates=23053`.
- `valid_candidates=2510`.
- `trade_allowed_setup_count=8`.
- `no_trade_setup_count=37`.
- Alle 8 handelbaren Setups waren `weekly_momentum`.
- Blindtest-Trades: `1018`.
- Gesamtprofit: `-95.002452155 USDC`.
- Endkapital: ca. `4.9975 USDC`.
- Maximaler Drawdown: ca. `95%`.
- Router-Trade-Signale: `11771`.
- Engine-Entry-Versuche: `11771`.
- Engine-Entry-Ausfuehrungen: `1018`.
- Engine-Entry-Rejections: `10753`.
- Haupt-Rejection: `minNotional`.

Fachliche Bewertung gegen README 01/02/05:
- Technisch wurden Datencheck, Training, Router-Freeze, Blindtest und Artefakte ausgefuehrt.
- Fachlich ist das Ergebnis nicht der Zielzustand.
- Der Bot hat noch keine breite, robuste Landschaft wiederkehrender handelbarer Situationen gelernt.
- Er findet weiterhin nur wenige handelbare Momentum-Setups, konkret nur `weekly_momentum`.
- Im Blindtest handeln diese Setups sehr viel oefter als vorher, aber stark verlustreich und laufen danach in `minNotional`-Rejections.
- Es darf daraus kein Kandidat uebernommen werden.

Naechster fachlicher Engpass:
- Nicht mehr nur fehlende Engine-Ausfuehrung: `router_signal=trade` wird jetzt dokumentiert und vielfach ausgefuehrt.
- Hauptproblem ist jetzt Setup-Qualitaet/Breite:
  - zu wenige Strategiefamilien werden am Ende handelbar,
  - `weekly_momentum` dominiert,
  - Blindtest-Nettoergebnis ist nach Kosten stark negativ,
  - Kapital faellt so weit, dass `minNotional` spaeter viele weitere Signale blockiert.

## Umsetzung 2026-06-02 - README-Zielbild aus Beispielbild uebernommen und Report-Abnahme geschaerft

Ausloeser:
- Neue Datei `BEISPIELBILD_FUER_CODEX_CLUSTER_TRAINING_BLINDTEST.md` beschrieb ein Zielbild fuer Cluster-Training und Blindtest.
- Die Datei war kein echter Report und keine neue Wahrheit, aber fachlich als Pruefraster mit README 00-05 vereinbar.

Geaendert:
- `01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md`
- `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`
- `backtest/reports.py`
- `backtest/runner.py`
- `tests/test_reports_schema.py`
- `06_UMSETZUNG_AUDIT_FORTSCHRITT.md`

Erledigt:
- README 01/02 stellen jetzt klarer: 100 Cluster reichen nicht als Selbstzweck.
- Ein Lauf muss auswerten, ob eine breite, robuste Landschaft wiederkehrender handelbarer Situationen gelernt wurde.
- Pflichtauswertung umfasst jetzt:
  - handelbare Cluster/Situationen,
  - Strategiefamilien-Breite,
  - aktive Cluster-Tage,
  - Trades pro aktivem Cluster-Tag,
  - Blindtest-Wiedererkennung,
  - Engine-Ausfuehrungen und Engine-Rejections,
  - naechster konkreter Engpass.
- `BEISPIELBILD_FUER_CODEX_CLUSTER_TRAINING_BLINDTEST.md` wurde nach Uebernahme geloescht.

Report-/Code-Fix:
- `_phase_active_cluster_days()` priorisiert jetzt `training_active_cluster_days` vor `training_days`.
- Dadurch fallen `phase_setup_performance.csv` und verwandte Reports nicht mehr auf 730 Trainingstage zurueck, wenn die aktive Situationsdauer bekannt ist.
- `summary.json` fuehrt neue Abnahmefelder:
  - `situation_landscape_assessment`
  - `broad_robust_landscape_learned`
  - `next_bottleneck`
- Die Summary benennt damit automatisch, ob der Lauf breite robuste Setups gelernt hat oder z. B. weiter an `strategy_family_breadth_too_narrow_weekly_momentum_only`, zu wenigen handelbaren Setups, Engine-Rejections oder negativem Blindtest-PnL scheitert.

Verifikation:
- `python -m compileall backtest tests`
- `python -m pytest tests\test_reports_schema.py`
- `python -m pytest`
- Ergebnis: 66 Tests bestanden.

Bewusst offen:
- Kein neuer Backtest wurde nach diesem Fix gestartet, weil der PC danach ausgeschaltet werden soll.
- Der naechste Run muss bestaetigen, dass die neuen Felder in echten Abschlussartefakten stehen und dass aktive Cluster-Tage nicht mehr als 730-Tage-Fallback erscheinen.
