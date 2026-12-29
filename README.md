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

The integration provides entities and a dashboard card. It does not send notifications. It only changes a thermostat if you select one for a room, see [Raise the heating](#raise-the-heating).

## Entities

One device for each room:

| Entity                 | Meaning                                                 |
| ---------------------- | ------------------------------------------------------- |
| Room climate           | The assessment, see below                               |
| Condensation margin    | Distance of the coldest spot to the dew point in K      |
| Dew point              | Dew point of the room air                               |
| Absolute humidity      | Water content of the room air in g/m³                   |
| Ventilation worthwhile | On if the outdoor air is drier. Disabled by default     |
| Heating raised         | On while the setpoint is raised. Only with a thermostat |

An additional **Outdoor** device provides the dew point and absolute humidity of the outdoor air.

### Room climate

The first matching state applies:

| State                                        | Value for automations      | When                                                      |
| -------------------------------------------- | -------------------------- | --------------------------------------------------------- |
| Ventilating                                  | `ventilating`              | The window is open                                        |
| Condensation!                                | `condensation`             | The margin is 0 K or less                                 |
| Ventilation recommended                      | `ventilate`                | The margin is too small, and the outdoor air is drier     |
| Condensation risk, ventilating will not help | `risk_ventilation_useless` | The margin is too small, but the outdoor air is not drier |
| OK                                           | `ok`                       | Otherwise                                                 |

## Installation

1. In the Marketplace (HACS), add `https://github.com/open-supporterAC/Condensation-Guard` as a custom repository of the type **Integration**.
2. Download **Condensation Guard** and restart Home Assistant.
3. Go to **Settings** > **Devices & services** > **Add integration** and select **Condensation Guard**.
4. Select your outdoor temperature and humidity sensors.
5. On the integration page, select **Add room** for each room.

Home Assistant asks for an area after each step. It can make the area part of the entity IDs, so leave it empty at first if you want short IDs, and assign it later on the device page.

## Dashboard card

1. After installation and restart, reload the page in your browser.
2. Edit your dashboard, add a card, open the tab for all cards and search for **Condensation Guard**.
3. Select the room.

The card shows the assessment, the condensation margin and the dew point, plus temperature, relative and absolute humidity for indoors and outdoors. The gauge colors follow your settings.

## Configuration

**Each room:** temperature sensor, humidity sensor, an optional window contact, the U-value of the window, an optional threshold of its own, and optionally a thermostat.

**All rooms** (options of the integration):

| Threshold                                            | Default |
| ---------------------------------------------------- | ------- |
| Recommend ventilating below this condensation margin | 1.5 K   |
| Outdoor air must be absolutely drier by              | 1 g/m³  |

### U-value of the window

The U-value describes how much heat the window lets through. Lower is better. Select a typical value, or select **Custom value** and enter your own.

| Window                            | Typical U-value in W/(m²K) |
| --------------------------------- | -------------------------- |
| New building, triple glazing      | 1.1                        |
| Newer low-e double glazing        | 1.5                        |
| Low-e double glazing of the 1990s | 1.9                        |
| Older double glazing              | 2.7                        |
| Single glazing                    | 5.0                        |

To calibrate, watch the window: at the moment it starts to fog up, the margin should be about 0 K. If it is still clearly above 0 K, enter a higher U-value. If it is below 0 K while the window is dry, enter a lower one.

### Raise the heating

Useful at night, when nobody can react. Select a thermostat for the room to turn this on.

1. If the margin stays below 0 K for 1 hour and the window was closed all the time, the setpoint is raised by stage 1.
2. If the margin is still not above 0.3 K after 1 more hour, stage 2 is added.
3. As soon as the window is open or the margin is above 0.3 K, the old setpoint applies again.

| Setting                 | Default |
| ----------------------- | ------- |
| Stage 1                 | 1 °C    |
| Stage 2, 0 turns it off | 1 °C    |
| Highest setpoint        | 22 °C   |

- If you or a schedule change the thermostat meanwhile, that setpoint stays.
- The old setpoint survives a restart. It also applies again if the sensors fail for 1 hour, or if you remove the thermostat, the room or the integration.
- A thermostat that is off is left alone. One thermostat can only belong to one room.
- If the room is already much warmer than the setpoint, raising it may not start the heating.
- Heating removes no moisture. It only buys time until you ventilate.

## How it is calculated

```text
factor              = 0.25 / (1 / U-value + 0.12)
coldest spot        = indoor temperature - factor × (indoor temperature - outdoor temperature)
condensation margin = coldest spot - indoor dew point
```

The factor assumes that the edge of the window gets less warm air than the middle of the pane. The coldest spot is never assumed to be warmer than the room. The dew point uses the Magnus formula.

Only the window is assessed. With very good windows, a corner of an outside wall can be colder, and mold can grow there although the window stays dry.

The results are estimates. They do not replace a professional assessment of moisture or mold damage.

---

## Deutsch

Condensation Guard zeigt dir für jeden Raum, ob deine Fenster bald beschlagen und ob Lüften hilft.

> [!NOTE]
> Frühe Version (0.1.0). Lege vor der Installation ein Backup an. Benötigt Home Assistant 2026.12 oder neuer.

### Was die Integration macht

Kondenswasser entsteht, wenn die kälteste Stelle im Raum, meist das Fenster, den Taupunkt der Raumluft erreicht. Condensation Guard berechnet diesen Abstand aus deinen vorhandenen Sensoren. Außerdem vergleicht es den Wassergehalt der Luft innen und außen, denn bei feuchter Außenluft bringt Lüften nichts.

Die Integration liefert Entitäten und eine Dashboard-Karte. Sie verschickt keine Benachrichtigungen. Ein Thermostat verstellt sie nur, wenn du es bei einem Raum auswählst, siehe [Heizung anheben](#heizung-anheben).

### Entitäten

Ein Gerät je Raum:

| Entität                   | Bedeutung                                                       |
| ------------------------- | --------------------------------------------------------------- |
| Raumklima                 | die Bewertung, siehe unten                                      |
| Kondensationsabstand      | Abstand der kältesten Stelle zum Taupunkt in K                  |
| Taupunkt                  | Taupunkt der Raumluft                                           |
| Absolute Luftfeuchtigkeit | Wassergehalt der Raumluft in g/m³                               |
| Lüften lohnt sich         | an, wenn die Außenluft trockener ist; standardmäßig deaktiviert |
| Heizung angehoben         | an, solange der Sollwert angehoben ist; nur mit Thermostat      |

Dazu kommt das Gerät **Außen** mit Taupunkt und absoluter Feuchte der Außenluft.

Die Namen erscheinen in der Systemsprache von Home Assistant, die Zustände in der Sprache deines Profils.

#### Raumklima

Der erste zutreffende Zustand gilt:

| Zustand                                 | Wert für Automationen      | Wann                                            |
| --------------------------------------- | -------------------------- | ----------------------------------------------- |
| Lüftet gerade                           | `ventilating`              | Fenster ist offen                               |
| Kondensation!                           | `condensation`             | Abstand 0 K oder weniger                        |
| Lüften empfohlen                        | `ventilate`                | Abstand zu klein, Außenluft ist trockener       |
| Kondensationsgefahr, Lüften hilft nicht | `risk_ventilation_useless` | Abstand zu klein, Außenluft ist nicht trockener |
| OK                                      | `ok`                       | sonst                                           |

### Integration installieren

1. Füge im Marketplace (HACS) `https://github.com/open-supporterAC/Condensation-Guard` als benutzerdefiniertes Repository vom Typ **Integration** hinzu.
2. Lade **Condensation Guard** herunter und starte Home Assistant neu.
3. Öffne **Einstellungen** > **Geräte & Dienste** > **Integration hinzufügen** und wähle **Condensation Guard**.
4. Wähle deine Sensoren für Außentemperatur und Außenfeuchte.
5. Lege auf der Seite der Integration mit **Raum hinzufügen** jeden Raum an.

Home Assistant fragt nach jedem Schritt nach einem Bereich. Der Bereich kann Teil der Entitäts-IDs werden. Für kurze IDs lässt du ihn zuerst leer und trägst ihn später auf der Geräteseite ein.

### Dashboard-Karte

1. Lade nach Installation und Neustart die Seite im Browser neu.
2. Bearbeite dein Dashboard, füge eine Karte hinzu, öffne **Nach Karte** und suche **Condensation Guard**.
3. Wähle den Raum.

Die Karte zeigt Bewertung, Kondensationsabstand und Taupunkt sowie Temperatur, relative und absolute Feuchte für innen und außen. Die Farben der Messuhr folgen deinen Einstellungen.

### Einstellungen

**Je Raum:** Temperatursensor, Feuchtesensor, optional ein Fensterkontakt, der U-Wert des Fensters, optional eine eigene Schwelle und optional ein Thermostat.

**Für alle Räume** (Optionen der Integration):

| Schwelle                                           | Startwert |
| -------------------------------------------------- | --------- |
| Lüften empfehlen unter diesem Kondensationsabstand | 1,5 K     |
| Außenluft muss absolut trockener sein um           | 1 g/m³    |

#### U-Wert des Fensters

Der U-Wert beschreibt, wie viel Wärme das Fenster durchlässt. Kleiner ist besser. Wähle einen typischen Wert, oder wähle **Eigener Wert** und trage deinen ein.

| Fenster                           | Typischer U-Wert in W/(m²K) |
| --------------------------------- | --------------------------- |
| Neubau, 3-fach verglast           | 1,1                         |
| Neueres 2-fach-Wärmeschutzglas    | 1,5                         |
| 2-fach-Wärmeschutzglas der 1990er | 1,9                         |
| Älteres Isolierglas               | 2,7                         |
| Einfachglas                       | 5,0                         |

Zum Einstellen beobachtest du das Fenster: Wenn es gerade anfängt zu beschlagen, sollte der Abstand etwa 0 K sein. Liegt er dann noch deutlich über 0 K, trage einen höheren U-Wert ein. Liegt er unter 0 K und das Fenster ist trocken, trage einen niedrigeren ein.

#### Heizung anheben

Hilfreich in der Nacht, wenn niemand reagieren kann. Zum Einschalten wählst du beim Raum ein Thermostat aus.

1. Liegt der Abstand 1 Stunde lang unter 0 K und war das Fenster die ganze Zeit zu, wird der Sollwert um Stufe 1 angehoben.
2. Liegt der Abstand nach 1 weiteren Stunde noch nicht über 0,3 K, kommt Stufe 2 dazu.
3. Sobald das Fenster offen ist oder der Abstand über 0,3 K liegt, gilt wieder der alte Sollwert.

| Einstellung                 | Startwert |
| --------------------------- | --------- |
| Stufe 1                     | 1 °C      |
| Stufe 2, 0 schaltet sie aus | 1 °C      |
| Höchster Sollwert           | 22 °C     |

- Verstellst du oder ein Zeitplan das Thermostat in dieser Zeit, bleibt dieser Sollwert.
- Der alte Sollwert übersteht einen Neustart. Er gilt auch wieder, wenn die Sensoren 1 Stunde ausfallen oder du das Thermostat, den Raum oder die Integration entfernst.
- Ein ausgeschaltetes Thermostat bleibt unberührt. Jedes Thermostat kann nur zu einem Raum gehören.
- Ist der Raum schon deutlich wärmer als der Sollwert, springt die Heizung durch das Anheben eventuell nicht an.
- Heizen entfernt keine Feuchtigkeit. Es verschafft nur Zeit bis zum nächsten Lüften.

### So wird gerechnet

```text
Faktor               = 0,25 / (1 / U-Wert + 0,12)
kälteste Stelle      = Innentemperatur - Faktor × (Innentemperatur - Außentemperatur)
Kondensationsabstand = kälteste Stelle - Taupunkt innen
```

Der Faktor nimmt an, dass der Fensterrand weniger warme Luft abbekommt als die Scheibenmitte. Die kälteste Stelle wird nie wärmer als der Raum angenommen. Der Taupunkt wird mit der Magnus-Formel berechnet.

Bewertet wird nur das Fenster. Bei sehr guten Fenstern kann eine Außenwandecke kälter sein, und dort kann Schimmel entstehen, obwohl das Fenster trocken bleibt.

Die Ergebnisse sind Schätzwerte. Sie ersetzen keine fachliche Beurteilung von Feuchte- oder Schimmelschäden.

---

## License / Lizenz

[MIT](LICENSE). Based on / basiert auf [ha-integration-blueprint](https://github.com/jpawlowski/ha-integration-blueprint).
