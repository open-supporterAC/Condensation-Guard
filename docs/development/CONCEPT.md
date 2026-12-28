# Condensation Guard: Konzept

Stand 27.12.2026. Home-Assistant-Integration, die das Raumklima überwacht, mit Schwerpunkt Kondensation an Fenstern.

- Domain: `condensation_guard`
- Die Integration liefert **nur Entitäten**. Ansagen und Benachrichtigungen baut jeder selbst als Automation.

## Einrichtung

- Einmalig: Außentemperatur und relative Außenfeuchte.
- Je Raum: Temperatur, relative Feuchte, optional Fensterkontakt, U-Wert des Fensters, Schwellen.

## Begriffe

| Begriff                  | Bedeutung                                              |
| ------------------------ | ------------------------------------------------------ |
| Kondensationsabstand (K) | Temperatur der kältesten Stelle minus Taupunkt innen   |
| Faktor                   | nur intern, wird aus dem U-Wert des Fensters berechnet |

Berechnung: `Oberfläche = Ti − Faktor × (Ti − Ta)`, höchstens Ti, `Kondensationsabstand = Oberfläche − Taupunkt innen`.
In der Praxis haben sich bei älterem Isolierglas je nach Raum 0,40 bis 0,50 bewährt.

Der Nutzer wählt einen typischen U-Wert (1,1 / 1,5 / 1,9 / 2,7 / 5,0) oder trägt einen eigenen ein, der die Auswahl ersetzt. Der Faktor erscheint nicht in der Oberfläche.

`Faktor = 0,25 / (1 / U + 0,12)`: Der U-Wert enthält innen einen Wärmeübergangswiderstand von 0,13 m²K/W (Scheibenmitte). Für den kälteren Rand wird stattdessen mit 0,25 m²K/W gerechnet. Die bewährten 0,40 bis 0,50 entsprechen U-Werten von etwa 2,0 bis 2,6.

## Bewertung je Raum

Die erste zutreffende Zeile gilt.

| Zustand                                 | Bedingung                                                                  |
| --------------------------------------- | -------------------------------------------------------------------------- |
| Lüftet gerade / Fenster schließen       | Fenster offen (Kriterien zum Schließen noch festzulegen)                   |
| Kondensation                            | Kondensationsabstand ≤ 0 K                                                 |
| Lüften empfohlen                        | Abstand unter Schwelle oder Feuchte über Schwelle, außen absolut trockener |
| Kondensationsgefahr, Lüften hilft nicht | Abstand unter Schwelle, außen nicht trockener                              |
| Feuchte hoch, Lüften hilft nicht        | nur Feuchte über Schwelle, außen nicht trockener (typisch im Sommer)       |
| OK                                      | sonst                                                                      |

## Schwellen

Global einstellbar, je Raum überschreibbar. Der Raum-Dialog zeigt die globalen Werte vorausgefüllt. Unverändert werden sie nicht im Raum gespeichert, er folgt dann späteren globalen Änderungen.

| Schwelle                                    | Startwert |
| ------------------------------------------- | --------- |
| Kondensationsabstand für Lüftungsempfehlung | 1,5 K     |
| relative Feuchte                            | 60 %      |
| Außenluft absolut trockener um mindestens   | 1 g/m³    |

## Entitäten je Raum

Raumklima (Bewertung), Kondensationsabstand, Taupunkt, absolute Feuchte innen, „Lüften lohnt sich“ (standardmäßig deaktiviert).
Außen einmalig: Taupunkt und absolute Feuchte.

## Spätere Ausbaustufen

- **Heizen statt lüften:** eigener Zustand, wenn Lüften nötig wäre, die Außenluft aber nicht trockener ist.
- **Warnung bei zu kaltem Raum:** Startwert 16 °C.
- CO₂-Sensor je Raum, um Lüften wegen verbrauchter Luft zu empfehlen, auch wenn es außen feuchter ist.
- **Dashboard-Karte erweitern:** automatische Ansicht aller Räume.

## Dashboard-Karte (abgestimmter Aufbau)

1. Raumname und Bewertung
2. Messuhr Kondensationsabstand
3. Taupunkt direkt darunter
4. Innen: Temperatur, relative Feuchte, absolute Feuchte
5. Außen: Temperatur, relative Feuchte, absolute Feuchte

„Lüften lohnt sich“ steht nicht auf der Karte, das wäre neben der Bewertung doppelt.

Temperatur und relative Feuchte kommen direkt von den eingebundenen Sensoren. Die Integration legt dafür keine eigenen Entitäten an.

Die Karte `condensation-guard-card.js` liegt in der Integration und meldet sich selbst in der Kartenauswahl an. Eingestellt wird nur der Raum. Sie setzt die Standardkarten `tile`, `gauge` und `glance` zusammen. Welche Sensoren zum Raum gehören und ab welchem Kondensationsabstand die Messuhr grün ist, liest sie aus den Attributen der Entität „Raumklima“.
