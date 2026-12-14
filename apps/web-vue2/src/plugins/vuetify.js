import "@mdi/font/css/materialdesignicons.css";
import Vue from "vue";
import Vuetify from "vuetify";
import "vuetify/dist/vuetify.min.css";

Vue.use(Vuetify);

export default new Vuetify({
  icons: {
    iconfont: "mdi",
  },
  theme: {
    dark: false,
    themes: {
      light: {
        primary: "#2347c8",
        secondary: "#5a6068",
        accent: "#2347c8",
        success: "#1e6b34",
        warning: "#9a4a06",
        error: "#b42318",
        info: "#2347c8",
      },
    },
  },
});
