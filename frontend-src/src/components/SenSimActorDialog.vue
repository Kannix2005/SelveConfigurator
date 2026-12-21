<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)" @show="actor = null">
    <q-card v-if="sim">
      <q-card-section class="sc-card-title">{{ $t(`sensim.${mode}.title`, { name: sim.name }) }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <ol class="sc-steps q-my-none">
            <li v-for="step in steps" :key="step">{{ $t(`sensim.${mode}.${step}`) }}</li>
          </ol>
        </div>
        <div v-if="mode === 'store'" class="sc-note is-warning">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("sensim.store.warning") }}</div>
        </div>
        <div v-if="!actors" class="sc-note is-error">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("sensim.actorsFailed") }}</div>
        </div>
        <div v-else-if="!actors.length" class="sc-muted">{{ $t("sensim.noActors") }}</div>
        <q-select
          v-else
          v-model="actor"
          outlined
          dense
          emit-value
          map-options
          :label="$t('sensim.actor')"
          :options="options"
        />
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="$emit('update:modelValue', false)" />
        <q-btn
          unelevated
          :color="mode === 'store' ? 'warning' : 'primary'"
          :label="$t(`sensim.${mode}.ok`)"
          :disable="actor === null"
          :loading="busy"
          @click="run"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Teaches a simulation into a commeo actuator (6.1.1, 6.2) or removes it again (6.1.2, 6.3).
import { computed, ref } from "vue";
import { mdiAlert, mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sim: { type: Object, default: null },
  mode: { type: String, default: "store" }, // store | delete
  actors: { type: Array, default: null }, // commeo actuators, null when they could not be read
});
const emit = defineEmits(["update:modelValue", "done"]);

const actor = ref(null);
const busy = ref(false);
const steps = computed(() => (props.mode === "store" ? ["range", "known"] : ["range", "effect"]));
const options = computed(() =>
  props.actors.map((device) => ({
    value: device.id,
    label: `${device.name || t("sensim.actorUnnamed")} · ID ${device.id}`,
  })));

async function run() {
  busy.value = true;
  const ok = await perform(
    () => call(`sensim_${props.mode}`, { id: props.sim.id, actor_id: actor.value }),
    t(`sensim.${props.mode}.done`),
  );
  busy.value = false;
  if (!ok) return;
  emit("done");
  emit("update:modelValue", false);
}
</script>
