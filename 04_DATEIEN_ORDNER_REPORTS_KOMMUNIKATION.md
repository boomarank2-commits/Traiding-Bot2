# 04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md

## Ziel

Diese README ist die feste Strukturuebersicht.

Sie beschreibt:
- Ordner
- Dateien
- Speicherorte
- Zweck je Datei
- keine spontanen Zusatzdateien
- getrennte Datenordner
- zentrale Kommunikationswege

Neue Dateien oder Ordner sind nur erlaubt, wenn diese README vorher erweitert wird.

## Umbau-Regel: erweitern statt parallel neu bauen

Vor jeder neuen Datei, jedem neuen Ordner und jeder groesseren technischen Aenderung muss die bestehende Implementierung geprueft werden.
Der vorhandene Bot ist Ausgangspunkt.
README 00 bis 05 definieren den Sollzustand, aber der Weg dorthin fuehrt ueber die vorhandene Struktur.

Pflichtpruefung:
- Existiert die benoetigte Funktion bereits teilweise?
- Existiert eine passende Datei bereits?
- Existiert dieselbe oder aehnliche Logik bereits an anderer Stelle?
- Existiert die Datenstruktur bereits?
- Existiert die Kommunikation zwischen UI, API, Worker, Backtest, Engine oder Reports bereits?
- Existiert die UI-Anzeige bereits?
- Existiert die Report-Struktur bereits?

Wenn ja:
- bestehende Datei erweitern
- bestehende Logik korrigieren
- bestehende Struktur an README anpassen
- bestehende Kommunikation integrieren
- keine zweite parallele Implementierung erzeugen

Neue Komponenten sind nur erlaubt, wenn:
- keine passende bestehende Datei oder Struktur existiert
- eine README-Pflichtfunktion sonst nicht sauber umsetzbar ist
- diese README vorher Dateiname, Ordner, Zweck, Leser, Schreiber und Sicherheitsregel dokumentiert

Besonders vor Aenderungen zu pruefen:
- `backtest/`
- `core/`
- `live/`
- `paper/`
- `strategies/`
- `ui/`
- `reports/`
- `configs/`

Diese Regel gilt auch fuer Single Source of Truth:
Eine neue Datei darf keine zweite Wahrheit fuer einen Zustand erzeugen, der bereits durch `runtime_config.json`, `progress.json`, `summary.json`, `active_config.json`, `candidate_config.json` oder einen definierten Report gefuehrt wird.

## Grundstruktur

```text
tradingbot/
|-- 00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md
|-- 01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md
|-- 02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md
|-- 03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md
|-- 04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md
|-- requirements.txt
|-- pyproject.toml
|-- .env.example
|-- .gitignore
|-- run_backtest_worker.py
|-- Start_Bot_UI.bat
|-- configs/
|-- core/
|-- strategies/
|-- data_pipeline/
|-- data/
|-- backtest/
|-- paper/
|-- live/
|-- ui/
|-- reports/
|-- logs/
|-- scripts/
+-- tests/
```

## Root-Dateien

- `00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md`: Oberster Projektanker und Prioritaeten.
- `01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md`: Fachliche Wahrheit fuer Training, Regime-Lernen und Strategie-Router.
- `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`: Technische Backtest-, Trainings-, Optimierungs- und Blindtest-Regeln.
- `03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md`: UI-Dashboard, Bedienung und Startdialog.
- `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`: Struktur, erlaubte Dateien, Reports und Kommunikation zwischen Komponenten.
- requirements.txt: Python-Abhaengigkeiten.
- pyproject.toml: Projekt/Test-Konfiguration.
- .env.example: Beispielvariablen ohne echte Keys.
- .gitignore: Ausschluesse fuer Secrets, Cache, Logs, grosse Daten.
- run_backtest_worker.py: separater Backtest-Worker-Prozess. Er erhaelt Startkapital, Zeitbudget und Risiko von `ui/api.py`, damit die UI responsiv bleibt.
- Start_Bot_UI.bat: Windows-Startdatei fuer die UI.

Wenn `requirements.txt` fehlt und Abhaengigkeiten stattdessen ueber `pyproject.toml` oder die lokale Python-Installation verwaltet werden, muss das dokumentiert werden.
Die Datei darf nicht stillschweigend als vorhanden angenommen werden.

## configs/

```text
configs/
|-- default_config.json
|-- active_config.json
|-- candidate_config.json
|-- runtime_config.json
+-- adopted_configs/
    +-- adopted_<timestamp>_<run_id>.json
```

- default_config.json: Standardwerte. Standard-Startkapital fuer den Backtest ist 100 USDC, Standard-Zeitbudget 60 Minuten.
- active_config.json: bewusst uebernommene aktive Config.
- candidate_config.json: bester neuer Backtest-Kandidat.
- runtime_config.json: Laufzeitstatus und UI-Startwerte.
- adopted_configs/: Archiv uebernommener Configs.

## Aktive Wahrheit und Datei-Fuehrung

Es gibt immer nur eine aktuelle Laufzeit-Wahrheit.
Dateien duerfen sich nicht gegenseitig stillschweigend ueberstimmen.

Fuehrende Dateien nach Zustand:
- Vor Start oder im Idle-Zustand: `configs/runtime_config.json` ist fuehrend und muss `status=idle` oder einen eindeutig finalen letzten Status enthalten.
- Beim Start eines neuen Runs: `configs/runtime_config.json` erzeugt und fuehrt die neue `active_run_id`; alte Run-Ordner bleiben historisch.
- Waehrend eines laufenden oder pausierten Runs: `configs/runtime_config.json` fuehrt `active_run_id` und Kontrollwunsche; `reports/backtests/<active_run_id>/progress.json` fuehrt den Fortschritt.
- Beim Abbruch: `runtime_config.json`, `progress.json` und spaeter `summary.json` muessen dieselbe `run_id` und `status=aborted` zeigen; ein abgebrochener Run ist nicht adoptierbar.
- Beim Abschluss: `reports/backtests/<active_run_id>/summary.json` ist die Abschluss-Wahrheit; `runtime_config.json` muss auf denselben finalen Status verweisen.
- Bei Adoption: `configs/candidate_config.json` darf nur uebernommen werden, wenn sie zur finalen `run_id` gehoert und `adoption_allowed=true` ist; danach ist `configs/active_config.json` die bewusst uebernommene Handelskonfiguration.

Nicht fuehrend:
- `reports/backtests/<old_run_id>/` ist Historie.
- `logs/*.log` ist Diagnose.
- `data/cache/ui_cache/` ist Anzeigehilfe.
- UI-Zustand im Speicher ist keine Wahrheit.

Blockierende Widersprueche:
- `runtime_config.json` zeigt run_A, UI zeigt run_B.
- `progress.json` aus run_A wird fuer run_B angezeigt.
- `summary.json` eines alten Runs ueberschreibt den Abschluss eines neuen Runs.
- `candidate_config.json` stammt aus einem alten oder abgebrochenen Run.
- Worker-Prozess laeuft fuer eine andere `run_id` als `runtime_config.json`.

Bei einem Widerspruch gilt:
- Status `inconsistent_runtime_state`.
- Uebernahme, Paper, Live und Testtrade sind gesperrt.
- Der Konflikt wird in `reports/backtests/<active_run_id>/errors.log` oder `logs/errors.log` dokumentiert.
- Keine Datei darf nachtraeglich so veraendert werden, dass der Konflikt versteckt wird.

## core/

```text
core/
|-- engine.py
|-- strategy_base.py
|-- signal.py
|-- position.py
|-- portfolio.py
|-- risk.py
|-- execution.py
|-- binance_rules.py
|-- fees.py
|-- slippage.py
+-- events.py
```

- engine.py: einzige Handelsausfuehrung.
- strategy_base.py: Strategie-Schnittstelle.
- signal.py: BUY/SELL/HOLD Signalformat.
- position.py: Positionsmodell.
- portfolio.py: Kapital/offene Positionen.
- risk.py: Risiko- und Kapitalregeln.
- execution.py: Ausfuehrung, Rundung, Kosten.
- binance_rules.py: tickSize, stepSize, minQty, minNotional.
- fees.py: Gebuehren.
- slippage.py: Slippage.
- events.py: Engine-Events.

## strategies/

```text
strategies/
|-- trend_pullback.py
|-- trend_follow.py
|-- mean_reversion.py
|-- momentum_breakout.py
|-- micro_scalp.py
+-- panic_bounce.py
```

Strategien erzeugen nur Signale. Sie fuehren keine Trades aus.
Diese Dateien sind Strategiefamilien-Bausteine.
Sie duerfen nicht als vollstaendige globale Handelsstrategien oder als abschliessender Strategiekatalog verstanden werden.
Konkrete Strategievarianten und Situation-Setups entstehen im Backtest pro `run_id` aus dem Trainingsfenster und gehoeren in das Router-Artefakt des jeweiligen Runs.

## data_pipeline/

```text
data_pipeline/
|-- downloader.py
|-- updater.py
|-- validator.py
|-- feature_builder.py
|-- data_catalog.py
+-- exchange_info_loader.py
```

- downloader.py: laedt Rohdaten.
- updater.py: 7-Tage-Regel.
- validator.py: Datenqualitaet.
- feature_builder.py: Features.
- data_catalog.py: Datenstatus fuer UI.
- exchange_info_loader.py: Binance-Regeln.

## data/raw/

```text
data/raw/binance/ETHUSDC/
|-- klines_1m/
|-- agg_trades/
|-- trades/
|-- book_ticker/
|-- orderbook_snapshots/
|-- exchange_info/
|-- fee_reference/
+-- download_manifests/
```

- klines_1m/: 1-Minuten-Kerzen.
- agg_trades/: aggregierte Trades.
- trades/: Einzeltrades.
- book_ticker/: Bid/Ask.
- orderbook_snapshots/: Orderbuchdaten.
- exchange_info/: Binance-Regeln.
- fee_reference/: Gebuehrenannahmen.
- download_manifests/: Downloadnachweise.

Weitere erlaubte Rohdatenordner fuer Markt-Kontext:

```text
data/raw/binance/BTCUSDC/
|-- klines_1m/
+-- download_manifests/

data/raw/binance/ETHBTC/
|-- klines_1m/
+-- download_manifests/
```

- BTCUSDC/klines_1m/: bevorzugter BTC-Spot-Kontext fuer ETHUSDC.
- ETHBTC/klines_1m/: ETH-Staerke/Schwaeche gegen BTC.
- download_manifests/: Nachweise je Kontext-Download.

Diese Daten sind Kontextdaten.
Sie duerfen keine Handelsinstrumente werden und keine Orders ausloesen.
Gehandelt wird weiterhin nur ETHUSDC Spot LONG-only.
BTCUSDC ist der bevorzugte BTC-Kontext.
BTCUSDT darf nur als dokumentierter Kontext-Fallback genutzt werden, wenn BTCUSDC nicht verfuegbar, nicht ausreichend historisch oder dauerhaft fehlerhaft ist.
Wenn BTCUSDT als Fallback aktiviert wird, muss diese README vorher um den aktiven Fallback-Pfad erweitert werden.

## data/processed/

```text
data/processed/ETHUSDC/
|-- klines_1m/
|-- agg_trades_1m/
|-- trades_1m/
|-- book_ticker_1m/
|-- orderbook_1m/
+-- merged_market_data/
```

Zusaetzliche verarbeitete Kontextdaten:

```text
data/processed/BTCUSDC/
|-- klines_1m/
+-- multi_timeframe/

data/processed/ETHBTC/
|-- klines_1m/
+-- multi_timeframe/
```

## data/features/

```text
data/features/ETHUSDC/
|-- candle_features/
|-- volume_features/
|-- tradeflow_features/
|-- spread_features/
|-- orderbook_features/
+-- final_feature_matrix/
```

Zusaetzliche Feature-Ordner:

```text
data/features/market_context/
|-- btc_context_features/
|-- ethbtc_strength_features/
|-- alignment_features/
+-- context_quality/

data/features/microstructure/
|-- spread_features/
|-- orderbook_imbalance_features/
|-- taker_pressure_features/
+-- liquidity_features/
```

- market_context/: BTC-/ETHBTC-Kontext und Alignment fuer ETHUSDC-Entscheidungen.
- microstructure/: Spread, Orderbuch, Tradeflow und Liquiditaet.
- final_feature_matrix/: darf nur validierte, lookahead-sichere Features enthalten.

## data/cache/

```text
data/cache/
|-- backtest_cache/
|-- optimizer_cache/
+-- ui_cache/
```

## backtest/

```text
backtest/
|-- runner.py
|-- optimizer.py
|-- smoke_test.py
|-- candidate_builder.py
|-- progress_writer.py
|-- metrics.py
+-- reports.py
```

- runner.py: Backtest-Steuerung.
- optimizer.py: Kandidatensuche.
- smoke_test.py: kurzer Vorcheck.
- candidate_builder.py: Parameterkandidaten.
- progress_writer.py: progress.json.
- metrics.py: Kennzahlen.
- reports.py: Reports.

## paper/

```text
paper/
|-- paper_runner.py
+-- paper_market_adapter.py
```

## live/

```text
live/
|-- live_runner.py
|-- binance_client.py
|-- order_adapter.py
+-- account_reader.py
```

## ui/

```text
ui/
|-- app.py
|-- api.py
|-- state.py
|-- ui_models.py
+-- static/
```

- app.py: Windows-UI.
- api.py: Verbindung UI/Backend.
- state.py: UI-Zustand.
- ui_models.py: Anzeige-Modelle.
- static/: UI-Assets.

## reports/

```text
reports/
|-- backtests/
|-- data_quality/
|-- comparisons/
|-- adopted/
|-- paper/
+-- live/
```

### reports/backtests/<run_id>/

Pflichtreports eines vollstaendigen normalen Backtests:
- summary.json
- trades.csv
- daily_results.csv
- monthly_results.csv
- strategy_breakdown.csv
- config_used.json
- optimizer_report.json
- progress.json
- errors.log
- market_phases.csv
- phase_strategy_map.json
- phase_performance.csv
- strategy_switches.csv
- phase_setups.json
- phase_setup_performance.csv
- router_decisions.csv
- no_trade_analysis.csv
- loss_analysis.csv
- data_inputs.json
- context_alignment_report.json
- feature_build_report.json

Zweck der adaptiven Reports:
- router_decisions.csv: jede Router-Entscheidung im Blindtest, inklusive Phase, Situation, Setup, Trade/No-Trade und Grund.
- no_trade_analysis.csv: begruendet, ob No-Trade eine Schutzentscheidung oder eine Modellluecke war.
- loss_analysis.csv: erklaert Verluste nach Ursache und zeigt, ob sie innerhalb der erwarteten Risikogrenzen lagen.
- router/router.json: eingefrorenes Router-Artefakt mit Phase/Situation -> Setup-Zuordnung, Freigaben, Filtern und Trainingsstatistiken.
- router/manifest.json: kompakte Indexdatei fuer UI, Adoption und Nachverfolgung.
- data_inputs.json: listet alle geprueften und verwendeten Roh-/Kontext-/Feature-Daten.
- context_alignment_report.json: dokumentiert BTCUSDC/ETHBTC-Alignment, fehlende Kontextpunkte und Lookahead-Sicherheit.
- feature_build_report.json: dokumentiert erzeugte Multi-Timeframe-, Kontext- und Microstructure-Features.

### reports/data_quality/download_status.json

`download_status.json` ist die technische Datenbereitschaft fuer UI und Backtest-Start.

Pflichtregeln:
- `update_required=true` bedeutet: der Datensatz muss vor dem normalen Backtest aktualisiert werden.
- `blocking_backtest=true` bedeutet: der normale Backtest darf nicht starten.
- `included_in_backtest=true` darf nur gesetzt werden, wenn der konkrete Pfad existiert, die Mindesthistorie erreicht ist, `progress_pct=100`, kein Fehler gesetzt ist und der Status `current`, `completed` oder `present` ist.
- Alte Werte aus vorherigen Pruefungen duerfen nicht geerbt werden, wenn der aktuelle Pfad fehlt.
- Abgeleitete Feature-Gruppen wie `derived_timeframes`, `market_context_features`, `microstructure_features`, `tradeflow_features` und `taker_pressure_features` sind keine externen Downloads. Sie duerfen nur als verwendet gemeldet werden, wenn das konkrete Feature-Artefakt vorhanden und backtestfaehig ist.
- Wenn ein Feature im Backtest aus aktuellen Rohdaten im Speicher erzeugt wird, muss mindestens ein kompaktes Qualitaetsartefakt im passenden `data/features/...`-Ordner geschrieben werden. Dieses Artefakt dokumentiert Zeitraum, Zeilen, Feature-Spalten, Abdeckung, Lookahead-Sicherheit und ob das Feature im Backtest verwendet wurde.
- Grosse doppelte Feature-Matrix-Kopien sind nicht verpflichtend, wenn der Backtest die erzeugten Features im selben Lauf im Speicher verwendet und das Qualitaetsartefakt die Verwendung reproduzierbar dokumentiert.
- Unreife Live-Snapshot-Daten wie `book_ticker` oder `orderbook_snapshots` bleiben `optional_missing`, `live_collected=true` und `included_in_backtest=false`, bis die geforderte Mindesthistorie erreicht ist.
- Roh-Kontextdaten wie `btc_usdc_klines_1m` und `ethbtc_klines_1m` duerfen im Backtest verwendet werden, auch wenn persistierte `market_context_features` noch fehlen. Das muss in `data_inputs.json`, `context_alignment_report.json` und `feature_build_report.json` nachvollziehbar sein.
- Diagnose-Features mit zu geringer Abdeckung duerfen `included_in_backtest=true` sein, wenn sie technisch erzeugt wurden, muessen aber `diagnostic_only=true` und `positive_candidate_influence_allowed=false` melden. Fehlende Werte muessen neutral bleiben und duerfen keine positive Kandidatenbestaetigung erzeugen.

Regel fuer phase-namige Reports:
Dateien wie `phase_strategy_map.json`, `phase_setups.json`, `phase_performance.csv` und `phase_setup_performance.csv` duerfen aus Kompatibilitaetsgruenden so heissen, muessen aber Situation-Cluster abbilden.
Ein normaler uebernahmefaehiger Backtest ist nur gueltig, wenn diese Reports `situation_id`, `setup_id`, Strategiefamilie, Strategievariante, `trade_allowed`, `adoption_allowed` und No-Trade-Grund enthalten.
Ein reines Mapping `phase_id -> Strategie` ist kein gueltiger Router und darf nicht als aktive Handelswahrheit verwendet werden.

Unvollstaendige Run-Ordner duerfen waehrend eines laufenden, abgebrochenen oder fehlgeschlagenen Backtests existieren.
Ein Run gilt erst als vollstaendiger gueltiger Report, wenn alle Pflichtreports vorhanden sind und `summary.json` einen abschliessenden Status enthaelt.

## scripts/

```text
scripts/
|-- run_backtest_helper.py
|-- manual_regime_research_probe.py
+-- manual_strategy_research_probe.py
```

- run_backtest_helper.py: Konsolenhelfer fuer lokalen Backtest-Start und Statusausgabe.
- manual_regime_research_probe.py: manuelle Diagnose fuer Regime-/Phasenforschung, nicht uebernahmefaehig.
- manual_strategy_research_probe.py: manuelle Diagnose fuer Strategieideen, nicht uebernahmefaehig.

Regel:
Skripte in `scripts/` duerfen Research und Diagnose unterstuetzen.
Sie duerfen keine aktive Config ersetzen, keine Reports nachtraeglich verbessern und keine Blindtest-Regeln umgehen.

Strategiedateien unter `strategies/` sind Strategiefamilien und technische Bausteine.
Sie sind kein fester Strategiekatalog und keine Liste fertiger globaler Gewinner.
Der Backtest darf aus diesen Familien pro Run viele lokale Strategievarianten und Situation-Setups erzeugen.
Diese erzeugten Setups gehoeren zum jeweiligen Router-Artefakt des Runs und nicht als dauerhaft harte Logik in die Strategiedateien.

```text
reports/backtests/<run_id>/
|-- summary.json
|-- trades.csv
|-- daily_results.csv
|-- monthly_results.csv
|-- strategy_breakdown.csv
|-- config_used.json
|-- optimizer_report.json
|-- progress.json
|-- errors.log
|-- market_phases.csv
|-- phase_strategy_map.json
|-- phase_performance.csv
|-- strategy_switches.csv
|-- phase_setups.json
|-- phase_setup_performance.csv
|-- router_decisions.csv
|-- no_trade_analysis.csv
|-- loss_analysis.csv
|-- data_inputs.json
|-- context_alignment_report.json
|-- feature_build_report.json
|-- router/
|   |-- router.json
|   +-- manifest.json
```

```text
reports/data_quality/
|-- download_status.json
|-- ETHUSDC_data_quality.json
|-- klines_1m_quality.json
|-- agg_trades_quality.json
|-- trades_quality.json
|-- book_ticker_quality.json
|-- orderbook_quality.json
+-- exchange_info_quality.json
```

```text
reports/live/
|-- test_trades/
+-- sessions/
```

```text
reports/live/test_trades/<test_trade_id>/
+-- summary.json
```

```text
reports/paper/
+-- sessions/
```

## logs/

```text
logs/
|-- app.log
|-- ui.log
|-- api.log
|-- backtest.log
|-- optimizer.log
|-- data_download.log
|-- data_validation.log
|-- paper.log
|-- live.log
+-- errors.log
```

## tests/

```text
tests/
|-- test_engine.py
|-- test_long_only.py
|-- test_capital_limits.py
|-- test_binance_rules.py
|-- test_backtest_paper_parity.py
|-- test_no_ui_trading_logic.py
|-- test_no_backtest_trading_logic.py
|-- test_data_validator.py
|-- test_reports_schema.py
+-- test_file_communication_rules.py
```

## Kurze Kommunikationsregeln

UI -> ui/api.py -> Backend-Modul -> Reports/Engine -> ui/api.py -> UI

## UI-bearbeitbare Daten und Schreibwege

Die UI darf nicht beliebig Dateien bearbeiten. Alle UI-Schreibzugriffe laufen ueber `ui/api.py`.

Direkt aus der UI bearbeitbar:
- `start_capital_usdc`: kommt aus dem Backtest-Startdialog
- `selected_time_budget_minutes`: kommt aus dem Backtest-Startdialog

Diese UI-Werte werden geschrieben nach:
- `configs/runtime_config.json`
- `reports/backtests/<run_id>/config_used.json`
- `reports/backtests/<run_id>/progress.json`
- `configs/candidate_config.json`, aber nur wenn der Kandidat gueltig und uebernehmbar ist

Aus der UI ausloesbare Aktionen und Schreiborte:
- Backtest starten: `configs/runtime_config.json`, `reports/data_quality/download_status.json`, spaeter `reports/backtests/<run_id>/`
- Daten pruefen / aktualisieren: `reports/data_quality/download_status.json` und Datenqualitaetsreports
- Backtest pausieren/fortsetzen/abbrechen: `configs/runtime_config.json` und `progress.json`, soweit ein Run existiert
- Backtest Neustart: neuer Run, alte Reports bleiben erhalten
- Neuen Backtest uebernehmen: `configs/active_config.json` und `configs/adopted_configs/`
- Bot auf Null setzen: `configs/runtime_config.json`
- Testtrade starten: `reports/live/test_trades/<test_trade_id>/summary.json`

Nicht direkt aus der UI editierbar:
- `configs/default_config.json`
- `configs/active_config.json` per Freitext
- Backtest-Reports in `reports/backtests/<run_id>/`
- Rohdaten unter `data/raw/`
- Strategiedateien unter `strategies/`
- Engine-Dateien unter `core/`
- Binance-Regeln, Fee-Modell oder Slippage-Modell als Freitext-Override

Regel:
Wenn ein neuer UI-Editor fuer weitere Werte gebaut wird, muss diese README vorher den Dateipfad, das Feld, den Schreiber, den Leser und die Sicherheitsregel nennen.

Backtest:
ui/app.py -> Startdialog -> ui/api.py -> runtime_config.json -> run_backtest_worker.py -> backtest/runner.py -> core/engine.py -> reports/backtests/<run_id>/

Der Startdialog uebergibt:
- start_capital_usdc
- selected_time_budget_minutes

Diese Werte muessen vor dem Lauf in `runtime_config.json` stehen und im Backtest-Report sichtbar bleiben.

Downloads:
ui/api.py -> data_pipeline/updater.py -> data_pipeline/downloader.py -> reports/data_quality/

Download-/Aktualisierungsregel:
- `data_pipeline/updater.py` loescht beim normalen Refresh keine vorhandenen gueltigen Rohdaten.
- `data_pipeline/downloader.py` ergaenzt historisch ladbare CSV-Daten inkrementell, soweit moeglich.
- Live-/Snapshot-Daten werden als Sammlung weitergefuehrt.
- `_latest`-Dateien duerfen als schnelle aktuelle Ansicht existieren, zaehlen aber nicht allein als volle Sammelhistorie.
- Kern-Pflichtdaten blockieren den Backtest-Start, bis sie `current`, validiert und 100 Prozent sind.
- Live-Zusatzdaten wie `book_ticker` und `orderbook_snapshots` blockieren den Start nicht; sie werden erst bei vollstaendiger Sammelhistorie mit `included_in_backtest=true` verwendet.
- Vollstaendiges Loeschen und Neuaufbau ist nur Reparatur- oder bewusst gestarteter Neuaufbau, kein normaler 7-Tage-Refresh.

Verbindliche Vor-Backtest-Datenregel:
- Vor jedem Backtest prueft das System alle bekannten Datenarten aus dem Datenkatalog.
- Fehlt eine ladbare Datenart, wird sie vor dem Backtest heruntergeladen oder als nicht verfuegbar dokumentiert.
- Ist eine vorhandene Datenart aelter als der erlaubte Aktualitaetsgrenzwert, Standard `7 Tage`, wird sie vor dem Backtest aktualisiert.
- Nach jedem Download oder Skip wird `reports/data_quality/download_status.json` aktualisiert.
- Der Backtest darf erst starten, wenn alle Pflichtdaten vollstaendig, validiert, aktuell und nicht blockierend sind.
- ETHUSDC 1m Klines, Binance-Regeln, Fees/Slippage-Referenz und freigegebene Pflicht-Microstructure-Daten muessen vor dem normalen Backtest bereit sein.
- BTCUSDC- und ETHBTC-Kontextdaten werden vor dem Backtest ebenfalls geprueft und, falls noetig, aktualisiert, weil sie zur bestmoeglichen Regime-/Situationserkennung gehoeren.
- Live-/Snapshot-Daten werden ebenfalls geprueft und gesammelt, duerfen aber bei unzureichender Historie nur `diagnostic_only` oder `not_included` sein.
- Unreife Live-Daten, z. B. nur 10 Tage BookTicker oder Orderbuch gegenueber einem 1095-Tage-Backtestfenster, muessen nicht zwingend in den Backtest einfliessen.
- Wenn unreife Live-Daten nicht verwendet werden, muss der Report den Grund nennen und darf daraus keinen positiven Uebernahmevorteil ableiten.
- Fehlende oder unreife optionale Daten duerfen den Backtest nicht schoenrechnen und duerfen keinen Kandidaten positiv freigeben.
- Live-Datensammlung laeuft weiter, sobald der Bot an ist, unabhaengig davon, ob gerade ein Backtest laeuft.
- Der Backtest verwendet alle vorhandenen, validierten, aktuellen und fachlich freigegebenen Daten, um das bestmoegliche realistische Ergebnis zu erzeugen.

Optimizer:
backtest/optimizer.py -> backtest/runner.py -> configs/candidate_config.json

Live:
ui/api.py -> live/live_runner.py -> core/engine.py -> live/order_adapter.py -> live/binance_client.py

Testtrade:
ui/api.py -> live/live_runner.py -> core/engine.py -> live/order_adapter.py -> live/binance_client.py -> reports/live/test_trades/<test_trade_id>/

Verboten:
- ui/app.py direkt zu core/engine.py
- strategies/* zu live/binance_client.py
- data_pipeline/* zu core/engine.py
- backtest/optimizer.py mit eigener Handelslogik

Schreibrechte:
- ui/app.py schreibt keine Reports direkt
- ui/app.py schreibt keine Configs direkt
- ui/api.py darf Backend-Aktionen anstossen und UI-Startwerte in runtime_config.json schreiben
- backtest/reports.py schreibt reports/backtests/<run_id>/
- backtest/progress_writer.py schreibt progress.json
- data_pipeline/validator.py schreibt reports/data_quality/
- live/live_runner.py schreibt reports/live/
- configs/active_config.json wird nur durch den Uebernahmeprozess geschrieben

## Regel fuer neue Dateien

Neue Dateien oder Ordner sind nur erlaubt, wenn vorher diese README erweitert wird mit:
- Dateiname
- Ordner
- Zweck
- Leser
- Schreiber
- dauerhaft oder temporaer
- warum bestehende Datei nicht reicht

## Archivtrennung

Es gibt zwei verschiedene Archivbereiche.

### configs/adopted_configs/

Zweck:
Archiviert uebernommene aktive Konfigurationen.

Enthaelt:
- adopted_<timestamp>_<run_id>.json
- alte active_config.json Versionen

Diese Dateien dienen dazu, alte aktive Bot-Konfigurationen wieder nachvollziehen zu koennen.

### reports/adopted/

Zweck:
Archiviert Uebernahmeberichte und Zusammenfassungen.

Enthaelt:
- adopted_summary_<timestamp>_<run_id>.json
- Vergleichs- oder Entscheidungsberichte zur Uebernahme

Regel:
Config-Archiv bleibt in configs/adopted_configs/.
Report-/Entscheidungsarchiv bleibt in reports/adopted/.
Diese Bereiche duerfen nicht vermischt werden.

## Download-, Kontext- und Feature-Datenarten

Die Projektstruktur unterscheidet drei Ebenen. Diese Trennung verhindert doppelte UI-Zeilen und unklare Backtest-Nutzung.

### Ebene 1: ETHUSDC-Kern-Downloaddaten

```text
data/raw/binance/ETHUSDC/
|-- klines_1m/
|-- agg_trades/
|-- trades/
|-- book_ticker/
|-- orderbook_snapshots/
+-- exchange_info/
```

Diese Ordner sind die festen ETHUSDC-Kern-Download-/Sammeldaten.

### Ebene 2: Kontextdaten

```text
data/raw/binance/BTCUSDC/
|-- klines_1m/

data/raw/binance/ETHBTC/
+-- klines_1m/
```

Diese Kontextdaten muessen sichtbar sein und in `download_status.json`, `data_inputs.json`, `config_used.json` und den Kontextreports dokumentiert werden.
Sie sind keine Handelsinstrumente und duerfen keine Orders ausloesen.

### Ebene 3: interne Referenzen und Feature-Verarbeitung

Weitere Ordner wie:

```text
fee_reference/
download_manifests/
processed/
features/
reports/
```

sind interne System-, Verarbeitungs- oder Reportbereiche und keine zusaetzlichen externen Download-Datenarten.

Regel:
- UI-Downloadbereich zeigt die ETHUSDC-Kerndatenarten.
- BTCUSDC und ETHBTC werden als Kontextdaten klar getrennt von den ETHUSDC-Kerndaten angezeigt.
- Interne Feature-Dateien werden nicht als siebter, achter oder zwanzigster externer Download dargestellt.
- Feature-Erzeugung darf in einem eigenen Feature-/Verarbeitungsstatus angezeigt werden.
- Jede sichtbare Datenart hat eigenen Speicherort, Status, Fortschritt, Rolle und Grund, falls sie nicht im Backtest verwendet wird.

