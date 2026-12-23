<template>
  <page-frame
    :title="$t('nav.groups')"
    :subtitle="$t('groups.subtitle')"
    :loading="loading"
    :error="error"
    :ready="data !== null"
    :empty="groups && !groups.length ? $t('groups.empty') : ''"
    :empty-icon="mdiAccountMultipleOutline"
    :note="changed ? $t('common.haChanged') : ''"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn unelevated color="primary" :icon="mdiPlus" :label="$t('groups.add')" :disable="!free.length" @click="create">
        <q-tooltip v-if="!free.length">{{ $t(current ? "groups.full" : "common.notCurrent") }}</q-tooltip>
      </q-btn>
    </template>

    <div class="sc-grid">
      <item-card
        v-for="group in groups"
        :key="group.id"
        :icon="mdiAccountMultipleOutline"
        :title="group.name || $t('groups.unnamed', { id: group.id })"
        :caption="`ID ${group.id} · ${$t('groups.count', { count: group.ids.length })}`"
      >
        <template #top><item-menu :entries="menuOf(group)" /></template>
        <q-card-section v-if="group.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <template v-else>
          <q-card-section class="q-pt-none col">
            <div v-if="!group.ids.length" class="sc-muted">{{ $t("groups.noMembers") }}</div>
            <div v-else class="row q-gutter-xs">
              <span v-for="member in group.ids" :key="member" class="sc-chip" :class="nameOfMember(member) ? '' : 'is-warning'">
                {{ nameOfMember(member) || $t("groups.gone", { id: member }) }}
              </span>
            </div>
          </q-card-section>
          <q-card-actions class="q-pt-none">
            <drive-buttons @drive="(direction) => drive(group, direction)" />
          </q-card-actions>
        </template>
      </item-card>
    </div>

    <group-edit-dialog v-model="editing" :group="target" :used-ids="usedIds" :devices="devices" @saved="refresh" />
  </page-frame>
</template>

<script setup>
import { computed, ref } from "vue";
import { mdiAccountMultipleOutline, mdiDeleteOutline, mdiPencil, mdiPlus } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { confirm, perform, useLoader } from "src/actions";
import { loadDevices, loadGroups } from "src/data";
import { t } from "src/i18n";
import { LIMITS, freeIds } from "src/selve";
import DriveButtons from "components/DriveButtons.vue";
import GroupEditDialog from "components/GroupEditDialog.vue";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import PageFrame from "components/PageFrame.vue";

const { data, loading, error, current, reload } = useLoader(async () => {
  const [groups, devices] = await Promise.all([loadGroups(), loadDevices()]);
  return { groups, devices };
});
const groups = computed(() => (data.value ? data.value.groups : null));
const devices = computed(() => (data.value ? data.value.devices : []));
const usedIds = computed(() => (current.value ? groups.value.map((group) => group.id) : null));

const changed = ref(false); // Home Assistant has to follow
function refresh() {
  changed.value = true;
  reload(true);
}
const free = computed(() => freeIds(usedIds.value, LIMITS.group));

const nameOfMember = (id) => {
  const device = devices.value.find((entry) => entry.id === id);
  return device ? device.name || t("devices.unnamed", { id }) : "";
};

const drive = (group, direction) =>
  perform(() => call(`group_${direction === "stop" ? "stop" : `move_${direction}`}`, { id: group.id }), t("common.sent"));

// --- edit -------------------------------------------------------------------
const editing = ref(false);
const target = ref(null);

function create() {
  target.value = null;
  editing.value = true;
}

function edit(group) {
  target.value = group;
  editing.value = true;
}

const menuOf = (group) => [
  { label: t("groups.edit"), icon: mdiPencil, action: () => edit(group) },
  { separator: true },
  { label: t("common.delete"), icon: mdiDeleteOutline, danger: true, action: () => remove(group) },
];

async function remove(group) {
  const ok = await confirm({
    title: t("groups.deleteTitle", { name: group.name || group.id }),
    warning: t("groups.deleteText"),
    ok: t("common.delete"),
    danger: true,
  });
  if (ok && (await perform(() => call("group_delete", { id: group.id }), t("common.deleted")))) refresh();
}
</script>
