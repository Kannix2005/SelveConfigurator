<template>
  <q-dialog ref="dialogRef" @hide="onDialogHide">
    <q-card>
      <q-card-section class="sc-card-title">{{ title }}</q-card-section>
      <q-card-section class="q-pt-none">
        <name-field v-model="value" autofocus @keyup.enter="submit" />
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="onDialogCancel" />
        <q-btn unelevated color="primary" :label="$t('common.save')" :disable="!valid" @click="submit" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { useDialogPluginComponent } from "quasar";
import { labelError } from "src/selve";
import NameField from "./NameField.vue";

const props = defineProps({
  title: { type: String, required: true },
  name: { type: String, default: "" },
});
defineEmits([...useDialogPluginComponent.emits]);
const { dialogRef, onDialogHide, onDialogOK, onDialogCancel } = useDialogPluginComponent();

const value = ref(props.name);
const valid = computed(() => !labelError(value.value));
const submit = () => valid.value && onDialogOK(value.value.trim());
</script>
