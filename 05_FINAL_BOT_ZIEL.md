# 05_FINAL_BOT_ZIEL.md

# ETHUSDC Adaptive Spot Bot - Endgueltiger Sollzustand (README 05)

## Zweck dieser Datei

Prioritaetsregel:
- README 05 beschreibt das langfristige strategische Zielbild des Projekts.
- `00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md` ist der operative Master fuer konkrete Umsetzungsregeln.
- Wenn 00 oder eine Detail-README dem Zielbild aus README 05 widerspricht, muss die Detailregel korrigiert werden.
- Wenn README 05 absichtlich grob bleibt, gelten die genaueren Regeln aus 00 bis 04.

Diese Datei beschreibt den endgueltigen Zielzustand des Bots.

README 05 ist KEINE normale technische README, sondern die hoechste Zieldefinition des gesamten Projekts.

Alle weiteren READMEs (README 1, 2, 3, 4 usw.) dienen dazu, diesen Zustand Schritt fuer Schritt technisch zu erreichen.

Diese Datei ist der langfristige Leitfaden fuer:
- Codex
- zukuenftige Entwickler
- spaetere Refactorings
- Architekturentscheidungen
- Prioritaeten
- Qualitaetskontrolle
- Backtest-Validierung
- Live-Verhalten
- UI-Entwicklung
- Datenbeschaffung
- Optimizer-Logik
- Risiko-Management

Der Bot darf langfristig NICHT einfach ein "Tradingbot" sein.

Das Ziel ist ein:
ADAPTIVER ETHUSDC SPOT-LONG-ONLY MICROSTRUCTURE MARKET PHASE BOT.

----------------------------------------------------------------------------------------------------
# 1. GESAMTZIEL DES BOTS
----------------------------------------------------------------------------------------------------

Der Bot soll:
- Marktphasen erkennen
- Situationen klassifizieren
- historische Aehnlichkeiten finden
- Wahrscheinlichkeiten bewerten
- schlechte Marktphasen vermeiden
- gute Marktphasen aggressiver nutzen
- Kapital intelligent einsetzen
- sich monatlich neu anpassen
- Backtest und Live moeglichst identisch halten
- langfristig robuste Gewinne erzeugen

Der Bot soll NICHT:
- dauerhaft handeln
- jeden Markt traden
- blind Signale ausfuehren
- nur Indikatoren verwenden
- auf Glueck basieren
- ueberoptimiert werden
- unrealistische Gewinne simulieren

Das Hauptziel ist:
KEINE maximale Tradeanzahl.
KEINE maximale Aktivitaet.
SONDERN:
die hoechste realistische langfristige Edge.

----------------------------------------------------------------------------------------------------
# 2. KERNPHILOSOPHIE
----------------------------------------------------------------------------------------------------

Der wichtigste Gedanke des gesamten Projekts lautet:

"Nicht jede Marktphase ist handelbar."

Die groesste Staerke des Bots soll sein:
schlechte Situationen NICHT zu handeln.

Viele Bots verlieren:
- in Seitwaertsphasen
- in Fake-Moves
- in ineffizienten Marktbedingungen
- durch Gebuehren
- durch Overtrading
- durch fehlende Anpassung

Dieser Bot soll:
- selektiv handeln
- nur gute Situationen nutzen
- schlechte Situationen vermeiden
- Marktphasen unterschiedlich behandeln

Das Ziel ist NICHT:
immer Gewinne zu machen.

Das Ziel ist:
- Verluste klein halten
- gute Phasen effizient nutzen
- langfristig positiven Erwartungswert erzeugen

----------------------------------------------------------------------------------------------------
# 3. SPOT LONG ONLY
----------------------------------------------------------------------------------------------------

Der Bot arbeitet ausschliesslich:
- auf Binance Spot
- ausschliesslich LONG
- kein Margin
- kein Futures
- kein Leverage
- kein Shorting

Der Bot darf:
- ETH kaufen
- ETH verkaufen
- in USDC zurueckgehen
- still bleiben

Der Bot darf NICHT:
- shorten
- geliehenes Kapital nutzen
- kuenstlich Risiko erhoehen

Grund:
Das Ziel ist ein langfristig robuster Echtgeldbot.

----------------------------------------------------------------------------------------------------
# 4. DATENQUELLEN
----------------------------------------------------------------------------------------------------

Der Bot soll moeglichst viele sinnvolle Datenquellen kombinieren.

Die Datenquellen dienen NICHT dazu,
die Vergangenheit auswendig zu lernen.

Sie dienen dazu:
- Marktphasen besser zu verstehen
- Wahrscheinlichkeiten besser einzuschaetzen
- schlechte Situationen herauszufiltern
- echte Marktstruktur zu erkennen

Verbindliches Datenziel vor jedem Backtest:
- alle Datenarten aus dem Datenkatalog werden vor dem Backtest geprueft
- fehlende ladbare Daten werden heruntergeladen
- vorhandene Daten werden auf Vollstaendigkeit, Validitaet und Alter geprueft
- Daten aelter als der Aktualitaetsgrenzwert, Standard `7 Tage`, werden aktualisiert
- Pflichtdaten blockieren den Backtest, wenn sie fehlen, unvollstaendig, ungueltig oder zu alt sind
- Live-/Snapshot-Daten werden gesammelt und dokumentiert, auch wenn gerade kein Backtest laeuft
- sobald der Bot an ist, laeuft die Live-Datensammlung weiter
- der Backtest verwendet alle vorhandenen, validierten, aktuellen und fachlich sinnvollen Daten
- unreife Live-Daten, z. B. nur 10 Tage BookTicker oder Orderbuch, muessen nicht zwingend verwendet werden
- unreife Daten duerfen nur `diagnostic_only` oder `not_included` sein und keinen positiven Uebernahmevorteil erzeugen
- mehr Daten sind nur dann wertvoll, wenn Abdeckung, Qualitaet und Zeitbezug sauber genug sind

----------------------------------------------------------------------------------------------------
# 4.1 KLINES
----------------------------------------------------------------------------------------------------

1m ETHUSDC Klines sind die Hauptbasis.

Aus den Klines sollen spaeter erzeugt werden:
- 5m
- 15m
- 30m
- 1h
- 4h
- 1d
- 7d
- 14d
- 30d

Wichtige Informationen:
- Trend
- Volatilitaet
- Momentum
- ATR
- Drawdown
- Marktstruktur
- Regime
- Expansion/Kompression

----------------------------------------------------------------------------------------------------
# 4.2 TRADES
----------------------------------------------------------------------------------------------------

Trades liefern:
- tatsaechliche Marktaktivitaet
- Flow
- Intensitaet
- Druck

Trades sind wichtig, weil:
Klines alleine nur Endergebnisse zeigen.

Trades zeigen:
WIE der Markt sich bewegt hat.

----------------------------------------------------------------------------------------------------
# 4.3 AGGTRADES
----------------------------------------------------------------------------------------------------

AggTrades sind extrem wichtig fuer:
- Taker-Druck
- Aggressivitaet
- kurzfristige Impulse
- Momentum
- Scalping-Kontext

----------------------------------------------------------------------------------------------------
# 4.4 ORDERBOOK
----------------------------------------------------------------------------------------------------

Das spaetere Ziel:
echte Orderbuchintegration.

Wichtig:
Orderbuchdaten sollen NICHT blind benutzt werden.

Sie sollen:
- Liquiditaet einschaetzen
- Imbalances erkennen
- Fake-Moves reduzieren
- Slippage realistischer machen
- Entry-Qualitaet verbessern

----------------------------------------------------------------------------------------------------
# 4.5 BOOKTICKER
----------------------------------------------------------------------------------------------------

BookTicker soll verwendet werden fuer:
- Spread
- Bid/Ask-Verhalten
- kurzfristige Marktspannung
- Fill-Naehe
- Live-Realismus

----------------------------------------------------------------------------------------------------
# 4.6 ETHBTC
----------------------------------------------------------------------------------------------------

ETHBTC ist wichtig fuer:
relative Staerke.

Der Bot soll erkennen:
- laeuft ETH wirklich stark?
- oder nur zusammen mit BTC?
- ist ETH schwaecher als BTC?
- wann ist ETH dominant?

----------------------------------------------------------------------------------------------------
# 4.7 BTC-KONTEXT
----------------------------------------------------------------------------------------------------

BTC beeinflusst ETH massiv.

Der Bot soll:
BTC als Marktklima nutzen.

Beispiele:
- BTC panisch
- BTC breakout
- BTC seitwaerts
- BTC volatility expansion

----------------------------------------------------------------------------------------------------
# 5. MARKTPHASEN
----------------------------------------------------------------------------------------------------

Der Bot soll KEINE einzelne Strategie sein.

Er soll:
Marktphasen erkennen.

Beispiele:
- Trend
- Pullback
- Mean Reversion
- Momentum Breakout
- Panic Bounce
- Micro Scalping
- Low Volatility
- High Volatility
- Fake Breakout
- Range Expansion
- Liquidity Sweep
- Trend Exhaustion

Der Bot soll:
pro Marktphase andere Regeln verwenden.

Die Marktphasen und Situationen sind nicht dauerhaft fest eingebaut.
Jeder neue echte Backtest muss aus seinem aktuellen Trainingsfenster neu lernen, welche Phasen und Situation-Cluster diesmal existieren.
Bis zu 100 gelernte Phasen/Situationen pro Backtest sind als Obergrenze erlaubt, aber nicht erzwungen.
Der Bot darf nicht auf wenige globale Phasen begrenzt werden und darf nicht kuenstlich 100 Phasen erzeugen.
Eine grobe Marktphase ist nur Kontext.
Handeln darf der Bot nur, wenn eine konkrete wiedererkannte Situation ein freigegebenes Situation-Setup besitzt.

----------------------------------------------------------------------------------------------------
# 6. STRATEGIE-SYSTEM
----------------------------------------------------------------------------------------------------

Der Bot soll mehrere Strategiefamilien besitzen.

Diese Strategien konkurrieren NICHT direkt.

Stattdessen:
waehlt der Bot situationsabhaengig aus.

Das Ziel:
- adaptive Auswahl
- dynamische Aktivitaet
- bessere Robustheit

Strategiefamilien sind Werkzeugkasten, nicht fertige globale Antworten.
Das Training erzeugt daraus pro erkannter Situation konkrete Strategievarianten und Situation-Setups mit eigenen Parametern, Filtern, Exit-Regeln, Positionsgroessen und No-Trade-Regeln.
Ein alter Router oder ein altes Setup ist nur historische Dokumentation oder bewusst uebernommene aktive Config.
Ein neuer Backtest muss seinen Router neu aus dem Trainingsfenster bauen.

----------------------------------------------------------------------------------------------------
# 7. TRAINING
----------------------------------------------------------------------------------------------------

Das Training ist der wichtigste Teil.

Das Training soll NICHT:
die Vergangenheit auswendig lernen.

Das Training soll:
- Situationen verstehen
- Aehnlichkeiten erkennen
- Wahrscheinlichkeiten bewerten
- Marktphasen clustern
- robuste Parameter finden

----------------------------------------------------------------------------------------------------
# 8. ZEITFENSTER
----------------------------------------------------------------------------------------------------

Geplanter Standard:
- ca. 3 Jahre Daten
- ca. 2 Jahre Optimierung/Training
- letztes Jahr = strikter Blindtest

Der Blindtest darf:
NICHT trainiert werden.

----------------------------------------------------------------------------------------------------
# 9. BLINDTEST
----------------------------------------------------------------------------------------------------

Der Blindtest ist die wichtigste Qualitaetskontrolle.

Wenn ein Setup:
nur im Training gut ist,
aber im Blindtest zusammenbricht,
ist das Setup wertlos.

Das Ziel:
robuste Generalisierung.

----------------------------------------------------------------------------------------------------
# 10. LIVE = BACKTEST
----------------------------------------------------------------------------------------------------

Das ist eines der wichtigsten Ziele ueberhaupt.

Backtest:
MUSS moeglichst identisch zum Livebot sein.

Kein:
- Fake-Fill
- unrealistischer Spread
- unrealistische Gebuehren
- vereinfachte Ausfuehrung

Der Bot soll:
live moeglichst aehnlich performen wie im Backtest.

----------------------------------------------------------------------------------------------------
# 11. REALISMUS
----------------------------------------------------------------------------------------------------

Es muessen beruecksichtigt werden:
- Gebuehren
- Slippage
- Binance-Regeln
- Tick Size
- Quantity Step
- Min Notional
- Teilfills
- Spread
- Latenzannahmen

----------------------------------------------------------------------------------------------------
# 12. KAPITALLOGIK
----------------------------------------------------------------------------------------------------

Das UI-Kapital ist die harte Grenze.

Wenn:
100 USDC eingestellt sind,
duerfen niemals mehr als 100 USDC genutzt werden.

Keine kuenstliche Hebelwirkung.

----------------------------------------------------------------------------------------------------
# 13. RISIKOMANAGEMENT
----------------------------------------------------------------------------------------------------

Der Bot soll:
nicht maximal aggressiv sein.

Ziel:
langfristige Stabilitaet.

Wichtiger als:
einzelne hohe Gewinne.

----------------------------------------------------------------------------------------------------
# 14. MONATLICHE NEUOPTIMIERUNG
----------------------------------------------------------------------------------------------------

Der Markt veraendert sich.

Deshalb soll:
monatlich neu bewertet werden.

Der Bot soll:
- neue Daten laden
- Marktphasen neu analysieren
- Situation-Cluster neu bilden
- Strategiefamilien je Situation neu bewerten
- Strategievarianten und Situation-Setups neu lernen
- Parameter, Filter, Exit-Regeln und No-Trade-Regeln je Situation neu anpassen
- den Router neu einfrieren

----------------------------------------------------------------------------------------------------
# 15. UI-ZIELE
----------------------------------------------------------------------------------------------------

Die UI soll:
nicht nur schoen aussehen.

Sie soll:
vollstaendige Transparenz bieten.

Geplante Informationen:
- USDC pro Tag
- bester Tag
- schlechtester Tag
- bester Monat
- schlechtester Monat
- Winrate
- aktive Tage
- Inaktivitaet
- Trades pro Tag
- aktuelle Marktphase
- aktuelle Situation
- aktives Situation-Setup
- Strategiefamilie und Strategievariante
- Router-Entscheidung
- Risiko-Level
- Live vs Backtest Vergleich

----------------------------------------------------------------------------------------------------
# 16. TEST TRADE MODUS
----------------------------------------------------------------------------------------------------

Der Bot soll:
einen echten Test-Trade-Modus besitzen.

Ziel:
Live-Ausfuehrung gegen Backtest validieren.

----------------------------------------------------------------------------------------------------
# 17. PAPER TRADING
----------------------------------------------------------------------------------------------------

Paper Trading soll:
die echte Engine verwenden.

Nicht:
eine vereinfachte Simulation.

----------------------------------------------------------------------------------------------------
# 18. LANGFRISTIGE ZIELWERTE
----------------------------------------------------------------------------------------------------

Realistische Zielbereiche:

Anfang:
0.1 bis 0.5 USDC/Tag

Fortgeschritten:
0.5 bis 1.5 USDC/Tag

Sehr guter Zustand:
1 bis 3 USDC/Tag

Extrem guter Zustand:
2 bis 5 USDC/Tag moeglich

Wichtig:
Diese Werte gelten fuer:
100 USDC Kapital.

----------------------------------------------------------------------------------------------------
# 19. WICHTIGE WARNUNG
----------------------------------------------------------------------------------------------------

Mehr Daten bedeuten NICHT automatisch mehr Profit.

Mehr Daten sollen:
- schlechte Trades reduzieren
- bessere Situationen finden
- Robustheit erhoehen

----------------------------------------------------------------------------------------------------
# 20. ENDZIEL
----------------------------------------------------------------------------------------------------

Das endgueltige Ziel ist:

Ein professioneller,
adaptiver,
selbstoptimierender,
live-naher,
realistischer,
ETHUSDC Spot LONG-only Marktphasen-Bot,
der langfristig robuste Gewinne erzielt,
schlechte Marktphasen vermeidet
und sich kontinuierlich an den Markt anpasst.

## 21. RUN-KLASSIFIKATION UND WAHRE BEDEUTUNG VON "COMPLETED"

Ein Lauf darf technisch abgeschlossen sein, ohne fachlich der Ziel-Backtest zu sein.

Verbindliche Trennung:
- `technical_smoke_completed`: nur Engine, Datenpfad, Reports und UI technisch verifiziert
- `diagnostic_short_run_completed`: kurze Suche mit Diagnosewert, aber ohne README-kompatible Tiefe
- `real_training_backtest_completed`: realer Trainings-/Optimierungslauf mit ausreichender Tiefe
- `readme_compliant_backtest_completed`: nur dann true, wenn README 01/02/05 fachlich voll erfuellt sind

Ein 1-Minuten- oder 30-Minuten-Lauf ist kein Beweis fuer das Endziel.
Er darf hoechstens zeigen, dass die Kette laeuft und diagnostische Reports erzeugt werden.

Zeitbudgets wie 60, 120, 180, 360 oder 720 Minuten sind Laufzeitbudgets, keine Suchraum-Budgets.
Der fachliche Auftrag des Backtests bleibt bei jedem dieser Budgets identisch:
- alle freigegebenen Daten verwenden
- alle verfuegbaren Features verwenden
- alle erkannten Marktphasen und Situationen verwenden
- alle vorgesehenen Strategiefamilien und Setup-Kandidaten pruefen
- alle vorgesehenen Optimierungsstufen versuchen
- den eingefrorenen Router im Blindtest pruefen

Der Unterschied zwischen 60, 120, 180, 360 und 720 Minuten ist nur:
Wie lange darf der volle Suchversuch laufen?

Der Unterschied darf nicht sein:
Was darf gesucht werden?

Wenn ein 60-Minuten-Lauf den notwendigen Such- und Lernprozess nicht belastbar abschliessen kann, muss er das offen melden, zum Beispiel als `optimizer_depth_insufficient`, `minimum_required_search_not_completed`, `phase_learning_incomplete` oder `result_not_reliable_yet`.
Ein abgeschlossener technischer Lauf darf niemals so dargestellt werden, als sei das Endziel erreicht, wenn nur die Laufzeit abgelaufen ist.

README-kompatibel ist ein Lauf nur dann, wenn mindestens folgendes erreicht ist:
- echte datengetriebene Phase-Discovery
- echte Situation-Clusterbildung
- per-Cluster-Optimierung
- eingefrorenes Router-Artefakt
- Blindtest ohne Nachlernen
- klare Trennung zwischen handelbaren und nicht handelbaren Clustern
- verwertbarer Abschlussbericht bei Adoption oder Nicht-Adoption
- eindeutige aktive Laufzeit-Wahrheit ohne widerspruechliche `run_id`
- keine Uebernahme alter Kandidaten oder Router als Ergebnis eines neuen Runs



