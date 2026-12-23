<template>
  <page-frame
    :title="$t('nav.devices')"
    :subtitle="$t('devices.subtitle')"
    :loading="loading"
    :error="error"
    :ready="devices !== null"
    :empty="devices && !devices.length ? $t('devices.empty') : ''"
    :empty-icon="mdiWindowShutter"
    :note="changed ? $t('common.haChanged') : ''"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn unelevated color="primary" :icon="mdiMagnify" :label="$t('devices.scan')" @click="scanning = true" />
      <item-menu :entries="pageMenu" />
    </template>

    <div class="sc-grid">
      <item-card
        v-for="device in devices"
        :key="device.id"
        :icon="typeIcon(device.type)"
        :tone="toneOf(device)"
        :title="device.name || $t('devices.unnamed', { id: device.id })"
        :caption="`${$t(`type.${device.type.value}`)} · ID ${device.id}`"
      >
        <template #top><item-menu :entries="menuOf(device)" /></template>
        <q-card-section v-if="device.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <template v-else>
          <q-card-section class="q-pt-none col">
            <div class="row items-baseline justify-between no-wrap">
              <span>{{ positionText(device.type.kind, device.value) }}</span>
              <span class="sc-small sc-muted">{{ movementText(device) }}</span>
            </div>
            <div class="sc-level q-mt-sm"><div :style="{ width: `${device.value || 0}%` }" /></div>
            <div v-if="device.flags.length || device.state !== 'USED'" class="row q-gutter-xs q-mt-sm">
              <span v-if="device.state !== 'USED'" class="sc-chip is-warning">{{ $t(`deviceState.${device.state}`) }}</span>
              <span v-for="flag in device.flags" :key="flag" class="sc-chip is-error">{{ $t(`flag.${flag}`) }}</span>
            </div>
          </q-card-section>
          <q-card-actions class="q-pt-none justify-between">
            <drive-buttons :kind="device.type.kind" @drive="(direction) => drive(device, direction)" />
            <q-btn flat dense :label="$t('devices.control')" @click="open(device)" />
          </q-card-actions>
        </template>
      </item-card>
    </div>

    <!-- Position, intermediate positions, details -->
    <q-dialog v-model="controlOpen">
      <q-card v-if="shown">
        <q-card-section class="row items-center no-wrap">
          <div class="col sc-card-title ellipsis">{{ shown.name || $t("devices.unnamed", { id: shown.id }) }}</div>
          <q-btn flat round dense :icon="mdiClose" :aria-label="$t('common.close')" @click="controlOpen = false" />
        </q-card-section>

        <q-card-section v-if="shown.type.kind !== 'switch'" class="q-pt-none">
          <div class="row items-baseline justify-between">
            <span class="text-weight-medium">{{ $t(`position.${shown.type.kind}.slider`) }}</span>
            <span>{{ target }} %</span>
          </div>
          <q-slider v-model="target" :min="0" :max="100" :step="1" color="primary" />
          <div class="row q-gutter-sm">
            <q-btn unelevated color="primary" :label="$t('devices.moveTo', { percent: target })" @click="moveTo" />
            <q-btn outline color="primary" :label="$t('drive.pos1')" @click="command('device_move_pos1')">
              <q-tooltip>{{ $t("devices.pos1Hint") }}</q-tooltip>
            </q-btn>
            <q-btn outline color="primary" :label="$t('drive.pos2')" @click="command('device_move_pos2')">
              <q-tooltip>{{ $t("devices.pos2Hint") }}</q-tooltip>
            </q-btn>
          </div>
        </q-card-section>

        <q-card-section class="q-pt-none">
          <div class="text-weight-medium">{{ $t("devices.step") }}</div>
          <div class="sc-small sc-muted q-mb-sm">{{ $t("devices.stepHint") }}</div>
          <div class="row items-center q-gutter-sm">
            <q-input
              v-model.number="degrees"
              type="number"
              outlined
              dense
              style="width: 110px"
              suffix="°"
              :min="1"
              :max="360"
              :error="!degreesValid"
              hide-bottom-space
            />
            <q-btn outline color="primary" :icon="mdiArrowUp" :label="$t('drive.up')" :disable="!degreesValid" @click="step('up')" />
            <q-btn outline color="primary" :icon="mdiArrowDown" :label="$t('drive.down')" :disable="!degreesValid" @click="step('down')" />
          </div>
        </q-card-section>

        <q-separator />
        <q-card-section>
          <dl class="sc-facts">
            <dt>{{ $t("common.id") }}</dt>
            <dd>{{ shown.id }}</dd>
            <dt>{{ $t("common.type") }}</dt>
            <dd>{{ $t(`type.${shown.type.value}`) }}</dd>
            <dt>{{ $t("common.address") }}</dt>
            <dd class="sc-mono">{{ hexAddress(shown.address) || "–" }}</dd>
            <dt>{{ $t("devices.storage") }}</dt>
            <dd>{{ $t(`deviceState.${shown.state}`) }}</dd>
            <dt>{{ $t("devices.state") }}</dt>
            <dd>{{ [positionText(shown.type.kind, shown.value), movementText(shown)].filter(Boolean).join(" · ") }}</dd>
            <dt>{{ $t("devices.automatic") }}</dt>
            <dd>{{ shown.automatic === null ? "–" : $t(shown.automatic ? "devices.automaticOn" : "devices.automaticOff") }}</dd>
            <dt>{{ $t("devices.dayMode") }}</dt>
            <dd>{{ $t(`dayMode.${shown.dayMode}`) }}</dd>
            <dt>{{ $t("devices.faults") }}</dt>
            <dd>{{ shown.flags.length ? shown.flags.map((flag) => $t(`flag.${flag}`)).join(", ") : $t("devices.noFaults") }}</dd>
          </dl>
        </q-card-section>
      </q-card>
    </q-dialog>

    <scan-dialog v-model="scanning" @changed="reload(true)" @saved="changed = true" />
    <end-positions-dialog v-if="adjusting" :device="adjusting" @close="closeEndPositions" />
    <manual-entry-dialog
      v-model="adding"
      kind="device"
      :used-ids="current ? devices.map((device) => device.id) : null"
      @saved="refresh"
    />
  </page-frame>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from "vue";
import {
  mdiArrowDown, mdiArrowUp, mdiClose, mdiContentSaveOutline, mdiCursorDefaultClickOutline, mdiDeleteOutline,
  mdiLinkVariant, mdiMagnify, mdiMotionSensor, mdiPencil, mdiPlus, mdiShapeOutline, mdiTuneVariant, mdiWindowShutter,
} from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askChoice, askName, confirm, perform, useLoader } from "src/actions";
import { loadDevice, loadDevices } from "src/data";
import { t } from "src/i18n";
import { displayPercent, hexAddress, keepReadable } from "src/selve";
import { positionText, typeIcon, typeOptions } from "components/DevicesShared";
import DriveButtons from "components/DriveButtons.vue";
import EndPositionsDialog from "components/EndPositionsDialog.vue";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import ManualEntryDialog from "components/ManualEntryDialog.vue";
import PageFrame from "components/PageFrame.vue";
import ScanDialog from "components/ScanDialog.vue";

const { data: devices, loading, error, current, reload } = useLoader(loadDevices);

const changed = ref(false); // Home Assistant has to follow
function refresh() {
  changed.value = true;
  reload(true);
}

const COMMEO = "COMMEO"; // these are the gateway's commeo actuators; IVEO has its own page
const moving = (device) => device.movement === "UP" || device.movement === "DOWN";
const isOn = (device) => moving(device) || (device.type.kind === "switch" && device.value > 0);
const toneOf = (device) => (device.flags.length || device.missing ? "problem" : isOn(device) ? "active" : "");

// Only worth a word while something happens; a switch says it all with on / off.
function movementText(device) {
  if (device.type.kind === "switch" || device.movement === "STOPPED") return "";
  return t(`movement.${device.movement}`);
}

// --- following a drive ------------------------------------------------------
// The gateway reports changes as events to the integration; this page asks
// again for a while after a command instead of polling all the time.
const watches = new Map();

function unwatch(id) {
  clearInterval(watches.get(id));
  watches.delete(id);
}

function watch(id) {
  unwatch(id);
  let ticks = 0;
  let reading = false;
  watches.set(id, setInterval(async () => {
    if (reading) return; // the last read is still on its way
    reading = true;
    ticks += 1;
    try {
      const read = await loadDevice(id);
      const index = devices.value.findIndex((device) => device.id === id);
      if (index < 0) return unwatch(id);
      const fresh = keepReadable(devices.value[index], read); // one failed read is no reason to blank the card
      devices.value[index] = fresh;
      if (shown.value && shown.value.id === id) shown.value = fresh;
      if ((ticks >= 3 && !moving(fresh)) || ticks >= 60) unwatch(id);
    } catch {
      unwatch(id);
    } finally {
      reading = false;
    }
  }, 2000));
}
onBeforeUnmount(() => [...watches.keys()].forEach(unwatch));

async function send(device, service, data = {}) {
  if (await perform(() => call(service, { id: device.id, type: COMMEO, ...data }))) watch(device.id);
}
const drive = (device, direction) => send(device, `device_move_${direction}`);

// --- control dialog ---------------------------------------------------------
const controlOpen = ref(false);
const shown = ref(null);
const target = ref(0); // as displayed: open % for covers
const degrees = ref(15);
const degreesValid = computed(() => Number.isInteger(degrees.value) && degrees.value >= 1 && degrees.value <= 360);

function open(device) {
  shown.value = device;
  target.value = displayPercent(device.type.kind, device.value) ?? 0;
  controlOpen.value = true;
}
const command = (service, data) => send(shown.value, service, data);
const moveTo = () => command("device_move_pos", { position: displayPercent(shown.value.type.kind, target.value) });
const step = (direction) => command(`device_move_step_${direction}`, { degrees: degrees.value });

// --- menus -------------------------------------------------------------------
const scanning = ref(false);
const adding = ref(false);
const adjusting = ref(null);

const pageMenu = computed(() => [
  { header: t("common.expert") },
  { label: t("devices.addManually"), icon: mdiPlus, disable: !current.value, action: () => (adding.value = true) },
]);

const menuOf = (device) => [
  { label: t("common.rename"), icon: mdiPencil, action: () => rename(device) },
  { label: t("devices.changeType"), icon: mdiShapeOutline, action: () => changeType(device) },
  { label: t("devices.identify"), icon: mdiCursorDefaultClickOutline, action: () => setFunction(device, "SELECT", t("devices.identified")) },
  { separator: true },
  { header: t("common.expert") },
  { label: t("devices.savePos1"), icon: mdiContentSaveOutline, action: () => savePosition(device, 1) },
  { label: t("devices.savePos2"), icon: mdiContentSaveOutline, action: () => savePosition(device, 2) },
  ...(device.type.kind === "switch" ? [] : [{ label: t("devices.endPositions"), icon: mdiTuneVariant, action: () => (adjusting.value = device) }]),
  { label: t("devices.installMode"), icon: mdiLinkVariant, action: () => installMode(device) },
  { label: t("devices.sensorMode"), icon: mdiMotionSensor, action: () => sensorMode(device) },
  { separator: true },
  { label: t("common.delete"), icon: mdiDeleteOutline, danger: true, action: () => remove(device) },
];

const label = (device) => device.name || t("devices.unnamed", { id: device.id });
const setFunction = (device, name, success) =>
  perform(() => call("device_set_function", { id: device.id, function: name }), success);

async function rename(device) {
  const name = await askName({ title: t("devices.renameTitle"), name: device.name });
  if (name === null || name === device.name) return;
  if (await perform(() => call("device_set_label", { id: device.id, label: name }), t("common.renamed", { name }))) {
    device.name = name;
    changed.value = true;
  }
}

async function changeType(device) {
  const type = await askChoice({
    title: t("devices.changeType"),
    message: t("devices.changeTypeHint"),
    value: device.type.value,
    options: typeOptions(),
  });
  if (!type || type === device.type.value) return;
  if (await perform(() => call("device_set_type", { id: device.id, type }), t("common.saved"))) reload(true);
}

async function savePosition(device, number) {
  const ok = await confirm({
    title: t(`devices.savePos${number}`),
    message: t(`devices.savePos${number}Text`, { name: label(device) }),
    ok: t("common.save"),
  });
  if (ok) await perform(() => call(`device_save_pos${number}`, { id: device.id, type: COMMEO }), t("common.sent"));
}

async function installMode(device) {
  const ok = await confirm({ title: t("devices.installMode"), message: t("devices.installModeText", { name: label(device) }), ok: t("common.start") });
  if (ok) await setFunction(device, "INSTALL", t("common.sent"));
}

async function sensorMode(device) {
  const ok = await confirm({ title: t("devices.sensorMode"), message: t("devices.sensorModeText", { name: label(device) }), ok: t("common.start") });
  if (ok) await setFunction(device, "SENSOR", t("common.sent"));
}

async function remove(device) {
  const ok = await confirm({
    title: t("devices.deleteTitle", { name: device.name || device.id }),
    warning: t("devices.deleteText"),
    ok: t("common.delete"),
    danger: true,
  });
  if (ok && (await perform(() => call("device_delete", { id: device.id }), t("common.deleted")))) refresh();
}

function closeEndPositions() {
  adjusting.value = null;
  reload(true);
}
</script>
