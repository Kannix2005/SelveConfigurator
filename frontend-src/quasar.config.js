/* eslint-env node */
const { configure } = require("quasar/wrappers");

module.exports = configure(function (ctx) {
  return {
    eslint: { warnings: true, errors: true },
    boot: ["app"],
    css: ["app.scss"],
    extras: ["roboto-font"],
    build: {
      target: { browser: ["es2019", "edge88", "firefox78", "chrome87", "safari13.1"], node: "node16" },
      vueRouterMode: "hash",
      // Relative asset paths: the app runs below Home Assistant's ingress path.
      extendViteConf(viteConf) {
        if (ctx.prod) viteConf.base = "";
      },
    },
    devServer: {
      open: false,
      // python dev/fake_ha.py && HA_URL=http://127.0.0.1:8123 HA_TOKEN=x python run.py
      proxy: { "/api": "http://127.0.0.1:8199" },
    },
    framework: {
      iconSet: "svg-mdi-v6",
      plugins: ["Dialog", "Notify"],
      config: { notify: { position: "bottom", timeout: 3500 } },
    },
  };
});
