<template>
  <q-dialog :model-value="modelValue" @update:model-value="(value) => $emit('update:modelValue', value)" @show="reset">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t(group ? "groups.editTitle" : "groups.newTitle") }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <q-select v-if="!group" v-model="id" outlined dense :options="free" :label="$t('groups.slot')" :hint="$t('groups.slotHint')" />
        <name-field v-model="name" />
        <div>
          <div class="text-weight-medium">{{ $t("groups.members") }}</div>
          <div v-if="!rows.length" class="sc-muted">{{ $t("groups.noActuators") }}</div>
          <q-list v-else dense style="max-height: 280px; overflow: auto">
            <q-item v-for="row in rows" :key="row.id" tag="label" v-ripple>
              <q-item-section avatar style="min-width: 36px"><q-checkbox v-model="members" :val="row.id" dense /></q-item-section>
              <q-item-section>
                <q-item-label>{{ row.label }}</q-item-label>
                <q-item-label caption>{{ row.caption }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>
          <div class="sc-small sc-muted q-mt-xs">{{ $t("groups.membersHint") }}</div>
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="$emit('update:modelValue', false)" />
        <q-btn unelevated color="primary" :label="$t('common.save')" :disable="!valid" :loading="busy" @click="save" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Creates a group or changes its name and members (specification 8.2). Members are commeo actuators only.
import { computed, ref, watch } from "vue";
import { call } from "src/api";
import { perform } from "src/actions";
import { t } from "src/i18n";
import { LIMITS, freeIds, labelError } from "src/selve";
import NameField from "./NameField.vue";

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  group: { type: Object, default: null }, // an entry of loadGroups(); null creates a new group
  usedIds: { type: Array, default: () => [] },
  devices: { type: Array, default: () => [] }, // entries of loadDevices()
});
const emit = defineEmits(["update:modelValue", "saved"]);

const free = computed(() => freeIds(props.usedIds, LIMITS.group));
const id = ref(null);
const name = ref("");
const members = ref([]);
const busy = ref(false);

// A slot taken while the dialog is open is given up.
watch(free, (now) => {
  if (now.length && !now.includes(id.value)) id.value = now[0];
});

// Members that no longer exist as actuator stay listed so they can be removed.
const rows = computed(() => {
  const known = new Set(props.devices.map((device) => device.id));
  const gone = (props.group ? props.group.ids : []).filter((member) => !known.has(member));
  return [
    ...props.devices.map((device) => ({
      id: device.id,
      label: device.name || t("devices.unnamed", { id: device.id }),
      caption: `${t(`type.${device.type.value}`)} · ID ${device.id}`,
    })),
    ...gone.map((member) => ({ id: member, label: t("groups.gone", { id: member }), caption: `ID ${member}` })),
  ];
});

function reset() {
  id.value = free.value.length ? free.value[0] : null;
  name.value = props.group ? props.group.name : "";
  members.value = props.group ? [...props.group.ids] : [];
}

// The specification does not forbid an empty group, but it would do nothing.
const valid = computed(() => (props.group || free.value.includes(id.value)) && !labelError(name.value) && members.value.length > 0);

async function save() {
  busy.value = true;
  const data = {
    id: props.group ? props.group.id : id.value,
    ids: [...members.value].sort((a, b) => a - b),
    name: name.value.trim(),
  };
  const ok = await perform(() => call("group_write", data), t("common.saved"));
  busy.value = false;
  if (!ok) return;
  emit("saved");
  emit("update:modelValue", false);
}
</script>
