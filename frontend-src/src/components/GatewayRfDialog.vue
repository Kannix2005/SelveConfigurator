<template>
  <q-dialog ref="dialogRef" @hide="onDialogHide">
    <q-card>
      <q-card-section class="sc-card-title">{{ $t("gateway.rfTitle") }}</q-card-section>
      <q-card-section class="q-pt-none q-gutter-y-md">
        <div class="sc-note is-error">
          <q-icon :name="mdiAlert" size="20px" />
          <div>{{ $t("gateway.rfWarning") }}</div>
        </div>
        <q-input
          v-model="net"
          outlined
          dense
          autofocus
          :label="$t('gateway.netAddress')"
          :hint="$t('gateway.rfNetHint')"
          :error="netNumber === null"
          :error-message="$t('gateway.rfInvalid')"
        />
        <q-input
          v-model="count"
          outlined
          dense
          :label="$t('gateway.resetCount')"
          :error="countNumber === null"
          :error-message="$t('gateway.rfInvalid')"
        />
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat :label="$t('common.cancel')" @click="onDialogCancel" />
        <q-btn unelevated color="primary" :label="$t('common.continue')" :disable="!valid" @click="submit" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
// Asks for the two values of set_rf; resolves { net_address, reset_count }.
import { computed, ref } from "vue";
import { useDialogPluginComponent } from "quasar";
import { mdiAlert } from "@quasar/extras/mdi-v6";
import { hexAddress, parseAddress } from "src/selve";

const props = defineProps({
  netAddress: { type: Number, default: null },
  resetCount: { type: Number, default: null },
});
defineEmits([...useDialogPluginComponent.emits]);
const { dialogRef, onDialogHide, onDialogOK, onDialogCancel } = useDialogPluginComponent();

const net = ref(hexAddress(props.netAddress));
const count = ref(props.resetCount === null ? "" : String(props.resetCount));
const netNumber = computed(() => parseAddress(net.value));
const countNumber = computed(() => (/^\d+$/.test(count.value.trim()) ? Number(count.value) : null));
const valid = computed(() => netNumber.value !== null && countNumber.value !== null);

const submit = () => valid.value && onDialogOK({ net_address: netNumber.value, reset_count: countNumber.value });
</script>
