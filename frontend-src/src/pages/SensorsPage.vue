<template>
  <page-frame
    :title="$t('nav.sensors')"
    :subtitle="$t('sensors.subtitle')"
    :loading="loading"
    :error="error"
    :ready="sensors !== null"
    :empty="sensors && !sensors.length ? $t('sensors.empty') : ''"
    :empty-icon="mdiWeatherPartlyCloudy"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn unelevated color="primary" :icon="mdiPlus" :label="$t('sensors.teach')" :disable="full" @click="teaching = true">
        <q-tooltip v-if="full">{{ $t("sensors.full", { max: LIMITS.sensor }) }}</q-tooltip>
      </q-btn>
      <item-menu :entries="pageMenu" />
    </template>

    <div v-if="full" class="sc-note q-mb-md">
      <q-icon :name="mdiInformationOutline" size="20px" />
      <div>{{ $t("sensors.full", { max: LIMITS.sensor }) }}</div>
    </div>

    <div class="sc-grid">
      <item-card
        v-for="sensor in sensors"
        :key="sensor.id"
        :icon="mdiWeatherPartlyCloudy"
        :tone="toneOf(sensor)"
        :title="sensor.name || $t('sensors.unnamed', { id: sensor.id })"
        :caption="`ID ${sensor.id} · ${hexAddress(sensor.address) || '–'}`"
      >
        <template #top><item-menu :entries="menuOf(sensor)" /></template>
        <q-card-section v-if="sensor.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <q-card-section v-else class="q-pt-none q-gutter-y-sm">
          <div><span class="sc-chip" :class="stateTone[sensor.state]">{{ $t(`sensorState.${sensor.state}`) }}</span></div>
          <dl v-if="rowsOf(sensor).length" class="sc-facts">
            <template v-for="row in rowsOf(sensor)" :key="row.key">
              <dt>{{ row.label }}</dt>
              <dd>
                <span v-if="row.tone" class="sc-chip" :class="row.tone">{{ row.text }}</span>
                <template v-else>{{ row.text }}</template>
              </dd>
            </template>
          </dl>
          <div v-else class="sc-muted">{{ $t("sensors.noValues") }}</div>
        </q-card-section>
      </item-card>
    </div>

    <teach-dialog v-model="teaching" kind="sensor" @changed="reload(true)" />
    <manual-entry-dialog
      v-model="adding"
      kind="sensor"
      :used-ids="current ? sensors.map((sensor) => sensor.id) : null"
      @saved="reload(true)"
    />
  </page-frame>
</template>

<script setup>
import { computed, ref } from "vue";
import { mdiDeleteOutline, mdiInformationOutline, mdiPencil, mdiPlus, mdiWeatherPartlyCloudy } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askName, confirm, perform, useLoader } from "src/actions";
import { loadSensors } from "src/data";
import { t } from "src/i18n";
import { ANALOG, DIGITAL, LIMITS, formatAnalog, hexAddress, nameOf } from "src/selve";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import ManualEntryDialog from "components/ManualEntryDialog.vue";
import PageFrame from "components/PageFrame.vue";
import TeachDialog from "components/TeachDialog.vue";

const { data: sensors, loading, error, current, reload } = useLoader(loadSensors);

const teaching = ref(false);
const adding = ref(false);
const full = computed(() => (sensors.value || []).length >= LIMITS.sensor);

const stateTone = {
  AVAILABLE: "is-ok",
  LOW_BATTERY: "is-warning",
  TESTMODE: "is-warning",
  SERVICEMODE: "is-warning",
  COMMUNICATION_LOSS: "is-error",
  INVALID: "",
};
// Digital values that deserve attention, by "<table>.<NAME>".
const alarmTone = { "wind.ALARM": "is-error", "rain.ALARM": "is-error", "temp.FREEZING": "is-warning" };

// Only what the sensor really reports: digital 0 = no such probe or no data yet, analog -1 = not available.
function rowsOf(sensor) {
  const rows = [];
  for (const [key, table] of Object.entries(DIGITAL)) {
    const value = sensor.values[key];
    if (!value) continue;
    const name = nameOf(table, value);
    rows.push({ key, label: t(`digital.${key}`), text: t(`${table}.${name}`), tone: alarmTone[`${table}.${name}`] || "" });
  }
  for (const key of Object.keys(ANALOG)) {
    const text = formatAnalog(key, sensor.values[key]);
    if (text) rows.push({ key, label: t(`analog.${key}`), text, tone: "" });
  }
  return rows;
}

const toneOf = (sensor) => {
  if (sensor.missing || sensor.state === "COMMUNICATION_LOSS") return "problem";
  return rowsOf(sensor).some((row) => row.tone === "is-error") ? "problem" : "";
};

const pageMenu = computed(() => [
  { header: t("common.expert") },
  { label: t("sensors.addManually"), icon: mdiPlus, disable: !current.value, action: () => (adding.value = true) },
]);

const menuOf = (sensor) => [
  { label: t("common.rename"), icon: mdiPencil, action: () => rename(sensor) },
  { separator: true },
  { label: t("common.delete"), icon: mdiDeleteOutline, danger: true, action: () => remove(sensor) },
];

async function rename(sensor) {
  const name = await askName({ title: t("sensors.renameTitle"), name: sensor.name });
  if (name === null || name === sensor.name) return;
  if (await perform(() => call("sensor_set_label", { id: sensor.id, label: name }), t("common.renamed", { name }))) {
    sensor.name = name;
  }
}

async function remove(sensor) {
  const ok = await confirm({
    title: t("sensors.deleteTitle", { name: sensor.name || sensor.id }),
    warning: t("sensors.deleteText"),
    ok: t("common.delete"),
    danger: true,
  });
  if (ok && (await perform(() => call("sensor_delete", { id: sensor.id }), t("common.deleted")))) reload(true);
}
</script>
