<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)">
    <q-card v-if="sim">
      <q-card-section class="row items-center no-wrap">
        <div class="col sc-card-title ellipsis">{{ $t("sensim.drive.title", { name: sim.name }) }}</div>
        <q-btn flat round dense :icon="mdiClose" :aria-label="$t('common.close')" @click="$emit('update:modelValue', false)" />
      </q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <div class="sc-note is-warning">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("sensim.drive.hint") }}</div>
        </div>
        <div class="row q-gutter-sm">
          <q-btn
            v-for="command in COMMANDS"
            :key="command.value"
            outline
            color="primary"
            :icon="command.icon"
            :label="$t(command.label)"
            :loading="busy === command.value"
            :disable="busy !== null"
            @click="send(command.value)"
          />
        </div>
      </q-card-section>
    </q-card>
  </q-dialog>
</template>

<script setup>
// A drive command sent as the simulated sensor (6.11), for a visual check at the actuator.
import { ref } from "vue";
import { mdiAlert, mdiArrowDown, mdiArrowUp, mdiClose, mdiNumeric1Box, mdiNumeric2Box, mdiStop } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sim: { type: Object, default: null },
});
defineEmits(["update:modelValue"]);

const COMMANDS = [
  { value: "DRIVEUP", icon: mdiArrowUp, label: "drive.up" },
  { value: "STOP", icon: mdiStop, label: "drive.stop" },
  { value: "DRIVEDOWN", icon: mdiArrowDown, label: "drive.down" },
  { value: "POSITION_1", icon: mdiNumeric1Box, label: "drive.pos1" },
  { value: "POSITION_2", icon: mdiNumeric2Box, label: "drive.pos2" },
];
const busy = ref(null);

async function send(command) {
  busy.value = command;
  await perform(() => call("sensim_drive", { id: props.sim.id, command }), t("common.sent"));
  busy.value = null;
}
</script>
