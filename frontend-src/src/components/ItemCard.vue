<template>
  <q-card flat class="sc-card column">
    <q-card-section class="row no-wrap items-center q-gutter-x-md">
      <div class="sc-avatar" :class="tone ? `is-${tone}` : ''"><q-icon :name="icon" size="22px" /></div>
      <div class="col" style="min-width: 0">
        <div class="ellipsis text-weight-medium">{{ title }}</div>
        <div class="sc-small sc-muted ellipsis">{{ caption }}</div>
      </div>
      <slot name="top" />
    </q-card-section>
    <slot />
  </q-card>
</template>

<script setup>
// One device, group, sensor ... as a card: icon, name, caption, then the page's content.
defineProps({
  icon: { type: String, required: true },
  tone: { type: String, default: "" }, // "", "active" or "problem"
  title: { type: String, required: true },
  caption: { type: String, default: "" },
});
</script>
