<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)" @show="reset">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t(`manual.${kind}.title`) }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <div class="sc-note">
          <q-icon :name="mdiInformationOutline" size="20px" />
          <div>{{ $t(`manual.${kind}.hint`) }}</div>
        </div>
        <q-select v-model="id" outlined dense :options="free" :label="$t('manual.id')" :hint="$t('manual.idHint')" />
        <q-input
          v-model="address"
          outlined
          dense
          class="sc-mono"
          :label="$t('common.address')"
          :hint="$t('manual.addressHint', { min: hexAddress(range[0]), max: hexAddress(range[1]) })"
          :error="address !== '' && addressNumber === null"
          :error-message="$t('manual.addressError', { min: hexAddress(range[0]), max: hexAddress(range[1]) })"
        />
        <template v-if="kind === 'sender'">
          <q-input v-model.number="channel" type="number" outlined dense :min="0" :max="63" :label="$t('manual.channel')" :hint="$t('manual.channelHint')" :error="!inRange(channel, 63)" hide-bottom-space />
          <q-input v-model.number="resetCount" type="number" outlined dense :min="0" :max="255" :label="$t('manual.resetCount')" :hint="$t('manual.resetCountHint')" :error="!inRange(resetCount, 255)" hide-bottom-space />
        </template>
        <name-field v-model="name" />
        <q-select v-if="kind === 'device'" v-model="type" outlined dense emit-value map-options :options="typeOptions()" :label="$t('common.type')" />
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="$emit('update:modelValue', false)" />
        <q-btn unelevated color="primary" :label="$t('common.save')" :disable="!valid" :loading="busy" @click="save" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Enters an actuator, sensor or sender by its radio address ("writeManual"),
// which the specification provides for restoring a backup.
import { computed, ref, watch } from "vue";
import { mdiInformationOutline } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";
import { ADDRESS_RANGES, LIMITS, freeIds, hexAddress, labelError, parseAddress } from "src/selve";
import { typeOptions } from "./DevicesShared";
import NameField from "./NameField.vue";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  kind: { type: String, required: true }, // device | sensor | sender
  usedIds: { type: Array, default: () => [] },
});
const emit = defineEmits(["update:modelValue", "saved"]);

const range = computed(() => ADDRESS_RANGES[props.kind]);
const free = computed(() => freeIds(props.usedIds, LIMITS[props.kind]));

const id = ref(null);
const address = ref("");
const name = ref("");
const type = ref("SHUTTER");
const channel = ref(0);
const resetCount = ref(0);
const busy = ref(false);

// A slot taken while the dialog is open is given up.
watch(free, (now) => {
  if (now.length && !now.includes(id.value)) id.value = now[0];
});

function reset() {
  id.value = free.value.length ? free.value[0] : null;
  address.value = "";
  name.value = "";
  type.value = "SHUTTER";
  channel.value = 0;
  resetCount.value = 0;
}

const inRange = (value, max) => Number.isInteger(value) && value >= 0 && value <= max;
const addressNumber = computed(() => parseAddress(address.value, range.value[0], range.value[1]));
const valid = computed(() =>
  free.value.includes(id.value) && addressNumber.value !== null && !labelError(name.value) &&
  (props.kind !== "sender" || (inRange(channel.value, 63) && inRange(resetCount.value, 255))));

async function save() {
  const data = { id: id.value, address: addressNumber.value, name: name.value.trim() };
  if (props.kind === "device") data.type = type.value;
  if (props.kind === "sender") Object.assign(data, { channel: channel.value, reset_count: resetCount.value });
  busy.value = true;
  const ok = await perform(() => call(`${props.kind}_write_manual`, data), t("common.saved"));
  busy.value = false;
  if (!ok) return;
  emit("saved");
  emit("update:modelValue", false);
}
</script>
