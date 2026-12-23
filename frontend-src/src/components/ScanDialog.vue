<template>
  <q-dialog :model-value="modelValue" persistent @show="reset" @hide="finish">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t("scan.title") }}</q-card-section>

      <q-card-section v-if="phase === 'intro'" class="q-pt-none q-gutter-y-md">
        <ol class="sc-steps">
          <li>{{ $t("scan.step1") }}</li>
          <li>{{ $t("scan.step2") }}</li>
          <li>{{ $t("scan.step3") }}</li>
        </ol>
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t("scan.note") }}</div>
        </div>
      </q-card-section>

      <q-card-section v-else-if="phase === 'running'" class="q-pt-none q-gutter-y-md">
        <div class="row items-center q-gutter-x-md">
          <q-spinner size="28px" color="primary" />
          <div class="col">
            <div>{{ $t(`scan.state.${state}`) }}</div>
            <div class="sc-small sc-muted">{{ $t("scan.found", { count }) }} · {{ $t("common.secondsLeft", { seconds: left }) }}</div>
          </div>
        </div>
        <q-linear-progress :value="1 - left / WINDOW" color="primary" rounded />
      </q-card-section>

      <q-card-section v-else class="q-pt-none q-gutter-y-md">
        <div v-if="phase === 'failed'" class="sc-note is-error">
          <q-icon :name="mdiAlertCircle" size="20px" />
          <div>{{ failure }}</div>
        </div>
        <div v-else-if="!found.length" class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t("scan.nothing") }}</div>
        </div>
        <template v-else>
          <div>{{ $t("scan.result") }}</div>
          <q-list bordered separator style="border-radius: 8px">
            <q-item v-for="entry in found" :key="entry.id">
              <q-item-section>
                <q-item-label>{{ entry.name || $t("devices.unnamed", { id: entry.id }) }}</q-item-label>
                <q-item-label caption>ID {{ entry.id }} · {{ hexAddress(entry.address) }}</q-item-label>
              </q-item-section>
              <q-item-section side>
                <div class="row items-center q-gutter-x-xs">
                  <q-btn flat dense :label="$t('devices.identify')" @click="identify(entry)" />
                  <span v-if="entry.saved" class="sc-chip is-ok"><q-icon :name="mdiCheck" size="14px" />{{ $t("scan.saved") }}</span>
                  <q-btn v-else unelevated dense color="primary" class="q-px-sm" :label="$t('common.save')" :loading="entry.busy" @click="save(entry)" />
                </div>
              </q-item-section>
            </q-item>
          </q-list>
          <div class="sc-small sc-muted">{{ $t("scan.resultHint") }}</div>
        </template>
      </q-card-section>

      <q-card-actions align="right">
        <template v-if="phase === 'intro'">
          <q-btn flat :label="$t('common.cancel')" @click="close" />
          <q-btn unelevated color="primary" :label="$t('scan.start')" :loading="starting" @click="start" />
        </template>
        <q-btn v-else-if="phase === 'running'" flat :label="$t('scan.stop')" @click="close" />
        <template v-else>
          <q-btn flat :label="$t('scan.again')" @click="start" />
          <q-btn unelevated color="primary" :label="$t('common.close')" @click="close" />
        </template>
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Finding and saving new commeo actuators (specification 4.1.1).
import { onBeforeUnmount, ref } from "vue";
import { mdiAlertCircle, mdiCheck, mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { batch, call } from "src/api";
import { askName, errorText, perform } from "src/actions";
import { t } from "src/i18n";
import { cleanName, hexAddress, nameOf } from "src/selve";
import { createSession, oneAtATime } from "src/session";

defineProps({ modelValue: { type: Boolean, default: false } });
const emit = defineEmits(["update:modelValue", "changed", "saved"]);

const WINDOW = 240; // seconds an actuator stays in installation mode
const phase = ref("intro"); // intro | running | done | failed
const state = ref("RUN");
const count = ref(0);
const left = ref(WINDOW);
const found = ref([]);
const failure = ref("");
const starting = ref(false);
let timer = null;
let started = 0;
let misses = 0;
// Stopping also removes found actuators that were not saved.
const session = createSession(
  () => call("device_scan_start"),
  () => call("device_scan_stop").catch(() => {}).finally(() => emit("changed")),
);

function stopTimer() {
  clearInterval(timer);
  timer = null;
}

function reset() {
  stopTimer();
  phase.value = "intro";
  found.value = [];
}

function fail(message) {
  stopTimer();
  failure.value = message;
  phase.value = "failed";
}

async function start() {
  starting.value = true;
  let running = false;
  await perform(async () => (running = await session.start()));
  starting.value = false;
  if (!running) return;
  stopTimer();
  started = Date.now();
  misses = 0;
  count.value = 0;
  left.value = WINDOW;
  state.value = "RUN";
  found.value = [];
  phase.value = "running";
  timer = setInterval(poll, 2000);
}

const poll = oneAtATime(async () => {
  const seconds = Math.round((Date.now() - started) / 1000);
  left.value = Math.max(0, WINDOW - seconds);
  let result;
  try {
    result = await call("device_scan_result");
  } catch (err) {
    misses += 1;
    if (misses >= 5) fail(errorText(err));
    return;
  }
  if (phase.value !== "running") return; // stopped while the answer was on its way
  misses = 0;
  const ids = result.foundIds || [];
  count.value = ids.length;
  const now = nameOf("scan", result.scanState);
  if (now === "END_SUCCESS" || (now === "IDLE" && seconds > 10)) await showResult(ids);
  else if (now === "END_FAILED") fail(t("scan.failed"));
  else if (seconds > WINDOW + 90) fail(t("scan.timeout"));
  else if (now !== "IDLE") state.value = now;
});

async function showResult(ids) {
  stopTimer();
  let rows;
  try {
    rows = await batch(ids.map((id) => ({ service: "device_get_info", data: { id } })));
  } catch (err) {
    return fail(errorText(err));
  }
  found.value = ids.map((id, i) => ({
    id,
    name: cleanName(rows[i].ok && rows[i].result.name),
    address: rows[i].ok ? rows[i].result.rfAddress : null,
    saved: false,
    busy: false,
  }));
  phase.value = "done";
}

const identify = (entry) =>
  perform(() => call("device_set_function", { id: entry.id, function: "SELECT" }), t("devices.identified"));

async function save(entry) {
  entry.busy = true;
  entry.saved = await perform(() => call("device_save", { id: entry.id }), t("scan.savedOne"));
  entry.busy = false;
  if (!entry.saved) return;
  emit("changed");
  emit("saved");
  const name = await askName({ title: t("scan.nameTitle"), name: entry.name });
  if (name && name !== entry.name && (await perform(() => call("device_set_label", { id: entry.id, label: name })))) {
    entry.name = name;
    emit("changed");
  }
}

const close = () => emit("update:modelValue", false);

// Leaving the dialog ends the search.
function finish() {
  stopTimer();
  session.leave();
}
onBeforeUnmount(finish);
</script>
