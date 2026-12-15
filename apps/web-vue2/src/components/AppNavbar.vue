<template>
  <header class="no-print" style="background: #ffffff; border-bottom: 1px solid #e3e5ea">
    <div
      class="mx-auto d-flex flex-wrap align-center justify-space-between px-6 px-sm-8"
      style="max-width: 1640px; padding-top: 14px; padding-bottom: 14px; gap: 16px"
    >
      <router-link to="/" class="d-flex align-center text-decoration-none" style="gap: 12px">
        <svg viewBox="0 0 64 64" width="38" height="38" fill="none" style="flex-shrink: 0" aria-hidden="true">
          <defs>
            <radialGradient id="vue-inet-dot" cx="35%" cy="30%" r="70%">
              <stop offset="0%" stop-color="#8EE43B" />
              <stop offset="55%" stop-color="#48B824" />
              <stop offset="100%" stop-color="#227E18" />
            </radialGradient>
          </defs>
          <ellipse cx="26.5" cy="55" rx="1.8" ry="1.15" transform="rotate(-14 26.5 55)" fill="url(#vue-inet-dot)" />
          <ellipse cx="20.5" cy="50.5" rx="2.05" ry="1.45" transform="rotate(-24 20.5 50.5)" fill="url(#vue-inet-dot)" />
          <ellipse cx="15.2" cy="44.2" rx="2.35" ry="1.85" transform="rotate(-30 15.2 44.2)" fill="url(#vue-inet-dot)" />
          <ellipse cx="11.8" cy="36.5" rx="2.65" ry="2.25" transform="rotate(-18 11.8 36.5)" fill="url(#vue-inet-dot)" />
          <ellipse cx="11.2" cy="28" rx="2.95" ry="2.65" transform="rotate(-6 11.2 28)" fill="url(#vue-inet-dot)" />
          <ellipse cx="13.8" cy="19.5" rx="3.25" ry="3.05" transform="rotate(10 13.8 19.5)" fill="url(#vue-inet-dot)" />
          <ellipse cx="34.5" cy="57" rx="1.8" ry="1.15" transform="rotate(-10 34.5 57)" fill="url(#vue-inet-dot)" />
          <ellipse cx="29" cy="53" rx="2.1" ry="1.5" transform="rotate(-18 29 53)" fill="url(#vue-inet-dot)" />
          <ellipse cx="24" cy="47.2" rx="2.45" ry="1.95" transform="rotate(-22 24 47.2)" fill="url(#vue-inet-dot)" />
          <ellipse cx="20.8" cy="39.8" rx="2.8" ry="2.4" transform="rotate(-12 20.8 39.8)" fill="url(#vue-inet-dot)" />
          <ellipse cx="20" cy="31.5" rx="3.15" ry="2.85" transform="rotate(-2 20 31.5)" fill="url(#vue-inet-dot)" />
          <ellipse cx="21.8" cy="22.5" rx="3.5" ry="3.25" transform="rotate(10 21.8 22.5)" fill="url(#vue-inet-dot)" />
          <ellipse cx="26.5" cy="13.5" rx="3.9" ry="3.65" transform="rotate(20 26.5 13.5)" fill="url(#vue-inet-dot)" />
          <path
            d="M36 21H33.5C31.84 21 30.5 22.34 30.5 24V27M50 21H52.5C54.16 21 55.5 22.34 55.5 24V27M36 45H33.5C31.84 45 30.5 43.66 30.5 42V39M50 45H52.5C54.16 45 55.5 43.66 55.5 42V39"
            stroke="#5A6068"
            stroke-width="3"
            stroke-linecap="round"
          />
          <rect x="35" y="25.5" width="16" height="2.4" rx="1.2" fill="#5A6068" opacity="0.85" />
          <rect x="35" y="38.2" width="11.5" height="2.4" rx="1.2" fill="#5A6068" opacity="0.65" />
          <rect x="28.5" y="31.8" width="29" height="2.5" rx="1.25" fill="#48B824" />
        </svg>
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
export default {
  name: "AppNavbar",
  data() {
    return {
      navItems: [
        { to: "/", label: "สแกนเรซูเม่" },
        { to: "/history", label: "ประวัติ" },
        { to: "/criteria", label: "ตั้งค่าเกณฑ์" },
      ],
    };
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
