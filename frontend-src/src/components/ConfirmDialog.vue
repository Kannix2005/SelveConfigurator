<template>
  <q-dialog ref="dialogRef" @hide="onDialogHide">
    <q-card>
      <q-card-section class="sc-card-title">{{ title }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <div v-if="message" style="white-space: pre-line">{{ message }}</div>
        <div v-if="warning" class="sc-note" :class="danger ? 'is-error' : 'is-warning'">
          <q-icon :name="mdiAlert" size="20px" />
          <div style="white-space: pre-line">{{ warning }}</div>
        </div>
        <q-input
          v-if="phrase"
          v-model="typed"
          outlined
          dense
          autofocus
          :label="$t('common.confirmPhrase', { phrase })"
          @keyup.enter="allowed && onDialogOK()"
        />
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="onDialogCancel" />
        <q-btn
          unelevated
          :color="danger ? 'negative' : 'primary'"
          :label="ok || $t('common.continue')"
          :disable="!allowed"
          @click="onDialogOK()"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { useDialogPluginComponent } from "quasar";
import { mdiAlert } from "@quasar/extras/mdi-v6";

const props = defineProps({
  title: { type: String, required: true },
  message: { type: String, default: "" },
  warning: { type: String, default: "" },
  ok: { type: String, default: "" },
  danger: { type: Boolean, default: false },
  phrase: { type: String, default: "" },
});
defineEmits([...useDialogPluginComponent.emits]);
const { dialogRef, onDialogHide, onDialogOK, onDialogCancel } = useDialogPluginComponent();

const typed = ref("");
const allowed = computed(() => !props.phrase || typed.value.trim().toLowerCase() === props.phrase.toLowerCase());
</script>
