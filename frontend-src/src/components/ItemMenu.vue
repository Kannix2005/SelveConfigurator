<template>
  <q-btn flat round dense :icon="mdiDotsVertical" :aria-label="$t('common.more')">
    <q-menu auto-close anchor="bottom right" self="top right">
      <q-list style="min-width: 230px">
        <template v-for="(entry, index) in entries" :key="index">
          <q-separator v-if="entry.separator" spaced />
          <q-item-label v-else-if="entry.header" header class="q-py-sm">{{ entry.header }}</q-item-label>
          <q-item v-else clickable :disable="entry.disable" @click="entry.action">
            <q-item-section v-if="entry.icon" avatar style="min-width: 36px">
              <q-icon :name="entry.icon" size="20px" :color="entry.danger ? 'negative' : undefined" />
            </q-item-section>
            <q-item-section :class="entry.danger ? 'text-negative' : ''">{{ entry.label }}</q-item-section>
          </q-item>
        </template>
      </q-list>
    </q-menu>
  </q-btn>
</template>

<script setup>
// "More" button. entries: { label, icon?, action, danger?, disable? } | { separator: true } | { header }
import { mdiDotsVertical } from "@quasar/extras/mdi-v6";

defineProps({ entries: { type: Array, required: true } });
</script>
