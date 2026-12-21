<template>
  <q-input
    :model-value="modelValue"
    outlined
    dense
    :autofocus="autofocus"
    :label="label || $t('name.label')"
    :hint="$t('name.bytes', { count: labelBytes(String(modelValue ?? '').trim()) })"
    :error="touched && !!problem"
    :error-message="problem ? $t(`name.${problem}`) : ''"
    @update:model-value="(value) => { touched = true; $emit('update:modelValue', value); }"
  />
</template>

<script setup>
// Input for a name the gateway can store (23 bytes, no XML characters).
// The parent checks validity itself with labelError() from src/selve.js.
import { computed, ref } from "vue";
import { labelBytes, labelError } from "src/selve";

const props = defineProps({
  modelValue: { type: String, default: "" },
  label: { type: String, default: "" },
  autofocus: { type: Boolean, default: false },
});
defineEmits(["update:modelValue"]);

const touched = ref(false);
const problem = computed(() => labelError(props.modelValue));
</script>
