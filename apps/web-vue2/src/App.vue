<template>
  <v-app>
    <AppNavbar />
    <v-main>
      <div class="mx-auto px-6 py-7" style="max-width: 1640px">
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
