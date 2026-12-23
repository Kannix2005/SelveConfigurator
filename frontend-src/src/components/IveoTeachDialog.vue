<template>
  <q-dialog :model-value="modelValue" persistent @update:model-value="(value) => $emit('update:modelValue', value)" @show="reset" @hide="finish">
    <q-card v-if="channel">
      <q-card-section class="sc-card-title">{{ $t(`iveo.${mode}.title`, { name: channel.name || channel.id }) }}</q-card-section>

      <q-card-section v-if="phase === 'intro'" class="q-pt-none q-gutter-y-md">
        <ol class="sc-steps">
          <li v-for="n in steps" :key="n">{{ $t(`iveo.${mode}.step${n}`) }}</li>
        </ol>
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t(`iveo.${mode}.note`) }}</div>
        </div>
      </q-card-section>

      <q-card-section v-else-if="phase === 'running'" class="q-pt-none">
        <div class="row items-center q-gutter-x-md">
          <q-spinner size="28px" color="primary" />
          <div class="col">{{ $t("iveo.sending") }}</div>
        </div>
      </q-card-section>

      <q-card-section v-else class="q-pt-none">
        <div class="sc-note" :class="phase === 'failed' ? 'is-error' : ''">
          <q-icon :name="phase === 'failed' ? mdiAlertCircle : mdiCheck" size="20px" />
          <div>{{ phase === "failed" ? failure : $t(`iveo.${mode}.sent`) }}</div>
        </div>
      </q-card-section>

      <q-card-actions align="right">
        <template v-if="phase === 'intro'">
          <q-btn flat :label="$t('common.cancel')" @click="close" />
          <q-btn unelevated color="primary" :label="$t(`iveo.${mode}.start`)" :loading="starting" @click="start" />
        </template>
        <q-btn v-else-if="phase === 'running'" flat :label="$t('common.close')" @click="close" />
        <template v-else>
          <q-btn v-if="phase === 'failed'" flat :label="$t('iveo.retry')" @click="start" />
          <q-btn unelevated color="primary" :label="$t('common.close')" @click="close" />
        </template>
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Sends the teach or learn telegram of one IVEO channel (specification 11.1.2 to 11.1.4, 11.9, 11.10)
// and waits until the gateway has finished sending it (11.13). The actuator never answers, so
// "sent" is all the gateway can tell.
import { onBeforeUnmount, ref } from "vue";
import { mdiAlertCircle, mdiCheck, mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { errorText, perform } from "src/actions";
import { t } from "src/i18n";
import { createSession } from "src/session";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  channel: { type: Object, default: null }, // { id, name }
  mode: { type: String, default: "teach" }, // teach | learn
});
const emit = defineEmits(["update:modelValue"]);

const steps = [1, 2, 3];
const GIVE_UP = 20; // seconds without the gateway reporting "idle"
const phase = ref("intro"); // intro | running | done | failed
const failure = ref("");
const starting = ref(false);
let timer = null;
let started = 0;

function stopTimer() {
  clearInterval(timer);
  timer = null;
}

// A telegram cannot be called back; the session only tells whether the dialog was left meanwhile.
const session = createSession(() => call(`iveo_${props.mode}`, { id: props.channel.id }), () => {});
function finish() {
  stopTimer();
  session.leave();
}
onBeforeUnmount(finish);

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
  stopTimer();
  started = Date.now();
  phase.value = "running";
  timer = setInterval(poll, 2000);
}

async function poll() {
  try {
    const result = await call("iveo_command_result");
    if (phase.value !== "running") return;
    if (result.state === "IDLE") {
      stopTimer();
      phase.value = "done";
    } else if (Date.now() - started > GIVE_UP * 1000) {
      fail(t("iveo.timeout"));
    }
  } catch (err) {
    if (phase.value === "running") fail(errorText(err));
  }
}

const close = () => emit("update:modelValue", false);
</script>
