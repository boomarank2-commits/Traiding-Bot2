# 00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md

## Zweck

Diese Datei ist der operative Master des Projekts. Sie beschreibt den Sollzustand kurz, eindeutig und ohne Zusatzideen.
Details stehen in `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`, `03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md` und `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`.

`05_FINAL_BOT_ZIEL.md` beschreibt das langfristige strategische Zielbild. Diese Datei uebersetzt dieses Zielbild in verbindliche operative Projektregeln.

Wenn etwas widerspruechlich ist, gilt:
1. `05_FINAL_BOT_ZIEL.md` fuer das langfristige Zielbild
2. `00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md` fuer operative Projektregeln
3. `01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md`
4. `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md`
5. `03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md`
6. `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`

## Kernidee

Der Bot soll fuer ETHUSDC ein dynamisches Marktphasen-System bauen.

Performen bedeutet in diesem Projekt nicht, in jeder Marktphase durchgehend Gewinn zu erzwingen.
Performen bedeutet:
- die aktuelle Marktphase und konkrete Situation korrekt genug erkennen
- das dazu passende gelernte Setup auswaehlen
- in Phasen mit belastbarer Edge handeln
- in schlechten, unklaren oder zu teuren Phasen bewusst nicht handeln
- Verluste akzeptieren, aber begrenzen und diagnostizieren
- ueber alle handelbaren Phasen hinweg nach Gebuehren und Slippage besser abschneiden als die Verlustphasen

Ein Kandidat ist nur gut, wenn seine Reaktion je Phase nachvollziehbar ist.
Ein reiner Gesamtgewinn ohne erklaerbare Phase-/Situation-Qualitaet reicht nicht.
Ein Verlust in einzelnen Phasen ist erlaubt, wenn der Router diese Phasen spaeter erkennt, begrenzt oder meidet und die robuste Netto-Performance insgesamt positiv bleibt.

## Operative Masterregel: immer nur eine aktuelle Wahrheit

Im gesamten Bot darf es zu jedem Zeitpunkt nur eine aktuelle Laufzeit-Wahrheit geben.
Historische Runs, alte Reports, alte Kandidaten, alte Progress-Dateien und UI-Caches duerfen erhalten bleiben, aber niemals als aktueller aktiver Zustand erscheinen.

Fuehrende Dateien und Rollen:
- `configs/runtime_config.json`: aktuelle Laufzeit-Wahrheit fuer aktive `run_id`, Status, Pause/Abort-Wunsch, UI-Startwerte und letzten bekannten Laufzustand.
- `reports/backtests/<active_run_id>/progress.json`: aktuelle Fortschritts-Wahrheit waehrend eines laufenden, pausierten oder sauber abbrechenden Runs.
- `reports/backtests/<active_run_id>/summary.json`: Abschluss-Wahrheit nach Ende eines Runs.
- `configs/active_config.json`: nur bewusst uebernommene Handelskonfiguration, niemals automatisch durch einen Backtest ersetzt.
- `configs/candidate_config.json`: nur der aktuell uebernehmbare neue Kandidat, wenn er nachweislich zur erzeugenden `run_id` gehoert.
- `reports/backtests/<old_run_id>/`: historische Dokumentation, niemals aktuelle Wahrheit.
- `logs/*.log`: Diagnose, aber keine fuehrende Wahrheit.
- UI-Cache: niemals fuehrende Wahrheit.
- Worker-Prozess: muss zur `active_run_id` aus `runtime_config.json` passen.

Widersprueche zwischen `runtime_config.json`, Worker-Prozess, UI-Anzeige, `progress.json`, `summary.json`, `candidate_config.json` oder Reportpfaden sind blockierend.
Der Status muss dann z. B. `inconsistent_runtime_state` lauten.
Bei einem solchen Konflikt gilt:
- UI zeigt den Konflikt sichtbar an.
- kein neuer Kandidat darf uebernommen werden.
- Paper bleibt gesperrt.
- Live bleibt gesperrt.
- Testtrade bleibt gesperrt.
- Backend darf den Konflikt nicht stillschweigend ueberschreiben.
- Reports duerfen nicht nachtraeglich so geaendert werden, dass der Konflikt versteckt wird.
- der Konflikt muss in `errors.log` oder einem passenden Report dokumentiert werden.

Akzeptanzkriterium nach jedem Start, Abbruch, Abschluss oder Neustart:
- genau eine aktuelle `run_id` ist erkennbar oder der Bot steht eindeutig auf `idle`
- Status, Progress, Summary, Reportordner, Kandidat und UI beziehen sich auf dieselbe `run_id`
- alte Runs sind klar historisch markiert
- ein abgebrochener Run ist eindeutig `aborted` und nicht adoptierbar
- ein abgeschlossener Run hat eine finale Abschlusswahrheit
- ein neuer Run kann keine alten Zwischenstaende als aktuelle Wahrheit erben

## Umbau-Grundsatz: bestehenden Bot zuerst pruefen

Der Bot existiert bereits.
Die vorhandene Implementierung ist der technische Ist-Zustand und die Ausgangsbasis fuer jeden Umbau.
Codex und spaetere Entwickler duerfen nicht so arbeiten, als wuerde ein neuer Bot auf gruener Wiese gebaut.

Vor jeder Code-Aenderung gilt:
1. README 00 bis 05 sind die fachliche Wahrheit.
2. Bestehender Code ist der aktuelle technische Ist-Zustand.
3. Zuerst wird geprueft, ob Funktion, Datei, Logik, Datenstruktur, Kommunikation, UI-Anzeige oder Report-Struktur bereits existieren.
4. Wenn etwas bereits existiert, wird es erweitert, korrigiert, integriert und an die README angepasst.
5. Nur wenn eine notwendige README-Funktion nachweislich nicht existiert, darf eine neue Komponente ergaenzt werden.

Pflichtpruefung vor Umbauten:
- `backtest/`
- `core/`
- `live/`
- `paper/`
- `strategies/`
- `ui/`
- `reports/`
- `configs/`

Verboten:
- unnoetige Parallelstrukturen
- zweite Implementierung derselben Funktion
- neue Architektur, wenn die bestehende erweitert werden kann
- neue Dateien, bevor geprueft wurde, ob bestehende Dateien die richtige Erweiterungsstelle sind
- vorhandene Logik ignorieren, nur weil ein Neubau einfacher wirkt

Leitfrage fuer jeden Umbau:

```text
Wie bringe ich den bestehenden Bot naeher an den README-Sollzustand?
```

Nicht:

```text
Wie wuerde ich einen neuen Bot bauen?
```

## Daten-Grundsatz

Der Bot darf nicht nur aus ETHUSDC-Kerzen lernen.
Ein professioneller Backtest muss alle verfuegbaren, validierten und lookahead-sicheren Daten verwenden, die fuer ETHUSDC Spot LONG-only eine echte Entscheidungshilfe liefern.

Pflicht-Grunddaten fuer jeden normalen ETHUSDC-Backtest:
- ETHUSDC 1m Klines
- ETHUSDC AggTrades
- ETHUSDC Recent/Historical Trades, soweit verfuegbar
- ETHUSDC Exchange Info
- Binance-Regeln
- Gebuehrenmodell oder echte Fee-Referenz
- Slippage-Modell
- abgeleitete Multi-Timeframe-Features aus ETHUSDC

Professionelle Kontextdaten fuer Marktphasen und Situation-Cluster:
- BTCUSDC 1m Klines, wenn verfuegbar
- ETHBTC 1m Klines
- BTC-Kontextfeatures aus 5m/15m/30m/1h/1d/7d/14d/30d
- ETHBTC-Staerkefeatures aus 5m/15m/30m/1h/1d/7d/14d/30d
- Session-/Zeitfeatures
- Volatilitaets-, Trend-, Range-, Drawdown- und Momentumfeatures

Live- und Microstructure-Daten:
- ETHUSDC BookTicker
- ETHUSDC Orderbuch-Snapshots
- Spread-Features
- Orderbuch-Tiefe
- Orderbuch-Imbalance
- Taker-/Tradeflow-Features

Regel:
Neue Daten duerfen den Backtest nur beeinflussen, wenn sie validiert, zeitlich korrekt ausgerichtet und lookahead-sicher sind.
Wenn eine wichtige Datenquelle zwar gesammelt wird, aber ihre Mindesthistorie noch nicht erreicht hat, muss sie im Report sichtbar sein und darf noch nicht zur Entscheidung beitragen.
Wenn eine professionelle Kontextdatenquelle angebunden und als Pflicht-Kontext aktiviert ist, darf ein uebernahmefaehiger Kandidat nicht entstehen, solange diese Quelle fehlt, veraltet oder nicht validiert ist.

Eine-Wahrheit-Regel fuer BTC-Kontext:
- Standard-BTC-Kontext ist `BTCUSDC`, weil der Bot ETHUSDC handelt und beide gegen USDC notieren.
- `BTCUSDT` ist kein paralleler Standarddownload.
- `BTCUSDT` darf nur als dokumentierter Kontext-Fallback verwendet werden, wenn `BTCUSDC` nicht verfuegbar, nicht ausreichend historisch oder dauerhaft fehlerhaft ist.
- Es duerfen nicht gleichzeitig BTCUSDC und BTCUSDT als gleichwertige BTC-Bestaetigung in dieselbe Entscheidung eingehen.
- Ein BTC-Fallback ist nur Marktklima-Kontext und niemals Handelsinstrument oder Kapitalbasis.

Ablauf:
1. Nutzer startet Backtest in der UI.
2. System prueft und aktualisiert benoetigte Daten.
3. System nutzt 3 Jahre ETHUSDC-Daten.
4. Erste 2 Jahre dienen Training, Analyse und Optimierung.
5. Letzte 365 Tage dienen ausschliesslich als Blindtest.
6. Backtest findet Marktphasen / Bewegungsarten.
7. Innerhalb jeder Phase werden konkrete Situation-Cluster gesucht.
8. Fuer jedes robuste profitable Situation-Cluster wird ein eigenes Setup gelernt.
9. Im Blindtest wird liveaehnlich geprueft, ob der Bot passende Situationen wiedererkennt und zwischen Setups wechseln kann.
10. UI zeigt Ergebnis, Health, Phasen, Situation-Cluster, Strategien und Vergleich an.
11. Nutzer uebernimmt bewusst einen Kandidaten.
12. Spaeter nutzt Live dieselbe Engine und die erkannte Marktphase/Situation.

## Projektfokus

- Handelspaar: ETHUSDC
- Kapitalbasis: USDC
- Handelsart: Binance Spot LONG-only
- Keine manuelle Strategiewahl fuer den Handel
- Keine freie Strategie-Erzwingung ueber UI
- Keine andere Kapitalbasis im System

## UI-bearbeitbare Werte

Die UI ist die Bedienoberflaeche, aber keine freie Strategiekonsole.

Aus der UI heraus darf der Nutzer aktuell bearbeiten oder ausloesen:
- Startkapital fuer einen neuen Backtest in USDC
- Zeitbudget fuer einen neuen Backtest
- Backtest starten
- Backtest pausieren
- Backtest fortsetzen
- Backtest abbrechen
- Backtest neu starten
- Daten pruefen / aktualisieren
- gueltigen neuen Backtest-Kandidaten uebernehmen
- Bot-Laufzeitstatus auf idle/zurueckgesetzt setzen
- Testtrade starten, wenn eine aktive Config vorhanden ist und Schutzregeln greifen

Aus der UI heraus nicht frei editierbar:
- Symbol, bleibt ETHUSDC
- Quote Asset, bleibt USDC
- Handelsart, bleibt Spot LONG-only
- Strategien direkt auswaehlen oder erzwingen
- TP/SL/Trailing/Reentry manuell fuer Live erzwingen
- Binance-Regeln, Fee-Modell oder Slippage-Modell frei ueberschreiben
- active_config.json direkt bearbeiten
- Backtest-Reports manuell veraendern
- Blindtest-Ergebnisse nachtraeglich verbessern

Regel:
Die UI darf Startwerte und Aktionen anstossen. Handelslogik, Strategieauswahl und Kandidatenbewertung bleiben im Backend und in der Engine.

## Verboten

- SHORT
- Margin
- Futures
- Handelslogik in UI
- Handelslogik im Backtest
- Handelslogik im Optimizer
- Handelslogik in Downloadern
- perfekte Backtest-Fills
- Gebuehren ignorieren
- Slippage ignorieren
- Binance-Regeln ignorieren
- Kapitalgrenze ueberschreiten
- Blindtestdaten fuer Training/Optimierung nutzen
- neue Dateien ohne Erweiterung von `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md`

## Engine-Grundsatz

Die Handelsausfuehrung ist zentral.

Die Engine verarbeitet:
- Signal
- aktuelle Marktphase
- aktuelle Situation
- zugehoeriges Situation-Setup
- Kapital
- Gebuehren
- Slippage
- Binance-Regeln
- Positionen

Die Engine fuehrt aus:
- Entry
- Exit
- TP
- SL
- Trailing
- Reentry
- Kapitalpruefung
- Gebuehren
- Slippage
- Binance-Rundungen

Backtest, Paper, Testtrade und Live nutzen dieselbe technische Engine.
Unterschiedlich duerfen nur die aktiven Parameter der erkannten Marktphase sein.

## Marktphasen, Situationen und Setups

Der Backtest findet selbst sinnvolle Marktphasen und konkrete Situation-Cluster.
Die Anzahl ist nicht festgelegt.
Bis zu 100 gelernte Phasen/Situationen pro Backtest-Lauf sind erlaubt, aber nicht erzwungen.
Die Anzahl entsteht aus den Trainingsdaten und darf nicht hart im Code verdrahtet werden.

Jede handelbare Situation kann ein eigenes Situation-Setup haben:
- Strategiefamilie
- lokal gelernte Strategievariante
- Take Profit
- Stop Loss
- Trailing Stop
- Reentry
- Cooldown
- Positionsgroesse
- max_open
- Mindestkonfidenz
- Filter
- No-Trade-Regel

Wenn eine bekannte Phase/Situation spaeter wiederkommt, darf das System wieder in das passende gelernte Situation-Setup wechseln.

Eine grobe Marktphase allein ist kein Handelsgrund.
Der Bot darf nur handeln, wenn die aktuelle Situation einem im Training robust profitablen Situation-Cluster entspricht.
Ein Fallback von nicht handelbarer `situation_id` auf eine grobe `phase_id` ist fuer aktive Trades verboten.

Diagnostic-only-Setups, beste Verlierer, negative Cluster oder Cluster mit `friction_to_move_not_acceptable` duerfen im Blindtest nicht als aktive Strategie laufen.

Bewertungspflicht:
- jede Phase wird einzeln bewertet
- jedes Situation-Cluster wird einzeln bewertet
- jeder Router-/Setupwechsel im Blindtest muss nachvollziehbar sein
- der Report muss zeigen, ob Gewinne/Verluste aus richtiger Phase-Erkennung, Strategieauswahl, Entry, Exit, Kosten, Slippage oder No-Trade-Entscheidung entstanden sind
- ein Kandidat darf nicht uebernommen werden, wenn nur das Gesamtergebnis gut aussieht, die Phase-/Situation-Reaktion aber nicht erklaerbar oder nicht robust ist

## No-Trade

Nicht-Handeln ist erlaubt und wichtig.

Wenn keine sichere oder sinnvolle Phase erkannt wird:
- unknown_market
- cost_reduction_no_trade

Grundsatz:
Kein Trade ist besser als ein schlechter Trade.

No-Trade darf aber kein Trick sein, um fehlende Modellqualitaet zu verstecken.
Wenn ein Lauf fast nur nicht handelt, muss der Report belegen:
- welche Phasen blockiert wurden
- warum sie blockiert wurden
- ob die Blockade Verluste sinnvoll verhindert hat
- ob trotzdem genug handelbare robuste Situationen gefunden wurden, um einen uebernahmefaehigen Kandidaten zu rechtfertigen

## Blindtest

Die letzten 365 Tage duerfen nicht zum Lernen genutzt werden.

Verboten:
- Blindtestdaten zum Training nutzen
- Blindtestdaten zur Parameteroptimierung nutzen
- Strategien nach Blindtest-Ergebnis austauschen
- Phasen im Blindtest rueckwirkend schoener einteilen
- spaetere Candles fuer fruehere Entscheidungen nutzen

Bei Verstoss:
- Backtest ungueltig
- Kandidat nicht uebernehmbar

## Kapitalregel

Das UI-Startkapital ist die harte Obergrenze.

Beispiele:
- 100 USDC Startkapital = maximal 100 USDC gleichzeitig im Markt
- 1000 USDC Startkapital = z. B. 10 x 100 oder 5 x 200 moeglich
- mehr als 1000 USDC gleichzeitig ist verboten

Kapitalverletzung:
- Backtest ungueltig
- Uebernahme gesperrt

## Realistische Ausfuehrung

Jeder Trade braucht:
- Gebuehren
- Slippage
- tickSize
- stepSize
- minQty
- minNotional
- Rundungen
- Kapitalpruefung nach Kosten

## Robustheit

Der beste Kandidat ist nicht automatisch der mit dem hoechsten Trainingsgewinn.

Bevorzugt wird ein Kandidat, der:
- genuegend Trades hat
- Gebuehren und Slippage ueberlebt
- Drawdown kontrolliert
- schlechte Phasen meidet
- No-Trade sinnvoll nutzt
- im Blindtest nachvollziehbar funktioniert
- nicht nur aus Glueckstreffern besteht
- pro Phase eine erklaerbare Reaktion zeigt
- in Verlustphasen begrenzt verliert oder defensiv wird
- in Gewinnphasen die passende Edge nutzt
- ueber mehrere Marktbedingungen hinweg stabil bleibt

## Reproduzierbarkeit

Gleiche Daten + gleiche Einstellungen + gleicher Seed muessen dasselbe Ergebnis erzeugen.

Jeder Backtest speichert:
- engine_version
- config_version
- report_version
- data_version
- strategy_version

Globale Zeitregel:
- alle Zeitstempel werden in UTC gespeichert
- Backtest-Fenster werden aus vollstaendigen UTC-Kalendertagen gebaut
- der Blindtest besteht immer aus exakt 365 vollstaendigen UTC-Tagen

Globale Zeitbudgetregel:
- Das vom Nutzer gewaehlte Backtest-Zeitbudget gilt nur fuer Training, Optimierung, Blindtest und Reporting.
- Datenpruefung, Download, Aktualisierung, Live-Sammlung und Validierung zaehlen nicht in dieses Zeitbudget.
- Der Timer startet erst, wenn alle Kern-Pflichtdaten freigegeben sind und der eigentliche Backtest beginnt.

Globale Dateiregel:
- erzeugte Dateien muessen in `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md` erlaubt sein
- Pflichtreports muessen dem Schema aus `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md` entsprechen
- unvollstaendige Dateien duerfen nicht als gueltige Reports oder Configs gelten
- aktive Configs duerfen nur atomar ersetzt werden

## Uebernahme-Grundsatz

Ein Backtest-Kandidat wird nie automatisch aktiv.
Die Uebernahme erfolgt nur bewusst ueber die UI, nachdem alle Pflichtpruefungen bestanden wurden.

Paper, Testtrade und Live bleiben nach einer Uebernahme aus, bis der Nutzer sie separat startet.

## Download-, Kontext- und Feature-Datenarten

Das System unterscheidet drei Ebenen, damit UI und Backtest nicht doppelt oder widerspruechlich zaehlen:

### Ebene 1: ETHUSDC-Kern-Downloaddaten

Diese ETHUSDC-Kerndaten sind die handelssymbolbezogene Kernbasis fuer Datenpruefung, Downloadstatus und spaetere Feature-Erzeugung:

1. klines_1m
2. agg_trades
3. trades
4. book_ticker
5. orderbook_snapshots
6. exchange_info

### Ebene 2: professionelle Kontextdaten

Diese Daten werden separat angezeigt und dokumentiert, sind aber keine weiteren ETHUSDC-Kern-Downloaddaten:

1. BTCUSDC klines_1m
2. ETHBTC klines_1m

Sie duerfen nur als Kontext fuer ETHUSDC Spot LONG-only verwendet werden und niemals eigene Orders ausloesen.

### Ebene 3: interne Referenzen und abgeleitete Features

Fee-/Slippage-Referenzen und Feature-Dateien sind interne System- oder Verarbeitungsdaten.
Sie muessen in Reports dokumentiert werden, duerfen aber nicht als doppelte externe Downloads neben denselben Rohdaten erscheinen.

Regel:
- Diese ETHUSDC-Kerndaten muessen im Downloadbereich der UI sichtbar sein.
- BTCUSDC und ETHBTC muessen als Kontextdaten sichtbar sein, klar getrennt von den ETHUSDC-Kerndaten.
- Interne Feature-Dateien duerfen in einem Feature-/Verarbeitungsstatus erscheinen, aber nicht als scheinbar weitere externe Downloadquelle derselben Daten.
- Jede Datenart bekommt einen eigenen Status und Fortschritt von 0 bis 100 Prozent.
- Daten, die historisch vollstaendig herunterladbar sind, werden fuer das 3-Jahres-Fenster geladen und validiert.
- Daten, die nicht vollstaendig historisch verfuegbar sind und live gesammelt werden muessen, werden mit Sammelfortschritt angezeigt.
- Solche live gesammelten Daten werden erst im Backtest genutzt, wenn genug Daten vorhanden und validiert sind.
- Bis dahin zeigt die UI klar: wird gesammelt, aktuell nicht eingebunden.
- Kern-Pflichtdaten blockieren den Backtest-Start; Live-Zusatzdaten blockieren den Start nicht, solange sie nicht verwendet werden.

