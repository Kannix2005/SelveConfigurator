<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)" @show="reset">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t(channel ? "iveo.editTitle" : "iveo.newTitle") }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <template v-if="!channel">
          <ol class="sc-steps">
            <li>{{ $t("iveo.newStep1") }}</li>
            <li>{{ $t("iveo.newStep2") }}</li>
            <li>{{ $t("iveo.newStep3") }}</li>
          </ol>
          <q-select v-model="id" outlined dense :options="free" :label="$t('iveo.channelId')" :hint="$t('iveo.channelIdHint')" />
          <name-field v-model="name" />
        </template>
        <div v-else class="sc-small sc-muted">{{ $t("iveo.editHint") }}</div>
        <q-select v-model="type" outlined dense emit-value map-options :options="options" :label="$t('common.type')" />
        <div v-if="channel">
          <q-toggle v-model="active" :label="$t('iveo.active')" />
          <div class="sc-small sc-muted">{{ $t(active ? "iveo.activeOn" : "iveo.activeOff") }}</div>
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="$emit('update:modelValue', false)" />
        <q-btn
          unelevated
          color="primary"
          :label="$t(channel ? 'common.save' : 'iveo.createAndPair')"
          :disable="!valid"
          :loading="busy"
          @click="save"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Sets up a new IVEO channel (specification 11.1: activate it with setConfig, name it,
// then teach it into the actuator) or changes type and activity of an existing one (11.5).
import { computed, ref, watch } from "vue";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";
import { LIMITS, freeIds, labelError } from "src/selve";
import { typeOptions } from "./DevicesShared";
import NameField from "./NameField.vue";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  channel: { type: Object, default: null }, // an entry of loadIveo(); null creates a new channel
  usedIds: { type: Array, default: () => [] },
});
// "created" carries the new channel so the page can go on with pairing.
const emit = defineEmits(["update:modelValue", "changed", "created"]);

// Set up by this dialog but not named yet: its own channel, which may be saved again.
const created = ref(null);
const free = computed(() => (created.value === null ? freeIds(props.usedIds, LIMITS.iveo) : [created.value]));
const id = ref(null);
const name = ref("");
const type = ref("SHUTTER");
const active = ref(true);
const busy = ref(false);

// A channel taken while the dialog is open is given up.
watch(free, (now) => {
  if (now.length && !now.includes(id.value)) id.value = now[0];
});

function reset() {
  created.value = null;
  id.value = free.value.length ? free.value[0] : null;
  name.value = "";
  type.value = props.channel ? props.channel.type.value : "SHUTTER";
  active.value = props.channel ? props.channel.active : true;
}

// Type 0 ("none") can be read and kept, but not newly chosen.
const options = computed(() =>
  props.channel && props.channel.typeId === 0 ? [{ label: t("type.UNKNOWN"), value: "UNKNOWN" }, ...typeOptions()] : typeOptions());
const valid = computed(() => (props.channel ? true : free.value.includes(id.value) && !labelError(name.value)));

async function save() {
  busy.value = true;
  const channelId = props.channel ? props.channel.id : id.value;
  const data = { id: channelId, activity: props.channel && !active.value ? 0 : 1, type: type.value };
  let ok = await perform(() => call("iveo_set_type", data), props.channel ? t("common.saved") : "");
  if (ok && !props.channel) created.value = channelId;
  if (ok) emit("changed");
  if (ok && !props.channel) {
    const label = name.value.trim();
    ok = await perform(() => call("iveo_set_label", { id: channelId, label }));
    if (ok) emit("created", { id: channelId, name: label });
  }
  busy.value = false;
  if (ok) emit("update:modelValue", false);
}
</script>
