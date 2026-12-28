/* Dashboard card for one room, built from Home Assistant's own cards. */

const DOMAIN = "condensation_guard";
const TYPE = "condensation-guard-card";

const TEXTS = {
  en: {
    description: "Room climate and condensation margin of a room",
    room: "Room",
    margin: "Condensation margin",
    dewPoint: "Dew point",
    indoor: "Indoor",
    outdoor: "Outdoor",
    temperature: "Temperature",
    relative: "Rel. humidity",
    absolute: "Abs. humidity",
  },
  de: {
    description: "Raumklima und Kondensationsabstand eines Raums",
    room: "Raum",
    margin: "Kondensationsabstand",
    dewPoint: "Taupunkt",
    indoor: "Innen",
    outdoor: "Außen",
    temperature: "Temperatur",
    relative: "Rel. Feuchte",
    absolute: "Abs. Feuchte",
  },
};

const texts = (language) => TEXTS[(language || "").split("-")[0]] || TEXTS.en;

const ownEntities = (hass) => Object.values(hass.entities).filter((entity) => entity.platform === DOMAIN);

const isRoom = (entity) => entity.translation_key === "room_climate";

const isAbsoluteHumidity = (hass, entity) =>
  hass.states[entity.entity_id]?.attributes.device_class === "absolute_humidity";

function buildCards(hass, entityId) {
  const text = texts(hass.locale?.language || hass.language);
  const own = ownEntities(hass);
  const deviceId = hass.entities[entityId]?.device_id;
  const device = hass.devices[deviceId];
  const inRoom = own.filter((entity) => entity.device_id === deviceId);
  const byKey = (key) => inRoom.find((entity) => entity.translation_key === key)?.entity_id;

  const roomDevices = new Set(own.filter(isRoom).map((entity) => entity.device_id));
  const outdoorHumidity = own.find(
    (entity) => !roomDevices.has(entity.device_id) && isAbsoluteHumidity(hass, entity)
  )?.entity_id;

  const source = hass.states[entityId]?.attributes || {};
  const threshold = source.min_margin ?? 1.5;
  const margin = byKey("condensation_margin");
  const dewPoint = byKey("dew_point");

  const values = (title, temperature, relative, absolute) => {
    const entities = [
      { entity: temperature, name: text.temperature },
      { entity: relative, name: text.relative },
      { entity: absolute, name: text.absolute },
    ].filter((row) => row.entity);
    return entities.length > 0 && { type: "glance", title, columns: entities.length, entities };
  };

  return [
    { type: "tile", entity: entityId, name: device?.name_by_user || device?.name || entityId },
    margin && {
      type: "gauge",
      entity: margin,
      name: text.margin,
      needle: true,
      min: -5,
      max: Math.max(5, threshold + 2),
      severity: { red: -5, yellow: 0, green: threshold },
    },
    dewPoint && { type: "tile", entity: dewPoint, name: text.dewPoint },
    values(
      text.indoor,
      source.temperature_entity,
      source.humidity_entity,
      inRoom.find((entity) => isAbsoluteHumidity(hass, entity))?.entity_id
    ),
    values(text.outdoor, source.outdoor_temperature_entity, source.outdoor_humidity_entity, outdoorHumidity),
  ].filter(Boolean);
}

class CondensationGuardCard extends HTMLElement {
  static getStubConfig(hass) {
    return { entity: ownEntities(hass).find(isRoom)?.entity_id || "" };
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: { entity: { filter: { integration: DOMAIN, domain: "sensor", device_class: "enum" } } },
        },
      ],
      computeLabel: () => texts(document.documentElement.lang).room,
    };
  }

  setConfig(config) {
    if (!config.entity) {
      throw new Error("Select a room (entity)");
    }
    this._config = config;
    this._built = undefined;
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  getCardSize() {
    return 10;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  async _update() {
    if (!this._hass || !this._config) {
      return;
    }
    // An unavailable sensor has no attributes: keep the cards that are already shown
    const unavailable = this._hass.states[this._config.entity]?.state === "unavailable";
    if (!this._built || !unavailable) {
      const cards = buildCards(this._hass, this._config.entity);
      const built = JSON.stringify(cards);
      if (built !== this._built) {
        this._built = built;
        const helpers = await window.loadCardHelpers();
        if (built !== this._built) {
          return;
        }
        const card = helpers.createCardElement({ type: "vertical-stack", cards });
        card.addEventListener("ll-upgrade", (event) => {
          event.stopPropagation();
          card.hass = this._hass;
        });
        card.addEventListener("ll-rebuild", (event) => {
          event.stopPropagation();
          this._built = undefined;
          this._update();
        });
        this._card = card;
        this.replaceChildren(card);
      }
    }
    if (this._card) {
      this._card.hass = this._hass;
    }
  }
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, CondensationGuardCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: TYPE,
    name: "Condensation Guard",
    // Read when the picker opens: the language is not known yet while this file loads
    get description() {
      return texts(document.documentElement.lang).description;
    },
    preview: true,
    documentationURL: "https://github.com/open-supporterAC/Condensation-Guard",
    getEntitySuggestion: (hass, entityId) => {
      const entity = hass.entities[entityId];
      const room =
        entity?.platform === DOMAIN &&
        ownEntities(hass).find((other) => isRoom(other) && other.device_id === entity.device_id);
      return room ? { config: { type: `custom:${TYPE}`, entity: room.entity_id } } : null;
    },
  });
}
