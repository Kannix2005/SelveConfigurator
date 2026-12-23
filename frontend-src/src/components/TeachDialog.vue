<template>
  <q-dialog :model-value="modelValue" persistent @show="reset" @hide="finish">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t(`${prefix}.teach.title`) }}</q-card-section>

      <q-card-section v-if="phase === 'intro'" class="q-pt-none q-gutter-y-md">
        <ol class="sc-steps">
          <li>{{ $t(`${prefix}.teach.step1`) }}</li>
          <li>{{ $t(`${prefix}.teach.step2`) }}</li>
          <li>{{ $t(`${prefix}.teach.step3`) }}</li>
        </ol>
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t(`${prefix}.teach.note`) }}</div>
        </div>
      </q-card-section>

      <q-card-section v-else-if="phase === 'running'" class="q-pt-none q-gutter-y-md">
        <div class="row items-center q-gutter-x-md">
          <q-spinner size="28px" color="primary" />
          <div class="col">
            <div>{{ $t(`${prefix}.teach.waiting`) }}</div>
            <div class="sc-small sc-muted">{{ $t("common.secondsLeft", { seconds: left }) }}</div>
          </div>
        </div>
        <q-linear-progress :value="1 - left / WINDOW" color="primary" rounded />
        <div v-if="kind === 'sender' && event" class="sc-small">
          {{ $t("senders.teach.lastKey") }}: <span class="text-weight-medium">{{ $t(`senders.event.${event}`) }}</span>
        </div>
      </q-card-section>

      <q-card-section v-else class="q-pt-none q-gutter-y-md">
        <div v-if="phase === 'failed'" class="sc-note is-error">
          <q-icon :name="mdiAlertCircle" size="20px" />
          <div>{{ failure }}</div>
        </div>
        <div v-else-if="phase === 'ended'" class="sc-note is-warning">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t(`${prefix}.teach.ended`) }}</div>
        </div>
        <div v-else class="sc-note">
          <q-icon :name="mdiCheck" size="20px" />
          <div>{{ $t(`${prefix}.teach.done`, { id: foundId, name: foundName || $t(`${prefix}.unnamed`, { id: foundId }) }) }}</div>
        </div>
      </q-card-section>

      <q-card-actions align="right">
        <template v-if="phase === 'intro'">
          <q-btn flat :label="$t('common.cancel')" @click="close" />
          <q-btn unelevated color="primary" :label="$t(`${prefix}.teach.start`)" :loading="starting" @click="start" />
        </template>
        <q-btn v-else-if="phase === 'running'" flat :label="$t(`${prefix}.teach.stop`)" @click="close" />
        <template v-else>
          <q-btn v-if="phase === 'done'" flat :label="$t('common.rename')" @click="nameIt" />
          <q-btn v-else flat :label="$t(`${prefix}.teach.again`)" @click="start" />
          <q-btn unelevated color="primary" :label="$t('common.close')" @click="close" />
        </template>
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Guided teach-in of a sensor (specification 5.1.1) or a sender (7.1.1): one flow, two service families.
import { computed, onBeforeUnmount, ref } from "vue";
import { mdiAlertCircle, mdiCheck, mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askName, errorText, perform } from "src/actions";
import { t } from "src/i18n";
import { cleanName, nameOf } from "src/selve";
import { createSession, taughtId } from "src/session";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  kind: { type: String, required: true }, // sensor | sender
});
const emit = defineEmits(["update:modelValue", "changed"]);

const WINDOW = 240; // seconds the gateway stays ready to learn
const prefix = computed(() => `${props.kind}s`);
const phase = ref("intro"); // intro | running | done | ended | failed
const left = ref(WINDOW);
const event = ref(""); // sender: last key press seen during the teach-in
const foundId = ref(-1);
const foundName = ref("");
const failure = ref("");
const starting = ref(false);
let timer = null;
let started = 0;
let misses = 0;
let seenRun = false;
let known = null; // ids before the teach-in
const readIds = () => call(`${props.kind}_get_ids`).then((result) => result.ids, () => null);
const session = createSession(
  async () => {
    known = await readIds();
    await call(`${props.kind}_teach_start`);
  },
  () => call(`${props.kind}_teach_stop`).catch(() => {}),
);

function stopTimer() {
  clearInterval(timer);
  timer = null;
}

function reset() {
  stopTimer();
  phase.value = "intro";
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
  started = Date.now();
  misses = 0;
  seenRun = false;
  left.value = WINDOW;
  event.value = "";
  phase.value = "running";
  stopTimer();
  timer = setInterval(poll, 2000);
}

let asking = false;
async function poll() {
  if (asking) return; // the last question is still on its way
  const seconds = Math.round((Date.now() - started) / 1000);
  let result;
  asking = true;
  try {
    result = await call(`${props.kind}_teach_result`);
  } catch (err) {
    misses += 1;
    if (misses >= 5) fail(errorText(err));
    return;
  } finally {
    asking = false;
  }
  if (phase.value !== "running") return; // stopped while the answer was on its way
  misses = 0;
  const state = nameOf("teach", result.teach_state);
  if (state === "RUN") {
    seenRun = true;
    left.value = Number(result.time_left);
    const seen = props.kind === "sender" ? nameOf("senderEvent", result.sender_event) : "UNKNOWN";
    if (seen !== "UNKNOWN") event.value = seen;
  } else {
    left.value = Math.max(0, WINDOW - seconds);
  }
  const id = Number(props.kind === "sensor" ? result.found_id : result.sender_id);
  if (state === "END_SUCCESS" && id >= 0) await succeed(id, result.name);
  // Idle right after the start is the gateway not having switched yet, not a result.
  else if (state === "END_SUCCESS" || (state === "IDLE" && (seenRun || seconds > 10)) || seconds > WINDOW + 30) {
    stopTimer();
    session.ended();
    // The gateway shows a success only for a moment, which falls between two polls easily.
    const taught = taughtId(known, await readIds());
    if (phase.value !== "running") return;
    if (taught !== null) await succeed(taught, "");
    else phase.value = "ended";
  }
}

async function succeed(id, name) {
  stopTimer();
  session.ended(); // the gateway ends the teach-in itself
  foundId.value = id;
  foundName.value = cleanName(name);
  try {
    foundName.value = cleanName((await call(`${props.kind}_get_info`, { id })).name) || foundName.value;
  } catch {
    // the name is only a nicety here
  }
  phase.value = "done";
  emit("changed");
}

async function nameIt() {
  const name = await askName({ title: t(`${prefix.value}.teach.nameTitle`), name: foundName.value });
  if (!name || name === foundName.value) return;
  if (await perform(() => call(`${props.kind}_set_label`, { id: foundId.value, label: name }), t("common.renamed", { name }))) {
    foundName.value = name;
    emit("changed");
  }
}

const close = () => emit("update:modelValue", false);

// Leaving the dialog while the gateway still waits switches the teach-in off.
function finish() {
  stopTimer();
  session.leave();
}
onBeforeUnmount(finish);
</script>
