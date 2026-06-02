# 01_TRAINING_ADAPTIVES_MARKTMODELL_UND_STRATEGIE_ROUTER.md

## Verbindlicher Zweck

Diese Datei ist die fachliche Wahrheit fuer das adaptive Marktmodell.
`00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md` bleibt der oberste Projektanker.
`02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md` beschreibt die technische Backtest-Umsetzung.

Wenn diese Datei und der Code voneinander abweichen, wird der Code angepasst.
Diese Datei darf nicht nachtraeglich an falsches Code-Verhalten angepasst werden.

## Nicht-Ziele

Das Ziel ist nicht:

- eine einzelne perfekte Strategie zu finden
- eine globale Gewinnerstrategie fuer alle Marktphasen zu erzwingen
- dauerhaft dieselbe Strategie zu handeln
- historische Sonderfaelle auswendig zu lernen
- durch Nicht-Handeln ein scheinbar gutes Ergebnis zu erzeugen
- den besten Verlierer zu handeln

## Ziel des Systems

Das Ziel ist ein adaptives lernendes Marktmodell mit intelligentem Strategie-Router.

Das Training ist der Kern des Bots.
Es ist nicht ein vorgeschalteter Parameter-Suchlauf fuer eine einzelne Strategie, sondern der eigentliche Lernprozess.

Ein kurzer oder technisch abgeschlossener Lauf ist noch kein Beweis fuer ein readme-kompatibles Training.
Ein Lauf gilt fachlich erst dann als Zielzustand, wenn die Phase-Discovery, die Situation-Clusterbildung, die per-Cluster-Optimierung, das Router-Freeze und der anschliessende Blindtest wirklich aus dem Trainingsfenster heraus gelernt wurden.

Zeitbudgets wie 60, 120, 180, 360 oder 720 Minuten aendern diese fachliche Aufgabe nicht.
Sie begrenzen nur die maximal erlaubte Laufzeit des Optimizers.
Sie duerfen nicht bedeuten, dass der Bot absichtlich weniger Daten, weniger Features, weniger Marktphasen, weniger Situationen, weniger Strategiefamilien oder einen kleineren Router-/Setup-Suchraum verwendet.
Auch ein 60-Minuten-Lauf muss den vollen fachlichen Anspruch verfolgen und den bestmoeglichen Stand innerhalb dieser Zeit suchen.
Wenn diese Zeit nicht reicht, muss der Lauf das offen als unvollstaendige oder nicht belastbare Optimierung berichten, statt so zu tun, als sei das Zielmodell vollstaendig gelernt.

Aus den 730 Trainingstagen muss der Bot selbst ableiten:

- welche Marktphasen existieren
- wie viele Marktphasen existieren
- welche Unterphasen und Situation-Cluster existieren
- welche Phase oder Situation handelbar ist
- welche Phase oder Situation nicht handelbar ist
- welche Strategie-Familie je Phase/Situation sinnvoll ist
- welche Parameter je Phase/Situation optimal sind
- wann ein Setup nur diagnostisch interessant, aber nicht handelbar ist

Die Anzahl der Phasen ist nicht fest.
Es duerfen wenige oder viele Phasen/Situationen entstehen.
Bis zu 100 gelernte Phasen/Situationen pro Backtest-Lauf sind als Obergrenze und gedanklicher Rahmen erlaubt, aber nicht erzwungen.
10, 20, 30, 50 oder 70 koennen korrekt sein, wenn die Daten genau diese Trennung rechtfertigen.
Der Bot darf nicht kuenstlich 100 Phasen erzeugen und darf nicht auf 3 bis 5 grobe Endklassen begrenzt werden.
Die Phasen entstehen datengetrieben aus dem konkreten Trainingsfenster.
Sie duerfen nicht manuell fest verdrahtet, nicht als fixe globale Liste erzwungen und nicht aus dem Blindtest abgeleitet werden.

Performance wird fachlich als adaptive Marktreaktion definiert.
Der Bot performt gut, wenn er zur aktuellen Marktphase und konkreten Situation die passende gelernte Reaktion waehlt:
- handeln mit passendem Setup, wenn eine robuste Netto-Edge vorliegt
- defensiver handeln, wenn Risiko, Volatilitaet, Kosten oder Unsicherheit steigen
- bewusst `no_trade`, wenn keine belastbare Edge vorhanden ist
- Verluste begrenzen, statt eine falsche Phase weiter aggressiv zu handeln
- Gewinnphasen nutzen, ohne sie durch zu fruehe Exits, zu kleine Bewegung gegen Kosten oder Overtrading zu zerstoeren

Nicht jede Phase muss profitabel sein.
Pflicht ist, dass der Router nachweisbar lernt, welche Phasen handelbar sind, welche Phasen teuer oder gefaehrlich sind und welche Reaktion pro Situation die beste erwartete Netto-Entscheidung liefert.

Der Bot soll lernen:

- wann gehandelt werden darf
- wann nicht gehandelt werden darf
- wann aggressiver gehandelt werden darf
- wann defensiver gehandelt werden muss
- welche Strategie in welcher Marktphase funktioniert
- welche konkrete Situation innerhalb einer Marktphase handelbar ist
- welche Situationen wegen Fees, Slippage, Drawdown oder fehlender Edge blockiert werden muessen

Die Aggression wird vom Nutzer beim Backtest-Start als Profil vorgegeben:

- `leicht`: konservativer Einsatz, laengere Cooldowns, strengere Kosten-/Friction-Anforderung
- `mittel`: Standardprofil
- `stark`: kuerzere Cooldowns und aggressivere Kandidatensuche

Das Training darf diese Profile nutzen, um mehr oder weniger aktiv zu suchen und zu handeln.
Die Kapitalgrenze bleibt immer hart: Auch `stark` darf niemals mehr Kapital einsetzen als vorhanden ist.

Der Bot soll nicht denken:

```text
Eine Strategie hat gewonnen.
```

Sondern:

```text
In Marktphase X und Situation Y funktionierte Strategie Z robust.
In Marktphase A und Situation B ist no_trade korrekt.
```

## Trainings- und Blindtest-Fenster

Der Bot analysiert 3 Jahre historische Daten:

- 730 Tage Training, Research und Optimierung
- danach 365 Tage Blindtest

Diese 3 Jahre sind der Mindeststandard, nicht die Obergrenze.
Wenn der Bot im Blindtest keine robuste Netto-Performance erreicht oder wenn die Marktregimes im vorhandenen Fenster nicht breit genug sind, muss mehr Historie heruntergeladen, validiert und verwendet werden.
Ziel ist nicht ein guter Spezialfall, sondern ein Router, der auch nach dem Blindtest in neuen Marktbedingungen stabil bleibt.

Erweiterungsregel:

- Mindestfenster: 3 Jahre
- Ziel bei nicht robuster Blindtest-Performance: mindestens 5 Jahre oder alle sinnvoll verfuegbaren Binance-Historien
- Training bleibt strikt vor dem Blindtest
- die letzten 365 Tage bleiben Blindtest, solange kein anderes Fenster bewusst definiert wird
- zusaetzliche Jahre dienen dazu, mehr Marktregimes und Stressphasen im Training zu sehen

Die 730 Trainingstage dienen dazu:

- Marktbewegungen zu analysieren
- starke und schwache Marktphasen zu erkennen
- Bewegungsqualitaet zu bewerten
- Aktivitaet je Marktphase zu lernen
- Kostenstrukturen zu verstehen
- robuste Regimes und Situation-Cluster zu finden
- schlechte Regimes und Situationen zu blockieren
- Strategien je Marktphase zu bewerten
- einen eingefrorenen Strategie-Router aufzubauen

Ein fachlich guter Lauf darf nicht nur melden, dass Cluster existieren.
Er muss zeigen, ob aus diesen Clustern eine breite, robuste und wiederkehrende Situation-Setup-Landschaft entstanden ist.

Pflichtbewertung je Lauf:
- Wie viele Situation-Cluster wurden erkannt?
- Wie viele Cluster waren im Training aktiv?
- Wie viele Cluster hatten genug aktive Situationstage?
- Wie viele Cluster hatten genug Trades?
- Wie viele Cluster hatten positive Netto-Edge in ihrem aktiven Fenster?
- Wie viele Cluster wurden bewusst `no_trade`?
- Wie viele Cluster bekamen ein handelbares lokales Setup?
- Welche Strategiefamilien wurden handelbar?
- Waren mehrere Familien handelbar oder nur eine?
- Wie oft wurden handelbare Cluster im Blindtest wiedererkannt?
- Wie viele Router-Trade-Signale wurden von der Engine ausgefuehrt?
- Welche Engine-Rejections blockierten Signale?
- Ist `no_trade` Schutzentscheidung oder Modellluecke?

Ein Lauf ist fachlich nicht am Ziel, wenn zwar viele Cluster existieren, aber nur wenige seltene Momentum-Setups handelbar sind.
Insbesondere ist es kein ausreichendes Zielbild, wenn nur wenige `weekly_momentum`-Cluster handeln und die uebrigen Strategiefamilien keine wiedererkennbare, robuste Edge liefern.

Der Blindtest prueft danach nur:

- ob der Router wirklich funktioniert
- ob Strategiewechsel sinnvoll sind
- ob Regime-Erkennung robust ist
- ob Netto-Edge nach Fees und Slippage uebrig bleibt
- ob das gelernte Modell auf unbekannten Daten profitabel bleibt
- ob Verlustphasen erkannt, begrenzt oder gemieden werden
- ob Gewinnphasen mit dem passenden Setup genutzt werden
- ob `no_trade` eine begruendete Schutzentscheidung ist und nicht nur fehlende Aktivitaet
- ob die Reaktion je Phase/Situation nachvollziehbar zum gelernten Trainingsplan passt

Im Blindtest ist verboten:

- Nachlernen
- neue Features
- neue Strategien
- neue Optimizer-Regeln
- Anpassung anhand von Blindtest-Ergebnissen

Der Blindtest darf nur pruefen, ob der im Training eingefrorene Router die aktuelle Phase/Situation erkennt und das zugehoerige gelernte Setup ausfuehrt.
Er darf keine neue Phase bilden, keine Parameter nachziehen und keine Strategie wegen Blindtest-Ergebnissen austauschen.

## Datenquellen

Alle vorhandenen, validierten und fuer den Backtest freigegebenen Datenarten muessen fuer das Training verwendet werden.
Der normale Backtest darf nicht absichtlich mit weniger Daten oder weniger Features arbeiten, nur weil einzelne optionale Quellen noch nicht reif sind.
Er muss das Maximum aus den Daten nutzen, die technisch ladbar, aktuell, validiert, lookahead-sicher und fuer ihre Rolle freigegeben sind.

Automatische Datenregel:
- Historisch ladbare Rohdaten werden vor dem Backtest geprueft und bei Alter groesser/gleich 7 Tage aktualisiert.
- Fehlende historisch ladbare Rohdaten werden heruntergeladen, soweit die offizielle Datenquelle sie bereitstellt.
- Live-only Daten wie BookTicker und Orderbuch-Snapshots werden gesammelt, solange der Bot laeuft, aber erst nach erreichter Mindesthistorie als Backtest-Eingang freigegeben.
- Abgeleitete Features werden aus den aktuellen Rohdaten erzeugt und als Feature-Artefakt/Qualitaetsartefakt dokumentiert.
- Ein abgeleitetes Feature darf nur `included_in_backtest=true` sein, wenn es fuer das verwendete Backtest-Fenster erzeugt wurde, seine Mindestabdeckung erreicht und keine Lookahead-Verletzung vorliegt.
- Fehlende, unreife oder diagnostische Daten duerfen nie als positive Bestaetigung fuer einen Kandidaten wirken.

Kernpflichtdaten:

- ETHUSDC 1m Klines
- AggTrades
- Trades
- Exchange Info
- Binance-Regeln
- Fees
- Tick Size
- Step Size
- Min Notional
- Slippage-Modell

Kontext-Pflichtdaten fuer den professionellen Zielzustand:

- BTCUSDC 1m Klines, bevorzugter BTC-Spot-Kontext
- ETHBTC 1m Klines, ETH-Staerke gegen BTC
- aus diesen Maerkten abgeleitete Multi-Timeframe-Kontexte
- Datenqualitaets- und Alignment-Reports fuer alle Kontextdaten

Diese Kontextdaten sind keine Handelsinstrumente.
Gehandelt wird weiter ausschliesslich ETHUSDC Spot LONG-only.
BTCUSDC und ETHBTC duerfen nur helfen zu entscheiden, ob ein ETHUSDC-Long-Setup in der aktuellen Marktphase Sinn ergibt.
BTCUSDC ist der bevorzugte BTC-Kontext.
BTCUSDT darf nur als dokumentierter Kontext-Fallback genutzt werden, wenn BTCUSDC nicht verfuegbar, nicht ausreichend historisch oder dauerhaft fehlerhaft ist.
BTCUSDC und BTCUSDT duerfen niemals gleichzeitig als gleichwertige BTC-Bestaetigung in dieselbe Entscheidung eingehen.

Zusaetzliche Datenquellen:

- BookTicker
- Orderbuch-Snapshots
- weitere Microstructure-Daten
- BTCUSDC 1m Klines, sobald angebunden und validiert
- BTCUSDT 1m Klines nur als dokumentierter Kontext-Fallback, wenn BTCUSDC nicht nutzbar ist
- ETHBTC 1m Klines, sobald angebunden und validiert

BookTicker, Orderbuch und andere Live-Microstructure-Daten werden erst verwendet, wenn sie ihre in `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md` definierte Mindestmenge erreicht haben, validiert sind und `included_in_backtest=true` ist.

Solange sie nicht freigegeben sind:

- werden sie geprueft und dokumentiert
- werden sie weiter gesammelt
- duerfen sie Training und Blindtest nicht beeinflussen

BTC- und ETHBTC-Alignment duerfen erst als echte Pflichtbestaetigung genutzt werden, wenn die dafuer benoetigten BTCUSDC- und ETHBTC-Daten angebunden, validiert und lookahead-sicher verfuegbar sind.

Sobald diese Daten angebunden sind, gilt:
- sie werden vor jedem normalen Backtest geprueft und aktualisiert
- sie werden in `download_status.json` angezeigt
- sie werden in `data_inputs.json` dokumentiert
- sie werden in den Feature-Bau eingebunden
- sie duerfen nicht spaeter als die aktuelle ETHUSDC-Kerze in eine Entscheidung einfliessen
- bei Zeitluecken wird der Kontext fuer diesen Zeitpunkt als `context_missing` markiert
- ein Setup darf BTC-/ETHBTC-Bestaetigung nur verlangen, wenn die Daten fuer den jeweiligen Zeitpunkt vorhanden waren

Wenn Kontextdaten fehlen:
- Training darf daraus keine positive Bestaetigung ableiten
- Blindtest darf nicht so tun, als waere Alignment vorhanden
- der Report muss zeigen, ob ein Setup wegen fehlendem Kontext blockiert oder nur mit ETHUSDC-Kerndaten bewertet wurde

## Datenrollen

Jede Datenquelle hat genau eine Rolle:

- `trade_market`: ETHUSDC, die einzige handelbare Preisbasis.
- `execution_rules`: Exchange Info, Tick Size, Step Size, MinQty, MinNotional, Fees, Slippage.
- `market_context`: BTCUSDC und ETHBTC fuer Risiko-, Trend- und Alignment-Kontext.
- `microstructure`: BookTicker, Trades, AggTrades, Orderbuch fuer Spread, Liquiditaet, Taker-Druck und Slippage-Naehe.
- `derived_features`: Multi-Timeframe-, Session-, Volatilitaets-, Trend-, Range- und Drawdown-Features.

Keine Datenquelle darf mehrere Rollen vermischen, wenn dadurch Lookahead oder doppelte Zaehlen entsteht.
Reports muessen fuer jede Datenquelle ausweisen, ob sie geprueft, eingebunden, ignoriert oder wegen Mindesthistorie blockiert wurde.

## Regime-Erkennung

Regime-Erkennung ist ein eigener Lernschritt.

Die unten genannten Regime- und Strategienamen sind Start-Vokabular und technische Bausteine.
Sie duerfen dem Training helfen, aber sie duerfen das Training nicht ersetzen.
Der Bot darf nicht dauerhaft eine manuell vorgegebene Liste von Phase 1 bis Phase 10 abfahren.

Pflicht:

- das Training muss aus den aktuellen Trainingsdaten selbst ableiten, welche Phasen wirklich existieren
- die Anzahl der Phasen ist datengetrieben und darf sich je Backtest-Fenster aendern
- die Anzahl der Phasen darf klein oder gross sein; bis zu 100 gelernte Phasen/Situationen sind erlaubt, aber nicht erzwungen
- die Anzahl darf nicht hart im Code verdrahtet werden
- das Training darf nicht auf wenige globale Phasen reduziert werden, wenn die Daten mehr sinnvolle Situationen zeigen
- keine Phase darf nur deshalb existieren, weil sie manuell im Code als feste Endklasse verdrahtet wurde
- Phasen duerfen zusammengelegt werden, wenn sie dieselbe Handelsentscheidung rechtfertigen
- neue Unterphasen/Situation-Cluster duerfen entstehen, wenn sie eine andere robuste Entscheidung rechtfertigen
- manuelle Strategie-Familien sind nur Kandidaten-Bausteine, aus denen das Training Setups entwickelt
- TP, SL, Trail, Hold, Cooldown, Filter und no_trade werden je erkanntem Cluster aus dem Training bestimmt
- ein spaeterer Backtest mit anderen Kerzen muss den Router neu lernen und darf nicht blind die alte Phasenstruktur uebernehmen

Der Bot muss neben 1m/5m/15m/30m/1h auch Tages- und Wochenkontext beruecksichtigen.
Ein kurzfristiges Signal darf nicht allein handeln, wenn der Tages-/Wochenkontext dagegensteht.
Fuer ETHUSDC Spot/LONG-only bedeutet ein fallender Wochenmarkt nicht automatisch Short, sondern meistens `no_trade`; Long-Trades sind dort nur als bestaetigte Rebound-Setups erlaubt.

Beispiele fuer Regimes:

- weekly_uptrend
- daily_breakout
- daily_trend
- weekly_downtrend
- higher_timeframe_no_edge
- strong_uptrend
- weak_uptrend
- sideways_market
- sideways_low_vol
- fakeout_market
- panic_reversal
- panic_crash_rebound
- momentum_expansion
- high_volatility_trend
- high_volatility_breakout
- low_volume_dead_market
- quiet_no_edge
- chaotic_no_edge
- unknown_market

Standardmaessig nicht handelbar:

- higher_timeframe_no_edge
- weekly_downtrend ohne Rebound-Bestaetigung
- chaotic_no_edge
- low_volume_dead_market
- quiet_no_edge
- unknown_market
- fakeout_market

Diese Regimes duerfen nur handeln, wenn starke Zusatzbestaetigungen vorhanden sind:

- starke Volumenexpansion
- BTC-Alignment
- ETHBTC-Alignment
- starke Momentumstruktur
- erwartete Bewegung deutlich groesser als Fees und Slippage
- Taker-/Volumenbestaetigung, soweit Daten freigegeben sind

Wenn das fehlt:

```text
no_trade
```

## Situation-Cluster statt grober Einheitsphase

Eine grobe Phase wie `strong_uptrend`, `sideways_market` oder `high_volatility_breakout` reicht nicht als Handelsgrund.

Innerhalb jeder Marktphase muss der Bot wiederkehrende konkrete Trade-Situationen suchen.
Diese Situation-Cluster sind das eigentliche gelernte Modell.
Sie muessen aus den vorhandenen Kerzen, Trades, AggTrades, Exchange-Info, Kosten, Volumen- und Kontextdaten entstehen.
Manuell eingebaute Regeln duerfen nur als Suchraum, Schutzregel oder Strategie-Baustein dienen.
Die finale Handelsentscheidung muss aus dem Training kommen.

Eine Situation kann beschrieben werden durch:

- Tages-/Wochenregime
- Marktregime
- Session/Uhrzeit
- kurzfristiges Momentum
- 15m/30m/1h Struktur
- Volatilitaetsniveau
- Volumenexpansion oder Volumenmangel
- Pullback-/Breakout-Struktur
- BTC-Alignment
- ETHBTC-Staerke
- Taker-Druck
- erwartete Bewegung im Verhaeltnis zu Fees und Slippage

Jede erkannte Phase oder Situation bekommt ihr eigenes Setup.
Pro Phase/Situation muessen separat optimiert oder bewusst blockiert werden:

- Strategie-Familie
- Entry-Regeln
- Exit-Regeln
- TP
- SL
- Trailing
- Hold-Time
- Cooldown
- Reentry
- Positionsgroesse
- Filter
- No-Trade-Regel
- Kosten-/Slippage-Toleranz
- Mindestbewegung gegen Fees

Ein Setup aus Phase A darf nicht automatisch in Phase B verwendet werden.
Eine globale Strategie mit globalen Parametern ist kein gueltiges Ergebnis des Trainings.

Der Bot muss im Training lernen:

- welche Situationen mehrfach vorkamen
- welche Situationen netto profitabel waren
- welche Situationen nur brutto gut aussahen, aber von Kosten zerstoert wurden
- welche Situationen zu Stop-Loss-, Time-Exit- oder Trailing-Verlusten fuehrten
- welche Situationen komplett gemieden werden muessen

Gehandelt werden darf nur, wenn die aktuelle Situation einem gelernten profitablen Situation-Cluster ausreichend entspricht.

Fuer den normalen Blindtest gilt die harte Router-Regel:

```text
Nur das exakte aktuelle situation_id-Setup darf handeln.
Wenn dieses Setup nicht adoption_allowed=true ist: no_trade.
Kein Fallback auf grobe phase_id oder base_phase_id fuer aktive Trades.
```

## Mindestbeweis pro Situation

Ein Situation-Cluster ist nur handelbar, wenn es im Training robust genug war.

Pflicht:

- `training_net_profit > 0`
- `profit_factor > 1.0`
- erwartete Bewegung pro Trade deutlich groesser als Fees und Slippage
- genug Trades innerhalb der aktiven Tage des Clusters
- mehrere Vorkommen oder genuegend aktive Tage
- Walk-Forward-Stabilitaet innerhalb des Trainingsfensters
- positiver neuerer Trainingsabschnitt, damit alte Sonderphasen nicht blind uebernommen werden
- kein einzelner Glueckstag dominiert
- Drawdown im aktiven Cluster bleibt akzeptabel
- keine Lookahead-Verletzung
- kein Kapital- oder Binance-Regelbruch

Wenn alle Kandidaten eines Situation-Clusters negativ oder nicht robust sind:

```text
no_trade
```

Wenn ein Cluster nur diagnostisch interessant ist:

- `diagnostic_only=true`
- `research_only=true`
- `adoption_allowed=false`
- `candidate_eligible_for_adoption=false`
- kein aktiver Blindtest-Handel

## Research-Setups sind nicht handelbar

Research- und Diagnose-Setups duerfen dokumentiert werden, aber nicht handeln.

Ein Setup darf nur handeln, wenn alle Bedingungen erfuellt sind:

- `trade_allowed=true`
- `adoption_allowed=true`
- `candidate_eligible_for_adoption=true`
- `diagnostic_only=false`
- `research_only=false`

Sonst:

```text
no_trade
```

Das gilt besonders fuer:

- `friction_to_move_not_acceptable`
- `training_net_profit_not_positive`
- `training_activity_floor_not_met`
- `profit_factor_not_above_1`
- `situation_cluster_too_rare`
- `no_profitable_phase_setup_found`

## Strategien sind spezialisiert

Strategien duerfen nicht global bewertet werden.
Eine Strategie darf nur innerhalb ihrer passenden Marktphase und Situation bewertet werden.

Strategie-Familien sind keine fertigen Antworten.
Sie sind Bausteine, die das Training mit datengetriebenen Parametern, Filtern und Einsatzregeln ausstattet.
Wenn ein neuer Trainingszeitraum andere Kerzen, andere Volatilitaet oder andere Kostenstruktur zeigt, muss dieselbe Strategie-Familie andere Parameter bekommen oder komplett blockiert werden.

Eine Strategie-Familie darf niemals global ueber alle Marktphasen als Gewinner erklaert werden.
Ein Ergebnis wie "`daily_trend` gewinnt global" ist kein readme-konformer Zielzustand.
Gueltig ist nur: eine konkrete gelernte Strategievariante funktioniert fuer eine konkrete erkannte Situation robust genug oder wird blockiert.

Beispiele:

- `trend_follow`: starke Trendphasen
- `trend_pullback`: Ruecksetzer im Trend
- `momentum_breakout`: starke Impulsbewegungen
- `volatility_breakout`: Range- und Volumenausbrueche
- `mean_reversion`: Seitwaertsphasen
- `range_reversion`: Rueckkehr zur Range-Mitte
- `micro_scalp`: kleine Bewegungen nur bei gesundem Kostenverhaeltnis
- `panic_bounce`: Panic-/Capitulation-Reversal
- `session_momentum`: Session-getriebene Momentumfenster
- `no_trade_guard`: kein robuster Edge

Eine Strategie kann korrekt sein, obwohl sie selten aktiv ist.
Beispiel: `panic_bounce` kann nur an wenigen aktiven Tagen handeln, muss dann aber robust positiv sein.

## Dynamischer Strategie-Router

Der Bot muss dynamisch zwischen Strategien wechseln:

- im Training
- im Blindtest
- im Paper-Modus
- im Live-Modus

Beispiele:

- Trend erkannt: `trend_follow`
- Pullback erkannt: `trend_pullback`
- Seitwaertsmarkt erkannt: `mean_reversion` oder `range_reversion`
- Panic erkannt: `panic_bounce`
- kein robuster Edge: `no_trade_guard`

Der Router aktiviert nur Setups, die im Training fuer das konkrete Situation-Cluster freigegeben wurden.
Der Router wird pro Backtest-Lauf neu aus dem Trainingsfenster gebaut.
Ein alter Router darf nicht automatisch als Wahrheit fuer ein neues Marktfenster gelten.
Im Blindtest und spaeter live wird nur der im Training eingefrorene Router ausgefuehrt; es wird dort nicht nachoptimiert.

Der Router ist das eigentliche Ergebnis des Trainings.
Nach dem Training entsteht ein eingefrorenes Mapping:

```text
Situation/Phase A -> Setup A
Situation/Phase B -> Setup B
Situation/Phase C -> no_trade
Situation/Phase D -> Setup D
```

Der Blindtest muss dieses Mapping dynamisch anwenden.
Wenn im Blindtest nacheinander unterschiedliche Marktphasen auftreten, muss der Bot jeweils auf das passende gelernte Setup wechseln.

Beispiel:

```text
Minute/Tag X erkennt Phase 7  -> Setup 7
danach erkennt er Phase 12    -> Setup 12
danach erkennt er Phase 3     -> no_trade
danach erkennt er Phase 25    -> Setup 25
```

Es geht nicht darum, im ganzen Blindtest-Jahr eine einzige Strategie zu handeln.
Der Gesamtbot ist die Kombination aus gelernter Phasenerkennung, Setup-Auswahl und korrektem No-Trade.

Router-Qualitaet wird nicht nur am Gesamtprofit gemessen.
Der Report muss bewerten:
- ob der Router in bekannten Gewinnsituationen wirklich das passende Setup gewaehlt hat
- ob er in bekannten Verlust-/No-Edge-Situationen `no_trade` oder ein defensives Setup gewaehlt hat
- wie oft Phase oder Situation gewechselt wurden
- ob Wechsel zu spaet, zu frueh oder nachvollziehbar waren
- welche Verluste durch falsche Phase-Erkennung, falsche Strategieauswahl, Exit-Fehler oder Kosten entstanden sind
- ob der Router ohne Blindtest-Nachoptimierung stabil blieb

Ein Kandidat mit gutem Gesamtprofit, aber zufaelligen oder nicht erklaerbaren Router-Entscheidungen, ist nicht uebernahmefaehig.

## Aktivitaet richtig bewerten

Trades pro Tag duerfen nicht nur global ueber 3 Jahre gemittelt werden.

Dokumentiert werden muss nicht nur je Strategiename, sondern je erkannter Situation, Situation-Setup und Strategievariante:

- aktive Tage je Situation-Setup
- aktive Marktphasen und Situation-Cluster je Strategievariante
- Trades pro aktivem Tag
- Netto-USDC pro aktivem Tag und Situation-Setup
- Profit pro Marktphase und Situation-Cluster
- Trefferquote je Situation-Cluster
- Profit-Faktor je Situation-Cluster
- Fees und Slippage je Situation-Cluster
- Drawdown je Situation-Cluster
- no_trade-Tage und no_trade-Gruende

Ziel ist nicht maximale Aktivitaet.
Ziel ist robuste profitable Aktivitaet.

Ein leerer Blindtest ist erlaubt, wenn kein robustes Situation-Cluster gefunden wurde.
Ein leerer Blindtest ist besser als negativer Fake-Handel.

Ein normaler uebernahmefaehiger Kandidat braucht trotzdem die in `02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md` definierte Mindestaktivitaet.

No-Trade muss qualifiziert bewertet werden:
- gutes `no_trade`: vermeidet Phasen, die nach Training/Kosten/Volatilitaet keine Edge haben
- schlechtes `no_trade`: entsteht nur, weil der Router keine brauchbaren Situationen erkennt
- ungueltiges `no_trade`: macht einen Kandidaten scheinbar stabil, obwohl keine ausreichende Aktivitaet und keine uebertragbare Marktreaktion vorhanden ist

Der Unterschied muss im Report sichtbar sein.
Ein leerer Blindtest ist besser als Fake-Trades, aber kein Zielzustand.
Ein Kandidat darf durch fast vollstaendige Inaktivitaet nicht als professionell gelten, wenn der Router keine belastbaren handelbaren Setups gefunden hat.
Reports muessen deshalb ausweisen, ob `no_trade` eine echte gelernte Schutzentscheidung war oder nur Symptom fehlender Trainings-/Router-Leistung.

Wenn ein Kandidat im Training stabil wirkt, aber im Blindtest keine echte Aktivitaet erzeugt, muss der Status mindestens eine dieser Ursachen zeigen:

- `good_no_trade_training_phase_not_tradeable`
- `bad_no_trade_no_usable_setup_found`
- `invalid_no_trade_no_real_activity`
- `time_budget_too_short_for_candidate_search`

## Hohe Trefferquote als Ziel

Der Bot soll spaeter moeglichst nur dann handeln, wenn die Marktphase und die konkrete Situation wirklich zur Strategie passen.

Dadurch sollen:

- Trefferquote steigen
- Trade-Qualitaet steigen
- Overtrading sinken
- Fees sinken
- Slippage sinken
- schlechte Marktphasen vermieden werden

## Fees, Slippage und Friction-to-Move

Fees und Slippage sind Kernbestandteil der Entscheidung.

Eine Strategie ist nur gueltig, wenn:

- Netto nach Fees positiv
- Netto nach Slippage positiv
- Profit pro Trade deutlich ueber Kosten
- Friction-to-Move gesund
- erwartete Bewegung gross genug fuer TP/SL/Trail/Exit-Struktur

Wenn brutto gut, aber netto schlecht:

```text
diagnostic_only
no_trade im Blindtest
```

## Tradeflow- und Taker-Daten

Tradeflow-, AggTrade-, Trades- und Taker-Features duerfen nur dann einen uebernahmefaehigen Kandidaten positiv beeinflussen, wenn ihre historische Abdeckung fachlich ausreichend ist.
Eine Abdeckung von nur wenigen Tagen gegenueber 1095 Feature-Tagen ist fuer einen professionellen 3-Jahres-Backtest nicht ausreichend.
Eine Abdeckung wie aktuell ca. 0,61 Prozent der 1095-Tage-Feature-Zeilen ist nicht ausreichend fuer uebernahmefaehige Tradeflow-Signale.

## Datenaktualitaet und Live-Sammlung vor dem Lernen

Training darf nicht auf zufaellig veralteten oder nur teilweise bekannten Daten starten.

Vor jedem Trainings-/Backtestlauf gilt:
- alle Datenarten aus dem Datenkatalog werden geprueft
- fehlende ladbare Daten werden heruntergeladen
- vorhandene Daten werden auf Vollstaendigkeit, Validitaet und Alter geprueft
- Daten aelter als der Aktualitaetsgrenzwert, Standard `7 Tage`, werden aktualisiert
- Pflichtdaten muessen bereit sein, bevor Training startet
- Live-Daten werden weiter gesammelt, sobald der Bot laeuft, unabhaengig davon, ob gerade trainiert wird
- alle validierten und fachlich freigegebenen Daten werden fuer das bestmoegliche Training verwendet
- unreife Live-/Microstructure-Daten duerfen diagnostisch sichtbar sein, muessen aber nicht in das Training einfliessen
- unreife Daten duerfen keinen Kandidaten positiv uebernahmefaehig machen

Pflicht:

- der Downloader muss versuchen, historische AggTrades/Trades so tief nachzuladen, wie Binance es sinnvoll erlaubt
- wenn AggTrades/Trades nur wenige Tage abdecken, duerfen Tradeflow-/Taker-Features nur optional oder diagnostisch genutzt werden
- solche Features duerfen keinen uebernahmefaehigen Kandidaten positiv beeinflussen, solange die historische Abdeckung nicht ausreichend ist
- ein Kandidat darf nicht deshalb gewinnen, weil Tradeflow nur in einem kleinen, guenstigen Teilfenster vorhanden war
- fehlende Tradeflow-Abdeckung darf nicht stillschweigend als neutrale oder positive Bestaetigung behandelt werden

Der Report muss fuer AggTrades, Trades und daraus abgeleitete Tradeflow-Features klar zeigen:

- Abdeckung in Prozent des 1095-Tage-Fensters
- verfuegbare Tage
- benoetigte Tage
- verwendbar Ja/Nein
- `diagnostic_only` Ja/Nein
- ob ein Setup diese Features fuer eine positive Freigabe genutzt hat

Wenn die Abdeckung zu niedrig ist:

```text
tradeflow_usable=false
tradeflow_diagnostic_only=true
candidate_eligible_for_adoption=false, falls der Kandidat positiv von Tradeflow abhaengt
```

## Keine reine Erinnerung

Der Bot darf historische Einzelfaelle nicht auswendig lernen.
Er muss robuste Muster generalisieren.

Falsch:

```text
Am 14.03.2025 stieg ETH.
```

Richtig:

```text
Bei BTC stabil, ETHBTC stark, Trend aligned, Momentumstruktur und Volumenexpansion funktionierte Strategie X historisch robust.
```

## Live- und Paper-Lernen

Im Live- und Paperbetrieb darf kontrolliertes Walk-Forward-Lernen stattfinden.

Empfohlen:

- alle 7 Tage neues Research
- neue Daten integrieren
- Regimes neu bewerten
- Strategien neu bewerten
- schlechte Strategien entwerten
- gute Strategien staerken

Jede neue Version muss erneut einen Blind- oder Walk-Forward-Test bestehen.

Live darf nicht automatisch durch einen nicht uebernahmefaehigen Backtest veraendert werden.

## Aktueller technischer Fokus

Der letzte Situation-Cluster-Backtest pruefte `107280` Kandidaten.
Es wurden positive Trainingsbereiche gefunden, aber kein uebernahmefaehiger Kandidat.

Beispiel:

```text
high_volatility_breakout__asia_short_up_high_vol_vol_normal
```

war netto positiv, wurde aber wegen `friction_to_move_not_acceptable` korrekt verworfen.
Solche Cluster duerfen im Blindtest nicht handeln.

Naechste technische Prioritaeten:

1. Sicherstellen, dass der Router im Blindtest nur exakte `situation_id`-Setups mit `adoption_allowed=true` handeln laesst.
2. Pruefen, dass alle `diagnostic_only`, `research_only` und `friction_to_move_not_acceptable` Cluster blockiert werden.
3. Entry- und Situation-Qualitaet verbessern.
4. Erwartete Bewegung gegen Fees und Slippage besser bewerten.
5. BTCUSDC- und ETHBTC-Daten anbinden, bevor BTC/ETHBTC-Alignment harte Pflichtbestaetigung wird.
6. Taker-/Volumenbestaetigung verbessern.
7. Exit-Optimierung je Situation-Cluster verbessern.
8. Progress/UI-Anzeige fuer lange Situation-Cluster-Laeufe stabilisieren.
9. Aggressionsprofil `leicht`/`mittel`/`stark` weiter datengetrieben kalibrieren.

## Zielbild des Endsystems

Das Endsystem soll:

1. Daten laden
2. Daten validieren und freigeben
3. Marktregimes erkennen
4. aehnliche historische Regimes und Situationen finden
5. passende Strategiefamilien je Situation bewerten
6. robuste Strategievarianten und Situation-Setups aktivieren
7. schlechte Marktphasen meiden
8. Gewinner laenger laufen lassen
9. Verlierer schneller beenden
10. Fees und Slippage realistisch einrechnen
11. monatlich oder walk-forward neue Phasen, Situationen, Strategievarianten und Router lernen
12. mit neuen robusten Daten besser werden

Das Ziel ist nicht eine statische Strategie.
Das Ziel ist ein adaptives lernendes Marktmodell mit intelligentem Strategie-Router.

## Verbindliche Begriffe: Familie, Variante, Situation-Setup, Router

Diese Begriffe muessen im gesamten Projekt einheitlich verwendet werden.

Strategiefamilie:
- allgemeiner Baustein und Suchraum
- Beispiele: `trend_follow`, `mean_reversion`, `panic_bounce`, `micro_scalp`
- keine fertige globale Antwort
- keine Garantie, dass sie in einem neuen Backtest handelbar ist

Strategievariante:
- im Training erzeugte konkrete Variante einer Strategiefamilie
- enthaelt lokal gelernte Parameter, Filter, Entry-/Exit-Regeln und Kostenregeln
- gilt nur fuer die Phase/Situation, fuer die sie gelernt und freigegeben wurde

Situation-Setup:
- vollstaendige lokale Reaktion auf eine erkannte Situation
- enthaelt Strategiefamilie, Strategievariante, Entry, Exit, TP, SL, Trail, Hold, Cooldown, Reentry, Filter, Positionsgroesse, Kostenregeln und No-Trade-Regel
- entsteht pro Backtest aus dem aktuellen Trainingsfenster neu

Router:
- eingefrorenes Mapping aus erkannter Situation zu Situation-Setup oder `no_trade`
- ist das eigentliche Ergebnis des Trainings
- wird im Blindtest nur ausgefuehrt und nicht nachoptimiert
- ein alter Router ist historische Dokumentation oder bewusst uebernommene aktive Config, aber niemals automatische Wahrheit fuer einen neuen Backtest

Wichtig:
Strategiedateien und Strategienamen sind Werkzeugkasten.
Das Ziel ist kein fester Strategiekatalog und keine Liste von 100 hart programmierten Strategien.
Aus einer Strategiefamilie koennen viele lokale Strategievarianten entstehen.
Ein spaeterer Backtest darf und muss andere Setups erzeugen, wenn das neue Trainingsfenster andere Marktstruktur, Volatilitaet, Liquiditaet, Kostenwirkung oder ETH/BTC-Zusammenhaenge zeigt.

