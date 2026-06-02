# 03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md

## Ziel

Die UI ist eine echte Windows-Oberflaeche und zentrale Steuerzentrale des Bots.

Sie zeigt:
- Backtest-Steuerung
- Datenstatus
- Downloadstatus
- Kontextdatenstatus
- Live-Sammelstatus
- Feature-Bau-Status
- Startkapital
- Zeitbudget
- aktive Einstellungen
- neuen Kandidaten
- Vergleich alt vs neu
- Blindtest
- Marktphasen
- Situationen
- Strategiefamilien und Strategievarianten
- Router-Entscheidungen
- Health
- Logs
- Testtrade

Die UI enthaelt keine Handelslogik.

## Was aus der UI bearbeitbar ist

Die UI darf nur klar begrenzte Werte bearbeiten und Aktionen ausloesen.

Direkt bearbeitbare Eingaben:
- Startkapital in USDC im Backtest-Startdialog
- maximales Optimierungs-Zeitbudget im Backtest-Startdialog
- Aggression/Risiko im Backtest-Startdialog: `leicht`, `mittel`, `stark`

Ausloesbare Aktionen:
- Backtest starten
- Backtest pausieren
- Backtest fortsetzen
- Backtest abbrechen
- Backtest Neustart
- Neuen Backtest uebernehmen
- Bot auf Null setzen
- Testtrade starten
- Daten pruefen / aktualisieren

Nur Anzeige, nicht frei editierbar:
- Symbol ETHUSDC
- Quote Asset USDC
- aktive Config-Inhalte
- Kandidaten-Setups
- Marktphasen
- Situation-Cluster
- Strategiefamilien und Strategievarianten
- TP/SL/Trailing/Reentry/Cooldown
- Gebuehrenmodell
- Slippage-Modell
- Binance-Regeln
- Backtest-Reports
- Downloadstatus-Dateien

Schreibregel:
- UI-Eingaben werden ueber `ui/api.py` geschrieben, nicht direkt durch `ui/app.py`.
- Startkapital und Zeitbudget landen in `configs/runtime_config.json`.
- Aggression/Risiko landet als `ui_selected_risk_profile` in `configs/runtime_config.json`.
- Ein neuer Kandidat entsteht nur durch einen gueltigen Backtest.
- `active_config.json` wird nur durch den Button `Neuen Backtest uebernehmen` ersetzt.
- Reports werden nicht manuell in der UI bearbeitet.

## UI-Regel: nur die aktuelle aktive Wahrheit anzeigen

Die UI darf keine eigene Wahrheit erzeugen.
Sie liest den aktuellen Laufzustand aus `configs/runtime_config.json` und darf Progress, Summary, Reports und Kandidaten nur fuer die dort aktive `run_id` als aktuell anzeigen.

Pflicht:
- Wenn `active_run_id = run_X` ist, duerfen Fortschritt, Ergebnis, Logs, Reports und Kandidat nur dann als aktuell gelten, wenn sie zu `run_X` gehoeren.
- Alte Runs duerfen angezeigt werden, aber nur klar als Historie.
- UI-Cache darf niemals `runtime_config.json`, `progress.json`, `summary.json` oder den Worker-Zustand ueberschreiben.
- Bei einem neuen Backtest muessen alte Progresswerte, alte Kandidatenanzeigen und alte Backtest-Ergebnisse aus der aktuellen Ansicht entfernt oder sichtbar als historisch markiert werden.
- Ein abgebrochener Run muss als `aborted` sichtbar sein und darf nicht als laufend, fortsetzbar ohne Pruefung oder adoptierbar erscheinen.
- Ein abgeschlossener Run muss den finalen Abschlusszustand aus seiner `summary.json` anzeigen, nicht einen alten Zwischenstand.

Wenn UI, `runtime_config.json`, Worker-Prozess, `progress.json`, `summary.json` oder `candidate_config.json` widerspruechlich sind:
- Status in der UI: `inconsistent_runtime_state`
- Konflikt sichtbar mit beteiligten Dateien und `run_id` anzeigen
- Button `Neuen Backtest uebernehmen` sperren
- Paper sperren
- Live sperren
- Testtrade sperren
- keinen alten Report als aktuelles Ergebnis anzeigen

## Zeitbudget und Laufstatus

Das Zeitbudget ist ein Optimierungsbudget, kein harter Ergebnis-Abbruch.
Die UI darf das Budget daher nie als "nach Ablauf kein Ergebnis mehr" darstellen.

Die Datenaufbereitung bleibt getrennt vom Optimizer:
- Datenpruefung, Download und Validierung laufen vor dem Optimizer
- Feature-Bau laeuft vor dem Optimizer
- diese Zeiten muessen separat sichtbar sein
- nur die eigentliche Kandidatensuche gehoert in das Zeitbudget

Die UI muss beim Backtest zeigen:
- gewaehltes Zeitbudget
- effektiv genutzte Optimizer-Zeit
- Datenvorbereitungszeit
- Feature-Bau-Zeit
- getestete Kandidaten
- bester Zwischenstand
- beste Phase/Situation
- Adoptierbarkeit des besten Stands
- Grund, warum ein Stand nicht uebernehmbar ist
- Empfehlung fuer den naechsten Lauf

Zulaessige Abschlusszustande:
- `completed_with_adoptable_candidate`
- `completed_with_non_adoptable_best_candidate`
- `completed_with_diagnostic_result_only`
- `completed_with_time_budget_exhausted`
- `completed_with_time_budget_too_short_for_adoption`
- `failed_data_preparation`
- `failed_feature_build`
- `failed_engine_error`

Wenn das Zeitbudget endet, muss die UI nicht auf einen Abbruchstatus springen.
Sie muss den besten bis dahin gefundenen Stand anzeigen und den Abschlussbericht laden.

Wenn spaeter neue editierbare UI-Felder hinzukommen, muessen `03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md`, `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md` und `04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md` vorher erweitert werden.

## Layout und Scrollbarkeit

Die UI ist gross und muss scrollbar sein.

Pflicht:
- vertikales Scrollen von oben nach unten
- horizontales Scrollen bei breiten Tabellen
- Tabellen duerfen nicht abgeschnitten werden
- Buttons duerfen nicht verloren gehen
- lange Logs scrollbar
- grosse Ergebnisse duerfen Layout nicht zerstoeren

Wichtige Steuerbuttons sollen oben gut sichtbar bleiben.


## Responsive Fensteraufteilung und automatische Groessenanpassung

Die UI muss sich an die Fenstergroesse anpassen.

Wenn der Nutzer das Windows-Fenster vergroessert, duerfen die inneren Bereiche nicht klein bleiben.

Pflicht:
- Hauptfenster nutzt die verfuegbare Breite und Hoehe.
- Tabellenbereiche wachsen horizontal und vertikal mit.
- Logbereich waechst mit, wenn Platz vorhanden ist.
- Ergebnisbereich waechst mit, wenn Platz vorhanden ist.
- Downloadbereich waechst mit, wenn Platz vorhanden ist.
- Trade-Explorer waechst mit, wenn Platz vorhanden ist.
- Spalten duerfen nicht hart abgeschnitten werden.
- Scrollbars muessen weiterhin funktionieren.
- Leere graue Flaechen ohne Nutzen sollen vermieden werden.
- Die UI soll bei grossem Fenster uebersichtlicher werden, nicht nur groesserer leerer Rand.

Layout-Regel:
- Obere Steuerleiste bleibt gut erreichbar.
- Darunter werden die Inhaltsbereiche flexibel verteilt.
- Bei kleinem Fenster wird gescrollt.
- Bei grossem Fenster werden Bereiche breiter/hoeher angezeigt.
- Tabellen duerfen horizontales Scrollen nutzen, sollen aber so viel Platz wie moeglich bekommen.
- Die linke und rechte Spalte sind gleich breit.

Verboten:
- feste kleine Frame-Groessen, obwohl das Fenster groesser ist
- Inhalte bleiben links oben klein stehen und der Rest bleibt leer
- Tabellen werden bei grossem Fenster nicht breiter
- Logs bleiben winzig, obwohl Platz vorhanden ist
- Ergebnisbereiche bleiben abgeschnitten, obwohl das Fenster gross ist

Akzeptanzkriterium:
Wenn das Fenster maximiert wird, muessen alle Hauptbereiche sichtbar mehr Platz nutzen und besser lesbar werden.

## Pflichtbuttons

- Backtest starten
- Backtest pausieren
- Backtest fortsetzen
- Backtest abbrechen
- Backtest Neustart
- Neuen Backtest uebernehmen
- Bot auf Null setzen
- Testtrade starten
- Daten pruefen / aktualisieren

## Button-Regeln

Backtest starten:
- startet genau einen neuen Backtest, wenn kein Backtest laeuft
- liest Startkapital und Zeitbudget aus der UI
- schreibt keine aktive Config
- zeigt direkt in der UI die Meldung, dass vor dem Backtest Daten aktualisiert werden
- zeigt waehrend der Datenphase oben nur die laufende Phase mit der aktiven Datenart, nicht einen falschen Gesamtprozentsatz
- zeigt im Downloadbereich live den echten Datei-Fortschritt je Datenart
- zeigt im Downloadbereich `download_running` und danach `validation_running`, bis der eigentliche Blindtest startet
- startet den Blindtest erst, wenn alle Kern-Pflichtdaten `current` und 100 Prozent sind
- Live-Zusatzdaten wie `book_ticker` und `orderbook_snapshots` werden weiter gesammelt und erst bei 100 Prozent verwendet
- BTCUSDC/ETHBTC-Kontextdaten werden im Downloadbereich separat angezeigt
- abgeleitete Feature-Gruppen werden separat angezeigt
- fuer jede Datenart wird sichtbar, ob sie im aktuellen Backtest verwendet wird
- fuer jede nicht verwendete Datenart wird der Grund angezeigt
- im Ergebnisbereich zeigt sie nach Budgetende immer den besten Zwischenstand, nicht nur einen Abbruchgrund

Backtest pausieren:
- setzt nur den Pausenwunsch
- beendet keine laufende Engine-Operation mitten in einem Trade-Schritt
- veraendert keine Reports ausser progress.json/runtime_config.json

Backtest fortsetzen:
- setzt einen pausierten Backtest fort
- nutzt dieselbe run_id
- startet keine neue Optimierung mit neuer Config

Backtest abbrechen:
- setzt abort_requested
- beendet den aktuellen sinnvollen Schritt sauber
- markiert den Run als aborted
- erzeugt keinen uebernehmbaren Kandidaten

Backtest Neustart:
- startet einen neuen Run mit neuer run_id
- alte Reports bleiben erhalten
- candidate_config.json darf erst nach gueltigem Ergebnis ersetzt werden

Neuen Backtest uebernehmen:
- ist nur aktiv, wenn adoption_allowed true ist
- zeigt adoption_blockers, wenn Uebernahme gesperrt ist
- startet weder Paper noch Live automatisch

Bot auf Null setzen:
- stoppt keine externen Binance-Orders ohne separate Live-Schutzlogik
- loescht keine Backtest-Reports
- loescht keine Daten
- setzt runtime_config.json auf idle
- entfernt candidate_config.json nur, wenn kein Backtest laeuft
- active_config.json bleibt erhalten, ausser der Nutzer bestaetigt das Zuruecksetzen der aktiven Config ausdruecklich

Ein Button "Datei laden" ist nicht vorgesehen.
Falls vorhanden, muss er in "Daten pruefen / aktualisieren" umbenannt werden.

Dieser Button darf nur:
- Downloadstatus pruefen
- fehlende Daten laden
- veraltete Daten aktualisieren
- Datenvalidierung starten

Er darf nicht:
- beliebige Dateien importieren
- Configs ueberschreiben
- Backtest-Ergebnisse veraendern
- Handelslogik laden
- Strategien austauschen

## Startkapital

Pflichtfeld:
- Startkapital Backtest in USDC

Regeln:
- > 0
- harte Obergrenze
- 100 USDC = maximal 100 USDC gleichzeitig
- 1000 USDC = z. B. 10 x 100 oder 5 x 200 moeglich
- Kapitalverletzung = Uebernahme gesperrt

Anzeige:
- Startkapital
- maximal gleichzeitig gebunden
- durchschnittlich gebunden
- freie Mittel
- belegtes Kapital
- groesste/kleinste Positionsgroesse
- Kapitalverletzung Ja/Nein

## Zeitbudget

Pflichtfeld:
- maximale Backtest-Laufzeit

Werte:
- 30 Minuten
- 1 Stunde
- 2 Stunden
- 3 Stunden
- 6 Stunden
- 12 Stunden
- 24 Stunden
- unbegrenzt/manuell stoppen

Wichtig:
- Das Zeitbudget gilt nur fuer den eigentlichen Backtest.
- Datenpruefung, Download, Aktualisierung, Live-Sammlung und Validierung zaehlen nicht zur Backtestzeit.
- Wenn der Nutzer im Startdialog `100 USDC` und `1 Stunde` bestaetigt, startet diese Stunde erst, wenn alle Kern-Pflichtdaten bereit sind und der eigentliche Backtest beginnt.
- Die UI muss waehrend des Downloads Datenfortschritt anzeigen, aber den Backtest-Timer noch nicht herunterzaehlen.

UI zeigt:
- gewaehltes Zeitbudget
- gewaehlte Aggression/Risiko
- bisherige Laufzeit
- ungefaehr verbleibende Zeit
- gepruefte Kandidaten
- bester Kandidat bisher
- gewaehltes Startkapital in USDC

Beim Klick auf `Backtest starten` muss zuerst ein Startdialog erscheinen.
Der Dialog zeigt Startkapital und Zeitbudget vor dem Start sichtbar an.
Ohne bestaetigtes OK startet kein Backtest.
Der Dialog muss dunkle, gut lesbare Eingabefelder mit hohem Kontrast verwenden, damit Startkapital und Zeitbudget klar erkennbar sind.
Die gewaehlte Zeitbudget-Auswahl muss im geschlossenen Feld selbst dunkel und gut lesbar erscheinen, nicht nur im aufklappenden Menue.
Auch das Startkapitalfeld muss dunkel und kontrastreich bleiben, damit 100, 1000 oder groessere Werte sofort lesbar sind.

Wichtig:
- Die obere Statuszeile zeigt waehrend des Downloads keine freie Gesamtprozentzahl, sondern die laufende Phase mit der aktiven Datenart.
- Der echte Fortschritt pro Datei steht im Downloadbereich.
- Der Gesamtstand der Downloadphase steht dort als Kombination aus fertigen Datenquellen und aktiver Datei.
- Die Downloadanzeige bezieht sich immer auf alle Datenarten aus dem zentralen Datenkatalog, nicht auf eine fest verdrahtete Anzahl.
- ETHUSDC-Kerndaten, BTC-/ETHBTC-Kontextdaten, Live-Sammlungen und abgeleitete Feature-Daten werden gemeinsam angezeigt, aber klar nach Rolle/Kategorie getrennt.

## Downloadbereich

Pflichtspalten:
- Datenname
- Marktsymbol
- Rolle
- Kategorie
- Status
- letzter Download
- Datenalter
- Aktualisierung notwendig
- Fortschritt 0-100 %
- verfuegbare Tage
- benoetigte Mindesttage
- im Backtest verwendet
- Fehler/Warnung
- Speicherort

Statuswerte:
- missing
- present
- current
- outdated
- download_running
- validation_running
- completed
- failed
- optional_missing
- blocking_backtest

Darstellung:
- die Download-Readout-Quelle ist `reports/data_quality/download_status.json`
- oberhalb der Tabelle steht ein Kurzstatus mit Gesamtfortschritt, Pflichtdaten, Live-Sammlungen und Blockierstatus
- oberhalb der Tabelle steht ausserdem die letzte Statusaktualisierung mit Zeitstempel
- `download_running` und `validation_running` sind die aktiven Laufzustaende
- waehrend `download_running` zeigt die obere Statuszeile nur Phase + aktive Datenart, nicht einen zweiten Prozentwert
- wenn mehrere Dateien gleichzeitig laden, muessen alle laufenden Eintraege im Downloadbereich sichtbar ihren eigenen Fortschritt aktualisieren
- Pflichtdaten sind die historischen Dateien, die den Backtest direkt blockieren
- Kontextdaten sind BTCUSDC/ETHBTC und blockieren spaeter die Uebernahme, wenn sie als Pflicht-Kontext aktiviert sind
- Feature-Daten sind abgeleitete Dateien aus validierten Rohdaten
- Live-Sammlungen sind laufende Marktdaten, die 100 Prozent erreichen muessen, bevor sie im Backtest verwendet werden
- Live-Sammlungen blockieren den Backtest-Start nicht, wenn die Kern-Pflichtdaten bereit sind
- alle externen und abgeleiteten Datenarten stehen im zentralen Datenkatalog
- die UI darf keine Datenart verstecken, nur weil sie noch nicht verwendet wird

Rollen:
- `trade_market`: ETHUSDC, handelbare Marktpreise
- `execution_rules`: Exchange Info, Binance-Regeln, Fees
- `market_context`: BTCUSDC/ETHBTC
- `microstructure`: Trades, AggTrades, BookTicker, Orderbuch
- `derived_features`: Multi-Timeframe-, Alignment-, Spread- und Tradeflow-Features

Kategorien:
- Pflichtdaten
- Kontextdaten
- Live-Sammlung
- Feature-Daten
- Zusatzdaten

Zusammenfassung oben im Downloadbereich:
- Gesamt: fertig/gesamt
- Pflichtdaten: fertig/gesamt
- Kontextdaten: fertig/gesamt
- Live-Sammlung: fertig/gesamt
- Feature-Daten: fertig/gesamt
- blockiert: Ja/Nein plus aktive Datenart

Wenn `included_in_backtest=false` ist, muss der Grund sichtbar sein:
- Mindesthistorie nicht erreicht
- wird gesammelt
- Kontext fehlt
- Validierung fehlgeschlagen
- Lookahead-/Alignment-Pruefung fehlt
- Feature-Bau fehlt
- Datenquelle nur Diagnose/Research
- interne Feature-Dateien oder Zwischenprodukte erscheinen nicht als Download-Datenarten
- alle Kern-Pflichtdaten muessen vor dem eigentlichen Blindtest `current` und 100 Prozent sein
- die Tabelle ist farblich markiert:
  - gruen fuer fertig
  - gelb fuer laufend
  - grau fuer optionale bzw. nicht aktive Eintraege
  - rot fuer Fehler
- die Anzeige wird im Sekundentakt neu gelesen, damit der Downloadfortschritt in Echtzeit sichtbar bleibt

## Aktuell verwendete Einstellungen

Anzeige:
- aktive Konfiguration vorhanden Ja/Nein
- aktives Symbol ETHUSDC
- aktives Kapital
- aktive Kapitalaufteilung
- Router-Version
- aktive Phasen, Situation-Cluster und Situation-Setups
- Strategiefamilien und lokal gelernte Strategievarianten
- Timeframe
- Gebuehrenmodell
- Slippage-Modell
- Binance-Filterstatus
- Uebernahmedatum
- run_id der uebernommenen Config

Wenn keine aktive Config:
- Keine aktive Konfiguration uebernommen.
- Paper/Live gesperrt.

## Neuer Backtest-Kandidat

Anzeige:
- run_id
- Startkapital
- Kapitalaufteilung
- gefundene Marktphasen
- gefundene Situation-Cluster
- Strategiefamilie je Situation
- Strategievariante je Situation
- Setup je Situation oder `no_trade`
- Router-Artefakt und Router-Freeze-Status
- USDC/Tag
- Gesamtgewinn
- Trades/Tag
- Trefferquote
- Drawdown
- bester/schlechtester Tag
- bester/schlechtester voller Monat
- positive/negative/neutrale/no_trade Tage
- uebernehmbar Ja/Nein
- adoption_blockers

## Vergleich alt vs neu

Vergleich:
- Startkapital
- Kapitalaufteilung
- USDC/Tag
- Gesamtgewinn
- Trades/Tag
- Trefferquote
- Drawdown
- beste/schlechteste Tage
- beste/schlechteste Monate
- Gebuehren
- Slippage
- Profit-Faktor
- Anzahl Marktphasen
- Anzahl Situation-Cluster
- Anzahl handelbarer Situation-Setups
- Anzahl `no_trade`-Situationen
- No-Trade-Tage
- Router-/Setupwechsel
- beste/schlechteste Phase und Situation

UI darf nicht automatisch uebernehmen.

## 365-Tage-Blindtest

Anzeige:
- Startdatum
- Enddatum
- Gesamtzahl Tage
- positive Tage
- negative Tage
- neutrale Tage
- no_trade Tage
- Summe = 365/365

Wenn Summe nicht 365:
- Uebernahme gesperrt.

## Dynamische Marktphasen, Situationen und Setups

UI darf keine feste Anzahl Strategien, Phasen, Situationen oder Setups annehmen.
Die UI darf Strategiedateien nicht als fertigen Strategiekatalog darstellen.
Sie muss sichtbar zwischen Strategiefamilie, Strategievariante, Situation-Setup und Router-Entscheidung unterscheiden.

Sie liest:
- phase_setups.json
- phase_performance.csv
- phase_setup_performance.csv
- strategy_switches.csv
- router_decisions.csv
- router/manifest.json
- router/router.json

Anzeige je Phase/Situation:
- phase_id
- phase_name
- situation_id
- situation_name
- setup_id
- Strategiefamilie
- Strategievariante
- Handel erlaubt Ja/Nein
- Adoption erlaubt Ja/Nein
- No-Trade-Grund
- Tage im Training
- Tage im Blindtest
- Anteil %
- Trades
- USDC/Tag
- Trefferquote
- Drawdown
- TP
- SL
- Trailing
- Positionsgroesse
- Robustheitsscore

No-Trade wird sichtbar angezeigt.
Eine grobe Phase ohne freigegebene `situation_id` darf in der UI nicht als handelbares Setup erscheinen.

## Health-Bereich

Anzeige:
- Datenqualitaet %
- fehlende Candles
- Datenluecken
- Datenalter
- Exchange Info gueltig
- Gebuehrenmodell vorhanden
- Slippage-Modell vorhanden
- Kapitalverletzung
- Future-Leak-Verdacht
- 365-Tage-Blindtest vollstaendig
- zu wenige Trades
- unrealistische Performance-Warnung
- Backtest gueltig
- Uebernahme erlaubt

Farben:
- Gruen = gueltig
- Gelb = Hinweis
- Rot = blockierend

## Trade-Explorer

Spalten:
- Trade-ID
- Entry/Exit Zeit
- Marktphase
- Situation
- Setup-ID
- Strategiefamilie
- Strategievariante
- Entry/Exit Preis
- Positionsgroesse
- eingesetztes Kapital
- Brutto/Netto Gewinn
- Gebuehren
- Slippage
- Exit-Grund
- Dauer
- Kapital vorher/nachher

## Testtrade

Button:
- Testtrade starten

Ein Testtrade ist echt und genau ein Trade von Entry bis Exit.

Nach Exit:
- Bot stoppt automatisch
- Daten werden gespeichert
- UI zeigt Abweichung zur Engine-Erwartung

Speicherort:
reports/live/test_trades/<test_trade_id>/

## Logs und Warnungen

Warnungen:
- Daten aelter als 7 Tage
- Pflichtdaten fehlen
- Datenluecken
- Exchange Info fehlt
- Gebuehrenmodell fehlt
- Slippage fehlt
- Kapitalverletzung
- Binance-Regelverletzung
- unvollstaendiger Blindtest
- Future-Leak-Verdacht
- Paritaetsfehler
- zu wenige Trades
- unrealistische Performance
- Report fehlt

## Testtrade-Schutzregeln

Ein Testtrade ist ein echter Trade und darf nur mit Schutzregeln gestartet werden.

Pflicht vor Start:
- active_config.json vorhanden
- runtime_config.json ist konsistent und nicht `inconsistent_runtime_state`
- keine aktive oder widerspruechliche Backtest-run_id blockiert den Testtrade
- Nutzer bestaetigt bewusst den echten Trade
- Binance-Verbindung gueltig
- ausreichend USDC vorhanden
- keine andere Live-Position des Bots aktiv
- Positionsgroesse durch aktive Config begrenzt
- kein automatischer Dauer-Livebetrieb danach

Nach dem Testtrade:
- genau ein Entry und ein Exit
- Bot stoppt automatisch
- UI zeigt Ergebnis
- UI zeigt Abweichungen zur erwarteten Engine-Logik
- Live-Modus bleibt aus, bis Nutzer ihn spaeter bewusst startet

Pflichtreport:
reports/live/test_trades/<test_trade_id>/summary.json

Pflichtfelder summary.json:
- test_trade_id: string
- active_run_id: string
- symbol: ETHUSDC
- quote_asset: USDC
- started_at: ISO-datetime
- finished_at: ISO-datetime|null
- status: completed | failed | aborted
- entry_order_id: string|null
- exit_order_id: string|null
- entry_price: number|null
- exit_price: number|null
- quantity: number|null
- capital_used_usdc: number|null
- fees_usdc: number|null
- slippage_usdc: number|null
- net_profit_usdc: number|null
- engine_expected_exit_reason: string|null
- actual_exit_reason: string|null
- deviation_notes: list[string]

## Download- und Datenstatus-Fenster

Im Downloadbereich der UI muss ein eigenes Fenster / eine eigene Tabelle existieren:

```text
Download- und Datenstatus
```

Dieses Fenster zeigt die Datenbasis in klar getrennten Gruppen:

### ETHUSDC-Kerndaten

1. klines_1m
2. agg_trades
3. trades
4. book_ticker
5. orderbook_snapshots
6. exchange_info

### Kontextdaten

1. BTCUSDC klines_1m
2. ETHBTC klines_1m

### Interne Referenzen und Feature-Verarbeitung

- fee_reference / Fee- und Slippage-Annahmen
- Multi-Timeframe-Feature-Bau
- Kontext-/Alignment-Feature-Bau
- Microstructure-Feature-Bau

Interne Feature-Dateien duerfen nicht als doppelte externe Downloads erscheinen. Sie duerfen aber in einem eigenen Feature-/Verarbeitungsstatus sichtbar sein.

### Pflichtanzeige je sichtbarer Datenart

Jede sichtbare Datenart muss anzeigen:

- Datenname
- Status
- Fortschritt 0 bis 100 Prozent
- letzter Download oder letzter Sammelzeitpunkt
- Datenalter
- verfuegbare Tage
- benoetigte Mindesttage
- aktuell im Backtest eingebunden: Ja/Nein
- Fehler/Warnung
- Speicherort

### Adaptive Spaltenbreiten

Die Download-Tabelle soll ihre Spaltenbreiten an die verfuegbare Breite anpassen.

Regel:
- wichtige Spalten bekommen mehr Platz als unwichtige Spalten
- lange Spaltennamen wie `letzter Download oder letzter Sammelzeitpunkt` und `benoetigte Mindesttage` sollen nicht unnoetig abgeschnitten werden
- horizontales Scrollen bleibt nur als Reserve fuer wirklich zu schmale Fenster
- die Tabelle soll bevorzugt Breite in sich verteilen statt sofort Scrollen zu erzwingen

### Fortschrittslogik

Fortschritt 0 Prozent:
- Daten fehlen komplett oder sind noch nicht verwertbar.

Fortschritt 1 bis 99 Prozent:
- Daten werden heruntergeladen oder live gesammelt.
- Die benoetigte Mindestdatenmenge ist noch nicht erreicht.
- Der Backtest darf diese Daten noch nicht verwenden, wenn sie fuer die Strategie nicht ausreichend sind.

Fortschritt 100 Prozent:
- Daten sind ausreichend vorhanden.
- Datenqualitaet ist gueltig.
- Daten duerfen im Backtest verwendet werden.
- Die Sammlung darf trotzdem weiterlaufen, um die Datenbasis weiter zu verbessern.

Die Mindestmenge ist je Datenart unterschiedlich:
- `klines_1m`: 1095 vollstaendige UTC-Tage
- `agg_trades`: definierte API-Historie, aktuell mindestens 7 Tage
- `trades`: aktueller Recent-Trades-Snapshot bzw. definierte Mindestmenge
- `book_ticker`: definierte Live-Sammelmenge, aktuell 30 Tage
- `orderbook_snapshots`: definierte Live-Sammelmenge, aktuell 30 Tage
- `exchange_info`: aktueller Binance-Regelstand

### Echtzeit beim Backtest-Start

Wenn der Nutzer auf `Backtest starten` drueckt, muss die UI sofort sichtbar zeigen:

- Meldung im Statusbereich: `Backtest startet: Daten werden vorab aktualisiert`
- betroffene Downloadzeile wechselt in `download_running`
- danach wechselt die Downloadzeile bei der Pruefung in `validation_running`
- erst danach startet der Blindtest
- der Downloadbereich muss waehrenddessen sichtbar aktualisiert werden, nicht erst am Ende
- der Statusbereich zeigt den aktiven Downloaddatentyp und den Gesamtfortschritt

### Live gesammelte Daten

Besonders bei Daten wie:

```text
orderbook_snapshots
book_ticker
```

kann es sein, dass sie nicht vollstaendig fuer 3 Jahre historisch vorhanden sind.

Dann muss die UI anzeigen:

```text
Status: wird gesammelt
Fortschritt: 0 bis 100 Prozent
Im Backtest eingebunden: Nein
```

Sobald genug Daten vorhanden sind:

```text
Status: bereit
Fortschritt: 100 Prozent
Im Backtest eingebunden: Ja
```

### Keine versteckten Zusatzdaten

Die UI soll im Downloadbereich nicht 20 verschiedene interne Feature-Dateien als Downloads anzeigen.

Downloads sind externe Rohdaten oder live gesammelte Marktdaten.
Kontextdaten sind eigene Datenquellen, aber keine Handelsinstrumente.
Feature-Dateien sind interne Verarbeitungsergebnisse und duerfen nicht als doppelte Downloads derselben Rohdaten erscheinen.

Interne Dateien wie:

- candle_features
- volume_features
- tradeflow_features
- spread_features
- orderbook_features
- final_feature_matrix
- merged_market_data

werden intern erzeugt und duerfen in einem separaten Feature-/Verarbeitungsstatus angezeigt werden, aber nicht als externe Download-Datenarten.

## Finales UI-Layout: einfaches symmetrisches Dashboard

Die UI soll minimalistisch, ruhig und funktional sein.

Wichtig:
- Funktion vor Design
- klare Lesbarkeit
- keine komplizierten Layout-Experimente
- keine ueberladenen Farben
- keine riesigen leeren Flaechen
- keine verschobenen Panels
- keine Splitter-/PanedWindow-Experimente

Die UI soll wie ein einfaches Windows-Dashboard wirken.

## Grundaufbau

Oben befindet sich ein kompakter Steuerbereich mit den Buttons.

Darunter befindet sich ein scrollbarer Dashboardbereich mit gleichmaessigen Panels.

Pflichtstruktur:

```text
[ Steuerbuttons ueber volle Breite ]

[ Echtzeitstatus          ] [ Downloadstatus          ]
[ Ergebnisbereich         ] [ Blindtestbereich        ]
[ Vergleichsbereich       ] [ Warnsysteme             ]
[ Marktphasen/Strategien  ] [ Trade-Explorer          ]
[ Logs                    ] [ Testtrade               ]
```

Regel:
- zwei Spalten
- gleiche Spaltenbreite
- gleiche Panelhoehe pro Reihe
- gleiche Abstaende
- gleiche Rahmenoptik
- gleiche Schriftgroesse
- gleiche Innenabstaende

## Panel-Regel

Alle Hauptbereiche sind Panels.

Ein Panel ist ein eingerahmter Bereich mit:
- Titel
- Inhalt
- gleicher Grundhoehe wie das Gegenpanel in derselben Zeile
- internem Scrollbereich, falls der Inhalt zu gross ist

Pflicht:
- Echtzeitstatus und Downloadstatus sind gleich hoch
- Ergebnisbereich und Blindtestbereich sind gleich hoch
- Vergleichsbereich und Warnsysteme sind gleich hoch
- Marktphasen/Strategien und Trade-Explorer sind gleich hoch
- Logs und Testtrade sind gleich hoch

Verboten:
- ein Panel nimmt fast die ganze Fensterhoehe ein
- ein Panel bleibt winzig, waehrend daneben ein riesiges Panel steht
- Downloadstatus ist hoeher als andere Hauptpanels
- grosse Tabellen vergroessern das gesamte Dashboard
- leere graue Flaechen dominieren das Fenster

## Scroll-Regel

Wenn Inhalt zu gross ist:

```text
Panelgroesse bleibt gleich.
Inhalt scrollt intern.
Rest der UI bleibt sichtbar.
```

Das gilt besonders fuer:
- Downloadstatus
- Trade-Explorer
- Marktphasen-Tabelle
- Logs
- Config-Vergleich

Pflicht:
- Hauptfenster darf vertikal scrollen
- Tabellen scrollen intern vertikal und horizontal
- Logs scrollen intern
- lange Speicherorte duerfen horizontal scrollbar sein
- keine Tabelle darf die komplette Seite aufblaehen

## Downloadbereich

Der Downloadbereich ist nur ein normales Dashboard-Panel.

Er zeigt:
- ETHUSDC-Kerndaten
- BTCUSDC-/ETHBTC-Kontextdaten
- Live-Sammlungen
- internen Feature-/Verarbeitungsstatus, falls dieser fuer die Backtest-Freigabe relevant ist

Pflicht:
- gleiche Panelhoehe wie Echtzeitstatus
- interne Tabellen-Scrollbar
- horizontale Scrollbar innerhalb der Tabelle
- vertikale Scrollbar innerhalb der Tabelle
- kein eigener riesiger Layoutbereich
- keine Maus-Splitter zum Vergroessern des gesamten Panels

Verboten:
- Downloadbereich unten als breites Sonderfeld
- Downloadbereich groesser als andere Panels
- Downloadbereich per Splitter das Layout verschieben lassen
- PanedWindow fuer Downloadbereich
- resizable Panel fuer Downloadbereich

## Fensterverhalten

Wenn das Windows-Fenster vergroessert oder maximiert wird:

- beide Spalten wachsen gleichmaessig
- Panels wachsen moderat und gleichmaessig
- alle Panels bleiben im Raster
- Inhalte werden besser lesbar
- keine Seite dominiert die andere
- keine riesige Leerstelle entsteht

Wenn das Fenster kleiner ist:

- Hauptbereich wird vertikal scrollbar
- Panels behalten Mindestgroesse
- Tabellen bekommen interne Scrollbars

## Buttonbereich

Der Buttonbereich bleibt oben, kompakt und schlicht.

Buttons:
- Backtest starten
- Backtest pausieren
- Backtest fortsetzen
- Backtest abbrechen
- Backtest Neustart
- Neuen Backtest uebernehmen
- Bot auf Null setzen
- Testtrade starten
- Daten pruefen / aktualisieren

Regel:
- Buttons in 2 bis 3 sauberen Reihen
- gleiche Buttonhoehe
- gleiche Buttonbreite je Reihe
- keine uebergrossen Buttons
- kein Button ausserhalb des sichtbaren Bereichs

## Minimalistischer Stil

Die UI darf optional in Anthrazit/Dark-Optik gebaut werden.

Erlaubt:
- Anthrazit-Hintergrund
- leicht abgerundete Panels
- dezente Rahmen
- dezente Akzentfarben
- gruen fuer OK/gueltig
- rot fuer Fehler/blockierend
- gelb/orange fuer Warnung
- blau/grau fuer neutrale Information

Verboten:
- bunte Farbwelten
- starke Animationen
- uebertriebene Effekte
- komplexe Trading-Terminal-Optik
- Design wichtiger als Funktion

Prioritaet:
1. stabiler Backtest
2. klare Bedienung
3. Lesbarkeit
4. optische Schoenheit

## Codex-Regel fuer UI-Neuaufbau

Wenn das aktuelle UI-Layout chaotisch ist, soll Codex es nicht weiter flicken.

Codex soll die UI nach dieser festen Struktur neu aufbauen:
- Steuerbuttons oben
- darunter zweispaltiges Dashboard
- alle Panels gleichartig
- gleiche Hoehe pro Reihe
- interne Scrollbars fuer grosse Inhalte
- kein PanedWindow
- keine Splitter
- keine resizable Panels
- keine Sondergroesse fuer Downloadstatus

Akzeptanzkriterium:
Beim Start muss die UI wie ein gleichmaessiges Dashboard aussehen.
Der Downloadstatus darf nicht groesser wirken als Echtzeitstatus, Ergebnisbereich, Blindtestbereich oder Warnsysteme.




## Verhalten des Buttons "Backtest starten"

Der Nutzer soll moeglichst einfach arbeiten koennen.

Vision:
- Nutzer drueckt nur:
  ```text
  Backtest starten
  ```
- Das System erledigt den Rest automatisch.

Pflicht:
Der Button "Backtest starten" MUSS automatisch zuerst:

1. Daten pruefen
2. veraltete Daten aktualisieren
3. fehlende Daten herunterladen
4. Daten validieren
5. Downloadstatus aktualisieren

und erst DANACH:
- den eigentlichen Trainingslauf
- die Optimierung
- den Blindtest

starten.

## Manueller Datenbutton

Der Button:

```text
Daten pruefen / aktualisieren
```

bleibt trotzdem erhalten.

Zweck:
- manueller Vorabcheck
- manuelles Aktualisieren
- Downloadstatus ansehen
- Fehler frueh erkennen

Aber:
Dieser Button startet KEINEN Backtest.



## Parallele Downloads beim Backtest-Start

Wenn der Nutzer auf:

```text
Backtest starten
```

drueckt, duerfen die Datenarten NICHT nur nacheinander heruntergeladen werden.

Pflicht:
- alle fehlenden oder veralteten Datenarten duerfen gleichzeitig gestartet werden
- parallele Downloads sind erlaubt und gewuenscht
- die UI muss den Live-Status aller Datenarten gleichzeitig anzeigen
- die Download-Readout-Quelle ist die Backend-Datei `reports/data_quality/download_status.json`
- der Nutzer soll sofort sehen:
  - welche Daten aktuell heruntergeladen werden
  - welche Daten validiert werden
  - welche Daten aktuell sind
  - welche Daten veraltet sind
- die UI darf keine alte Prozentanzeige stehenlassen, wenn der Backend-Status weiterlaeuft
- der eigentliche Backtest darf erst starten, wenn alle Kern-Pflichtdaten den Status `current` und 100 Prozent haben
- Live-Zusatzdaten werden angezeigt und weiter gesammelt, blockieren den Start aber nicht

## Globale Startregel fuer den eigentlichen Backtest

WICHTIG:
Der eigentliche Trainingslauf/Blindtest darf ERST starten wenn:

- alle Pflichtdaten vorhanden sind
- alle Pflichtdaten validiert sind
- alle veralteten Pflichtdaten aktualisiert wurden
- kein Pflichtdownload mehr aktiv ist
- kein Pflichtdatensatz mehr den Status `outdated` besitzt
- kein Pflichtdatensatz mehr den Status `download_running` besitzt
- kein Pflichtdatensatz mehr den Status `validation_running` besitzt
- Live-Zusatzdaten duerfen noch `optional_missing` sein; sie werden dann nicht verwendet und im Report entsprechend markiert

Erst DANACH darf:
- Optimierung
- Training
- Marktphasenerkennung
- Blindtest

wirklich starten.

## Aktualisierung bei Datenalter ueber 7 Tage

Wenn Daten aelter als 7 Tage sind:

- muessen sie automatisch aktualisiert werden
- auch wenn bereits alte Daten vorhanden sind
- der alte Datensatz gilt dann als `outdated`
- die UI muss dies sichtbar anzeigen

Aktualisieren heisst:
- vorhandene gueltige Daten behalten
- fehlende/neue Daten ergaenzen
- historische CSV-Daten nach Moeglichkeit inkrementell anhaengen
- Live-/Snapshot-Daten weiter sammeln
- keine pauschale Loeschung vorhandener Daten beim normalen Refresh

Komplett neu herunterladen ist nur ein Reparaturfall:
- Datei fehlt
- Datei ist korrupt
- Validierung meldet nicht reparierbare Fehler
- Nutzer startet spaeter bewusst einen Neuaufbau

Pflichtanzeige waehrend der Aktualisierung:

```text
Status: outdated
-> danach:
Status: download_running
Fortschritt: 0 bis 100 Prozent
-> danach:
Status: validation_running
-> danach:
Status: current
```

Das gilt fuer jede einzelne Datenart separat.

## Live-Anzeige waehrend paralleler Downloads

Waehrend der Nutzer auf den Start des eigentlichen Backtests wartet, MUSS die UI live aktualisiert werden.

Pflicht:
- jede Datenart zeigt eigenen Fortschritt
- mehrere Datenarten duerfen gleichzeitig Fortschritt anzeigen
- Fortschritt muss sichtbar von 0 bis 100 laufen
- Statuswechsel muessen sichtbar sein
- die obere Statuszeile zeigt waehrenddessen die Phase und aktive Datenart, nicht einen konkurrierenden Prozentwert
- der Nutzer darf sehen:
  - welche Daten noch fehlen
  - welche gerade aktualisiert werden
  - welche fertig sind
  - welche noch validiert werden

Der eigentliche Blindtest darf erst starten, wenn alle Pflichtdaten den Status:

```text
current
```

besitzen.

Zusatzregel:
- kein Start des Blindtests, solange eine Kern-Pflichtdatenart noch unter 100 Prozent steht oder nicht `current` ist
- kein Einsatz von `book_ticker` oder `orderbook_snapshots`, solange diese Live-Zusatzdaten noch unter 100 Prozent stehen oder nicht `current` sind

## Startdialog vor jedem Backtest

Der Button:

```text
Backtest starten
```

darf den Backtest nicht sofort ohne Rueckfrage starten.

Beim Klick auf `Backtest starten` muss zuerst ein eigenes Startdialog-Fenster geoeffnet werden.

Titel:

```text
Backtest starten
```

Zweck:
Der Nutzer sieht und bestaetigt, mit welchen Einstellungen der Backtest gestartet wird.

## Pflichtfelder im Startdialog

Der Startdialog muss mindestens enthalten:

### Startkapital

Feld:

```text
Startkapital in USDC
```

Standardwert:

```text
100 USDC
```

Regeln:
- Wert muss groesser als 0 sein
- Kapitalbasis bleibt USDC
- dieses Startkapital ist die harte Kapitalgrenze des Backtests
- der Backtest darf niemals gleichzeitig mehr Kapital verwenden als hier eingetragen

Hinweis:
Falls der Nutzer versehentlich USDC schreibt, muss die UI klar auf USDC hinweisen, weil dieses Projekt mit ETHUSDC arbeitet.

### Zeitbudget

Feld:

```text
Maximales Optimierungs-Zeitbudget
```

Standardwert:

```text
1 Stunde
```

Erlaubte Werte:
- 30 Minuten
- 1 Stunde
- 2 Stunden
- 3 Stunden
- 6 Stunden
- 12 Stunden
- 24 Stunden
- unbegrenzt / manuell stoppen

### Aggression / Risiko

Feld:

```text
Aggression / Risiko
```

Standardwert:

```text
mittel
```

Erlaubte Werte:
- `leicht`
- `mittel`
- `stark`

Bedeutung:
- `leicht`: konservativer Einsatz, laengere Cooldowns, strengere Kosten-/Friction-Anforderung
- `mittel`: Standardverhalten
- `stark`: kuerzere Cooldowns und aggressivere Kandidatensuche, aber weiterhin keine Kapitalverletzung

Regel:
Auch `stark` darf niemals mehr Kapital einsetzen als im Startkapital vorhanden ist.

Wichtig:
Das Zeitbudget ist kein Versprechen auf einen fachlich vollstaendigen Ziel-Backtest.
Ein kurzer Lauf kann technisch abgeschlossen sein und trotzdem nur als `technical_smoke_completed` oder `diagnostic_short_run_completed` gelten.
Nur wenn Phase-Discovery, Clusterbildung, Router-Freeze und Blindtest fachlich vollstaendig sind, darf die UI einen Lauf als `readme_compliant_backtest_completed` behandeln.

### Symbol

Anzeige, nicht frei editierbar:

```text
ETHUSDC
```

### Datenregel

Anzeige im Dialog:

```text
Vor dem Backtest werden alle benoetigten Kern-, Kontext- und Zusatzdaten geprueft, aktualisiert und validiert.
Der Backtest startet erst, wenn alle Pflichtdaten bereit sind.
```

### Buttons im Dialog

Pflichtbuttons:

```text
OK / Backtest mit diesen Einstellungen starten
Abbrechen
```

## Verhalten bei OK

Wenn der Nutzer im Startdialog auf OK klickt:

1. Startkapital pruefen
2. Zeitbudget pruefen
3. Aggression/Risiko pruefen
4. run_id erzeugen
5. runtime_config.json mit den UI-Werten aktualisieren
6. UI zeigt die gewaehlten Werte im Statusbereich an
7. Download-/Datencheck starten
8. fehlende/veraltete Daten parallel aktualisieren
9. Daten validieren
10. erst danach eigentlichen Backtest starten

## Verhalten bei Abbrechen

Wenn der Nutzer auf Abbrechen klickt:

- kein run_id erzeugen
- kein Download starten
- kein Backtest starten
- UI bleibt im vorherigen Zustand

## Keine versteckten Standardwerte

Der Backtest darf nicht mit unsichtbaren oder unbekannten Einstellungen starten.

Verboten:
- Backtest startet ohne sichtbares Startkapital
- Backtest startet ohne sichtbares Zeitbudget
- Backtest startet mit hart codierten Werten, die der Nutzer nicht gesehen hat
- Backtest startet direkt beim Buttonklick ohne Startdialog

Pflicht:
Vor jedem normalen Backtest muss der Nutzer die Startwerte sehen und mit OK bestaetigen.

## Anzeige der gewaehlten Startwerte

Nach dem OK im Startdialog muss die UI im Status-/Einstellungsbereich anzeigen:

- run_id
- Startkapital in USDC
- Zeitbudget
- Aggression/Risiko
- Symbol ETHUSDC
- Status: Datenpruefung laeuft
- danach: Download/Aktualisierung/Validierung
- danach: Backtest laeuft

## Standardwerte sind nur Vorschlaege

Die voreingestellten Werte im Startdialog sollen das Starten einfach machen.

Aber:
- der Nutzer darf Startkapital aendern
- der Nutzer darf Zeitbudget aendern
- der Nutzer muss trotzdem OK druecken
- erst danach beginnt der Ablauf

