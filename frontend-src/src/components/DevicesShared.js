// What the pages for commeo actuators, IVEO actuators and groups have in common.
import { mdiBlinds, mdiLightbulbOutline, mdiStorefrontOutline, mdiWindowShutter } from "@quasar/extras/mdi-v6";
import { t } from "src/i18n";
import { DEVICE_TYPES, displayPercent } from "src/selve";

const ICONS = { cover: mdiWindowShutter, awning: mdiStorefrontOutline, switch: mdiLightbulbOutline };

/** Icon for an entry of DEVICE_TYPES. */
export const typeIcon = (type) => (type.value === "BLIND" ? mdiBlinds : ICONS[type.kind]);

/** Options for choosing a type; "unknown" (0) can only be read, never written. */
export const typeOptions = () =>
  DEVICE_TYPES.filter((type) => type.id > 0).map((type) => ({ label: t(`type.${type.value}`), value: type.value }));

/** "Open", "30 % open", "Extended", "On" ... for a position in the gateway's counting (0 = top). */
export function positionText(kind, value) {
  if (value === null || value === undefined) return t("position.unknown");
  if (value <= 0) return t(`position.${kind}.start`);
  if (value >= 100) return t(`position.${kind}.end`);
  return t(`position.${kind}.partial`, { percent: displayPercent(kind, value) });
}
