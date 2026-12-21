<template>
  <div class="row items-center no-wrap q-gutter-x-xs">
    <template v-if="kind === 'switch'">
      <q-btn flat dense :icon="mdiPower" :label="$t('drive.on')" :disable="disable" @click="$emit('drive', 'up')" />
      <q-btn flat dense :icon="mdiPowerOff" :label="$t('drive.off')" :disable="disable" @click="$emit('drive', 'stop')" />
    </template>
    <template v-else>
      <q-btn flat round :icon="mdiArrowUp" :disable="disable" @click="$emit('drive', 'up')">
        <q-tooltip>{{ $t(kind === "awning" ? "drive.in" : "drive.up") }}</q-tooltip>
      </q-btn>
      <q-btn flat round :icon="mdiStop" :disable="disable" @click="$emit('drive', 'stop')">
        <q-tooltip>{{ $t("drive.stop") }}</q-tooltip>
      </q-btn>
      <q-btn flat round :icon="mdiArrowDown" :disable="disable" @click="$emit('drive', 'down')">
        <q-tooltip>{{ $t(kind === "awning" ? "drive.out" : "drive.down") }}</q-tooltip>
      </q-btn>
    </template>
  </div>
</template>

<script setup>
// Up / stop / down. A switch actuator is switched on by "up" and off by "stop" (9.1.2).
import { mdiArrowDown, mdiArrowUp, mdiPower, mdiPowerOff, mdiStop } from "@quasar/extras/mdi-v6";

defineProps({
  kind: { type: String, default: "cover" }, // cover | awning | switch
  disable: { type: Boolean, default: false },
});
defineEmits(["drive"]); // "up" | "stop" | "down"
</script>
