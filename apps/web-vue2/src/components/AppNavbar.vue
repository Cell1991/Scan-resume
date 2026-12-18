<template>
  <header class="no-print" style="background: #ffffff; border-bottom: 1px solid #e3e5ea">
    <div
      class="mx-auto d-flex flex-wrap align-center justify-space-between px-6 px-sm-8"
      style="max-width: 1640px; padding-top: 14px; padding-bottom: 14px; gap: 16px"
    >
      <router-link :to="homePath" class="d-flex align-center text-decoration-none" style="gap: 12px">
        <BrandLogo :size="38" variant="screen" />
        <span class="font-weight-bold" style="font-size: 22px; letter-spacing: -0.02em; line-height: 1">
          <span style="color: #38A822">i</span><span style="color: #5A6068">Scan</span>
        </span>
      </router-link>

      <nav class="d-flex flex-wrap align-center" style="gap: 4px">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          exact
          class="nav-pill text-decoration-none"
          :class="{ 'nav-pill--active': $route.path === item.to }"
        >
          {{ item.label }}
        </router-link>
      </nav>
    </div>
  </header>
</template>

<script>
import BrandLogo from "@/components/ui/BrandLogo.vue";

export default {
  name: "AppNavbar",
  components: { BrandLogo },
  computed: {
    /** Candidate pages (route meta userNav) only get the scan page. */
    isUserNav() {
      return Boolean(this.$route.meta.userNav);
    },
    homePath() {
      return this.isUserNav ? "/user" : "/";
    },
    navItems() {
      if (this.isUserNav) return [{ to: "/user", label: "สแกนเรซูเม่" }];
      return [
        { to: "/", label: "สแกนเรซูเม่" },
        { to: "/history", label: "ประวัติ" },
        { to: "/criteria", label: "ตั้งค่าเกณฑ์" },
      ];
    },
  },
};
</script>

<style scoped>
.nav-pill {
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 14px;
  font-weight: 500;
  color: #4a4f5c;
  transition: background-color 150ms ease, color 150ms ease;
}

.nav-pill:hover {
  background-color: #f4f5f7;
}

.nav-pill--active {
  background-color: #eef1fb !important;
  color: #2347c8 !important;
  font-weight: 600;
}
</style>
