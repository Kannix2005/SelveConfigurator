<template>
  <q-dialog :model-value="true" persistent>
    <q-card>
      <q-card-section class="sc-card-title">{{ $t("limits.title", { name: device.name || $t("devices.unnamed", { id: device.id }) }) }}</q-card-section>

      <!-- 1: warning -->
      <q-card-section v-if="phase === 'warn'" class="q-pt-none q-gutter-y-md">
        <div class="sc-note is-error">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("limits.warning") }}</div>
        </div>
        <div>{{ $t("limits.intro") }}</div>
        <q-option-group v-model="mode" :options="modes" color="primary" />
        <q-checkbox v-model="agreed" :label="$t('limits.agree')" />
      </q-card-section>

      <!-- 2: dead man's operation -->
      <q-card-section v-else-if="phase === 'run'" class="q-pt-none q-gutter-y-md">
        <ol class="sc-steps">
          <li v-for="(text, index) in steps" :key="index" :class="index === current ? 'text-weight-medium' : 'sc-muted'">
            {{ text }}
          </li>
        </ol>
        <div class="sc-note is-warning">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("limits.hold") }}</div>
        </div>
        <div v-if="drive.unsure" class="sc-note is-error" role="alert">
          <q-icon :name="mdiAlertOctagon" size="20px" />
          <div>{{ $t("limits.unsure") }}</div>
        </div>
        <div class="row justify-center q-gutter-md">
          <q-btn
            v-for="button in HOLD"
            :key="button.fn"
            size="lg"
            :unelevated="drive.held === button.fn"
            :outline="drive.held !== button.fn"
            color="primary"
            :icon="button.icon"
            :label="$t(button.label)"
            style="touch-action: none; user-select: none"
            @pointerdown.prevent="press(button.fn)"
            @pointerup="release"
            @pointercancel="release"
            @pointerleave="release"
            @contextmenu.prevent
          />
        </div>
        <div class="row justify-center q-gutter-sm">
          <q-btn flat color="negative" :icon="mdiStop" :label="$t('limits.stopNow')" @click="stopNow" />
          <q-btn v-if="mode === 'MANPROG'" unelevated color="primary" :icon="mdiContentSaveOutline" :label="$t(stored ? 'limits.storeUpper' : 'limits.storeLower')" :loading="storing" :disable="!canStore" @click="store" />
        </div>
      </q-card-section>

      <!-- 3: done -->
      <q-card-section v-else class="q-pt-none">
        <div class="sc-note">
          <q-icon :name="mdiCheck" size="20px" />
          <div>{{ $t(mode === "MANPROG" ? "limits.doneManual" : "limits.doneAuto") }}</div>
        </div>
      </q-card-section>

      <q-card-actions align="right">
        <template v-if="phase === 'warn'">
          <q-btn flat :label="$t('devices.identify')" @click="fn('SELECT', $t('devices.identified'))" />
          <q-space />
          <q-btn flat :label="$t('common.cancel')" @click="$emit('close')" />
          <q-btn unelevated color="negative" :label="$t('limits.begin')" :disable="!agreed" :loading="starting" @click="begin" />
        </template>
        <template v-else-if="phase === 'run'">
          <q-btn flat :label="$t('limits.abort')" @click="abort" />
          <q-btn v-if="mode === 'AUTOPROG'" unelevated color="primary" :label="$t('limits.autoFinished')" @click="phase = 'done'" />
        </template>
        <q-btn v-else unelevated color="primary" :label="$t('common.close')" @click="$emit('close')" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Setting the end positions of a commeo drive (specification 4.1.3).
// While this runs the drive is in dead man's operation: it moves as long as a
// button is held and has to be told when the button is released.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { mdiAlert, mdiAlertOctagon, mdiArrowDown, mdiArrowUp, mdiCheck, mdiContentSaveOutline, mdiStop } from "@quasar/extras/mdi-v6";
import { call, callOnLeave } from "src/api";
import { confirm, notifyError, perform } from "src/actions";
import { createDeadMan } from "src/deadman";
import { t } from "src/i18n";

const props = defineProps({ device: { type: Object, required: true } });
const emit = defineEmits(["close"]);

const HOLD = [
  { fn: "DRIVEUP", icon: mdiArrowUp, label: "limits.holdUp" },
  { fn: "DRIVEDOWN", icon: mdiArrowDown, label: "limits.holdDown" },
];

const phase = ref("warn"); // warn | run | done
const mode = ref("MANPROG");
const agreed = ref(false);
const starting = ref(false);
const storing = ref(false);
const stored = ref(0); // manual: end positions saved so far (lower first, then upper)

const modes = computed(() => [
  { value: "MANPROG", label: t("limits.manual") },
  { value: "AUTOPROG", label: t("limits.auto") },
]);
const steps = computed(() =>
  (mode.value === "MANPROG" ? ["manual1", "manual2", "manual3", "manual4"] : ["auto1", "auto2", "auto3"]).map((key) =>
    t(`limits.${key}`)));
// Which step is the user's next one: manual = drive down / store / drive up / store.
const current = computed(() => (mode.value === "MANPROG" ? stored.value * 2 + (drive.moved ? 1 : 0) : 0));

const send = (name) => call("device_set_function", { id: props.device.id, function: name });
const fn = (name, success) => perform(() => send(name), success);

async function begin() {
  starting.value = true;
  const ok = await fn(mode.value);
  starting.value = false;
  if (ok) phase.value = "run";
}

// --- holding a drive button --------------------------------------------------
const drive = reactive({});
const deadMan = createDeadMan(send, drive);

const press = (name) => deadMan.press(name).catch(notifyError);
const release = () => deadMan.release().catch(notifyError);
const stopNow = () => perform(() => deadMan.stop());

// The page is going away with a button held: the last chance to stop the drive.
function leave() {
  if (phase.value !== "run" || !(drive.held || drive.pending)) return;
  for (const name of ["KEYRELEASE", "DRIVESTOP"]) callOnLeave("device_set_function", { id: props.device.id, function: name });
}

onMounted(() => {
  window.addEventListener("blur", release);
  window.addEventListener("pagehide", leave);
  document.addEventListener("visibilitychange", release);
});
onBeforeUnmount(() => {
  release();
  window.removeEventListener("blur", release);
  window.removeEventListener("pagehide", leave);
  document.removeEventListener("visibilitychange", release);
});

const canStore = computed(() => drive.moved && !drive.held && !drive.pending && !drive.unsure);

async function store() {
  storing.value = true;
  const ok = await perform(() => deadMan.store(), t(stored.value ? "limits.upperStored" : "limits.lowerStored"));
  storing.value = false;
  if (!ok) return;
  stored.value += 1;
  if (stored.value >= 2) phase.value = "done";
}

async function abort() {
  release();
  const ok = await confirm({ title: t("limits.abortTitle"), warning: t("limits.abortText"), ok: t("limits.abort"), danger: true });
  if (ok) emit("close");
}
</script>
