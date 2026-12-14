import Vue from "vue";
import VueRouter from "vue-router";
import CriteriaView from "@/views/CriteriaView.vue";
import HistoryView from "@/views/HistoryView.vue";
import ScannerView from "@/views/ScannerView.vue";

Vue.use(VueRouter);

export default new VueRouter({
  mode: "history",
  routes: [
    { path: "/", name: "scan", component: ScannerView },
    { path: "/history", name: "history", component: HistoryView },
    { path: "/criteria", name: "criteria", component: CriteriaView },
  ],
});
