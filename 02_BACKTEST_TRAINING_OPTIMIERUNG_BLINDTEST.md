# 02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md

## Ziel

Diese README beschreibt den Backtest. Die UI startet ihn nur. Die Handelslogik liegt in der Engine.

Es geht um maximalen belastbaren Netto-Profit, nicht darum, durch Nicht-Handeln moeglichst wenig falsch zu machen.
Maximal belastbar bedeutet hier nicht Gewinn in jeder einzelnen Phase.
Maximal belastbar bedeutet:
- passende Reaktion zur passenden Marktphase
- passende Parameter zur passenden Situation
- aktive Nutzung robuster Edge-Phasen
- defensives Verhalten oder `no_trade` in schlechten Phasen
- Verluste je Phase begrenzen und erklaeren
- nach Fees, Slippage und Binance-Regeln im Durchschnitt mehr robuste Gewinne als Verluste erzeugen

Der Sollzustand ist ein ETHUSDC Spot/LONG-only Bot mit zuerst 100 USDC Startkapital.
Der Bot darf niemals mehr Kapital einsetzen als vorhanden ist. Stake, Gebuehren und Slippage muessen zusammen innerhalb des verfuegbaren Cash bleiben.
Spaetere Kapitalwerte wie 500 oder 1000 USDC muessen ohne Sonderlogik funktionieren.

Der Backtest darf nicht nur eine feste Strategie testen. Er muss viele Strategie-Familien pruefen, je Marktphase bewerten und im Blindtest dynamisch zwischen ihnen wechseln.
Strategie-Familien sind dabei nur Suchraum.
Der Backtest darf keine globale Gewinnerstrategie, keinen globalen TP/SL und keinen dauerhaft festen Strategiekatalog als Zielzustand behandeln.
Das Ziel ist, aus dem aktuellen Trainingsfenster viele konkrete Situation-Setups neu zu lernen und daraus einen eingefrorenen Router fuer genau diesen Lauf zu bauen.
Wenn kein Kandidat gefunden wird, ist das kein Endzustand. Dann muss der Optimizer belegen, ob Suchraum, Strategiefamilien, Entry-Trigger, TP/SL/Hold/Trail-Kopplung, Phasenerkennung oder Timeframes die Ursache sind.

Das Training ist der Kern des Bots.
Der Backtest ist fachlich erst dann gueltig, wenn das Training aus 730 Tagen eigenstaendig ein Marktmodell und einen Strategie-Router erzeugt.
Es reicht nicht, eine einzelne Strategie mit globalen Parametern ueber das Jahr zu optimieren.
Das Training muss selbst erkennen:

- welche Marktphasen existieren
- wie viele Phasen existieren
- welche Unterphasen und Situation-Cluster existieren
- welche Phase/Situation handelbar ist
- welche Phase/Situation nicht handelbar ist
- welche Strategie-Familie je Phase/Situation sinnvoll ist
- welche Strategievariante je Phase/Situation entsteht
- welche Parameter, Filter, Exit-Regeln, Positionsgroessen und No-Trade-Regeln je Phase/Situation optimal sind

Der Blindtest ist danach keine Lernphase.
Er ist nur die Pruefung, ob der eingefrorene Router auf unbekannten Daten die aktuelle Phase/Situation erkennt und das gelernte passende Setup ausfuehrt.

## Zentrale Architekturregel: README ist Sollzustand

Diese README ist der verbindliche Sollzustand und der zentrale Anker des Backtests.

Der Ablauf ist immer:
1. README definiert den gewuenschten Zielzustand.
2. Danach wird der Code so gebaut, dass er exakt diesem Sollzustand entspricht.
3. Nicht umgekehrt.

Die README beschreibt nicht nur den aktuellen Stand.
Sie beschreibt, wie der Bot funktionieren muss.

Wenn Code und README voneinander abweichen:
- gilt die README als Wahrheit
- der Code muss angepasst werden
- die README darf nicht an den aktuellen Code schoengeschrieben werden

## Zentrale Optimierungsregel: pro Phase statt Gesamtjahresstrategie

Der Bot soll nicht eine einzige Gesamtjahresstrategie finden.

Er muss im Trainingszeitraum unterschiedliche Marktphasen, Zeitfenster und Regime erkennen und fuer jede davon ein eigenes optimiertes Setup bauen.
Diese Marktphasen duerfen nicht nur eine manuell gepflegte feste Liste sein.
Manuelle Phasen- und Strategienamen sind zulaessige Start-Bausteine, aber das Training muss daraus datengetrieben die tatsaechlich vorhandenen Phasen, Unterphasen und Situation-Cluster ableiten.
Bei einem spaeteren Backtest mit anderen Kerzen muss der Prozess wieder von vorne lernen.

Die Anzahl der Phasen ist nicht fest.
Es duerfen wenige oder viele Phasen/Situationen sein.
Bis zu 100 gelernte Phasen/Situationen pro Backtest-Lauf sind erlaubt, aber nicht erzwungen.
10, 20, 30, 50 oder 70 koennen korrekt sein, wenn die Trainingsdaten genau diese Trennung rechtfertigen.
Der Bot darf nicht kuenstlich 100 Phasen erzeugen und darf nicht auf 3 bis 5 grobe Phasen begrenzt werden.
Die Phasen entstehen aus dem Trainingsfenster.
Sie duerfen nicht als feste globale Endklassen im Code verdrahtet werden.
Manuelle Namen sind nur Suchraum, Start-Vokabular oder Reporting-Hilfe.

Jede Phase hat ihren eigenen Charakter und darf komplett eigene Regeln haben:
- eigene Strategie-Familie
- eigener Entry
- eigener Exit
- eigener TP
- eigener SL
- eigener Trail
- eigene Haltedauer
- eigener Cooldown
- eigene Reentry-Regel
- eigene Positionsgroesse
- eigene Filter
- eigene Aktivitaetslogik
- eigene No-Trade-Regel
- eigene Kosten-/Slippage-Toleranz
- eigene Mindestbewegung gegen Fees

Eine Phase darf nicht schlechter bewertet werden, nur weil sie nicht im ganzen Jahr funktioniert.
Sie muss in dem Marktregime funktionieren, fuer das sie gedacht ist.

Beispiele:
- starker Trend: `trend_follow` mit weitem TP
- ruhiger Seitwaertsmarkt: `mean_reversion` mit kleinem TP
- Panikphase: `panic_bounce` oder bewusst `no_trade`
- chaotischer Markt: `no_trade`
- Micro-Bewegungen: `micro_scalp` nur wenn Gebuehren und Slippage es zulassen

Der Optimizer muss pro Phase separat optimieren.
Noch genauer: Der Optimizer muss pro wiedererkennbarem Situation-Cluster separat lernen, ob Handel erlaubt ist, welche Strategiefamilie als Baustein passt, welche konkrete Strategievariante entsteht und welche lokalen Regeln gelten.
Eine grobe `phase_id` darf im normalen Blindtest nicht als Fallback handeln, wenn die konkrete `situation_id` nicht handelbar oder nicht freigegeben ist.

Danach wird im Blindtest geprueft, ob der Bot liveaehnlich zur richtigen Zeit die richtige Phase erkennt und das passende Setup nutzt.

Der Router ist das eigentliche Ergebnis des Trainings.
Nach dem Training muss ein eingefrorenes Mapping existieren:

```text
Situation/Phase A -> Setup A
Situation/Phase B -> Setup B
Situation/Phase C -> no_trade
Situation/Phase D -> Setup D
```

Im Blindtest darf dieses Mapping nicht veraendert werden.
Wenn nacheinander unterschiedliche Phasen auftreten, muss der Bot dynamisch auf das jeweils gelernte Setup wechseln:

```text
Minute/Tag X erkennt Phase 7  -> Setup 7
danach erkennt er Phase 12    -> Setup 12
danach erkennt er Phase 3     -> no_trade
danach erkennt er Phase 25    -> Setup 25
```

Es geht nicht darum, im ganzen Blindtest-Jahr eine einzige Strategie zu handeln.

Wichtig:
- ein Setup muss nicht im gesamten Jahr gut sein
- ein Setup muss in seiner eigenen erkannten Phase gut sein
- der Gesamtbot wird erst danach bewertet

Der Gesamtbot wird im Blindtest daran gemessen:
- erkennt er die Phasen korrekt?
- waehlt er zur richtigen Zeit das passende Setup?
- handelt er profitable Phasen?
- vermeidet er schlechte Phasen?
- ergibt die Kombination im 365-Tage-Blindtest netto Profit?
- begrenzt er Verluste in Phasen ohne Edge?
- reagiert er bei Phasenwechseln nachvollziehbar und ohne Zukunftswissen?
- ist `no_trade` eine begruendete Schutzentscheidung statt fehlender Modellleistung?
- bleibt die Phase-/Situation-Reaktion auch dann sinnvoll, wenn einzelne Trades verlieren?

## Zeitbudget- und Abschlusslogik

Das Zeitbudget im UI ist ein Laufzeitbudget fuer den Optimizer, kein fachliches Suchraum-Budget.
Es begrenzt nur, wie lange der Optimizer maximal suchen und bewerten darf.
Es darf nicht begrenzen, was der Optimizer fachlich versuchen muss.
Datenpruefung, Download, Validierung und Feature-Bau liegen ausserhalb dieses Budgets.

Verbindliche Klarstellung:
- 60 Minuten bedeuten voller Suchraum mit maximal 60 Minuten Optimizer-Zeit.
- 120 Minuten bedeuten derselbe Suchraum mit maximal 120 Minuten Optimizer-Zeit.
- 180 Minuten bedeuten derselbe Suchraum mit maximal 180 Minuten Optimizer-Zeit.
- 360 Minuten bedeuten derselbe Suchraum mit maximal 360 Minuten Optimizer-Zeit.
- 720 Minuten und laenger bedeuten derselbe Suchraum mit entsprechend mehr Optimizer-Zeit.

Zeitbudgets duerfen niemals bedeuten:
- weniger Daten
- weniger Features
- weniger Marktphasen
- weniger Situation-Cluster
- weniger Strategiefamilien
- weniger Router-/Setup-Kandidaten
- abgespeckte Entry-/Exit-/TP-/SL-/Trail-/Hold-/Cooldown-/Filter-Suche
- kuenstlich kleinerer fachlicher Anspruch

Jeder normale Backtest versucht unabhaengig vom gewaehlten Zeitbudget:
- alle verfuegbaren und freigegebenen Daten zu verwenden
- alle verfuegbaren Features zu verwenden
- alle erkannten Marktphasen und Situationen zu verwenden
- alle vorgesehenen Strategiefamilien als Suchraum zu pruefen
- alle vorgesehenen Optimierungsstufen zu starten
- den bestmoeglichen Router- und Setup-Stand innerhalb der erlaubten Laufzeit zu finden

Wenn das Zeitbudget endet, bevor diese fachlich notwendige Suche ausreichend abgeschlossen ist, muss der Lauf dies offen melden.
Moegliche Ergebnis- oder Diagnosegruende sind zum Beispiel:
- `optimizer_depth_insufficient`
- `minimum_required_search_not_completed`
- `training_not_completed`
- `phase_learning_incomplete`
- `result_not_reliable_yet`
- `time_budget_too_short_for_candidate_search`

Der Backtest darf nicht so tun, als sei ein Ergebnis vollstaendig oder README-kompatibel, wenn die notwendige Suche nur wegen Laufzeitende nicht abgeschlossen wurde.

Wichtig:
Ein kurzer Lauf mit abgeschlossenem Status ist fachlich noch kein readme-konformer Ziel-Backtest.
Die Ergebnisklasse muss klar unterscheiden zwischen:
- `technical_smoke_completed`
- `diagnostic_short_run_completed`
- `real_training_backtest_completed`
- `readme_compliant_backtest_completed`

Wichtig:
- 1 Minute ist nur ein Funktions- und Techniktest
- ein kurzer Smoke-Test prueft nur Richtung und Laufkette
- ein echter Kandidatenlauf muss am Budgetende den besten bis dahin gefundenen Stand liefern
- ein Lauf darf nie mit einem leeren Abbruch enden, wenn bereits Diagnostik moeglich ist

Wenn das Zeitbudget endet, muss der Backtest kontrolliert finalisieren:
- laufende Kandidatenbewertung abschliessen
- besten Zwischenstand speichern
- diagnostischen Best-Kandidaten schreiben, falls kein adoptierbarer Kandidat vorliegt
- Reports schreiben
- UI/Status aktualisieren

Der Abschlussbericht ist immer Pflicht.
Auch wenn kein uebernehmbarer Kandidat gefunden wurde, muss der Lauf verwertbar sein.
Der Report muss mindestens zeigen:
- `best_candidate_so_far`
- `tested_candidates`
- `invalid_candidates`
- warum der beste Stand nicht uebernehmbar ist
- ob ein laengerer Lauf empfohlen wird
- ob mehr Daten oder mehr Features noetig sind
- ob der Suchraum, die Strategien, die Cluster oder der Router das Problem sind

Saubere Statuswerte:
- `completed_with_adoptable_candidate`
- `completed_with_non_adoptable_best_candidate`
- `completed_with_diagnostic_result_only`
- `completed_with_time_budget_exhausted`
- `completed_with_time_budget_too_short_for_adoption`
- `failed_data_preparation`
- `failed_feature_build`
- `failed_engine_error`

Bei Zeitbudget-Ende gilt:
- kein harter Abbruch ohne Ergebnis
- `stop_requested_reason = time_budget_exhausted`
- `finalize_best_so_far = true`
- `write_reports = true`
- `candidate_config.json` nur bei `adoption_allowed=true`
- bei nicht uebernehmbaren Kandidaten ein diagnostischer Best-Kandidat-Report statt Kandidatenkonfig erzeugen

Das UI muss beim Abschluss zeigen:
- gewaehltes Zeitbudget
- effektiv genutzte Optimizer-Zeit
- Datenvorbereitungszeit getrennt
- Feature-Bau-Zeit getrennt
- getestete Kandidaten
- bester Zwischenstand
- beste Phase/Situation
- warum nicht uebernehmbar
- Empfehlung: laenger laufen lassen, Daten verbessern, Features reparieren oder Suchraum erweitern

## Situation-Cluster als Trainingskern

Der Backtest darf nicht nur eine grobe Phase handeln.
Eine grobe Phase wie `strong_uptrend`, `sideways_market` oder `high_volatility_breakout` ist nur der erste Kontext.

Innerhalb jeder Phase muss der Optimizer konkrete Situation-Cluster suchen, z. B.:
- Session/Uhrzeit
- Momentumrichtung
- 15m/30m/1h Struktur
- Volatilitaetsniveau
- Volumenexpansion oder Volumenmangel
- Pullback-/Breakout-Struktur
- erwartete Bewegung im Verhaeltnis zu Fees/Slippage

Ein Setup darf nur aktiv werden, wenn es in seinem Situation-Cluster robust positiv war.

Pflicht pro handelbarem Situation-Cluster:
- `training_net_profit > 0`
- `profit_factor > 1.0`
- genug Trades in aktiven Tagen
- mehrere Vorkommen oder genuegend aktive Tage
- erwartete Bewegung pro Trade deutlich groesser als Fees/Slippage
- kein einzelner Glueckstag dominiert
- Drawdown im Cluster akzeptabel

Wenn ein Cluster nur brutto gut aussieht, aber wegen Kosten, Slippage oder `friction_to_move_not_acceptable` durchfaellt:
- `diagnostic_only=true`
- `adoption_allowed=false`
- kein aktives Setup im Blindtest
- `no_trade_reason=no_profitable_phase_setup_found`

Der Bot darf niemals den besten Verlierer handeln.

Ein Situation-Cluster muss nicht in jedem Einzeltrade gewinnen.
Er muss aber zeigen, dass sein erwarteter Netto-Vorteil nach Kosten, Slippage, Drawdown und Aktivitaet belastbar ist.
Verlusttrades sind erlaubt, wenn:
- sie zur gelernten Phase/Situation passen
- sie durch SL, Time-Exit, Phase-Shift oder Risiko-Regeln begrenzt werden
- sie nicht die gesamte Edge des Clusters zerstoeren
- ihre Ursache im Report nachvollziehbar ist

## Strategie-Familien

Der Optimizer muss mindestens diese Familien sinnvoll testen:
- `weekly_momentum`
- `daily_trend`
- `strong_breakout`
- `trend_follow`
- `trend_pullback`
- `momentum_breakout`
- `mean_reversion`
- `micro_scalp`
- `panic_bounce`
- `range_reversion`
- `volatility_breakout`
- `session_momentum`
- `no_trade` als bewusste Schutzentscheidung

`no_trade` ist keine Gewinnstrategie. Sie darf nur pro Phase gewaehlt werden, wenn keine handelbare Familie nach realistischen Kosten eine belastbare Edge zeigt.

Wichtig:
Diese Familien sind Suchraum, nicht fest eingebaute Gewinner.
Das Training entscheidet je neuem Trainingsfenster, ob eine Familie benutzt, angepasst, kombiniert oder blockiert wird.
Ein manuell eingebauter Kandidat darf verwendet werden, aber nur wenn Training und Walk-Forward-Stabilitaet ihn fuer das konkrete Situation-Cluster bestaetigen.
Aus einer Familie duerfen pro Backtest viele lokale Strategievarianten entstehen.
Diese Varianten sind keine dauerhaft globalen Strategien, sondern nur innerhalb ihres gelernten Situation-Setups gueltig.
Ein spaeterer Backtest muss die Varianten, Parameter und Router-Zuordnung aus seinem eigenen Trainingsfenster neu lernen.

## Multi-Timeframe-Pflicht

Der Bot darf nicht nur 1m blind verwenden.
Er muss Signale aus mehreren Timeframes pruefen:
- 1m fuer Entry-Praezision
- 5m fuer kurzfristigen Trend
- 15m fuer Marktphase
- 30m/1h fuer uebergeordneten Filter
- 1d fuer Tagestrend, Breakout und Risikoabschirmung
- 7d/14d/30d fuer Wochen-/Monatskontext und Regime-Filter

Multi-Timeframe-Features muessen lookahead-sicher aus historischen Candles bis zum aktuellen Zeitpunkt berechnet werden.

Pflicht:
- Tages-/Wochenregime werden Teil des Situation-Clusters
- ein Short-Timeframe-Signal darf keinen Long-Trade erzwingen, wenn der hoeherliegende Kontext blockiert
- in einem Wochen-Downtrend sind ETHUSDC Spot/LONG-only Trades nur als bestaetigter Rebound erlaubt

## Optimizer-Stufen

Der Optimizer darf nicht bei 30 Kandidaten stehen bleiben, wenn dadurch keine echte Suche entsteht.
Er arbeitet stufenweise:

Stage 1: Grobe Suche
- viele Strategie-/Parameter-Kombinationen testen
- mindestens mehrere hundert Kandidaten moeglich machen
- offensichtlich schlechte Kandidaten frueh abbrechen
- Kandidatenzahl und Early-Stop-Gruende im Report dokumentieren

Stage 2: Beste Kandidaten vertiefen
- TP, SL, Trail, Max-Hold, Cooldown, Session und Volatilitaetsfilter lokal verbessern
- nicht blind alles kombinieren
- nur sinnvolle Nachbarschaften um robuste Stage-1-Kandidaten testen

Stage 3: Situation-Router bauen
- pro wiedererkennbarem Situation-Cluster ein lokales Situation-Setup oder bewusst `no_trade` festlegen
- Strategiefamilien nur als Bausteine verwenden, nicht als globale Gewinner
- falls keine Strategievariante in einer konkreten Situation positiv und robust ist, bewusst `no_trade` waehlen
- Ziel ist nicht jede Phase zu handeln, sondern nur Situationen mit echter Edge
- kein Fallback von nicht freigegebener `situation_id` auf grobe `phase_id`

Stage 4: Blindtest
- 365 Tage blind ohne Nachlernen
- dynamischer Wechsel zwischen Situation-Setups je erkannter Situation
- echte Engine fuer Orders, Fills, Fees, Slippage, TP/SL und Exits verwenden

## Zeitbudget-Regel

Das gewaehlte Zeitbudget entscheidet nicht, welcher Suchraum erlaubt ist.
Es entscheidet nur, wie lange der volle fachliche Suchversuch laufen darf.
Ein sehr kurzer Lauf darf niemals als Beweis fuer Kandidatenqualitaet gelten, wenn die notwendige Suche nicht abgeschlossen oder nicht belastbar genug war.

Pflichtklassifikation:

- 1 Minute = nur Funktionstest
- kurzer Smoke-Test = nur Richtung/Technik
- echter Kandidat = Optimizer-Lauf mit vollem Suchraum, vollstaendigen Reports und ausreichender, nicht nur zufaelliger Kandidatenabdeckung

Wenn das Zeitbudget zu kurz ist, muss der Lauf klar markiert werden:

```text
time_budget_too_short_for_candidate_search
```

Regeln:

- Ein 1-Minuten-Backtest darf nur pruefen, ob Datenpfad, Engine, Report-Erzeugung und UI technisch laufen.
- Ein kurzer Smoke-Test darf Hinweise auf Richtung, Fehler oder Blocker liefern, aber nur dann einen uebernahmefaehigen Kandidaten erzeugen, wenn der Report nachweist, dass die volle fachliche Suche fuer diesen Lauf ausreichend abgeschlossen wurde.
- Ein echter Kandidat braucht genug Optimizer-Zeit, um den vollen vorgesehenen Suchraum ueber Phasen, Situation-Cluster, Strategie-Familien und Parameter real zu durchsuchen.
- Wenn nur wenige Kandidaten geprueft wurden, darf `no_trade` nicht als fachlich gutes Ergebnis gewertet werden.
- Reports muessen zeigen, ob die Suche aus fachlichen Gruenden scheiterte oder ob das Zeitbudget zu kurz war.
- 60, 120, 180, 360 und 720 Minuten unterscheiden sich nur durch die erlaubte Suchdauer, nicht durch den fachlich erlaubten Suchraum.

## Grundablauf

1. Backtest-Anfrage aus UI empfangen.
2. Einstellungen lesen.
3. Zeitbudget lesen.
4. benoetigtes 3-Jahres-Fenster berechnen.
5. Download-Daten pruefen.
6. Daten aktualisieren, falls aelter als 7 Tage.
7. Daten validieren.
8. Features erzeugen/aktualisieren.
9. erste 2 Jahre fuer Training/Analyse/Optimierung nutzen.
10. Marktphasen und Situation-Cluster finden.
11. je Situation Strategiefamilie, Strategievariante, Setup, Parameter, Filter, Exit-Regeln und No-Trade-Regel lernen.
12. eingefrorenen Router und besten robusten Kandidaten bestimmen.
13. finalen Kandidaten auf 365 Tage Blindtest pruefen.
14. Reports schreiben.
15. UI zeigt Ergebnis an.

## Datenpruefung

Vor jedem normalen Backtest muessen alle Kern-Pflichtdaten vorhanden, validiert und hoechstens 7 Tage alt sein.

Der normale Backtest prueft und dokumentiert alle im Datenkatalog definierten Datenquellen.
Die bisherigen ETHUSDC-Datenquellen bleiben der sichtbare Kern, aber nicht die gesamte Datenbasis:
- `klines_1m`
- `agg_trades`
- `trades`
- `book_ticker`
- `orderbook_snapshots`
- `exchange_info`

Zusaetzliche professionelle Kontextdaten:
- `btc_usdc_klines_1m`
- `ethbtc_klines_1m`
- `fee_reference`
- `derived_timeframes`
- `market_context_features`
- `microstructure_features`

Pflichtregel:
- fuer den normalen Backtest blockieren nur Kern-Pflichtdaten den Start
- Kern-Pflichtdaten sind `klines_1m`, `agg_trades`, `trades`, `exchange_info` sowie die internen Gebuehren-/Slippage-/Feature-Grundlagen
- keine Kern-Pflichtdatenquelle darf beim Start `missing`, `outdated`, `download_running`, `validation_running` oder `failed` sein
- keine Kern-Pflichtdatenquelle darf unter ihrem definierten Sollzustand liegen
- keine Kern-Pflichtdatenquelle darf aelter als 7 Tage sein
- `book_ticker` und `orderbook_snapshots` sind Live-Zusatzdaten: sie werden gesammelt, angezeigt und erst dann im Backtest verwendet, wenn sie ihren Sollzustand erreicht haben
- BTCUSDC/ETHBTC sind Kontextdaten: sie werden heruntergeladen, validiert, angezeigt und im Backtest verwendet, sobald sie die Mindesthistorie und Lookahead-Sicherheit erreichen
- BTCUSDC ist der bevorzugte BTC-Kontext; BTCUSDT darf nur als dokumentierter Kontext-Fallback genutzt werden und wird nicht automatisch parallel als gleichwertige Bestaetigung geladen
- wenn Kontextdaten im System als Pflicht-Kontext aktiviert sind, blockiert ihr Fehlen die Uebernahme eines Kandidaten
- wenn Kontextdaten noch nicht freigegeben sind, muss der Backtest sichtbar ohne diese Bestaetigung laufen und darf daraus keinen positiven Alignment-Vorteil ableiten

Jede Datenquelle hat einen eigenen definierten Sollzustand:
- historische Daten muessen den benoetigten Zeitraum vollstaendig abdecken
- live gesammelte oder teilhistorische Daten muessen ihre definierte Mindestmenge erreicht haben
- 100 Prozent bedeutet: die jeweilige Datenquelle ist fuer ihre vorgesehene Nutzung freigegeben und validiert

Pflichtdaten fuer den normalen Backtest:
- ETHUSDC 1m Klines
- ETHUSDC Agg-Trades mit definierter API-Historie, Ziel 1095 Tage falls verfuegbar, Mindeststart 7 Tage
- ETHUSDC Recent-/Historical-Trades, Ziel 1095 Tage falls verfuegbar, Mindeststart 1 Tag
- Binance Exchange Info
- Gebuehrenreferenz
- Slippage-Modell/Parameter
- Feature-Grundlage
- Datenqualitaetsreports

Kontextdaten fuer den professionellen Backtest:
- BTCUSDC 1m Klines, Ziel 1095 Tage
- ETHBTC 1m Klines, Ziel 1095 Tage
- Multi-Timeframe-Features fuer ETHUSDC, BTCUSDC und ETHBTC
- Alignment-Features zwischen ETHUSDC, BTC und ETHBTC
- Spread-/Microstructure-Features, sobald BookTicker/Orderbuch genug Historie haben

Mindesthistorie:
- ETHUSDC klines_1m: 1095 vollstaendige UTC-Tage, blockierend
- ETHUSDC agg_trades: 7 Tage Mindeststart, spaeter so viel historische Tiefe wie sinnvoll verfuegbar
- ETHUSDC trades: 1 Tag Mindeststart, spaeter so viel historische Tiefe wie sinnvoll verfuegbar
- ETHUSDC exchange_info: 1 aktueller Snapshot, blockierend
- ETHUSDC fee_reference: 1 aktueller Snapshot oder validiertes Fee-Modell, blockierend fuer Uebernahme
- ETHUSDC book_ticker: 30 Tage Mindesthistorie fuer Einbindung, bis dahin live sammeln
- ETHUSDC orderbook_snapshots: 30 Tage Mindesthistorie fuer Einbindung, bis dahin live sammeln
- BTCUSDC klines_1m: 1095 Tage fuer volle Kontextfreigabe
- ETHBTC klines_1m: 1095 Tage fuer ETH-Staerkefreigabe

Wenn eine Kontextdatenquelle weniger als 1095 Tage hat:
- `included_in_backtest=false`, solange sie als harter Kontextfilter gedacht ist
- oder `included_in_backtest=partial_context`, wenn sie nur fuer Research/Diagnose genutzt wird
- kein uebernahmefaehiger Kandidat darf von einem partial_context-Vorteil abhaengen

Wenn eine benoetigte Datei fehlt oder aelter als 7 Tage ist:
- Status outdated/missing
- Daten aktualisieren
- danach validieren
- Backtest erst danach freigeben

Aktualisierungsregel:
- Aktualisieren bedeutet nicht automatisch komplett neu herunterladen.
- Vorhandene gueltige Daten bleiben erhalten.
- Historisch ladbare CSV-Daten werden inkrementell ergaenzt, soweit die Quelle das erlaubt.
- Wenn nur die letzten Tage fehlen, werden nur die fehlenden/neuen Daten angehaengt.
- Live-/Snapshot-Daten werden fortlaufend gesammelt und nicht beim normalen Refresh geloescht.
- Ein kompletter Neuaufbau ist nur erlaubt, wenn eine Datei fehlt, korrupt ist, nicht reparierbare Validierungsfehler hat oder der Nutzer bewusst einen Neuaufbau ausloest.
- Nach jeder Aktualisierung entscheidet die Validierung, ob der Datensatz backtestbereit ist.

## Daten, die live gesammelt werden

`book_ticker` und `orderbook_snapshots` koennen am Anfang noch gesammelt werden, solange ihre definierte Mindestmenge noch nicht erreicht ist.

Zusatz:
Recent Trades duerfen weiter live gesammelt werden, auch wenn ein Mindest-Snapshot bereits vorhanden ist.
Diese fortlaufende Sammlung verbessert spaeter Tradeflow-, Taker-Druck- und kurzfristige Ausfuehrungsdiagnosen.

Regel:
- diese Daten bleiben Teil der angezeigten und dokumentierten ETHUSDC-Kerndaten
- sie blockieren den normalen Backtest-Start nicht, solange die Kern-Pflichtdaten bereit sind
- solange sie nicht vollstaendig sind, stehen sie auf `optional_missing`/`wird gesammelt` und `included_in_backtest=false`
- der Backtest darf dann starten, verwendet diese Live-Zusatzdaten aber noch nicht
- sobald genug Daten vorhanden und validiert sind, werden sie im normalen Backtest eingebunden und im Report als aktive Datenquelle dokumentiert
- wenn sie eingebunden werden, muessen Spread, Liquiditaet, Orderbuch-Imbalance und Slippage-Naehe als eigene Feature-Gruppen sichtbar sein

Je Datenart muss sichtbar sein:
- verfuegbare Tage
- benoetigte Mindesttage
- aktuell eingebunden Ja/Nein
- Grund falls nicht eingebunden

## Kontextdaten: BTC und ETHBTC

BTCUSDC und ETHBTC werden nicht gehandelt.
Sie sind Kontextdaten fuer ETHUSDC-Long-Entscheidungen.

Zweck:
- BTC-Trend und BTC-Risiko erkennen
- Risk-On/Risk-Off Marktumfeld erkennen
- ETH-Staerke oder ETH-Schwaeche gegen BTC messen
- Long-Trades in falschem hoeherem Kontext blockieren
- Rebound-Setups in schwachen Maerkten nur mit ausreichender Bestaetigung erlauben

Download vor dem Backtest:
- BTCUSDC 1m Klines werden vor jedem normalen Backtest geprueft und aktualisiert
- ETHBTC 1m Klines werden vor jedem normalen Backtest geprueft und aktualisiert
- beide Quellen bekommen eigene Eintraege in `download_status.json`
- beide Quellen bekommen eigene Quality-Reports

Eine-Wahrheit-Regel:
- `BTCUSDC` ist der Standard-BTC-Kontext.
- `BTCUSDC` wird nicht parallel geladen und nicht parallel als zweite BTC-Bestaetigung verwendet.
- `BTCUSDC` darf nur als Fallback aktiviert werden, wenn `BTCUSDC` nicht verfuegbar oder nicht valide ist.
- Wenn ein Fallback aktiv ist, muss `data_inputs.json` klar zeigen, warum `BTCUSDC` statt `BTCUSDC` verwendet wurde.

Feature-Nutzung:
- BTC-Ret 5m/15m/30m/1h/1d/7d/14d/30d
- BTC-Trend-/Volatilitaetsstatus
- BTC-Drawdown-/Stressstatus
- ETHBTC-Ret 5m/15m/30m/1h/1d/7d/14d/30d
- ETHBTC relative Staerke
- Alignment-Felder: `btc_alignment`, `ethbtc_alignment`, `market_context_allowed`

Lookahead-Regel:
Fuer jede ETHUSDC-Entscheidung duerfen nur BTCUSDC-/ETHBTC-Kerzen verwendet werden, deren Close-Time kleiner oder gleich dem aktuellen ETHUSDC-Entscheidungszeitpunkt ist.
Fehlt fuer einen Zeitpunkt der Kontext, muss das Feature `context_missing=true` sein.
Fehlender Kontext darf niemals als positive Bestaetigung gewertet werden.

Reportpflicht:
- `data_inputs.json` zeigt fuer jede Kontextquelle, ob sie verwendet wurde
- `config_used.json` speichert, welche Kontextquellen aktiv waren
- `summary.json` enthaelt `context_data_used`
- `optimizer_report.json` enthaelt Rejections wegen fehlendem oder negativem Kontext
- `phase_setups.json` zeigt, ob ein Setup BTC-/ETHBTC-Bestaetigung verlangt

## 3-Jahres-Fenster

Der Backtest nutzt 3 Jahre rueckwaerts vom Startzeitpunkt bzw. vom letzten vollstaendigen Marktdatum.

Aufteilung:
- 3-Jahres-Fenster = exakt 1095 vollstaendige UTC-Kalendertage
- erste 730 Tage = Training, Analyse, Optimierung
- letzte 365 Tage = Blindtest

Der Blindtest ist tabu fuer Training und Optimierung.

Fuer die normale Backtest-Freigabe gilt:
- das 3-Jahres-Fenster muss vollstaendig verfuegbar sein
- die ersten 730 Tage dienen ausschliesslich Training, Analyse und Optimierung
- die letzten 365 Tage sind ausschliesslich Blindtest
- ein normaler Kandidat ist nur dann uebernehmbar, wenn das komplette 1095-Tage-Fenster und der 365-Tage-Blindtest vollstaendig und validiert sind

3 Jahre sind der Mindeststandard.
Wenn der Blindtest nicht robust profitabel ist, die Walk-Forward-Stabilitaet fehlt oder nach dem Blindtest keine belastbare Performance zu erwarten ist, darf das System nicht so tun, als sei das Training fertig.
Dann muessen mehr historische Daten heruntergeladen und verwendet werden.

Erweiterungsziel:
- mindestens 5 Jahre Historie, sobald das 3-Jahres-Fenster nicht ausreicht
- alternativ alle sinnvoll verfuegbaren Binance-Daten fuer ETHUSDC und die validierten Zusatzmaerkte
- weiterhin strikt getrennte Trainings-/Blindtest-Fenster
- keine Optimierung auf dem Blindtest

Zeitregeln:
- alle Timestamps werden in UTC gespeichert
- data_end ist der letzte vollstaendig verfuegbare UTC-Tag
- blind_end = data_end
- blind_start = blind_end minus 364 Tage
- training_end = Tag direkt vor blind_start
- training_start = training_end minus 729 Tage
- spaetere Candles duerfen fuer fruehere Entscheidungen nie sichtbar sein

## Trainingslogik und Blindtest-Logik

Der Backtest besteht aus zwei strikt getrennten Teilen:
1. Trainings-/Optimierungsphase: 730 Tage
2. Blindtestphase: 365 Tage

### Trainings-/Optimierungsphase

Die ersten 730 Tage dienen ausschliesslich dazu, aus den vorhandenen und freigegebenen Daten zu lernen:
- Wie viele Marktphasen existieren?
- Welche Marktphasen existieren?
- Welche Unterphasen und Situation-Cluster existieren?
- Welche Phasen/Situationen sind handelbar?
- Welche Phasen/Situationen sind nicht handelbar?
- Welche Strategie passt zu welcher Marktphase?
- Welche Entry-Regeln funktionieren pro Phase?
- Welche Exit-Regeln funktionieren pro Phase?
- Welcher Take-Profit passt pro Phase?
- Welcher Stop-Loss passt pro Phase?
- Welcher Trailing-Stop passt pro Phase?
- Welche maximale Haltezeit passt pro Phase?
- Welcher Cooldown passt pro Phase?
- Welche Reentry-Regel passt pro Phase?
- Welche Positionsgroesse passt pro Phase?
- Welche Kosten-/Slippage-Toleranz passt pro Phase?
- Welche Mindestbewegung gegen Fees ist erforderlich?
- Welche Filter sind sinnvoll?
- Wann ist No-Trade besser?

Jede Marktphase wird unabhaengig optimiert.
Die Phasenanzahl ist nicht vorgegeben.
Der Optimizer darf wenige oder viele Phasen finden, wenn die Daten diese Struktur tragen.
Er darf keine manuell fest verdrahtete Phasenliste als fertige Wahrheit behandeln.
Die Phasenanzahl ist dynamisch.
Der Optimizer darf nicht gezwungen sein, exakt eine feste Anzahl von Phasen zu verwenden.
Er soll Phasen bilden, zusammenlegen oder verwerfen, je nachdem ob dadurch eine andere robuste Handelsentscheidung entsteht.

Eine Strategie in Phase A darf andere Parameter haben als dieselbe oder eine andere Strategie in Phase B.
Es gibt keinen globalen TP, SL, Entry, Exit, Trail, Hold oder Cooldown fuer alle Phasen.

Beispiele:
- Phase 1 kann `trend_follow` mit TP 0.8 Prozent und SL 0.4 Prozent nutzen.
- Phase 2 kann `mean_reversion` mit TP 0.3 Prozent und SL 0.2 Prozent nutzen.
- Phase 3 kann bewusst `no_trade` sein.
- Phase 4 kann `panic_bounce` mit komplett anderen Regeln nutzen.

### Ergebnis der Trainingsphase

Nach dem Training entsteht ein eingefrorener Phasen-Strategie-Plan.

Fuer jede erkannte Marktphase steht fest:
- Phase erkannt Ja/Nein
- Trade erlaubt Ja/Nein
- Strategie-Familie
- Entry-Regel
- Exit-Regel
- TP
- SL
- Trail
- Max-Hold
- Cooldown
- Reentry
- Positionsgroesse
- Filter
- Kosten-/Slippage-Toleranz
- Mindestbewegung gegen Fees
- Mindestkonfidenz
- No-Trade-Grund, falls nicht handelbar

Dieser Plan darf nach dem Training nicht mehr auf Basis des Blindtests veraendert werden.

### Blindtestphase

Die letzten 365 Tage sind strikt blind.

Im Blindtest darf nicht mehr gelernt, optimiert oder angepasst werden.

Der Bot darf nur:
1. aktuelle Daten bis zu diesem Zeitpunkt sehen
2. daraus die Marktphase erkennen
3. das im Training festgelegte Setup dieser Phase auswaehlen
4. ueber die Engine handeln oder bewusst nicht handeln
5. Ergebnis speichern

Der Blindtest prueft, ob der im Training gelernte Phasen-Strategie-Plan auf unbekannten Daten funktioniert.

### Ziel des Blindtests

Der Blindtest muss zeigen:
- Gesamtprofit oder Verlust
- Trades
- gute und schlechte Trades
- gute und schlechte Tage
- gute und schlechte Monate
- welche Phase Geld verdient hat
- welche Phase Geld verloren hat
- welche Strategie funktioniert hat
- welche Strategie versagt hat
- welche Stellschrauben als naechstes verbessert werden muessen
- ob der Router in jeder Phase die trainierte Reaktion ausgefuehrt hat
- ob Verluste aus falscher Phase-Erkennung, falschem Setup, Entry, Exit, Kosten oder normalem Marktrisiko entstanden sind
- ob No-Trade-Tage gute Verlustvermeidung oder fehlende Aktivitaet waren
- ob der Kandidat nur durch wenige Glueckstreffer oder echte adaptive Reaktion getragen wurde

Wenn der Blindtest schlecht ist, reicht `keine Edge` nicht als Diagnose.
Der Report muss zeigen, ob das Problem bei Phasenerkennung, Strategieauswahl, Entry, Exit, TP, SL, Trail, Gebuehren, Slippage, Timeframe-Filtern oder zu wenig Aktivitaet liegt.

Wenn der Blindtest gut ist, reicht `Profit positiv` nicht als Beweis.
Der Report muss zeigen, welche Phasen/Situationen den Gewinn erzeugt haben, welche Phasen verloren haben, warum die Verluste akzeptabel waren und ob der Router die schlechten Phasen rechtzeitig defensiv behandelt hat.

## Exit-Diagnostik und Exit-Optimierung

Exit-Logik ist Teil des pro Phase gelernten Setups.
Es gibt keinen globalen Exit fuer alle Strategien und Phasen.

Fuer jede Strategie und Phase muss getrennt ausgewiesen werden:
- TP-Exit
- SL-Exit
- Time-Exit
- Phase-Shift-Exit
- Trailing-Exit
- manueller No-Trade-/Filter-Exit
- Profit/Loss je Exit-Art
- durchschnittliche Haltedauer je Exit-Art
- ob der Exit zu frueh, zu spaet oder sinnvoll war

Der Report `exit_diagnostics.csv` ist Pflicht.

Stage 2 muss Exit-Varianten testen:
- Phase-Shift-Exit sofort
- Phase-Shift-Exit mit Hysterese
- Phase-Shift-Exit erst nach X Kerzen Bestaetigung
- Mindesthaltezeit vor Phase-Exit
- Time-Exit kurz/mittel/lang
- Stop-Loss enger/weiter
- Stop-Loss erst nach Mindesthaltezeit
- Trailing an/aus je Strategie
- Break-even-Stop nach kleinem Gewinn

Ziel:
Der Optimizer muss herausfinden, ob vorhandene Rohsignale durch bessere Exit-Regeln profitabel werden koennen.

## Zeitbudget

Der Nutzer waehlt ein Zeitbudget:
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
- Wenn der Nutzer z. B. 100 USDC und 1 Stunde waehlt, startet diese 1 Stunde erst, sobald alle Kern-Pflichtdaten bereit sind und Training/Optimierung/Blindtest beginnt.
- Der Timer startet nicht beim Klick auf `Backtest starten`, sondern erst nach erfolgreicher Datenfreigabe.

Wenn Zeitbudget erreicht:
- keine neuen Kandidaten starten
- aktuellen sinnvollen Schritt sauber beenden
- besten gueltigen Kandidaten auswaehlen
- Reports schreiben
- UI Ergebnis anzeigen

Das Zeitbudget muss auch waehrend Training/Optimierung greifen.
Lange Situation-Cluster-Suchen duerfen nicht endlos weiterlaufen, nur weil der Blindtest noch nicht begonnen hat.
Wenn das Zeitbudget im Training erreicht wird, wird der aktuelle Kandidat sauber beendet, es werden Reports geschrieben und der Status lautet `completed_with_time_budget` oder `completed_with_time_budget_no_valid_candidate`.

Die Fortschrittsanzeige darf bei langen Trainingslaeufen nicht auf einem alten fixen Prozentwert stehen bleiben.
Sie muss den aktuell laufenden Run, die geprueften Kandidaten, gueltige Kandidaten und eine realistische Trainingsfortschrittsnaeherung anzeigen.

Laengere Laufzeit bedeutet intensivere Suche, aber keine garantierte bessere Performance.

Fachliche Statusregel:
- 1 Minute oder vergleichbar kurzer Debug-Lauf: `function_test_only`
- kurzer Smoke-Lauf: `smoke_test_only`
- zu kurzer Optimizer-Lauf fuer echte Kandidatensuche: `time_budget_too_short_for_candidate_search`
- uebernahmefaehige Kandidatensuche: nur mit realistischem laengerem Optimizer-Lauf und vollstaendiger Reportlage

## Startwerte aus der UI

Vor dem normalen Backtest liefert der Startdialog drei feste Eingabewerte:
- `start_capital_usdc`
- `selected_time_budget_minutes`
- `selected_risk_profile`

Diese Werte muessen vor dem Lauf in `runtime_config.json` geschrieben werden und sind Teil von `config_used.json` und `progress.json`.

Regel:
- `start_capital_usdc` ist die harte Kapitalgrenze des Backtests
- `selected_time_budget_minutes` ist die Obergrenze fuer den Lauf
- `selected_risk_profile` steuert die Aggression/Risiko-Stufe der Kandidatensuche und des Einsatzes
- wenn das Zeitbudget erreicht wird, endet der Lauf mit `completed_with_time_budget`
- der Backtest zeigt dann das aktuell beste Ergebnis bis zu diesem Punkt an

Erlaubte Risiko-/Aggressionswerte:
- `leicht`: konservativer Einsatz, laengere Cooldowns, strengere Kosten-/Friction-Anforderung
- `mittel`: Standardprofil
- `stark`: kuerzere Cooldowns und aggressivere Kandidatensuche, ohne Kapitalgrenze zu verletzen

Auch bei `stark` darf der Backtest niemals mehr Kapital einsetzen als vorhanden ist.

## Aus der UI bearbeitbar

Fuer den normalen Backtest darf der Nutzer aus der UI heraus nur diese Backtest-Eingaben bearbeiten:
- Startkapital in USDC
- Zeitbudget
- Aggression/Risiko: `leicht`, `mittel`, `stark`

Diese Werte kommen aus dem Startdialog und muessen vor dem Lauf in `runtime_config.json`, `config_used.json`, `progress.json` und bei gueltigem Kandidaten in `candidate_config.json` sichtbar sein.

Aus der UI heraus darf der Nutzer ausserdem Backtest-Aktionen ausloesen:
- Backtest starten
- Backtest pausieren
- Backtest fortsetzen
- Backtest abbrechen
- Backtest Neustart
- Daten pruefen / aktualisieren
- gueltigen Kandidaten uebernehmen

Nicht aus der UI frei editierbar:
- Symbol, immer ETHUSDC
- Quote Asset, immer USDC
- 3-Jahres-Fenster
- 730/365-Aufteilung
- Trainings-/Blindtest-Zeitraeume
- Strategien direkt erzwingen
- Marktphasen manuell setzen
- TP, SL, Trailing, Reentry oder Cooldown manuell als Live-Override setzen
- Fee-Modell, Slippage-Modell und Binance-Regeln manuell ueberschreiben
- Reports oder Kandidatenwerte nachtraeglich veraendern

Regel:
Die UI gibt Startkapital und Zeitbudget vor. Der Backtest optimiert danach selbst auf maximalen belastbaren Netto-Profit und darf nicht durch UI-Eingriffe auf ein Wunschresultat verbogen werden.

## Mindestaktivitaet

Ein normaler Kandidat darf nicht durch fast vollstaendiges Nicht-Handeln gewinnen.

Pflicht fuer einen normalen Kandidaten:
- mindestens 24 abgeschlossene Trades im 365-Tage-Blindtest
oder
- mindestens 20 aktive Handelstage im 365-Tage-Blindtest

Wenn diese Mindestaktivitaet nicht erreicht wird:
- der Kandidat ist nicht uebernehmbar
- `candidate_eligible_for_adoption = false`
- ein fast leerer Lauf darf nicht als bester normaler Kandidat gewinnen

Regel:
- Stabilitaet ist wichtig
- aber ein normaler Kandidat muss auch aktiv genug handeln, um echte Marktchancen zu pruefen
- zu wenig Trades ist ein Qualitaetsproblem, nicht nur ein Warnhinweis
- ein Kandidat mit zu wenig Aktivitaet darf nicht gegen einen aktiveren Kandidaten gewinnen, nur weil er defensiver ist

Aktivitaetsziel:
- der Backtest soll nicht auf Nicht-Handeln optimiert werden
- eine Kandidatenkonfiguration muss auch bei konservativer Risikosteuerung genuedgend Marktchancen nutzen
- wenn ein Kandidat nur mit extrem wenigen Trades gewinnt, ist die Marktidee nicht belastbar genug

No-Trade-Qualitaetsregel:
- `no_trade` ist gut, wenn es Phasen mit negativer Erwartung, zu hohen Kosten, schlechter Liquiditaet oder fehlender Bestaetigung meidet
- `no_trade` ist schlecht, wenn es nur entsteht, weil keine handelbaren Situationen erkannt werden
- ein Kandidat darf nicht uebernommen werden, wenn No-Trade zwar Verluste vermeidet, aber keine ausreichende robuste aktive Edge uebrig bleibt
- no_trade-Tage muessen nach Grund gruppiert und im Report ausgewiesen werden

## Marktphasen-Erkennung

Der Backtest soll selbst herausfinden, welche Marktphasen/Bewegungsarten in ETHUSDC vorkamen.
Die Anzahl ist dynamisch.
Feste Beispielphasen sind nur Orientierung.
Die technische Umsetzung muss darauf ausgelegt sein, dass das Training aus jedem neuen 2-Jahres-Trainingsfenster neu bestimmt:

- welche Phasen existieren
- welche Phasen identisch genug sind und zusammengelegt werden
- welche Unterphasen/Situation-Cluster getrennt behandelt werden muessen
- welche Strategie-Familien in welcher Phase Sinn ergeben
- welche Parameter zu dieser Phase passen
- wann no_trade die richtige Reaktion ist

Fuer jede Phase wird geprueft:
- soll gehandelt werden?
- welche Strategie passt?
- welche Parameter passen?
- welcher TP passt?
- welcher SL passt?
- Trailing sinnvoll?
- Positionsgroesse sinnvoll?
- No-Trade besser?

Jede Phase muss eine echte Marktineffizienz oder ein klares Verhaltensmuster beschreiben, nicht nur ein mathematisches Cluster.
Jede Phase braucht eine erklaerbare Edge-Hypothese.

Beispielhafte Phasen:
- starker Aufwaertstrend
- schwacher Aufwaertstrend
- Seitwaertsmarkt
- hoher Volatilitaetsausbruch
- Panik-/Crash-Rebound
- ruhiger Markt ohne Edge
- chaotischer Markt ohne Edge

Regel:
- eine Phase existiert nur, wenn sie eine andere Handelsentscheidung rechtfertigt als die anderen Phasen
- Phasen ohne klaren Edge sind `No-Trade` oder werden zusammengelegt
- Phasen ohne klar erklaerbaren Handelsvorteil duerfen nicht als eigenstaendige Gewinnphase bestehen bleiben

Edge-Hypothese pro Phase:
- Trendphase: Fortsetzung nach bestaetigtem Momentum
- Mean-Reversion-Phase: Rueckkehr nach Ueberdehnung
- Breakout-Phase: Folgebewegung nach Volumen- und Preisdurchbruch
- Panic-/Reversal-Phase: Gegenbewegung nach Ausverkauf
- Low-Liquidity-Phase: vorsichtiges oder gar kein Trading bei schlechter Ausfuehrung
- Volatilitaets-/Newsphase: nur handeln, wenn das Risiko ertragbar bleibt

## Eigene Setups je Phase

Jede Marktphase bekommt ihr eigenes Setup:
- Strategie
- Take Profit
- Stop Loss
- Trailing Stop
- Reentry-Regel
- Cooldown
- Positionsgroesse
- max_open
- Mindestkonfidenz
- Volumenfilter
- Spreadfilter
- Zeitfilter
- No-Trade-Regel

Es gibt keinen globalen TP/SL fuer alles.

Akzeptanzregel:
- Der normale Backtest muss im Trainingsfenster mehrere moegliche Phasen-/Strategie-/Parameter-Kandidaten pruefen.
- Der normale Backtest darf nicht einfach eine fest vorgegebene globale Strategie fuer alle 3 Jahre verwenden.
- Wenn als Ergebnis nur eine feste Default-Strategie ohne gelernte Phasen-Setups entsteht, ist der Lauf nicht README-konform.
- Eine Phase darf auch bewusst `No-Trade` lernen, wenn im Training kein positiver belastbarer Edge gefunden wurde.

## Dynamischer Wechsel

Im Blindtest wird liveaehnlich simuliert:
1. nur Daten bis zum aktuellen Zeitpunkt nutzen
2. Marktphase erkennen
3. passendes Setup waehlen
4. Engine ausfuehren
5. Ergebnis speichern

Wenn eine fruehere Phase wiederkommt, wird wieder in ihr Setup gewechselt.

Jeder Wechsel muss bewertbar sein:
- Wechselzeitpunkt
- alte Phase/Situation
- neue Phase/Situation
- altes Setup
- neues Setup
- Confidence
- Grund des Wechsels
- ob der Wechsel im Nachhinein zu frueh, zu spaet oder sinnvoll war

Diese Bewertung darf den Blindtest nicht veraendern.
Sie dient nur der Diagnose nach dem Lauf.

## Live-Naehe-Regel

Der Blindtest muss moeglichst nah am spaeteren Live-Verhalten sein.

Pflicht:
- realistische Fees
- realistische Slippage
- keine perfekten Fills
- Binance-Regeln strikt anwenden
- Spread und Orderbuchauswirkung beruecksichtigen
- moegliche Ausfuehrungsverzoegerung zulassen
- kein Zukunftswissen beim Entry, Exit oder beim Phasenwechsel
- kein perfektes Fill-Modell
- kein optimistisches Runden von Fees, Slippage oder Mindestnotional
- wenn Ausfuehrung im Live-Markt schlechter waere, muss der Backtest das abbilden

Wenn eine Strategie nur im perfekten Backtest gut ist, aber live scheitern wuerde, ist sie nicht robust genug.

## No-Trade

Nicht-Handeln ist erlaubt bei:
- unklarer Phase
- negativer Erwartung
- zu hoher Slippage
- zu hohen Gebuehren
- schlechter Liquiditaet
- schlechter Datenqualitaet
- zu geringem Confidence-Wert

Modus:
- unknown_market
- cost_reduction_no_trade

## Keine eigene Handelslogik im Backtest

Backtest darf nicht:
- Entry selbst berechnen
- Exit selbst berechnen
- TP/SL selbst ausfuehren
- Kapital anders berechnen
- eigene Fill-Logik besitzen
- Blindtestdaten zum Lernen nutzen

Backtest gibt Daten/Setups an die Engine.

## Kapitalregel

UI-Startkapital ist harte Grenze.

100 USDC = max. 100 USDC gleichzeitig.
1000 USDC = z. B. 10 x 100, 5 x 200, 2 x 500 moeglich.
Mehr als Startkapital gleichzeitig = ungueltig.

## Reports

Jeder run_id-Ordner enthaelt:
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

## JSON-Schemas

### summary.json

Pflichtfelder:
- run_id: string
- symbol: string, immer ETHUSDC
- quote_asset: string, immer USDC
- status: completed | completed_with_time_budget | failed | aborted
- data_start: ISO-date
- data_end: ISO-date
- training_start: ISO-date
- training_end: ISO-date
- blind_start: ISO-date
- blind_end: ISO-date
- blind_days: integer, muss 365 sein
- start_capital_usdc: number
- end_capital_usdc: number
- total_profit_usdc: number
- usdc_per_day: number
- total_trades: integer
- trades_per_day: number
- win_rate_pct: number
- best_day_usdc: number
- worst_day_usdc: number
- best_full_month_usdc: number
- worst_full_month_usdc: number
- positive_days: integer
- negative_days: integer
- neutral_days: integer
- no_trade_days: integer
- days_sum_check: integer, muss 365 sein
- max_drawdown_usdc: number
- max_drawdown_pct: number
- total_fees_usdc: number
- total_slippage_usdc: number
- profit_factor: number
- capital_violation: boolean
- binance_rules_valid: boolean
- data_quality_valid: boolean
- lookahead_safe: boolean
- candidate_eligible_for_adoption: boolean
- engine_version: string
- config_version: string
- report_version: string
- data_version: string
- strategy_version: string
- adaptive_performance_passed: boolean
- router_quality_score: number
- no_trade_quality_score: number
- loss_control_score: number
- phase_reaction_summary: object
- adoption_blockers: list[string]
- data_sources_used: list[string]
- data_sources_checked: list[string]
- context_data_used: list[string]
- context_data_missing: list[string]
- microstructure_data_used: list[string]
- partial_context_used: boolean

### progress.json

Pflichtfelder:
- run_id: string
- status: queued | running | paused | completed | completed_with_time_budget | failed | aborted
- phase: data_check | data_update | validation | feature_build | training | optimization | blindtest | reporting | adoption_check | idle
- progress_pct: number 0-100
- selected_time_budget_minutes: integer|null
- actual_runtime_seconds: integer
- time_budget_reached: boolean
- current_strategy: string|null
- current_market_phase: string|null
- current_candidate: string|null
- checked_candidates: integer
- valid_candidates_found: integer
- total_candidates_estimated: integer|null
- best_candidate_so_far: string|null
- current_usdc_per_day: number|null
- current_trades_per_day: number|null
- current_drawdown_usdc: number|null
- last_error: string|null
- updated_at: ISO-datetime
- active_data_type: string|null
- context_download_progress_pct: number|null
- microstructure_collection_progress_pct: number|null

### phase_setups.json

Pflichtstruktur:
- run_id: string
- symbol: ETHUSDC
- generated_at: ISO-datetime
- phases: list

Pflichtfelder je phase:
- phase_id: string
- phase_name: string
- phase_description: string
- selected_strategy: string
- trade_allowed: boolean
- no_trade_reason: string|null
- take_profit_pct: number|null
- stop_loss_pct: number|null
- trailing_stop_pct: number|null
- reentry_rule: string|null
- cooldown_bars: integer
- position_size_usdc: number
- max_open: integer
- min_confidence: number
- volume_filter: object|null
- spread_filter: object|null
- time_filter: object|null
- training_days: integer
- training_trades: integer
- training_win_rate_pct: number
- training_usdc_per_day: number
- training_drawdown_usdc: number
- robustness_score: number
- expected_edge_usdc_per_trade: number
- friction_to_move_ratio: number
- diagnostic_only: boolean
- research_only: boolean
- adoption_allowed: boolean
- adoption_blockers: list[string]

### candidate_config.json

Pflichtfelder:
- run_id: string
- created_at: ISO-datetime
- symbol: ETHUSDC
- quote_asset: USDC
- start_capital_usdc: number
- selected_time_budget_minutes: integer|null
- engine_version: string
- config_version: string
- strategy_version: string
- phase_setups: list wie phase_setups.json phases
- adoption_allowed: boolean
- adoption_blockers: list[string]
- data_sources_used: list[string]
- context_data_used: list[string]
- microstructure_data_used: list[string]
- requires_btc_alignment: boolean
- requires_ethbtc_alignment: boolean
- source_summary_path: string
- source_phase_setups_path: string

### active_config.json

Pflichtfelder:
- active_run_id: string
- adopted_at: ISO-datetime
- symbol: ETHUSDC
- quote_asset: USDC
- start_capital_usdc: number
- engine_version: string
- config_version: string
- strategy_version: string
- phase_setups: list
- source_candidate_config: string
- previous_active_config_archive: string|null

Regel:
active_config.json ist nicht blind identisch zu candidate_config.json.
Bei Uebernahme wird aus candidate_config.json ein neues active_config.json nach diesem Schema erzeugt.

## CSV-Schemas

### daily_results.csv

Spalten:
- date
- net_profit_usdc
- trades
- classification: positive | negative | neutral | no_trade
- market_phase
- strategy
- fees_usdc
- slippage_usdc
- capital_start_usdc
- capital_end_usdc

### phase_performance.csv

Spalten:
- phase_id
- phase_name
- blind_days
- trades
- wins
- losses
- win_rate_pct
- gross_profit_usdc
- fees_usdc
- slippage_usdc
- net_profit_usdc
- usdc_per_day
- max_drawdown_usdc
- trade_allowed
- no_trade_days
- no_trade_reason
- phase_reaction_quality
- loss_control_quality

### trades.csv

Spalten:
- trade_id
- run_id
- symbol
- strategy_name
- phase_id
- phase_name
- entry_time
- entry_price
- exit_time
- exit_price
- quantity
- capital_used_usdc
- gross_profit_usdc
- fees_usdc
- slippage_usdc
- net_profit_usdc
- exit_reason
- capital_before_usdc
- capital_after_usdc

### config_used.json

Pflichtfelder:
- run_id: string
- created_at: ISO-datetime
- symbol: ETHUSDC
- quote_asset: USDC
- start_capital_usdc: number
- selected_time_budget_minutes: integer|null
- engine_version: string
- config_version: string
- strategy_version: string
- report_version: string
- data_version: string
- fee_model: object
- slippage_model: object
- binance_rules_snapshot: object
- phase_setups: list
- random_seed: integer
- data_sources_checked: list[string]
- data_sources_used: list[string]
- context_sources_used: list[string]
- microstructure_sources_used: list[string]
- context_alignment_policy: object

config_used.json ist die eingefrorene Backtest-Konfiguration.
Sie darf nach Report-Erstellung nicht mehr veraendert werden.

### strategy_switches.csv

Spalten:
- timestamp
- from_phase_id
- to_phase_id
- from_strategy
- to_strategy
- confidence
- reason
- data_available_until
- lookahead_safe

Regel:
Jeder Wechsel im Blindtest muss hier nachvollziehbar sein.

### router_decisions.csv

Spalten:
- timestamp
- phase_id
- phase_name
- situation_id
- situation_name
- confidence
- selected_strategy
- selected_setup_id
- decision: trade | no_trade | exit | hold
- decision_reason
- trade_allowed
- no_trade_reason
- expected_edge_usdc
- expected_cost_usdc
- capital_available_usdc
- data_available_until
- lookahead_safe

Regel:
Jede Blindtest-Entscheidung des Routers muss hier nachvollziehbar sein.
Diese Datei beweist, ob der Bot zur passenden Situation die passende Reaktion gewaehlt hat.

### no_trade_analysis.csv

Spalten:
- date
- phase_id
- phase_name
- situation_id
- no_trade_reason
- avoided_trades_estimated
- avoided_loss_estimate_usdc
- missed_profit_estimate_usdc
- confidence
- quality: protective | missing_edge | too_uncertain | invalid | good_no_trade | bad_no_trade | invalid_no_trade
- no_trade_classification: good_no_trade_training_phase_not_tradeable | bad_no_trade_no_usable_setup_found | invalid_no_trade_no_real_activity | time_budget_too_short_for_candidate_search

Regel:
No-Trade muss als Schutzentscheidung oder als Modellluecke unterscheidbar sein.
Ein leerer Blindtest ist besser als Fake-Trades, aber kein Zielzustand.
Der Report muss trennen zwischen gutem `no_trade`, schlechtem `no_trade` und ungueltigem `no_trade`.

### loss_analysis.csv

Spalten:
- trade_id
- timestamp
- phase_id
- phase_name
- situation_id
- strategy_name
- net_loss_usdc
- loss_reason: normal_risk | wrong_phase | wrong_setup | entry_error | exit_error | fees_slippage | phase_shift_late | data_quality
- was_within_expected_risk: boolean
- corrective_hint

Regel:
Verluste sind erlaubt, aber sie muessen begrenzt und diagnostizierbar sein.
Wiederholte Verluste aus derselben Ursache blockieren die Uebernahme, wenn sie die robuste Edge zerstoeren.

## Uebernahmeprozess

Ein Kandidat darf nur uebernommen werden, wenn:
- candidate_eligible_for_adoption = true
- Blindtest 365 Tage vollstaendig
- days_sum_check = 365
- keine Kapitalverletzung
- Binance-Regeln gueltig
- Datenqualitaet gueltig
- keine Lookahead-Verletzung
- alle Pflichtreports vorhanden
- adaptive_performance_passed = true
- Router-Entscheidungen je Phase/Situation nachvollziehbar sind
- No-Trade nicht nur fehlende Aktivitaet kaschiert
- Verlustursachen begrenzt und im Report erklaert sind
- keine Phase mit wiederholtem nicht erklaertem Verlustverhalten die Gesamtperformance traegt

Ablauf:
1. candidate_config.json validieren.
2. alte active_config.json nach configs/adopted_configs/ archivieren.
3. neues active_config.json aus candidate_config.json erzeugen.
4. adopted_<timestamp>_<run_id>.json schreiben.
5. runtime_config.json aktualisieren.
6. UI zeigt neue aktive run_id.
7. Live bleibt aus, bis Nutzer Live/Testtrade bewusst startet.

Atomare Schreibregel:
- neue Dateien zuerst als .tmp im Zielordner schreiben
- danach per atomarem Rename auf den finalen Namen setzen
- bei Fehler bleibt die alte aktive Config gueltig
- teilweise geschriebene Configs duerfen nie aktiv werden

## Zusaetzliche Report- und Config-Schemas

### monthly_results.csv

Spalten:
- month: YYYY-MM
- is_full_month: boolean
- net_profit_usdc: number
- trades: integer
- positive_days: integer
- negative_days: integer
- neutral_days: integer
- no_trade_days: integer
- best_day_usdc: number
- worst_day_usdc: number
- fees_usdc: number
- slippage_usdc: number
- max_drawdown_usdc: number

Regel:
Bester und schlechtester voller Monat duerfen nur aus is_full_month = true berechnet werden.

### strategy_breakdown.csv

Spalten:
- strategy_name
- phase_id
- phase_name
- trade_allowed: boolean
- trades: integer
- wins: integer
- losses: integer
- win_rate_pct: number
- gross_profit_usdc: number
- fees_usdc: number
- slippage_usdc: number
- net_profit_usdc: number
- usdc_per_day: number
- max_drawdown_usdc: number
- active_days: integer
- no_trade_days: integer

### optimizer_report.json

Pflichtfelder:
- run_id: string
- optimizer_started_at: ISO-datetime
- optimizer_finished_at: ISO-datetime
- selected_time_budget_minutes: integer|null
- actual_runtime_seconds: integer
- time_budget_reached: boolean
- time_budget_classification: function_test | smoke_test | candidate_search
- time_budget_status: ok | time_budget_too_short_for_candidate_search
- candidates_checked: integer
- valid_candidates_found: integer
- invalid_candidates: integer
- best_candidate_id: string|null
- best_candidate_reason: string|null
- ranking_method: string
- robustness_rules_applied: list[string]
- rejected_reasons_summary: object
- blindtest_used_for_optimization: false
- router_frozen_after_training: true
- dynamic_phase_switching_tested: boolean
- no_trade_quality_summary: object
- tradeflow_coverage_summary: object
- errors: list[string]

### market_phases.csv

Spalten:
- timestamp_start
- timestamp_end
- phase_id
- phase_name
- situation_id
- situation_name
- setup_id
- confidence: number
- data_available_until
- selected_strategy_family
- selected_strategy_variant
- trade_allowed: boolean
- adoption_allowed: boolean
- lookahead_safe: boolean

Regel:
lookahead_safe muss true sein. Sonst ist der Kandidat nicht uebernehmbar.
Wenn nur `phase_id` ohne `situation_id` dokumentiert wird, ist der Report fuer einen normalen uebernahmefaehigen Backtest unvollstaendig.

### phase_strategy_map.json

Pflichtfelder:
- run_id: string
- symbol: ETHUSDC
- created_at: ISO-datetime
- phases: list

Pflichtfelder je Phase:
- phase_id: string
- phase_name: string
- phase_description: string
- situations: list
- phase_trade_allowed_without_situation: false

Pflichtfelder je Situation:
- situation_id: string
- situation_name: string
- setup_id: string
- selected_strategy_family: string
- selected_strategy_variant: string|null
- selected_parameters: object
- trade_allowed: boolean
- adoption_allowed: boolean
- no_trade_reason: string|null
- training_days: integer
- training_trades: integer
- training_usdc_per_day: number
- training_drawdown_usdc: number
- min_confidence: number

Regel:
`phase_strategy_map.json` darf trotz Dateiname kein grobes Phase-zu-Strategie-Mapping als Handelsfreigabe darstellen.
Aktiv handelbar ist nur ein freigegebenes `situation_id`-Setup.

### phase_setup_performance.csv

Spalten:
- phase_id
- phase_name
- situation_id
- situation_name
- setup_id
- selected_strategy_family
- selected_strategy_variant
- trade_allowed
- adoption_allowed
- take_profit_pct
- stop_loss_pct
- trailing_stop_pct
- position_size_usdc
- training_days
- blind_days
- training_trades
- blind_trades
- training_usdc_per_day
- blind_usdc_per_day
- training_win_rate_pct
- blind_win_rate_pct
- max_drawdown_usdc
- fees_usdc
- slippage_usdc
- robustness_score

### runtime_config.json

Pflichtfelder:
- mode: idle | backtest | paper | testtrade | live | error
- active_run_id: string|null
- active_process: string|null
- active_report_dir: string|null
- active_progress_path: string|null
- final_summary_path: string|null
- runtime_consistency_status: consistent | inconsistent_runtime_state
- is_paused: boolean
- abort_requested: boolean
- last_action: string|null
- last_error: string|null
- updated_at: ISO-datetime
- ui_selected_time_budget_minutes: integer|null
- ui_selected_start_capital_usdc: number|null
- ui_selected_risk_profile: leicht | mittel | stark | null

runtime_config.json enthaelt keine Handelslogik.
runtime_config.json darf keine alten Run-Pfade als aktuell behalten, wenn eine neue `active_run_id` gestartet wurde.
Wenn `runtime_consistency_status=inconsistent_runtime_state` ist, duerfen Kandidatenuebernahme, Paper, Live und Testtrade nicht freigegeben werden.

### default_config.json

Pflichtfelder:
- symbol: ETHUSDC
- quote_asset: USDC
- default_start_capital_usdc: number
- default_timeframe: 1m
- default_fee_model: object
- default_slippage_model: object
- default_time_budget_minutes: integer
- allowed_modes: list[string]
- engine_version: string
- config_version: string
- report_version: string

default_config.json darf nicht automatisch durch Backtests ueberschrieben werden.

## Data-Quality-Schemas

### reports/data_quality/download_status.json

Pflichtfelder:
- generated_at: ISO-datetime
- symbol: ETHUSDC
- overall_status: current | outdated | missing | failed | validation_running | download_running
- blocking_backtest: boolean
- items: list
- total_items: integer
- completed_items: integer
- active_data_type: string|null
- overall_progress_pct: number

Pflichtfelder je item:
- data_name: string
- symbol: ETHUSDC
- data_type: string
- market_symbol: string
- role: trade_market | execution_rules | market_context | microstructure | derived_features
- required: boolean
- status: missing | present | current | outdated | failed | optional_missing | blocking_backtest
- storage_path: string
- last_download_at: ISO-datetime|null
- data_start: ISO-date|null
- data_end: ISO-date|null
- data_age_days: integer|null
- update_required: boolean
- progress_pct: number
- coverage_pct_of_1095_days: number|null
- usable_for_candidate_adoption: boolean|null
- diagnostic_only: boolean|null
- error: string|null

### reports/data_quality/*_quality.json

Pflichtfelder:
- generated_at: ISO-datetime
- symbol: ETHUSDC
- data_type: string
- storage_path: string
- valid: boolean
- blocking_backtest: boolean
- data_start: ISO-date|null
- data_end: ISO-date|null
- available_days: integer
- required_min_days: integer
- missing_intervals: list
- duplicate_rows: integer
- invalid_rows: integer
- warnings: list[string]
- errors: list[string]
- aligned_to_ethusdc: boolean|null
- lookahead_safe: boolean|null
- included_in_backtest: boolean
- coverage_pct_of_1095_days: number|null
- usable_for_candidate_adoption: boolean|null
- diagnostic_only: boolean|null
- positive_candidate_influence_allowed: boolean|null

Regel:
Wenn blocking_backtest true ist, darf kein vollstaendiger Backtest starten.
Fuer AggTrades, Trades und Tradeflow-Features muessen die Coverage- und Diagnostic-Felder gesetzt sein.
Bei zu geringer historischer Abdeckung gilt `diagnostic_only=true` und `positive_candidate_influence_allowed=false`.

## Download-Datenarten

Der Backtest unterscheidet zentrale Download- und Sammel-Datenarten.
Die ETHUSDC-Kernbasis bleibt immer vorhanden:

1. klines_1m
2. agg_trades
3. trades
4. book_ticker
5. orderbook_snapshots
6. exchange_info

Zusaetzliche professionelle Datenarten:

7. fee_reference
8. btc_usdc_klines_1m
9. ethbtc_klines_1m
10. derived_timeframes
11. market_context_features
12. microstructure_features

Diese Datenarten bilden die erlaubte externe und abgeleitete Datenbasis fuer den ETHUSDC-Backtest.

### Nutzung im Backtest

- klines_1m: Pflicht fuer jeden Backtest.
- exchange_info: Pflicht fuer jeden Backtest, weil Binance-Regeln benoetigt werden.
- agg_trades: fuer Tradeflow, Volumenverhalten und aggressiven Kauf-/Verkaufsdruck.
- trades: fuer feinere Tradeanalyse, falls verfuegbar und benoetigt.
- book_ticker: fuer Spread, Bid/Ask und bessere Slippage-Nahe.
- orderbook_snapshots: fuer Orderbuchtiefe, Liquiditaet und Imbalance.
- fee_reference: fuer echtes oder validiertes Fee-Modell.
- btc_usdc_klines_1m: bevorzugter BTC-Spot-Kontext.
- ethbtc_klines_1m: relative ETH-Staerke gegen BTC.
- derived_timeframes: aus 1m-Daten berechnete 5m/15m/30m/1h/1d/7d/14d/30d-Kontexte.
- market_context_features: BTC-/ETHBTC-Alignment, Risk-On/Risk-Off, Kontextblocker.
- microstructure_features: Spread, Taker-Druck, Orderbuch-Imbalance, Slippage-Naehe.

### Tradeflow-/Taker-Abdeckung

AggTrades, Trades und daraus abgeleitete Tradeflow-/Taker-Features sind nur dann vollwertige Entscheidungsfeatures, wenn ihre historische Abdeckung fuer das 1095-Tage-Fenster fachlich ausreichend ist.
Eine Abdeckung von nur wenigen Tagen oder wenigen Prozent ist fuer einen professionellen 3-Jahres-Backtest zu wenig.
Eine Abdeckung wie aktuell ca. 0,61 Prozent der 1095-Tage-Feature-Zeilen reicht nicht fuer uebernahmefaehige Tradeflow-Signale.

Pflicht:

- der Downloader versucht, historische AggTrades/Trades deutlich tiefer nachzuladen, soweit Binance das sinnvoll erlaubt
- wenn AggTrades/Trades nur wenige Tage abdecken, werden Tradeflow-/Taker-Features nur optional oder diagnostisch genutzt
- solche Features duerfen keinen uebernahmefaehigen Kandidaten positiv beeinflussen, solange ihre Abdeckung nicht ausreichend ist
- ein Kandidat darf nicht gewinnen, weil Tradeflow nur in einem kleinen guenstigen Teilfenster verfuegbar war
- fehlender Tradeflow darf nicht als positive Bestaetigung oder stiller Nullwert behandelt werden

Reports muessen je Tradeflow-Datenquelle zeigen:

- Abdeckung Prozent gegen 1095 Tage
- verfuegbare Tage
- benoetigte Tage
- verwendbar Ja/Nein
- `diagnostic_only` Ja/Nein
- ob ein Setup diese Features fuer positive Freigabe oder Ranking genutzt hat

Wenn die Abdeckung nicht ausreicht:

```text
tradeflow_usable=false
tradeflow_diagnostic_only=true
candidate_eligible_for_adoption=false, falls der Kandidat positiv von Tradeflow abhaengt
```

### Historisch ladbar vs. live sammelbar

Nicht jede Datenart ist gleich gut fuer 3 Jahre historisch verfuegbar.

Regel:
- Wenn eine Datenart fuer 3 Jahre historisch ladbar ist, wird sie fuer das komplette 3-Jahres-Fenster geladen.
- Wenn eine Datenart nicht vollstaendig historisch ladbar ist, wird sie ab Projektstart live gesammelt.
- Solange live gesammelte Daten nicht ausreichend vorhanden sind, werden sie im normalen Backtest nicht genutzt.
- Die UI muss trotzdem anzeigen, wie viel Prozent der benoetigten Mindestdaten bereits vorhanden sind.
- Wenn 100 Prozent erreicht und die Daten validiert sind, darf der normale Backtest diese Daten einbinden und weiter fortlaufend sammeln.
- Historische Kontext-Klines fuer BTCUSDC/ETHBTC werden wie ETHUSDC-Klines inkrementell aktualisiert.
- Abgeleitete Features werden nach erfolgreicher Datenfreigabe neu gebaut oder aktualisiert.

### Fortschritt bei live gesammelten Daten

Beispiel:
- orderbook_snapshots = 0 Prozent, wenn noch keine verwertbare Mindesthistorie vorhanden ist.
- orderbook_snapshots = 1 Prozent, wenn erste verwertbare Daten gesammelt wurden.
- orderbook_snapshots = 100 Prozent, wenn die definierte Mindestmenge erreicht und validiert ist.

Wichtig:
100 Prozent bedeutet:
- genug Daten fuer Einbindung in den Backtest vorhanden
- Datenqualitaet gueltig
- Backtest darf diese Daten nutzen
- Sammlung laeuft trotzdem weiter, damit die Datenbasis mit der Zeit besser wird




## Automatische Datenpruefung vor jedem Backtest

WICHTIG:
Der Button:

```text
Backtest starten
```

startet niemals sofort direkt den eigentlichen Optimierungs- oder Trainingslauf.

Vor JEDEM Backtest MUSS automatisch ein kompletter Datencheck ausgefuehrt werden.

## Pflicht-Ablauf beim Start eines Backtests

Sobald der Nutzer auf:

```text
Backtest starten
```

drueckt, MUSS automatisch folgende Reihenfolge ausgefuehrt werden:

1. Pflichtdaten pruefen
2. Fehlende Daten erkennen
3. Datenalter pruefen
4. Daten aktualisieren wenn aelter als 7 Tage
5. Fehlende Daten herunterladen
6. Daten validieren
7. Downloadstatus aktualisieren
8. Datenqualitaetspruefung durchfuehren
9. Erst DANACH eigentlichen Backtest starten

## Wichtige Regel

Der Nutzer muss NICHT vorher manuell:

```text
Daten pruefen / aktualisieren
```

druecken.

Der Backtest fuehrt die komplette Datenpruefung IMMER automatisch selbst aus.

## Bedeutung der beiden Buttons

### Daten pruefen / aktualisieren

Dieser Button ist nur ein manueller Vorabcheck.

Er darf:
- Downloads starten
- Daten aktualisieren
- Validierung anzeigen
- Fehler anzeigen
- Downloadstatus aktualisieren

Aber:
Er startet KEINEN echten Backtest.

### Backtest starten

Dieser Button fuehrt IMMER automatisch aus:

```text
Datencheck
-> Download/Aktualisierung
-> Validierung
-> Qualitaetspruefung
-> erst danach Backtest
```

## Blockierende Fehler

Wenn Pflichtdaten fehlen oder ungueltig sind:

- Backtest darf NICHT starten
- Optimierung darf NICHT starten
- Blindtest darf NICHT starten
- UI zeigt klaren blockierenden Fehler
- Warnsysteme muessen aktualisiert werden

## Pflichtdaten fuer den normalen Backtest-Start

Der normale Backtest-Start ist der Lauf, der spaeter einen uebernehmbaren Kandidaten erzeugen darf.

Fuer diesen normalen Backtest gilt:

- alle Datenarten des zentralen Datenkatalogs muessen entsprechend ihrer Rolle geprueft werden
- alle Kern-Pflichtdaten muessen den Status `current` haben
- alle Kern-Pflichtdaten muessen validiert sein
- alle Kern-Pflichtdaten muessen 100 Prozent ihres definierten Sollzustands erreicht haben
- Pflicht-Kontextdaten muessen bereit sein, wenn sie fuer einen uebernehmbaren Kandidaten aktiviert sind
- Live-Zusatzdaten muessen nicht 100 Prozent haben, um den Backtest zu starten
- Live-Zusatzdaten duerfen erst verwendet werden, wenn sie 100 Prozent erreicht haben und `included_in_backtest=true` sind
- erst danach darf Training, Optimierung oder Blindtest starten

Die ETHUSDC-Kerndaten, die immer geprueft und angezeigt werden, sind:

1. klines_1m
2. agg_trades
3. trades
4. book_ticker
5. orderbook_snapshots
6. exchange_info

Wichtig:
Ein Lauf ohne vollstaendige Kern-Pflichtdaten darf hoechstens ein technischer Smoke-/Debug-Lauf sein.
Ein normaler Lauf ohne vollstaendige Live-Zusatzdaten ist erlaubt, wenn diese Daten nicht verwendet werden und im Report als nicht eingebunden dokumentiert sind.
BTCUSDC/ETHBTC-Kontextdaten, Gebuehren-/Slippage-Referenzen und abgeleitete Feature-Dateien werden zusaetzlich geprueft, dokumentiert und je nach Freigabestatus verwendet.

## Definition von 100 Prozent je Datenart

100 Prozent bedeutet nicht bei jeder Datenart automatisch dasselbe.

Regel:
- Fuer historisch ladbare Daten bedeutet 100 Prozent: benoetigter Zeitraum vorhanden, validiert, nicht aelter als 7 Tage.
- Fuer live gesammelte Daten bedeutet 100 Prozent: definierte Mindestmenge erreicht, validiert, aktuell und fuer die vorgesehene Nutzung freigegeben.

Beispiel:
- klines_1m: 1095 vollstaendige UTC-Kalendertage fuer das 3-Jahres-Fenster.
- agg_trades: definierte API-Historie, aktuell mindestens 7 Tage, validiert und aktuell.
- trades: aktueller Recent-Trades-Snapshot bzw. definierte Mindestmenge, validiert und aktuell.
- exchange_info: aktuelle Binance-Regeln, nicht aelter als 7 Tage.
- orderbook_snapshots: definierte Mindesthistorie fuer die geplante Nutzung, validiert und aktuell.

Wenn eine Datenart noch nicht 100 Prozent erreicht hat:

- Kern-Pflichtdaten blockieren den normalen uebernehmbaren Backtest
- Live-Zusatzdaten blockieren den Start nicht, werden aber nicht verwendet
- UI zeigt `wird gesammelt` oder `download_running`
- UI zeigt Fortschritt 0 bis 100 Prozent
- UI zeigt `aktuell nicht bereit`
- System laedt oder sammelt weiter

## Live gesammelte Daten

Besonders:
- book_ticker
- orderbook_snapshots

koennen am Anfang noch nicht fuer ein komplettes 3-Jahres-Fenster historisch vorhanden sein.

Regel:
- Sie bleiben trotzdem Teil der ETHUSDC-Kerndatenanzeige.
- Sie bekommen eigene Mindestanforderungen.
- Solange diese Mindestanforderungen nicht erreicht sind, werden sie nicht in den Backtest aufgenommen.
- Der normale Backtest darf trotzdem starten, wenn die Kern-Pflichtdaten bereit sind.
- Der Report muss dokumentieren, dass diese Live-Zusatzdaten geprueft, aber nicht aktiv verwendet wurden.

Sobald genug Daten vorhanden und validiert sind:
- duerfen sie in normale Backtests eingebunden werden
- muessen sie im Report als aktiv genutzte Datenquelle dokumentiert werden


## Paralleler Download- und Aktualisierungsablauf

Beim Klick auf `Backtest starten` werden fehlende oder veraltete Datenarten parallel vorbereitet.

Pflicht:
- alle fehlenden Datenarten duerfen gleichzeitig heruntergeladen werden
- alle veralteten Datenarten duerfen gleichzeitig aktualisiert werden
- alle Live-Sammelprozesse duerfen gleichzeitig laufen
- UI zeigt den Fortschritt jeder Datenart separat
- Backtest wartet, bis alle Pflichtdaten `current` und validiert sind

Der eigentliche Backtest darf nicht starten, solange eine Kern-Pflichtdatenart einen dieser Status besitzt:

- missing
- outdated
- download_running
- validation_running
- failed
- blocking_backtest

## Phase- und Situation-Erkennungs-Schema

Marktphase und konkrete Situation duerfen nicht implizit oder versteckt entschieden werden.

Jede Erkennung muss mindestens dokumentieren:

- phase_id
- phase_name
- situation_id
- situation_name
- setup_id
- timestamp_start
- timestamp_end
- verwendete Eingabedaten
- wichtigste Features
- confidence
- selected_strategy_family
- selected_strategy_variant
- trade_allowed
- no_trade_reason
- lookahead_safe

Erlaubte Eingabequellen fuer Phasenerkennung:

- klines_1m
- agg_trades
- trades
- book_ticker
- orderbook_snapshots
- daraus erzeugte validierte Features

## Vor-Backtest-Datenpflicht

Vor jedem Backtest gilt:
- alle bekannten Datenarten werden im Datenkatalog geprueft
- fehlende ladbare Daten werden heruntergeladen
- vorhandene Daten werden auf Vollstaendigkeit, Validitaet und Alter geprueft
- Daten, die aelter als der Aktualitaetsgrenzwert sind, Standard `7 Tage`, werden vor dem Backtest aktualisiert
- Pflichtdaten muessen `current`, validiert, vollstaendig und `included_in_backtest=true` sein
- erst danach darf der eigentliche Trainings-/Backtestlauf starten

Der Backtest muss alle vorhandenen, validierten, aktuellen und freigegebenen Daten nutzen, wenn sie fachlich sinnvoll sind.
Das umfasst insbesondere ETHUSDC 1m Klines, Multi-Timeframe-Features, BTCUSDC-Kontext, ETHBTC-Kontext, Binance-Regeln, Fees, Slippage und ausreichend abgedeckte Tradeflow-/Microstructure-Daten.

Maximaldaten-Regel:
- Der normale UI-Backtest ruft vor dem Start den Datenrefresh mit Aktualitaetsgrenzwert 7 Tage auf.
- Alles, was aus den bekannten Quellen technisch ladbar ist, wird heruntergeladen oder aktualisiert, sofern es fehlt oder veraltet ist.
- Live-only Daten, die nicht historisch vollstaendig nachladbar sind, werden nicht kuenstlich aufgefuellt. Sie werden weiter gesammelt und erst ab Mindesthistorie verwendet.
- Features, die aus vorhandenen Rohdaten berechnet werden koennen, muessen beim Feature-Bau erzeugt und mit Qualitaetsartefakt dokumentiert werden.
- Solche erzeugten Feature-Artefakte werden in `download_status.json`, `data_inputs.json`, `context_alignment_report.json` und `feature_build_report.json` sichtbar.
- Grosse doppelte Rohdaten- oder Feature-Kopien sind nicht Ziel; entscheidend ist, dass das verwendete Feature-Set reproduzierbar, lookahead-sicher und im Report belegbar ist.
- Wenn eine Datenart fachlich wertlos, unreif oder nicht ausreichend abgedeckt ist, bleibt sie `not_included` oder `diagnostic_only` und darf den Kandidaten nicht verbessern.

Live-/Snapshot-Daten:
- werden gesammelt, sobald der Bot laeuft
- werden vor dem Backtest geprueft
- werden nur dann im Backtest verwendet, wenn ihre Historie und Qualitaet fuer das jeweilige Feature sinnvoll ausreichend sind
- duerfen bei kurzer Historie, z. B. 10 Tagen, `diagnostic_only` oder `not_included` bleiben
- duerfen keinen Kandidaten positiv uebernahmefaehig machen, solange ihre Abdeckung nicht ausreichend ist

Wenn Daten nicht verwendet werden, muss der Report ausweisen:
- `used`
- `diagnostic_only`
- `not_included`
- Abdeckung und Grund
- ob der Kandidat von diesen Daten profitiert haette

## Breiten- und Wiedererkennungspruefung

Der Backtest muss am Ende nicht nur Gesamtprofit, USDC/Tag und Clusteranzahl melden.
Er muss pruefen, ob die gelernte Struktur dem Ziel eines adaptiven Situation-Routers entspricht.

Pflichtfelder oder Pflichtauswertung in bestehenden Reports:
- erkannte Cluster/Situationen
- im Training aktive Cluster
- aktive Cluster-Tage je Cluster
- aktive Trade-Tage je Cluster
- Trainings-Trades je Cluster
- USDC pro gesamtem Trainingstag
- USDC pro aktivem Cluster-Tag
- USDC pro Trade
- handelbare Cluster
- bewusst blockierte/no_trade Cluster
- No-Trade-Gruende und Blocker
- handelbare Strategiefamilien
- Blindtest-Wiedererkennung je Cluster
- Router-Trade-Signale je Cluster
- Engine-Entry-Attempts, Executions und Rejections je Cluster
- echte Blindtest-Trades je Cluster
- Profit/Verlust je Cluster im Blindtest

Eine hohe Clusteranzahl ist kein Erfolg, wenn daraus keine breite handelbare Landschaft entsteht.
Ein Lauf muss ausdruecklich ausweisen, ob er:
- eine breite robuste Situation-Setup-Landschaft gelernt hat
- oder weiterhin nur wenige seltene Momentum-Setups findet
- oder zwar viele Signale erzeugt, aber durch Engine-/Kapital-/MinNotional-Regeln blockiert wird
- oder im Blindtest handelt, aber nach Fees, Slippage und Verlustverteilung keine Edge behaelt

Wenn die Breite nicht erreicht wird, muss der Report den naechsten konkreten Engpass benennen:
- Clusterbildung nicht handelsrelevant genug
- Strategiezuordnung zu eng
- Entry-Logik zu streng oder zu schwach
- Exit-/TP-/SL-/Trail-/Hold-Suche ungeeignet
- Activity-Floor falsch oder zu grob
- Router erkennt Situationen, aber es gibt kein freigegebenes Setup
- Engine blockiert Signale wegen Kapital, MinNotional, Fees, Slippage oder Positionstatus
- Kostenstruktur frisst die Trainings-Edge im Blindtest auf

Verboten:
- zukuenftige Candles
- zukuenftige Trades
- spaetere Tagesergebnisse
- Blindtest-Ergebnisse zur Phasenverbesserung

## Router- und Setupwechsel-Regel

Wenn mehrere Phasen, Situationen oder Strategievarianten gleichzeitig moeglich erscheinen, muss der Backtest eine feste Router-Entscheidung treffen.

Pflichtlogik:
1. Situation mit hoechster zulaessiger Confidence innerhalb der aktuellen Phase pruefen.
2. Mindestkonfidenz fuer `situation_id` und Setup einhalten.
3. Wechsel-Cooldown einhalten.
4. Hysterese gegen Hin-und-her-Wechsel anwenden.
5. Bei Unsicherheit `unknown_market` verwenden.
6. Bei negativem Erwartungswert `cost_reduction_no_trade` verwenden.
7. Wenn das exakte Situation-Setup nicht freigegeben ist, `no_trade` verwenden.

Jeder Wechsel muss in `strategy_switches.csv` oder `router_decisions.csv` mit `phase_id`, `situation_id`, `setup_id`, Strategiefamilie, Strategievariante und Grund dokumentiert werden.

## Kandidatenbewertung und Ranking

Der beste Kandidat ist nicht automatisch der mit dem hoechsten USDC/Tag-Wert.

Vor dem Ranking gilt immer:
- alle verpflichtenden Kern-, Kontext-, Referenz- und Feature-Grundlagen sind entsprechend ihrer Rolle freigegeben
- das 1095-Tage-Fenster ist vollstaendig
- der 365-Tage-Blindtest ist vollstaendig
- alle Reports sind vorhanden und nicht nur Platzhalter
- keine Lookahead-Verletzung liegt vor
- keine Kapitalverletzung liegt vor
- kein Smoke-/Debug-Lauf darf einen uebernehmbaren Kandidaten erzeugen
- die Mindestaktivitaet ist erreicht
- die Strategie hat eine erklaerte Marktchance genutzt

Das Ranking muss zwei Dinge gleichzeitig ausbalancieren:
1. Robustheit
2. ausreichende Handelsaktivitaet

Empfohlene Prioritaet:
1. keine harten Blocker
2. Mindestaktivitaet erreicht
3. kontrollierter Drawdown
4. stabiler Profit-Faktor
5. ausreichend viele Trades
6. positive Monats-/Tagesverteilung
7. sinnvolle No-Trade-Nutzung
8. Gebuehren- und Slippage-Resistenz
9. USDC/Tag

Ein Kandidat mit fast null Trades darf nicht gegen einen real aktiven Kandidaten gewinnen, nur weil er minimal weniger Risiko zeigt.
Wenn zwei Kandidaten aehnlich robust sind, gewinnt der aktivere Kandidat mit erklaerbarer Edge.

Ein Kandidat wird zuerst auf harte Blocker geprueft.

Harte Blocker:
- Blindtest nicht 365 Tage
- days_sum_check != 365
- Kapitalverletzung
- fehlende Binance-Regeln
- fehlende Gebuehren
- fehlende Slippage
- Datenqualitaet ungueltig
- Lookahead-Verletzung
- Pflichtreports fehlen
- verpflichtende Kern-, Kontext-, Referenz- oder Feature-Grundlagen fuer den normalen Backtest nicht bereit
- Report-Dateien enthalten nur Platzhalter oder leere Pflichtwerte
- Aktivitaetsfloor nicht erreicht
- keine erklaerbare Edge-Hypothese vorhanden

Danach wird sortiert nach Robustheit.

Empfohlene Prioritaet:
1. keine harten Blocker
2. kontrollierter Drawdown
3. stabiler Profit-Faktor
4. ausreichend viele Trades
5. positive Monats-/Tagesverteilung
6. sinnvolle No-Trade-Nutzung
7. Gebuehren- und Slippage-Resistenz
8. USDC/Tag

Regel:
Ein Kandidat mit etwas weniger USDC/Tag darf gewinnen, wenn er deutlich stabiler und robuster ist.

## Overfitting-Schutz

Ein Kandidat darf nicht nur durch einzelne extreme Tage oder wenige Sonderphasen gewinnen.

Pflicht:
- Profit muss ueber mehrere Monate verteilt sein
- mindestens 3 profitable volle Monate sind erforderlich
- kein einzelner Tag darf mehr als 40 Prozent des Gesamtprofits erzeugen
- Kandidaten mit instabiler Monatsverteilung muessen im Ranking abgewertet werden
- seltene Glueckssituationen duerfen keinen uebernehmbaren Kandidaten erzeugen

Wenn diese Stabilitaetsregeln verletzt werden:
- `candidate_eligible_for_adoption = false`
- `optimizer_report.json` dokumentiert den Ablehnungsgrund
- `top_blindtest_candidates.csv` zeigt die verletzte Stabilitaetsregel

## Edge-Erklaerung

Ein normaler Kandidat muss erklaeren, warum er ueberhaupt Geld verdient.

Pflicht:
- jede Entscheidung muss auf eine erkennbare Marktidee zurueckfuehrbar sein
- der Report muss den wichtigsten Grund fuer den Gewinn dokumentieren
- die UI soll sichtbar machen, welche Edge-Hypothese gewonnen hat

Beispiele fuer zugelassene Edge-Hypothesen:
- Trendfortsetzung nach aggressivem Kaufdruck
- Mean-Reversion nach Spread-Ausweitung
- Reversal nach Panikverkauf
- Momentum nach klarer Imbalance
- Liquiditaetsluecke mit anschliessender Rueckkehr

Wenn kein klarer Edge beschrieben werden kann, ist das Ergebnis nur ein rechnerischer Gewinner, aber kein belastbarer Kandidat.

## Mindestinhalt der Reports

Reports duerfen nicht nur formal existieren.
Sie muessen echte Inhalte enthalten.

Pflichten:
- `monthly_results.csv` darf bei blind_days = 365 nicht leer sein.
- `daily_results.csv` muss genau 365 Zeilen oder 365 Kalendertage enthalten.
- `phase_performance.csv` muss jede im Blindtest erkannte Phase enthalten und darf nicht als Ersatz fuer Situation-Cluster-Bewertung dienen.
- `strategy_breakdown.csv` muss jede genutzte Strategiefamilie und Strategievariante enthalten.
- `market_phases.csv` muss alle Blindtest-Zeitraeume ohne Luecken oder Ueberlappungen abdecken.
- `phase_setups.json` muss fuer jede handelbare oder blockierte Situation ein vollstaendiges Situation-Setup oder `no_trade` enthalten; reine Phase-Setups ohne `situation_id` reichen nicht.
- `router/router.json` muss das eingefrorene Mapping aus `situation_id` zu Situation-Setup oder `no_trade` enthalten.
- `router_decisions.csv` muss jede Blindtest-Entscheidung mit `phase_id`, `situation_id`, `setup_id`, Strategiefamilie, Strategievariante, Trade/No-Trade und Grund enthalten.
- `optimizer_report.json` muss dokumentieren, warum der beste Kandidat und der finale Router ausgewaehlt oder abgelehnt wurden.
- `top_training_candidates.csv` muss die besten Trainingskandidaten inklusive Strategie-Familie, Strategievariante, Phase, Situation, TP, SL, Trail, Hold, Cooldown, Trades, Profit, Fees, Slippage und Ablehnungsgrund enthalten.
- `top_blindtest_candidates.csv` muss die im Blindtest geprueften finalen Kandidaten bzw. den finalen Situation-Router inklusive Profit, Trades, Drawdown, Aktivitaetsfloor und Uebernahmeentscheidung enthalten.
- `candidate_config.json` darf nur geschrieben werden, wenn der Kandidat alle harten Blocker bestanden hat.

Wenn ein Pflichtreport leer, unvollstaendig oder nur Platzhalter ist:

- Backtest gilt als ungueltig
- Kandidat nicht uebernehmbar
- UI zeigt blockierenden Fehler

## Wenn kein Kandidat gefunden wird

Wenn kein uebernehmbarer Kandidat entsteht, darf der Report nicht nur `keine Edge` sagen.
Er muss konkret ausweisen:
- wie gross der Suchraum war
- welche Strategie-Familien getestet wurden
- welche Familien gar keine Trades erzeugten
- welche Familien Trades erzeugten, aber nach Fees/Slippage negativ waren
- ob Entry-Trigger zu eng oder zu breit waren
- ob TP/SL/Hold/Trail unguenstig gekoppelt waren
- ob `no_trade` nur nach negativer Trainingsbewertung gesetzt wurde
- ob Multi-Timeframe-Filter Signale blockiert haben
- welche naechste technische Erweiterung fehlt

