<template>
  <v-app>
    <AppNavbar />
    <v-main>
      <div class="app-main-container mx-auto px-6 px-sm-8 pt-7 pb-14" style="max-width: 1640px">
        <router-view />
      </div>
    </v-main>
  </v-app>
</template>

<script>
import AppNavbar from "@/components/AppNavbar.vue";

export default {
  name: "App",
  components: { AppNavbar },
  created() {
    this.$store.dispatch("loadProfiles").catch(() => {});
  },
};
</script>
