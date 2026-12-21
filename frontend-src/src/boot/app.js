import { boot } from "quasar/wrappers";
import { followTheme } from "src/theme";
import { t } from "src/i18n";

export default boot(({ app }) => {
  followTheme();
  app.config.globalProperties.$t = t; // for texts in templates
});
