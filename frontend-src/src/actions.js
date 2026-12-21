// What every page does around a call: say what happened, ask before acting.
import { onBeforeUnmount, onMounted, ref } from "vue";
import { Dialog, Notify } from "quasar";
import { t } from "./i18n";
import ConfirmDialog from "./components/ConfirmDialog.vue";
import NameDialog from "./components/NameDialog.vue";

/** An error in the user's language. */
export function errorText(err) {
  // The integration's standard sentence says the same as our own text.
  const detail = err && /^No valid answer from the Selve gateway/.test(err.detail) ? "" : err && err.detail;
  if (err && err.kind) return t(`error.${err.kind}`, { detail }).trim();
  return String((err && err.message) || err);
}

export const notifyOk = (message) => Notify.create({ type: "positive", message });
export const notifyError = (err) => Notify.create({ type: "negative", message: errorText(err), timeout: 7000 });

/** Runs an action and reports the outcome. Resolves true when it worked. */
export async function perform(action, success) {
  try {
    await action();
    if (success) notifyOk(success);
    return true;
  } catch (err) {
    notifyError(err);
    return false;
  }
}

const dialog = (component, props) =>
  new Promise((resolve) => {
    Dialog.create({ component, componentProps: props })
      .onOk((value) => resolve(value === undefined ? true : value))
      .onCancel(() => resolve(null))
      .onDismiss(() => resolve(null));
  });

/**
 * Asks before acting; resolves true or null.
 * { title, message, warning?, ok?, danger?, phrase? } - with `phrase` the user
 * has to type that word, for actions that cannot be undone.
 */
export const confirm = (options) => dialog(ConfirmDialog, options);

/** Asks for a name the gateway can store; resolves the name or null. */
export const askName = (options) => dialog(NameDialog, options);

/** Lets the user pick one of [{ label, value }]; resolves the value or null. */
export const askChoice = ({ title, message, value, options }) =>
  new Promise((resolve) => {
    Dialog.create({
      title,
      message,
      options: { type: "radio", model: value, items: options },
      cancel: { flat: true, label: t("common.cancel") },
      ok: { unelevated: true, color: "primary", label: t("common.save") },
    })
      .onOk(resolve)
      .onCancel(() => resolve(null))
      .onDismiss(() => resolve(null));
  });

/**
 * Loads the data of a page: { data, loading, error, reload }.
 * reload(true) refreshes without the loading state and keeps the data on failure.
 */
export function useLoader(load) {
  const data = ref(null);
  const loading = ref(true);
  const error = ref(null);
  let running = null;

  function reload(silent = false) {
    if (running) return running;
    if (!silent) loading.value = true;
    running = load()
      .then((value) => {
        data.value = value;
        error.value = null;
      })
      .catch((err) => {
        if (!silent || data.value === null) error.value = err;
      })
      .finally(() => {
        loading.value = false;
        running = null;
      });
    return running;
  }

  onMounted(() => reload());
  return { data, loading, error, reload };
}

/** Calls fn every `ms` while the component is shown and the tab is visible. */
export function useInterval(fn, ms) {
  let timer = null;
  onMounted(() => {
    timer = setInterval(() => {
      if (!document.hidden) fn();
    }, ms);
  });
  onBeforeUnmount(() => clearInterval(timer));
}
