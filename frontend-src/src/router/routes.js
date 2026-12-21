// One entry per tab, in the order of the navigation.
export const PAGES = [
  { name: "devices", component: () => import("pages/DevicesPage.vue") },
  { name: "iveo", component: () => import("pages/IveoPage.vue") },
  { name: "groups", component: () => import("pages/GroupsPage.vue") },
  { name: "sensors", component: () => import("pages/SensorsPage.vue") },
  { name: "senders", component: () => import("pages/SendersPage.vue") },
  { name: "sensim", component: () => import("pages/SenSimPage.vue") },
  { name: "gateway", component: () => import("pages/GatewayPage.vue") },
  { name: "log", component: () => import("pages/LogPage.vue") },
];

export default [
  {
    path: "/",
    component: () => import("layouts/MainLayout.vue"),
    children: [
      { path: "", redirect: "/devices" },
      ...PAGES.map((page) => ({ path: page.name, name: page.name, component: page.component })),
    ],
  },
  { path: "/:catchAll(.*)*", redirect: "/devices" },
];
