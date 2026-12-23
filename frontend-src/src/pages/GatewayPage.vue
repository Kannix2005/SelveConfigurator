<template>
  <page-frame
    :title="$t('nav.gateway')"
    :subtitle="$t('gateway.subtitle')"
    :loading="loading"
    :error="error"
    :ready="gateway !== null"
    @refresh="reload()"
  >
    <template #actions><item-menu :entries="pageMenu" /></template>

    <div v-if="gateway && gateway.failed.length" class="sc-note is-warning q-mb-md" role="alert">
      <q-icon :name="mdiAlert" size="20px" />
      <div>
        {{ $t("gateway.failed", { count: gateway.failed.length }) }}
        <div v-if="gateway.reason" class="text-weight-medium">{{ errorText(gateway.reason) }}</div>
      </div>
    </div>
    <div v-if="restarting" class="sc-note q-mb-md">
      <q-icon :name="mdiRestart" size="20px" />
      <div>{{ $t("gateway.restarting") }}</div>
    </div>

    <div v-if="wasReset" class="sc-note q-mb-md" role="status">
      <q-icon :name="mdiHomeAssistant" size="20px" />
      <div>{{ $t("gateway.factoryHa") }}</div>
    </div>

    <div v-if="gateway" class="sc-grid is-top">
      <!-- Status -->
      <q-card flat class="sc-card">
        <q-card-section class="row items-center no-wrap">
          <div class="col sc-card-title">{{ $t("gateway.status") }}</div>
          <span v-if="gateway.state" class="sc-chip" :class="gateway.state === 'READY' ? 'is-ok' : 'is-warning'">
            {{ $t(`gateway.${gateway.state}`) }}
          </span>
          <span v-else class="sc-chip is-error">{{ $t("common.unreadable") }}</span>
        </q-card-section>
        <q-card-section class="q-pt-none">
          <dl class="sc-facts">
            <dt>{{ $t("gateway.firmware") }}</dt>
            <dd>{{ gateway.firmware || "–" }}</dd>
            <dt>{{ $t("gateway.serial") }}</dt>
            <dd class="sc-mono">{{ gateway.serial || "–" }}</dd>
            <dt>{{ $t("gateway.spec") }}</dt>
            <dd>{{ gateway.spec || "–" }}</dd>
            <dt>{{ $t("gateway.addon") }}</dt>
            <dd>{{ info ? info.version : "–" }}</dd>
          </dl>
        </q-card-section>
        <q-card-actions>
          <q-btn flat color="primary" :icon="mdiLanConnect" :label="$t('gateway.ping')" :loading="pinging" @click="ping" />
        </q-card-actions>
      </q-card>

      <!-- Radio load -->
      <q-card flat class="sc-card">
        <q-card-section class="row items-center no-wrap">
          <div class="col sc-card-title">{{ $t("gateway.duty") }}</div>
          <span v-if="gateway.duty && gateway.duty.blocked" class="sc-chip is-error">{{ $t("gateway.dutyBlocked") }}</span>
        </q-card-section>
        <q-card-section v-if="gateway.duty" class="q-pt-none">
          <div class="row items-baseline justify-between">
            <span class="text-h5">{{ gateway.duty.traffic }} %</span>
            <span class="sc-small sc-muted">{{ $t("gateway.dutyOf") }}</span>
          </div>
          <div class="sc-level q-my-sm">
            <div
              :style="{ width: `${Math.min(gateway.duty.traffic, 100)}%`, background: gateway.duty.blocked ? 'var(--sc-error)' : '' }"
            />
          </div>
          <div v-if="gateway.duty.blocked" class="sc-note is-error q-my-sm">
            <q-icon :name="mdiAlertOctagon" size="20px" />
            <div>{{ $t("gateway.dutyBlockedText") }}</div>
          </div>
          <p class="sc-small sc-muted q-mb-none">{{ $t("gateway.dutyExplain") }}</p>
        </q-card-section>
        <q-card-section v-else class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
      </q-card>

      <!-- Settings -->
      <q-card flat class="sc-card">
        <q-card-section class="sc-card-title">{{ $t("gateway.settings") }}</q-card-section>
        <q-list>
          <q-item tag="label">
            <q-item-section>
              <q-item-label>{{ $t("gateway.led") }}</q-item-label>
              <q-item-label caption>{{ $t("gateway.ledHint") }}</q-item-label>
            </q-item-section>
            <q-item-section side>
              <q-toggle
                :model-value="Boolean(gateway.led)"
                :disable="gateway.led === null || busy"
                @update:model-value="(value) => change('set_led', { state: value }, 'led', value)"
              />
            </q-item-section>
          </q-item>
          <q-item tag="label">
            <q-item-section>
              <q-item-label>{{ $t("gateway.forward") }}</q-item-label>
              <q-item-label caption>{{ $t("gateway.forwardHint") }}</q-item-label>
            </q-item-section>
            <q-item-section side>
              <q-toggle
                :model-value="Boolean(gateway.forward)"
                :disable="gateway.forward === null || busy"
                @update:model-value="(value) => change('set_forward', { state: value }, 'forward', value)"
              />
            </q-item-section>
          </q-item>
        </q-list>
        <q-separator spaced />
        <q-card-section class="q-py-none">
          <div class="text-weight-medium">{{ $t("gateway.events") }}</div>
          <div class="sc-small sc-muted">{{ $t("gateway.eventsHint") }}</div>
        </q-card-section>
        <q-list>
          <q-item v-for="entry in EVENTS" :key="entry.key" tag="label">
            <q-item-section>
              <q-item-label>{{ $t(`gateway.${entry.key}`) }}</q-item-label>
              <q-item-label caption>{{ $t(`gateway.${entry.key}Hint`) }}</q-item-label>
            </q-item-section>
            <q-item-section side>
              <q-toggle
                :model-value="Boolean(gateway.events && gateway.events[entry.field])"
                :disable="!gateway.events || busy"
                @update:model-value="(value) => setEvent(entry, value)"
              />
            </q-item-section>
          </q-item>
        </q-list>
      </q-card>

      <!-- Radio network -->
      <q-card flat class="sc-card">
        <q-card-section class="sc-card-title">{{ $t("gateway.radio") }}</q-card-section>
        <q-card-section v-if="gateway.rf" class="q-pt-none">
          <p class="sc-small sc-muted">{{ $t("gateway.radioHint") }}</p>
          <dl class="sc-facts">
            <template v-for="row in RF_ROWS" :key="row.field">
              <dt>{{ $t(`gateway.${row.field}`) }}</dt>
              <dd class="sc-mono">{{ row.hex ? hexAddress(gateway.rf[row.field]) || "–" : (gateway.rf[row.field] ?? "–") }}</dd>
            </template>
          </dl>
        </q-card-section>
        <q-card-section v-else class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
      </q-card>
    </div>
  </page-frame>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { Dialog } from "quasar";
import {
  mdiAlert, mdiAlertOctagon, mdiDeleteForever, mdiHomeAssistant, mdiLanConnect, mdiRadioTower, mdiRestart, mdiSync,
  mdiTimerSand,
} from "@quasar/extras/mdi-v6";
import { call, getInfo } from "src/api";
import { askChoice, confirm, errorText, perform, useLoader } from "src/actions";
import { loadGateway } from "src/data";
import { t } from "src/i18n";
import { hexAddress } from "src/selve";
import GatewayRfDialog from "components/GatewayRfDialog.vue";
import ItemMenu from "components/ItemMenu.vue";
import PageFrame from "components/PageFrame.vue";

const { data: gateway, loading, error, reload } = useLoader(loadGateway);

const info = ref(null);
onMounted(() => getInfo().then((value) => (info.value = value)).catch(() => {}));

// key = i18n name and service field; the integration depends on the first three for live states
const EVENTS = [
  { key: "event_device", field: "eventDevice", vital: true },
  { key: "event_sensor", field: "eventSensor", vital: true },
  { key: "event_sender", field: "eventSender", vital: true },
  { key: "event_logging", field: "eventLogging" },
  { key: "event_duty", field: "eventDuty" },
];
const RF_ROWS = [
  { field: "netAddress", hex: true },
  { field: "resetCount" },
  { field: "rfBaseId", hex: true },
  { field: "sensorNetAddress", hex: true },
  { field: "rfSensorId", hex: true },
  { field: "iveoResetCount" },
  { field: "rfIveoId", hex: true },
];

// --- settings: a toggle only flips after the gateway accepted the change -------
const busy = ref(false);

async function change(service, data, field, value) {
  busy.value = true;
  try {
    if (await perform(() => call(service, data), t("common.saved"))) {
      gateway.value[field] = value;
      reload(true);
    }
  } finally {
    busy.value = false;
  }
}

async function setEvent(entry, value) {
  if (entry.vital && !value) {
    const sure = await confirm({
      title: t("gateway.eventOffTitle", { name: t(`gateway.${entry.key}`) }),
      message: t(`gateway.${entry.key}Off`),
      warning: t("gateway.eventOffWarning"),
      ok: t("gateway.eventOffOk"),
      danger: true,
    });
    if (!sure) return;
  }
  // The service sets all five at once and treats missing ones as on.
  const data = Object.fromEntries(
    EVENTS.map((other) => [other.key, other.key === entry.key ? value : Boolean(gateway.value.events[other.field])]),
  );
  busy.value = true;
  try {
    if (await perform(() => call("set_events", data), t("common.saved"))) {
      gateway.value.events[entry.field] = value;
      reload(true);
    }
  } finally {
    busy.value = false;
  }
}

// --- actions -----------------------------------------------------------------
const pinging = ref(false);
async function ping() {
  pinging.value = true;
  await perform(() => call("ping_gateway"), t("gateway.pingOk"));
  pinging.value = false;
}

const reread = () => perform(() => call("update_all_devices"), t("gateway.rereadOk"));

// The gateway needs a moment after a restart; look again after that.
const restarting = ref(false);
let reloadTimer = null;
function reloadLater() {
  restarting.value = true;
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(async () => {
    await reload(true);
    restarting.value = false;
  }, 6000);
}
onBeforeUnmount(() => clearTimeout(reloadTimer));

async function restart() {
  const sure = await confirm({ title: t("gateway.restartTitle"), message: t("gateway.restartText"), ok: t("gateway.restart") });
  if (sure && (await perform(() => call("reset"), t("gateway.restartOk")))) reloadLater();
}

const wasReset = ref(false);
async function factoryReset() {
  const sure = await confirm({
    title: t("gateway.factoryTitle"),
    message: t("gateway.factoryText"),
    warning: t("gateway.factoryWarning"),
    ok: t("gateway.factory"),
    danger: true,
    phrase: "RESET",
  });
  if (sure && (await perform(() => call("factory_reset_gateway"), t("gateway.factoryOk")))) {
    wasReset.value = true;
    reloadLater();
  }
}

async function setDuty() {
  const mode = await askChoice({
    title: t("gateway.setDuty"),
    message: t("gateway.setDutyText"),
    value: gateway.value.duty ? gateway.value.duty.mode : 0,
    options: [
      { label: t("gateway.dutyMode0"), value: 0 },
      { label: t("gateway.dutyMode1"), value: 1 },
    ],
  });
  if (mode === null) return;
  if (await perform(() => call("set_duty", { mode }), t("common.saved"))) reload(true);
}

async function setRf() {
  const values = await new Promise((resolve) => {
    Dialog.create({
      component: GatewayRfDialog,
      componentProps: { netAddress: gateway.value.rf && gateway.value.rf.netAddress, resetCount: gateway.value.rf && gateway.value.rf.resetCount },
    })
      .onOk(resolve)
      .onCancel(() => resolve(null))
      .onDismiss(() => resolve(null));
  });
  if (!values) return;
  const sure = await confirm({
    title: t("gateway.rfTitle"),
    message: t("gateway.rfConfirm", { net: hexAddress(values.net_address), count: values.reset_count }),
    warning: t("gateway.rfWarning"),
    ok: t("gateway.rfWrite"),
    danger: true,
    phrase: t("gateway.rfPhrase"),
  });
  if (sure && (await perform(() => call("set_rf", values), t("common.saved")))) reload(true);
}

const pageMenu = computed(() => [
  { label: t("gateway.reread"), icon: mdiSync, action: reread },
  { label: t("gateway.restart"), icon: mdiRestart, action: restart },
  { separator: true },
  { header: t("common.expert") },
  { label: t("gateway.factory"), icon: mdiDeleteForever, danger: true, action: factoryReset },
  { label: t("gateway.setDuty"), icon: mdiTimerSand, action: setDuty },
  { label: t("gateway.setRf"), icon: mdiRadioTower, danger: true, action: setRf },
]);
</script>
