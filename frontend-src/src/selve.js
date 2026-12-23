// What the values of the Selve gateway protocol (XML specification 2.0.2) mean.
// Pure functions and tables, no UI: tested in tests/selve.test.mjs.

// Ids per table (section numbers of the specification).
export const LIMITS = { device: 64, iveo: 64, group: 32, sensor: 8, sender: 63, sensim: 8 };

// Radio addresses a manual entry may have (4.13, 5.10, 7.10).
export const ADDRESS_RANGES = {
  device: [0x000000, 0x7fffff],
  sender: [0x800000, 0xbfffff],
  sensor: [0xd80000, 0xefffff],
};

// 4.11: actuator types; 0 only appears when reading. `kind` picks icon and wording.
export const DEVICE_TYPES = [
  { value: "UNKNOWN", id: 0, kind: "cover" },
  { value: "SHUTTER", id: 1, kind: "cover" },
  { value: "BLIND", id: 2, kind: "cover" },
  { value: "AWNING", id: 3, kind: "awning" },
  { value: "SWITCH", id: 4, kind: "switch" },
  { value: "DIMMER", id: 5, kind: "switch" },
  { value: "NIGHT_LIGHT", id: 6, kind: "switch" },
  { value: "DRAWN_LIGHT", id: 7, kind: "switch" },
  { value: "HEATING", id: 8, kind: "switch" },
  { value: "COOLING", id: 9, kind: "switch" },
  { value: "SWITCHDAY", id: 10, kind: "switch" },
  { value: "GATEWAY", id: 11, kind: "switch" },
];
export const deviceType = (id) => DEVICE_TYPES[id] || DEVICE_TYPES[0];

/**
 * Position as the user reads it. The gateway counts 0 = top / retracted / off
 * to 100 = bottom / extended / on; a cover is shown as "open %" like in Home
 * Assistant, everything else as it is. The same function converts back.
 */
export const displayPercent = (kind, value) =>
  value === null || value === undefined ? null : kind === "cover" ? 100 - value : value;

// Names of numeric protocol values; the UI translates "<table>.<NAME>".
export const NAMES = {
  movement: ["UNKNOWN", "STOPPED", "UP", "DOWN"], // 4.8
  deviceState: ["UNUSED", "USED", "TEMPORARY", "STALLED"], // 4.7
  dayMode: ["UNKNOWN", "NIGHT", "DAWN", "DAY", "DUSK"], // 4.8
  scan: ["IDLE", "RUN", "VERIFY", "END_SUCCESS", "END_FAILED"], // 4.4
  teach: ["IDLE", "RUN", "END_SUCCESS"], // 5.4, 7.4
  gateway: ["BOOTLOADER", "UPDATE", "STARTUP", "READY"], // 2.2
  sensorState: ["INVALID", "AVAILABLE", "LOW_BATTERY", "COMMUNICATION_LOSS", "TESTMODE", "SERVICEMODE"], // 5.7
  wind: ["NONE", "NO_ALARM", "ALARM"], // 5.1.3
  rain: ["NONE", "NO_ALARM", "ALARM"],
  temp: ["NONE", "NORMAL", "FREEZING", "HEAT"],
  light: ["NONE", "DARK", "DAWN", "NORMAL", "LIGHT"],
  senderEvent: ["UNKNOWN", "DRIVEUP", "DRIVEDOWN", "STOP", "POS1", "POS2", "SAVEPOS1", "SAVEPOS2",
    "AUTO", "MAN", "NAME", "KEYRELEASE", "SELECT", "DELETE"], // 7.1.4
};
export const nameOf = (table, value) => NAMES[table][Number(value)] || NAMES[table][0];
// The gateway table has no entry for "nothing": a state that could not be read is null.
export const gatewayState = (value) => (value === null || value === undefined ? null : NAMES.gateway[Number(value)] || null);

// Flags of an actuator (4.8) in the order they matter to the user.
export const DEVICE_FLAGS = ["unreachable", "obstructed", "overload", "alarm", "windAlarm",
  "rainAlarm", "freezingAlarm", "lostSensor", "gatewayNotLearned"];

// 5.1.3: analog sensor values are steps of a physical unit; -1 means not available.
export const ANALOG = {
  temp_analog: { step: 0.5, offset: -40, max: 250, unit: "°C" },
  wind_analog: { step: 0.5, offset: 0, max: 100, unit: "m/s" },
  sun_1_analog: { step: 0.5, offset: 0, max: 250, unit: "kLux" },
  sun_2_analog: { step: 0.5, offset: 0, max: 250, unit: "kLux" },
  sun_3_analog: { step: 0.5, offset: 0, max: 250, unit: "kLux" },
  day_light_analog: { step: 4, offset: 0, max: 250, unit: "Lux" },
};
export const DIGITAL = { wind_digital: "wind", rain_digital: "rain", temp_digital: "temp", light_digital: "light" };

/** Raw analog value to its physical value, null when not available. */
export function fromRaw(key, raw) {
  const def = ANALOG[key];
  if (raw === null || raw === undefined || Number(raw) < 0 || Number.isNaN(Number(raw))) return null;
  return Number(raw) * def.step + def.offset;
}

/** Physical value to the raw value the gateway expects; null becomes -1. */
export function toRaw(key, value) {
  const def = ANALOG[key];
  if (value === null || value === undefined || value === "") return -1;
  return Math.min(def.max, Math.max(0, Math.round((Number(value) - def.offset) / def.step)));
}

export function formatAnalog(key, raw) {
  const value = fromRaw(key, raw);
  return value === null ? null : `${Number.isInteger(value) ? value : value.toFixed(1)} ${ANALOG[key].unit}`;
}

// Names: at most 23 bytes of UTF-8 and none of & < > " ' (1.2).
export const LABEL_BYTES = 23;
export const labelBytes = (text) => new TextEncoder().encode(String(text ?? "")).length;
export function labelError(text) {
  const value = String(text ?? "").trim(); // names are stored without the spaces around them
  if (!value) return "empty";
  if (/[&<>"']/.test(value)) return "forbidden";
  if (labelBytes(value) > LABEL_BYTES) return "tooLong";
  return null;
}

/** Radio address as the 6-digit hex number printed on Selve devices. */
export function hexAddress(address) {
  const number = Number(address);
  if (address === null || address === undefined || address === "" || Number.isNaN(number)) return "";
  return "0x" + number.toString(16).toUpperCase().padStart(6, "0");
}

/** A radio address as printed on the device: hexadecimal, with or without "0x"; null if invalid. */
export function parseAddress(text, min = 0, max = 0xffffff) {
  const value = String(text ?? "").trim();
  const number = /^(0x)?[0-9a-f]+$/i.test(value) ? parseInt(value, 16) : NaN;
  return Number.isInteger(number) && number >= min && number <= max ? number : null;
}

/** Lowest ids not used yet, e.g. for a new group. */
export function freeIds(used, limit) {
  if (!used) return []; // the list is not known: nothing may be taken for free
  const taken = new Set(used.map(Number));
  return Array.from({ length: limit }, (_, i) => i).filter((i) => !taken.has(i));
}

/** A name as the gateway stores it; libraries before 2.6.1 report an empty one as "None". */
export const cleanName = (name) => (!name || name === "None" ? "" : name);

/** The entry to show after a read again: a failed one keeps what was known. */
export const keepReadable = (old, fresh) => (fresh.missing && old ? old : fresh);

/** The reason of the first failed call when every one of them failed, else null. */
export const firstFailure = (rows) =>
  rows.length && rows.every((row) => !row.ok) ? { kind: rows[0].kind, detail: rows[0].error } : null;

/** 8 byte base64 mask to the ids whose bit is set (bit 0 of byte 0 is id 0). */
export function maskToIds(mask) {
  const bytes = Array.from(atob(mask || ""), (c) => c.charCodeAt(0));
  const ids = [];
  bytes.forEach((byte, index) => {
    for (let bit = 0; bit < 8; bit++) if (byte & (1 << bit)) ids.push(index * 8 + bit);
  });
  return ids;
}

/** Whether a call only reads; the log view hides those by default. */
export const isRead = (service) =>
  /(_get_|^get_|_result$|^group_read$|^ping_gateway$|^gateway_state$|_update_values$)/.test(service);

/** Whether the log view shows an entry; a failed read is never hidden. */
export function showLogEntry(entry, filter, showReads) {
  if (!showReads && entry.kind === "call" && entry.ok && isRead(entry.name)) return false;
  if (filter === "error") return !entry.ok;
  return filter === "all" || entry.kind === filter;
}
