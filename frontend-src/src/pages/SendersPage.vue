<template>
  <page-frame
    :title="$t('nav.senders')"
    :subtitle="$t('senders.subtitle')"
    :loading="loading"
    :error="error"
    :ready="senders !== null"
    :empty="senders && !senders.length ? $t('senders.empty') : ''"
    :empty-icon="mdiRemote"
    :note="changed ? $t('senders.haChanged') : ''"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn unelevated color="primary" :icon="mdiPlus" :label="$t('senders.teach')" :disable="full" @click="teaching = true">
        <q-tooltip v-if="full">{{ $t("senders.full", { max: LIMITS.sender }) }}</q-tooltip>
      </q-btn>
      <item-menu :entries="pageMenu" />
    </template>

    <div v-if="full" class="sc-note q-mb-md">
      <q-icon :name="mdiInformationOutline" size="20px" />
      <div>{{ $t("senders.full", { max: LIMITS.sender }) }}</div>
    </div>
    <div v-if="senders && senders.length" class="sc-small sc-muted q-mb-md">{{ $t("senders.eventNote") }}</div>

    <div class="sc-grid">
      <item-card
        v-for="sender in senders"
        :key="sender.id"
        :icon="mdiRemote"
        :tone="sender.missing ? 'problem' : ''"
        :title="sender.name || $t('senders.unnamed', { id: sender.id })"
        :caption="`ID ${sender.id} · ${hexAddress(sender.address) || '–'}`"
      >
        <template #top><item-menu :entries="menuOf(sender)" /></template>
        <q-card-section v-if="sender.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <q-card-section v-else class="q-pt-none">
          <dl class="sc-facts">
            <dt>{{ $t("senders.channel") }}</dt>
            <dd>{{ sender.channel }}</dd>
            <dt>{{ $t("senders.lastEvent") }}</dt>
            <dd>
              {{ $t(`senders.event.${sender.lastEvent}`) }}
              <q-tooltip v-if="sender.lastEvent === 'UNKNOWN'">{{ $t("senders.eventUnknownHint") }}</q-tooltip>
            </dd>
          </dl>
          <div class="sc-small sc-muted q-mt-sm">
            {{ $t("senders.resetCount") }}: {{ sender.resetCount }}
            <q-tooltip>{{ $t("senders.resetCountHint") }}</q-tooltip>
          </div>
        </q-card-section>
      </item-card>
    </div>

    <teach-dialog v-model="teaching" kind="sender" @changed="refresh" />
    <manual-entry-dialog
      v-model="adding"
      kind="sender"
      :used-ids="current ? senders.map((sender) => sender.id) : null"
      @saved="refresh"
    />
  </page-frame>
</template>

<script setup>
import { computed, ref } from "vue";
import { mdiDeleteOutline, mdiInformationOutline, mdiPencil, mdiPlus, mdiRemote } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askName, confirm, perform, useLoader } from "src/actions";
import { loadSenders } from "src/data";
import { t } from "src/i18n";
import { LIMITS, hexAddress } from "src/selve";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import ManualEntryDialog from "components/ManualEntryDialog.vue";
import PageFrame from "components/PageFrame.vue";
import TeachDialog from "components/TeachDialog.vue";

const { data: senders, loading, error, current, reload } = useLoader(loadSenders);

const changed = ref(false); // Home Assistant has to follow
function refresh() {
  changed.value = true;
  reload(true);
}

const teaching = ref(false);
const adding = ref(false);
const full = computed(() => (senders.value || []).length >= LIMITS.sender);

const pageMenu = computed(() => [
  { header: t("common.expert") },
  { label: t("senders.addManually"), icon: mdiPlus, disable: !current.value, action: () => (adding.value = true) },
]);

const menuOf = (sender) => [
  { label: t("common.rename"), icon: mdiPencil, action: () => rename(sender) },
  { separator: true },
  { label: t("common.delete"), icon: mdiDeleteOutline, danger: true, action: () => remove(sender) },
];

async function rename(sender) {
  const name = await askName({ title: t("senders.renameTitle"), name: sender.name });
  if (name === null || name === sender.name) return;
  if (await perform(() => call("sender_set_label", { id: sender.id, label: name }), t("common.renamed", { name }))) {
    sender.name = name;
    changed.value = true;
  }
}

async function remove(sender) {
  const ok = await confirm({
    title: t("senders.deleteTitle", { name: sender.name || sender.id }),
    warning: t("senders.deleteText"),
    ok: t("common.delete"),
    danger: true,
  });
  if (ok && (await perform(() => call("sender_delete", { id: sender.id }), t("common.deleted")))) refresh();
}
</script>
