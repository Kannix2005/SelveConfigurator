<template>
  <q-layout view="hHh lpR fFf">
    <q-header class="sc-header">
      <q-toolbar>
        <q-toolbar-title shrink class="text-subtitle1 text-weight-medium">{{ $t("app.title") }}</q-toolbar-title>
        <q-space />
        <span class="sc-chip" :class="gateway.css">
          <q-icon :name="mdiAccessPoint" size="14px" />
          {{ gateway.text }}
          <q-tooltip v-if="gateway.detail" max-width="320px">{{ gateway.detail }}</q-tooltip>
        </span>
        <q-btn flat dense no-caps class="q-ml-sm" :label="locale.toUpperCase()" :aria-label="$t('common.language')">
          <q-menu auto-close>
            <q-list dense style="min-width: 120px">
              <q-item v-for="option in LANGUAGES" :key="option.value" clickable :active="locale === option.value" @click="setLocale(option.value)">
                <q-item-section>{{ option.label }}</q-item-section>
              </q-item>
            </q-list>
          </q-menu>
        </q-btn>
      </q-toolbar>
      <q-tabs align="left" dense inline-label outside-arrows mobile-arrows active-color="primary" indicator-color="primary">
        <q-route-tab v-for="page in PAGES" :key="page.name" :to="{ name: page.name }" :label="$t(`nav.${page.name}`)" />
      </q-tabs>
    </q-header>

    <q-page-container>
      <router-view />
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { mdiAccessPoint } from "@quasar/extras/mdi-v6";
import { call } from "src/api";
import { errorText, useInterval } from "src/actions";
import { locale, setLocale, t } from "src/i18n";
import { PAGES } from "src/router/routes";
import { gatewayState } from "src/selve";

const LANGUAGES = [
  { value: "de", label: "Deutsch" },
  { value: "en", label: "English" },
];

// State of the gateway, shown on every page.
const state = ref(null); // name of the service state, or null
const problem = ref(null);

async function check() {
  try {
    state.value = gatewayState((await call("gateway_state")).state);
    problem.value = null;
  } catch (err) {
    state.value = null;
    problem.value = err;
  }
}
onMounted(check);
useInterval(check, 60000);

const gateway = computed(() => {
  if (problem.value) return { css: "is-error", text: t("gateway.offline"), detail: errorText(problem.value) };
  if (!state.value) return { css: "", text: "…", detail: "" };
  return { css: state.value === "READY" ? "is-ok" : "is-warning", text: t(`gateway.${state.value}`), detail: "" };
});
</script>
