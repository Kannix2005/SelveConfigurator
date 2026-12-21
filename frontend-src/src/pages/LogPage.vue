<template>
  <page-frame :title="$t('nav.log')" :subtitle="$t('log.subtitle')" :refreshable="false">
    <template #actions>
      <q-btn flat :icon="paused ? mdiPlay : mdiPause" :label="$t(paused ? 'log.resume' : 'log.pause')" @click="togglePause" />
      <q-btn flat :icon="mdiDeleteSweep" :label="$t('log.clear')" :disable="!entries.length" @click="clear" />
    </template>

    <div class="row items-center q-gutter-sm q-mb-md">
      <q-btn-toggle
        v-model="filter"
        unelevated
        no-caps
        padding="4px 12px"
        class="sc-segments"
        toggle-color="primary"
        :options="filterOptions"
      />
      <q-toggle v-model="showReads" dense :label="$t('log.showReads')" />
      <q-space />
      <span class="sc-chip" :class="eventsConnected ? 'is-ok' : 'is-warning'">
        {{ $t(eventsConnected ? "log.eventsOn" : "log.eventsOff") }}
        <q-tooltip max-width="300px">{{ $t(eventsConnected ? "log.eventsOnHint" : "log.eventsOffHint") }}</q-tooltip>
      </span>
      <span v-if="paused" class="sc-chip is-info">{{ $t("log.paused") }}</span>
    </div>

    <div v-if="pollError" class="sc-note is-warning q-mb-md" role="alert">
      <q-icon :name="mdiAlert" size="20px" />
      <div>{{ pollError }}</div>
    </div>

    <q-card flat class="sc-card">
      <div v-if="!shown.length" class="column items-center text-center q-pa-xl sc-muted">
        <q-icon :name="mdiTextBoxSearchOutline" size="48px" class="q-mb-sm" />
        <div style="max-width: 46ch">{{ $t(entries.length ? "log.noMatch" : "log.empty") }}</div>
      </div>
      <q-virtual-scroll v-else :items="shown" separator style="max-height: calc(100vh - 290px); min-height: 240px" v-slot="{ item }">
        <q-expansion-item :key="item.seq" dense>
          <template #header>
            <q-item-section avatar style="min-width: 28px; padding-right: 8px">
              <q-icon :name="iconOf(item)" size="20px" :color="item.ok ? (item.kind === 'event' ? 'primary' : undefined) : 'negative'" />
            </q-item-section>
            <q-item-section>
              <q-item-label class="row items-baseline no-wrap q-gutter-x-sm">
                <span class="text-weight-medium ellipsis">{{ titleOf(item) }}</span>
                <span class="sc-small sc-muted col-auto" style="margin-left: auto">
                  {{ time(item.time) }}<template v-if="item.ms !== null"> · {{ item.ms }} ms</template>
                </span>
              </q-item-label>
              <q-item-label caption lines="1" class="sc-mono">{{ summary(item.data) }}</q-item-label>
              <q-item-label v-if="!item.ok" class="text-negative sc-small">{{ item.error }}</q-item-label>
            </q-item-section>
          </template>
          <div class="q-px-md q-pb-md">
            <div class="sc-small sc-muted">{{ $t("log.data") }}</div>
            <pre class="sc-mono log-json">{{ pretty(item.data) }}</pre>
            <template v-if="item.kind === 'call'">
              <div class="sc-small sc-muted">{{ $t(item.ok ? "log.result" : "log.error") }}</div>
              <pre class="sc-mono log-json">{{ item.ok ? pretty(item.result) : item.error }}</pre>
            </template>
          </div>
        </q-expansion-item>
      </q-virtual-scroll>
    </q-card>
  </page-frame>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import {
  mdiAlert, mdiAlertCircle, mdiBroadcast, mdiCallMade, mdiDeleteSweep, mdiPause, mdiPlay, mdiTextBoxSearchOutline,
} from "@quasar/extras/mdi-v6";
import { clearLog, getLog } from "src/api";
import { errorText, useInterval } from "src/actions";
import { has, t } from "src/i18n";
import { isRead } from "src/selve";
import PageFrame from "components/PageFrame.vue";

const MAX = 500;

const entries = ref([]); // newest first
const eventsConnected = ref(false);
const paused = ref(false);
const pollError = ref("");
const filter = ref("all");
const showReads = ref(false);
let last = 0;
let fetching = false;

const filterOptions = computed(() =>
  ["all", "call", "event", "error"].map((value) => ({ value, label: t(`log.filter.${value}`) })),
);

async function poll() {
  if (paused.value || fetching) return;
  fetching = true;
  try {
    const answer = await getLog(last);
    pollError.value = "";
    eventsConnected.value = Boolean(answer.events_connected);
    if (answer.seq < last) {
      // The add-on was restarted and counts from the beginning again.
      last = 0;
      return;
    }
    last = answer.seq;
    if (answer.entries.length) entries.value = [...answer.entries.reverse(), ...entries.value].slice(0, MAX);
  } catch (err) {
    pollError.value = errorText(err);
  } finally {
    fetching = false;
  }
}
onMounted(poll);
useInterval(poll, 2000);

function togglePause() {
  paused.value = !paused.value;
  if (!paused.value) poll();
}

async function clear() {
  try {
    await clearLog();
    entries.value = [];
  } catch (err) {
    pollError.value = errorText(err);
  }
}

const shown = computed(() =>
  entries.value.filter((entry) => {
    if (!showReads.value && entry.kind === "call" && isRead(entry.name)) return false;
    if (filter.value === "error") return !entry.ok;
    return filter.value === "all" || entry.kind === filter.value;
  }),
);

const iconOf = (entry) => (!entry.ok ? mdiAlertCircle : entry.kind === "event" ? mdiBroadcast : mdiCallMade);
const titleOf = (entry) => (entry.kind === "event" && has(`log.event.${entry.name}`) ? t(`log.event.${entry.name}`) : entry.name);
const time = (seconds) => new Date(seconds * 1000).toLocaleTimeString([], { hour12: false });
const pretty = (value) => (value === null || value === undefined ? "–" : JSON.stringify(value, null, 2));
const summary = (data) =>
  Object.entries(data || {})
    .map(([key, value]) => `${key}=${typeof value === "object" ? JSON.stringify(value) : value}`)
    .join(", ");
</script>

<style scoped>
.log-json { margin: 2px 0 8px; padding: 8px; border-radius: 6px; overflow-x: auto; white-space: pre-wrap; overflow-wrap: anywhere; background: color-mix(in srgb, var(--sc-text2) 10%, transparent); }
</style>
