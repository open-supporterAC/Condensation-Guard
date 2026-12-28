<p align="center">
  <img src="https://raw.githubusercontent.com/open-supporterAC/Condensation-Guard/main/custom_components/condensation_guard/brand/icon.png" alt="Condensation Guard" width="128">
</p>

# Condensation Guard

A Home Assistant integration that tells you, for each room, whether your windows are about to fog up and whether ventilating will help.

**[Deutsche Anleitung](#deutsch)**

> [!NOTE]
> Early version (0.1.0). Create a backup before you install it. Requires Home Assistant 2026.12 or newer.

## What it does

Condensation forms when the coldest spot in a room, usually the window, drops to the dew point of the room air. Condensation Guard calculates that distance from sensors you already have. It also compares the water content of the indoor and outdoor air, because humid outdoor air makes ventilating pointless.

The integration only provides entities. It does not switch anything and does not send notifications.

## Entities

One device for each room:

| Entity                 | Meaning                                             |
| ---------------------- | --------------------------------------------------- |
| Room climate           | The assessment, see below                           |
| Condensation margin    | Distance of the coldest spot to the dew point in K  |
| Dew point              | Dew point of the room air                           |
| Absolute humidity      | Water content of the room air in g/m³               |
| Ventilation worthwhile | On if the outdoor air is drier. Disabled by default |

An additional **Outdoor** device provides the dew point and absolute humidity of the outdoor air.

### Room climate

The first matching state applies:

| State                                        | Value for automations       | When                                                                           |
| -------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------ |
| Ventilating                                  | `ventilating`               | The window is open                                                             |
| Condensation!                                | `condensation`              | The margin is 0 K or less                                                      |
| Ventilation recommended                      | `ventilate`                 | The margin is too small or the humidity too high, and the outdoor air is drier |
| Condensation risk, ventilating will not help | `risk_ventilation_useless`  | The margin is too small, but the outdoor air is not drier                      |
| Humidity high, ventilating will not help     | `humid_ventilation_useless` | Only the humidity is too high, and the outdoor air is not drier                |
| OK                                           | `ok`                        | Otherwise                                                                      |

## Installation

1. In the Marketplace (HACS), add `https://github.com/open-supporterAC/Condensation-Guard` as a custom repository of the type **Integration**.
2. Download **Condensation Guard** and restart Home Assistant.
3. Go to **Settings** > **Devices & services** > **Add integration** and select **Condensation Guard**.
4. Select your outdoor temperature and humidity sensors.
5. On the integration page, select **Add room** for each room.

## Configuration

**Each room:** temperature sensor, humidity sensor, an optional window contact, the window/insulation factor, and optional thresholds of its own.

**All rooms** (options of the integration):

| Threshold                                            | Default |
| ---------------------------------------------------- | ------- |
| Recommend ventilating below this condensation margin | 2 K     |
| Recommend ventilating above this relative humidity   | 55 %    |
| Outdoor air must be absolutely drier by              | 1 g/m³  |

### Window/insulation factor

The factor describes how cold the coldest spot gets. Lower is better, like a U-value. 0 means as warm as the room, 1 as cold as outside.

| Window                          | Starting value |
| ------------------------------- | -------------- |
| New building, triple glazing    | 0.25           |
| Renovated, newer double glazing | 0.35           |
| Older double glazing            | 0.50           |
| Single glazing                  | 0.70           |

These are rough starting values. To calibrate, watch the window: at the moment it starts to fog up, the margin should be about 0 K. If it is still clearly above 0 K, increase the factor. If it is below 0 K while the window is dry, decrease it.

## How it is calculated

```text
coldest spot        = indoor temperature - factor × (indoor temperature - outdoor temperature)
condensation margin = coldest spot - indoor dew point
```

The coldest spot is never assumed to be warmer than the room. The dew point uses the Magnus formula.

The results are estimates. They do not replace a professional assessment of moisture or mold damage.

---

## Deutsch

Condensation Guard zeigt dir für jeden Raum, ob deine Fenster bald beschlagen und ob Lüften hilft.

> [!NOTE]
> Frühe Version (0.1.0). Lege vor der Installation ein Backup an. Benötigt Home Assistant 2026.12 oder neuer.

### Was die Integration macht

Kondenswasser entsteht, wenn die kälteste Stelle im Raum, meist das Fenster, den Taupunkt der Raumluft erreicht. Condensation Guard berechnet diesen Abstand aus deinen vorhandenen Sensoren. Außerdem vergleicht es den Wassergehalt der Luft innen und außen, denn bei feuchter Außenluft bringt Lüften nichts.

Die Integration liefert nur Entitäten. Sie schaltet nichts und verschickt keine Benachrichtigungen.

### Entitäten

Ein Gerät je Raum:

| Entität                   | Bedeutung                                                       |
| ------------------------- | --------------------------------------------------------------- |
| Raumklima                 | die Bewertung, siehe unten                                      |
| Kondensationsabstand      | Abstand der kältesten Stelle zum Taupunkt in K                  |
| Taupunkt                  | Taupunkt der Raumluft                                           |
| Absolute Luftfeuchtigkeit | Wassergehalt der Raumluft in g/m³                               |
| Lüften lohnt sich         | an, wenn die Außenluft trockener ist; standardmäßig deaktiviert |

Dazu kommt das Gerät **Außen** mit Taupunkt und absoluter Feuchte der Außenluft.

Die Namen erscheinen in der Systemsprache von Home Assistant, die Zustände in der Sprache deines Profils.

#### Raumklima

Der erste zutreffende Zustand gilt:

| Zustand                                 | Wert für Automationen       | Wann                                                           |
| --------------------------------------- | --------------------------- | -------------------------------------------------------------- |
| Lüftet gerade                           | `ventilating`               | Fenster ist offen                                              |
| Kondensation!                           | `condensation`              | Abstand 0 K oder weniger                                       |
| Lüften empfohlen                        | `ventilate`                 | Abstand zu klein oder Feuchte zu hoch, Außenluft ist trockener |
| Kondensationsgefahr, Lüften hilft nicht | `risk_ventilation_useless`  | Abstand zu klein, Außenluft ist nicht trockener                |
| Feuchte hoch, Lüften hilft nicht        | `humid_ventilation_useless` | nur die Feuchte ist zu hoch, Außenluft ist nicht trockener     |
| OK                                      | `ok`                        | sonst                                                          |

### Integration installieren

1. Füge im Marketplace (HACS) `https://github.com/open-supporterAC/Condensation-Guard` als benutzerdefiniertes Repository vom Typ **Integration** hinzu.
2. Lade **Condensation Guard** herunter und starte Home Assistant neu.
3. Öffne **Einstellungen** > **Geräte & Dienste** > **Integration hinzufügen** und wähle **Condensation Guard**.
4. Wähle deine Sensoren für Außentemperatur und Außenfeuchte.
5. Lege auf der Seite der Integration mit **Raum hinzufügen** jeden Raum an.

### Einstellungen

**Je Raum:** Temperatursensor, Feuchtesensor, optional ein Fensterkontakt, der Fenster-/Dämmfaktor und optional eigene Schwellen.

**Für alle Räume** (Optionen der Integration):

| Schwelle                                           | Startwert |
| -------------------------------------------------- | --------- |
| Lüften empfehlen unter diesem Kondensationsabstand | 2 K       |
| Lüften empfehlen über dieser relativen Feuchte     | 55 %      |
| Außenluft muss absolut trockener sein um           | 1 g/m³    |

#### Fenster-/Dämmfaktor

Der Faktor beschreibt, wie kalt die kälteste Stelle wird. Kleiner ist besser, wie beim U-Wert. 0 bedeutet so warm wie der Raum, 1 so kalt wie draußen.

| Fenster                 | Startwert |
| ----------------------- | --------- |
| Neubau, 3-fach verglast | 0,25      |
| Saniert, neueres 2-fach | 0,35      |
| Älteres Isolierglas     | 0,50      |
| Einfachglas             | 0,70      |

Das sind grobe Startwerte. Zum Einstellen beobachtest du das Fenster: Wenn es gerade anfängt zu beschlagen, sollte der Abstand etwa 0 K sein. Liegt er dann noch deutlich über 0 K, erhöhe den Faktor. Liegt er unter 0 K und das Fenster ist trocken, verringere ihn.

### So wird gerechnet

```text
kälteste Stelle      = Innentemperatur - Faktor × (Innentemperatur - Außentemperatur)
Kondensationsabstand = kälteste Stelle - Taupunkt innen
```

Die kälteste Stelle wird nie wärmer als der Raum angenommen. Der Taupunkt wird mit der Magnus-Formel berechnet.

Die Ergebnisse sind Schätzwerte. Sie ersetzen keine fachliche Beurteilung von Feuchte- oder Schimmelschäden.

---

## License / Lizenz

[MIT](LICENSE). Based on / basiert auf [ha-integration-blueprint](https://github.com/jpawlowski/ha-integration-blueprint).
