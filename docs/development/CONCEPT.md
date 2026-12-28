# Condensation Guard: Konzept

Stand 27.12.2026. Home-Assistant-Integration, die das Raumklima überwacht, mit Schwerpunkt Kondensation an Fenstern.

- Domain: `condensation_guard`
- Die Integration liefert **nur Entitäten**. Ansagen und Benachrichtigungen baut jeder selbst als Automation.

## Einrichtung

- Einmalig: Außentemperatur und relative Außenfeuchte.
- Je Raum: Temperatur, relative Feuchte, optional Fensterkontakt, Fenster-/Dämmfaktor, Schwellen.

## Begriffe

| Begriff                  | Bedeutung                                                                     |
| ------------------------ | ----------------------------------------------------------------------------- |
| Kondensationsabstand (K) | Temperatur der kältesten Stelle minus Taupunkt innen                          |
| Fenster-/Dämmfaktor      | Isolierung von Gebäudehülle und Fenster, kleiner ist besser (wie beim U-Wert) |

Berechnung: `Oberfläche = Ti − Faktor × (Ti − Ta)`, höchstens Ti, `Kondensationsabstand = Oberfläche − Taupunkt innen`.
In der Praxis haben sich bei älterem Isolierglas je nach Raum 0,40 bis 0,50 bewährt.

Vorauswahl (grobe Startwerte, nicht aus einer Norm):

| Fenster                 | Fenster-/Dämmfaktor |
| ----------------------- | ------------------- |
| Neubau, 3-fach verglast | 0,25                |
| saniert, neueres 2-fach | 0,35                |
| älteres Isolierglas     | 0,50                |
| Einfachglas             | 0,70                |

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

Global einstellbar, je Raum überschreibbar.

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
- **U-Wert eintragen:** Die Integration rechnet ihn in die Fenster-/Dämmfaktor um. Ansatz: `Faktor = U × 0,25`, noch zu prüfen.
- CO₂-Sensor je Raum, um Lüften wegen verbrauchter Luft zu empfehlen, auch wenn es außen feuchter ist.
- **Dashboard-Karte:** fertige Karte je Raum, Aufbau wie unten. Als Varianten denkbar: eigene Karte mit Raumauswahl oder automatische Ansicht aller Räume.

## Dashboard-Karte (abgestimmter Aufbau)

1. Raumname und Bewertung
2. Messuhr Kondensationsabstand
3. Taupunkt direkt darunter
4. Innen: Temperatur, relative Feuchte, absolute Feuchte
5. Außen: Temperatur, relative Feuchte, absolute Feuchte

„Lüften lohnt sich“ steht nicht auf der Karte, das wäre neben der Bewertung doppelt.

Temperatur und relative Feuchte kommen direkt von den eingebundenen Sensoren. Die Integration legt dafür keine eigenen Entitäten an.

Beispiel mit Standardkarten für einen Raum „Schlafzimmer“, angezeigt und geprüft in Home Assistant 2026.12.3 (Desktop, Handybreite, dunkles Design). Die IDs der Integrations-Entitäten gelten, wenn der Raum bei Systemsprache Englisch angelegt wurde. Die Sensoren für Temperatur und Feuchte sind Platzhalter für die eigenen. `green` ist die Schwelle für den Kondensationsabstand und muss von Hand angepasst werden, wenn sie in der Integration geändert wird.

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: sensor.schlafzimmer_room_climate
    name: Schlafzimmer
  - type: gauge
    entity: sensor.schlafzimmer_condensation_margin
    name: Kondensationsabstand
    needle: true
    min: -5
    max: 5
    severity:
      red: -5
      yellow: 0
      green: 1.5
  - type: tile
    entity: sensor.schlafzimmer_dew_point
    name: Taupunkt
  - type: glance
    title: Innen
    columns: 3
    entities:
      - entity: sensor.schlafzimmer_temperatur
        name: Temperatur
      - entity: sensor.schlafzimmer_feuchte
        name: Rel. Feuchte
      - entity: sensor.schlafzimmer_absolute_humidity
        name: Abs. Feuchte
  - type: glance
    title: Außen
    columns: 3
    entities:
      - entity: sensor.aussen_temperatur
        name: Temperatur
      - entity: sensor.aussen_feuchte
        name: Rel. Feuchte
      - entity: sensor.outdoor_absolute_humidity
        name: Abs. Feuchte
```
