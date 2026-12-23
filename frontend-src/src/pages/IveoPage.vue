<template>
  <page-frame
    :title="$t('nav.iveo')"
    :subtitle="$t('iveo.subtitle')"
    :loading="loading"
    :error="error"
    :ready="data !== null"
    :empty="channels && !channels.length ? $t('iveo.empty') : ''"
    :empty-icon="mdiRemote"
    :note="changed ? $t('common.haChanged') : ''"
    @refresh="reload()"
  >
    <template #actions>
      <q-btn unelevated color="primary" :icon="mdiPlus" :label="$t('iveo.add')" :disable="!free.length" @click="creating = true">
        <q-tooltip v-if="!free.length">{{ $t(current ? "iveo.full" : "common.notCurrent") }}</q-tooltip>
      </q-btn>
    </template>

    <q-card v-if="data" flat class="sc-card q-mb-md">
      <q-card-section class="row items-center no-wrap q-gutter-x-md">
        <q-icon :name="mdiRepeat" size="22px" />
        <div class="col">
          <div class="text-weight-medium">
            {{ $t("iveo.repeater") }}: {{ data.repeater ? $t(`iveo.mode.${data.repeater}`) : $t("common.notAvailable") }}
          </div>
          <div class="sc-small sc-muted">{{ $t("iveo.repeaterHint") }}</div>
        </div>
        <q-btn flat dense :label="$t('iveo.repeaterChange')" :disable="!data.repeater" @click="changeRepeater" />
      </q-card-section>
    </q-card>

    <div class="sc-grid">
      <item-card
        v-for="channel in channels"
        :key="channel.id"
        :icon="typeIcon(channel.type)"
        :title="channel.name || $t('iveo.unnamed', { id: channel.id })"
        :caption="`${$t(`type.${channel.type.value}`)} · ${$t('iveo.channel', { id: channel.id })}`"
      >
        <template #top><item-menu :entries="menuOf(channel)" /></template>
        <q-card-section v-if="channel.missing" class="q-pt-none sc-muted">{{ $t("common.unreadable") }}</q-card-section>
        <template v-else>
          <q-card-section v-if="!channel.active" class="q-pt-none">
            <span class="sc-chip is-warning">{{ $t("iveo.inactive") }}</span>
          </q-card-section>
          <q-card-actions class="q-pt-none">
            <drive-buttons :kind="channel.type.kind" :disable="!channel.active" @drive="(direction) => drive(channel, direction)" />
          </q-card-actions>
        </template>
      </item-card>
    </div>

    <iveo-channel-dialog v-model="creating" :used-ids="usedIds" @changed="refresh" @created="(channel) => pair(channel, 'teach')" />
    <iveo-channel-dialog v-model="editing" :channel="editTarget" :used-ids="usedIds" @changed="refresh" />
    <iveo-teach-dialog v-model="teaching" :channel="teachTarget" :mode="teachMode" />
  </page-frame>
</template>

<script setup>
import { computed, ref } from "vue";
import {
  mdiLinkVariant, mdiNumeric1BoxOutline, mdiNumeric2BoxOutline, mdiPencil, mdiPlus, mdiRemote, mdiRepeat, mdiRestore, mdiSchoolOutline,
  mdiShapeOutline,
} from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { askChoice, askName, confirm, perform, useLoader } from "src/actions";
import { loadIveo } from "src/data";
import { t } from "src/i18n";
import { LIMITS, freeIds } from "src/selve";
import { typeIcon } from "components/DevicesShared";
import DriveButtons from "components/DriveButtons.vue";
import ItemCard from "components/ItemCard.vue";
import ItemMenu from "components/ItemMenu.vue";
import IveoChannelDialog from "components/IveoChannelDialog.vue";
import IveoTeachDialog from "components/IveoTeachDialog.vue";
import PageFrame from "components/PageFrame.vue";

const REPEATER = ["NONE", "SINGLEREPEAT", "MULTIREPEAT"];

// The repeater setting is optional: the channels are still worth showing when it cannot be read.
async function load() {
  const channels = await loadIveo();
  const repeater = await call("iveo_get_repeater").then((answer) => answer.repeater_state, () => null);
  return { channels, repeater };
}

const { data, loading, error, current, reload } = useLoader(load);
const channels = computed(() => (data.value ? data.value.channels : null));
const usedIds = computed(() => (current.value ? channels.value.map((channel) => channel.id) : null));

const changed = ref(false); // Home Assistant has to follow
function refresh() {
  changed.value = true;
  reload(true);
}
const free = computed(() => freeIds(usedIds.value, LIMITS.iveo));

// IVEO is one-way radio: nothing comes back from the actuator, so there is no position to ask for.
const send = (channel, command) => perform(() => call("iveo_command_manual", { id: channel.id, command }), t("common.sent"));
const drive = (channel, direction) => send(channel, direction.toUpperCase());

// --- repeater ----------------------------------------------------------------
async function changeRepeater() {
  const config = await askChoice({
    title: t("iveo.repeater"),
    message: t("iveo.repeaterText"),
    value: data.value.repeater,
    options: REPEATER.map((value) => ({ label: t(`iveo.mode.${value}`), value })),
  });
  if (!config || config === data.value.repeater) return;
  if (await perform(() => call("iveo_set_repeater", { config }), t("common.saved"))) data.value.repeater = config;
}

// --- dialogs -----------------------------------------------------------------
const creating = ref(false);
const editing = ref(false);
const editTarget = ref(null);
const teaching = ref(false);
const teachTarget = ref(null);
const teachMode = ref("teach");

function pair(channel, mode) {
  teachTarget.value = channel;
  teachMode.value = mode;
  teaching.value = true;
}

function edit(channel) {
  editTarget.value = channel;
  editing.value = true;
}

const menuOf = (channel) => [
  ...(channel.type.kind === "switch" ? [] : [
    { label: t("drive.pos1"), icon: mdiNumeric1BoxOutline, action: () => send(channel, "POS1") },
    { label: t("drive.pos2"), icon: mdiNumeric2BoxOutline, action: () => send(channel, "POS2") },
    { separator: true },
  ]),
  { label: t("common.rename"), icon: mdiPencil, action: () => rename(channel) },
  { label: t("iveo.changeType"), icon: mdiShapeOutline, action: () => edit(channel) },
  { separator: true },
  { header: t("common.expert") },
  { label: t("iveo.teach.menu"), icon: mdiLinkVariant, action: () => pair(channel, "teach") },
  { label: t("iveo.learn.menu"), icon: mdiSchoolOutline, action: () => pair(channel, "learn") },
  { label: t("iveo.reset"), icon: mdiRestore, danger: true, action: () => reset(channel) },
];

async function rename(channel) {
  const name = await askName({ title: t("iveo.renameTitle"), name: channel.name });
  if (name === null || name === channel.name) return;
  if (await perform(() => call("iveo_set_label", { id: channel.id, label: name }), t("common.renamed", { name }))) {
    channel.name = name;
    changed.value = true;
  }
}

async function reset(channel) {
  const ok = await confirm({
    title: t("iveo.resetTitle", { id: channel.id }),
    message: t("iveo.resetText", { name: channel.name || channel.id, id: channel.id }),
    warning: t("iveo.resetWarning"),
    ok: t("iveo.reset"),
    danger: true,
    phrase: t("iveo.resetPhrase"),
  });
  if (ok && (await perform(() => call("iveo_factory_reset", { id: channel.id }), t("iveo.resetDone")))) refresh();
}
</script>
