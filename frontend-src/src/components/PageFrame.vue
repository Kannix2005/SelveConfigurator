<template>
  <q-page class="sc-page">
    <div class="row items-start q-col-gutter-sm q-mb-md">
      <div class="col-12 col-sm">
        <h1 class="sc-title">{{ title }}</h1>
        <p v-if="subtitle" class="sc-subtitle">{{ subtitle }}</p>
      </div>
      <div class="col-12 col-sm-auto row items-center q-gutter-x-sm">
        <slot name="actions" />
        <q-btn v-if="refreshable" flat round dense :icon="mdiRefresh" :loading="loading" @click="$emit('refresh')">
          <q-tooltip>{{ $t("common.refresh") }}</q-tooltip>
        </q-btn>
      </div>
    </div>

    <div v-if="error" class="sc-note is-error q-mb-md" role="alert">
      <q-icon :name="mdiAlertCircle" size="20px" />
      <div class="col">
        <div class="text-weight-medium">{{ $t("error.load") }}</div>
        <div>{{ errorText(error) }}</div>
      </div>
    </div>

    <div v-if="note" class="sc-note q-mb-md" role="status">
      <q-icon :name="mdiHomeAssistant" size="20px" />
      <div>{{ note }}</div>
    </div>

    <div v-if="loading && !ready" class="row justify-center q-pa-xl">
      <q-spinner size="32px" color="primary" />
    </div>
    <template v-else-if="ready">
      <div v-if="empty" class="column items-center text-center q-pa-xl sc-muted">
        <q-icon v-if="emptyIcon" :name="emptyIcon" size="48px" class="q-mb-sm" />
        <div style="max-width: 46ch">{{ empty }}</div>
      </div>
      <slot />
    </template>
  </q-page>
</template>

<script setup>
// Frame of a page: title, actions, loading and error state, text for "nothing here".
import { mdiAlertCircle, mdiHomeAssistant, mdiRefresh } from "@quasar/extras/mdi-v6";
import { errorText } from "src/actions";

defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
  loading: { type: Boolean, default: false },
  error: { type: [Object, String], default: null },
  ready: { type: Boolean, default: true }, // data has been loaded at least once
  empty: { type: String, default: "" }, // shown instead of nothing when there is no entry
  emptyIcon: { type: String, default: "" },
  refreshable: { type: Boolean, default: true },
  note: { type: String, default: "" }, // a lasting remark about what was just done
});
defineEmits(["refresh"]);
</script>
