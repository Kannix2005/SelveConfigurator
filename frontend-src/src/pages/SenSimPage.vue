<template>
  <page-frame
    :title="$t('nav.sensim')"
    :subtitle="$t('sensim.subtitle')"
    :loading="loading"
    :error="error"
    :ready="sims !== null"
    :empty="sims && !sims.length ? $t('sensim.empty') : ''"
    :empty-icon="mdiWeatherPartlyCloudy"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn
        v-if="sims && freeId !== null"
        unelevated
        color="primary"
        :icon="mdiPlus"
        :label="$t('sensim.add')"
        @click="add"
      />
    </template>

    <div v-if="sims && sims.length" class="sc-note q-mb-md">
      <q-icon :name="mdiInformationOutline" size="20px" />
      <div>{{ $t("sensim.restartHint") }}</div>
    </div>

    <div class="sc-grid">
      <item-card
        v-for="sim in sims"
        :key="sim.id"
        :icon="mdiWeatherPartlyCloudy"
        :tone="sim.active ? 'active' : sim.missing ? 'problem' : ''"
        :title="sim.name || $t('sensim.unnamed', { id: sim.id })"
        :caption="`ID ${sim.id}`"
      >
        <template #top><item-menu :entries="menuOf(sim)" /></template>
        <q-card-section v-if="sim.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <template v-else>
          <q-card-section class="q-pt-none col">
            <div class="row q-gutter-xs q-mb-sm">
              <span class="sc-chip" :class="sim.active ? 'is-ok' : 'is-warning'">
                {{ $t(sim.active ? "sensim.active" : "sensim.inactive") }}
              </span>
              <span v-if="sim.testMode" class="sc-chip is-info">{{ $t("sensim.testOn") }}</span>
            </div>
            <dl v-if="shownValues(sim).length" class="sc-facts">
              <template v-for="row in shownValues(sim)" :key="row.key">
                <dt>{{ row.label }}</dt>
                <dd>{{ row.text }}</dd>
              </template>
            </dl>
            <div v-else class="sc-small sc-muted">{{ $t("sensim.noValues") }}</div>
          </q-card-section>
          <q-card-actions class="q-pt-none justify-between">
            <q-btn flat dense color="primary" :icon="mdiTuneVariant" :label="$t('sensim.setValues')" @click="editValues(sim)" />
            <q-btn
              flat
              dense
              :icon="mdiPower"
              :label="$t(sim.active ? 'sensim.deactivate' : 'sensim.activate')"
              @click="setActive(sim, !sim.active)"
            />
          </q-card-actions>
        </template>
      </item-card>
    </div>

    <sen-sim-values-dialog v-model="valuesOpen" :sim="target" @saved="reload(true)" />
    <sen-sim-actor-dialog v-model="actorOpen" :sim="target" :mode="actorMode" :actors="devices" @done="reload(true)" />
    <sen-sim-drive-dialog v-model="driveOpen" :sim="target" />
  </page-frame>
</template>

<script setup>
import { computed, ref } from "vue";
import {
  mdiArrowDecisionOutline, mdiInformationOutline, mdiLinkVariant, mdiLinkVariantOff, mdiPencil, mdiPlus, mdiPower,
  mdiRestore, mdiTimerOutline, mdiTuneVariant, mdiWeatherPartlyCloudy,
} from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askName, confirm, perform, useLoader } from "src/actions";
import { loadDevices, loadSenSims } from "src/data";
import { t } from "src/i18n";
import { ANALOG, DIGITAL, LIMITS, formatAnalog, freeIds, nameOf } from "src/selve";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import PageFrame from "components/PageFrame.vue";
import SenSimActorDialog from "components/SenSimActorDialog.vue";
import SenSimDriveDialog from "components/SenSimDriveDialog.vue";
import SenSimValuesDialog from "components/SenSimValuesDialog.vue";

// The actuators are only needed to pick one; the page works without them.
const { data, loading, error, current, reload } = useLoader(async () => {
  const [sims, devices] = await Promise.all([loadSenSims(), loadDevices().catch(() => null)]);
  return { sims, devices };
});
const sims = computed(() => (data.value ? data.value.sims : null));
const devices = computed(() => (data.value ? data.value.devices : null));

// The gateway lists only the simulations in use; a free slot becomes one by activating it.
const freeId = computed(() => {
  const free = freeIds(current.value ? sims.value.map((sim) => sim.id) : null, LIMITS.sensim);
  return free.length ? free[0] : null;
});

// What a real sensor would report: 0 / -1 mean "no such value" and are left out.
function shownValues(sim) {
  const rows = [];
  for (const [key, table] of Object.entries(DIGITAL)) {
    const value = Number(sim.values[key] ?? 0);
    if (value) rows.push({ key, label: t(`digital.${key}`), text: t(`${table}.${nameOf(table, value)}`) });
  }
  for (const key of Object.keys(ANALOG)) {
    const text = formatAnalog(key, sim.values[key]);
    if (text) rows.push({ key, label: t(`analog.${key}`), text });
  }
  return rows;
}

// --- dialogs ----------------------------------------------------------------
const target = ref(null);
const valuesOpen = ref(false);
const actorOpen = ref(false);
const actorMode = ref("store");
const driveOpen = ref(false);

function editValues(sim) {
  target.value = sim;
  valuesOpen.value = true;
}

function openActor(sim, mode) {
  target.value = sim;
  actorMode.value = mode;
  actorOpen.value = true;
}

// --- actions ----------------------------------------------------------------
const menuOf = (sim) => [
  { label: t("common.rename"), icon: mdiPencil, action: () => rename(sim) },
  {
    label: t(sim.testMode ? "sensim.testStop" : "sensim.testStart"),
    icon: mdiTimerOutline,
    action: () => setTest(sim, !sim.testMode),
  },
  { separator: true },
  { header: t("common.expert") },
  { label: t("sensim.storeAction"), icon: mdiLinkVariant, action: () => openActor(sim, "store") },
  { label: t("sensim.deleteAction"), icon: mdiLinkVariantOff, action: () => openActor(sim, "delete") },
  { label: t("sensim.driveAction"), icon: mdiArrowDecisionOutline, action: () => ((target.value = sim), (driveOpen.value = true)) },
  { separator: true },
  { label: t("sensim.reset"), icon: mdiRestore, danger: true, action: () => resetSim(sim) },
];

async function add() {
  const id = freeId.value;
  const name = await askName({ title: t("sensim.addTitle", { id }), name: "" });
  if (name === null) return;
  if (!(await perform(() => call("sensim_set_config", { id, activity: true })))) return;
  const named = await perform(() => call("sensim_set_label", { id, label: name }), t("sensim.added", { name }));
  await reload(true);
  if (named) editValues(sims.value.find((sim) => sim.id === id) || { id, name, values: {} });
}

async function rename(sim) {
  const name = await askName({ title: t("sensim.renameTitle"), name: sim.name });
  if (name === null || name === sim.name) return;
  if (await perform(() => call("sensim_set_label", { id: sim.id, label: name }), t("common.renamed", { name }))) {
    sim.name = name;
  }
}

async function setActive(sim, activity) {
  if (await perform(() => call("sensim_set_config", { id: sim.id, activity }), t(activity ? "sensim.activated" : "sensim.deactivated"))) {
    sim.active = activity;
  }
}

async function setTest(sim, on) {
  if (await perform(() => call("sensim_set_test", { id: sim.id, test_mode: on ? 1 : 0 }), t(on ? "sensim.testStarted" : "sensim.testStopped"))) {
    sim.testMode = on;
  }
}

async function resetSim(sim) {
  const ok = await confirm({
    title: t("sensim.resetTitle", { name: sim.name || sim.id }),
    message: t("sensim.resetText"),
    warning: t("sensim.resetWarning"),
    ok: t("sensim.reset"),
    danger: true,
    phrase: t("sensim.resetPhrase"),
  });
  if (ok && (await perform(() => call("sensim_factory", { id: sim.id }), t("sensim.resetDone")))) reload(true);
}
</script>
