<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)" @show="reset">
    <q-card v-if="sim">
      <q-card-section class="row items-center no-wrap">
        <div class="col sc-card-title ellipsis">{{ $t("sensim.valuesTitle", { name: sim.name }) }}</div>
        <q-btn flat round dense :icon="mdiClose" :aria-label="$t('common.close')" @click="$emit('update:modelValue', false)" />
      </q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md scroll" style="max-height: 62vh">
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t("sensim.valuesHint") }}</div>
        </div>

        <div class="text-weight-medium">{{ $t("sensim.states") }}</div>
        <q-select
          v-for="(table, key) in DIGITAL"
          :key="key"
          v-model="digital[key]"
          outlined
          dense
          emit-value
          map-options
          :label="$t(`digital.${key}`)"
          :options="digitalOptions(table)"
        />

        <div class="text-weight-medium q-pt-sm">{{ $t("sensim.measurements") }}</div>
        <div v-for="(def, key) in ANALOG" :key="key">
          <q-input
            v-model.number="analog[key].value"
            type="number"
            outlined
            dense
            :label="$t(`analog.${key}`)"
            :suffix="def.unit"
            :step="def.step"
            :disable="analog[key].na"
            :error="!analog[key].na && !analogValid(key)"
            :error-message="$t('sensim.range', { min: min(key), max: max(key), step: def.step })"
            :hint="analog[key].na ? '' : $t('sensim.range', { min: min(key), max: max(key), step: def.step })"
            hide-bottom-space
          />
          <q-checkbox v-model="analog[key].na" dense size="sm" class="q-mt-xs" :label="$t('common.notAvailable')" />
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="$emit('update:modelValue', false)" />
        <q-btn unelevated color="primary" :label="$t('sensim.send')" :disable="!valid" :loading="busy" @click="save" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// All ten values of a simulation in physical units; they are sent together because
// the integration sets every value that is left out to 0.
import { computed, reactive, ref } from "vue";
import { mdiClose, mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";
import { ANALOG, DIGITAL, NAMES, fromRaw, toRaw } from "src/selve";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sim: { type: Object, default: null },
});
const emit = defineEmits(["update:modelValue", "saved"]);

const digital = reactive(Object.fromEntries(Object.keys(DIGITAL).map((key) => [key, 0])));
const analog = reactive(Object.fromEntries(Object.keys(ANALOG).map((key) => [key, { na: true, value: null }])));
const busy = ref(false);

const min = (key) => ANALOG[key].offset;
const max = (key) => fromRaw(key, ANALOG[key].max);

function reset() {
  const values = props.sim.values;
  for (const key of Object.keys(DIGITAL)) digital[key] = Number(values[key] ?? 0);
  for (const key of Object.keys(ANALOG)) {
    const physical = fromRaw(key, values[key]);
    // A value that is switched on again starts at the lowest step.
    analog[key] = { na: physical === null, value: physical ?? min(key) };
  }
}

const digitalOptions = (table) =>
  NAMES[table].map((name, value) => ({ value, label: t(`${table}.${name}`) }));

function analogValid(key) {
  const value = analog[key].value;
  if (typeof value !== "number" || !Number.isFinite(value)) return false;
  const steps = (value - ANALOG[key].offset) / ANALOG[key].step;
  return steps >= 0 && steps <= ANALOG[key].max && Number.isInteger(steps);
}
const valid = computed(() => Object.keys(ANALOG).every((key) => analog[key].na || analogValid(key)));

async function save() {
  const data = { id: props.sim.id, ...digital };
  for (const key of Object.keys(ANALOG)) data[key] = toRaw(key, analog[key].na ? null : analog[key].value);
  busy.value = true;
  const ok = await perform(() => call("sensim_set_values", data), t("sensim.sent"));
  busy.value = false;
  if (!ok) return;
  emit("saved");
  emit("update:modelValue", false);
}
</script>
