import Vue from "vue";
import VueRouter from "vue-router";
import CriteriaView from "@/views/CriteriaView.vue";
import DebugView from "@/views/DebugView.vue";
import HistoryView from "@/views/HistoryView.vue";
import ScannerView from "@/views/ScannerView.vue";
import UserView from "@/views/UserView.vue";

Vue.use(VueRouter);

export default new VueRouter({
  mode: "history",
  routes: [
    { path: "/", name: "scan", component: ScannerView },
    { path: "/history", name: "history", component: HistoryView },
    { path: "/criteria", name: "criteria", component: CriteriaView },
    { path: "/user", name: "user", component: UserView, meta: { userNav: true } },
    { path: "/debug", name: "debug", component: DebugView },
  ],
});
