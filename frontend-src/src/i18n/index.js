// A small translation table: German and English, picked from the browser language.
// One file per page in de/ and en/, each a flat object of "page.key": "text" entries.
import { ref } from "vue";

import deCommon from "./de/common";
import deDevices from "./de/devices";
import deIveo from "./de/iveo";
import deGroups from "./de/groups";
import deSensors from "./de/sensors";
import deSenders from "./de/senders";
import deSensim from "./de/sensim";
import deGateway from "./de/gateway";
import deLog from "./de/log";
import enCommon from "./en/common";
import enDevices from "./en/devices";
import enIveo from "./en/iveo";
import enGroups from "./en/groups";
import enSensors from "./en/sensors";
import enSenders from "./en/senders";
import enSensim from "./en/sensim";
import enGateway from "./en/gateway";
import enLog from "./en/log";

const messages = {
  de: Object.assign({}, deCommon, deDevices, deIveo, deGroups, deSensors, deSenders, deSensim, deGateway, deLog),
  en: Object.assign({}, enCommon, enDevices, enIveo, enGroups, enSensors, enSenders, enSensim, enGateway, enLog),
};

const STORAGE_KEY = "selve-configurator-language";
function initial() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved in messages) return saved;
  } catch {
    // storage is not available in every embedding
  }
  return (navigator.language || "en").toLowerCase().startsWith("de") ? "de" : "en";
}

export const locale = ref(initial());

export function setLocale(value) {
  locale.value = value;
  try {
    localStorage.setItem(STORAGE_KEY, value);
  } catch {
    // see above
  }
}

/** Text for a key; {name} placeholders are filled from params. */
export function t(key, params) {
  const text = messages[locale.value][key] ?? messages.en[key] ?? key;
  return params ? text.replace(/\{(\w+)\}/g, (_, name) => params[name] ?? "") : text;
}

/** Whether a key has a text, e.g. for optional hints. */
export const has = (key) => key in messages[locale.value] || key in messages.en;
