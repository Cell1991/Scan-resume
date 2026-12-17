<template>
  <div ref="root" class="cs-root">
    <button
      type="button"
      :disabled="disabled"
      :aria-label="ariaLabel"
      aria-haspopup="listbox"
      :aria-expanded="open ? 'true' : 'false'"
      class="cs-trigger"
      :class="[size === 'sm' ? 'cs-trigger--sm' : 'cs-trigger--md', { 'cs-trigger--open': open }]"
      @click="toggle"
    >
      <span class="cs-label" :class="current ? current.textClass : ''">{{ current ? current.label : placeholder }}</span>
      <svg
        viewBox="0 0 24 24"
        width="14"
        height="14"
        fill="none"
        stroke="#5d6270"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        class="cs-chevron"
        :class="{ 'cs-chevron--open': open }"
        aria-hidden="true"
      >
        <polyline points="6 9 12 15 18 9" />
      </svg>
    </button>

    <div v-if="open" class="cs-menu" role="listbox" :aria-label="ariaLabel">
      <button
        v-for="opt in options"
        :key="opt.value"
        type="button"
        role="option"
        :aria-selected="opt.value === value ? 'true' : 'false'"
        class="cs-option"
        :class="{ 'cs-option--active': opt.value === value }"
        @click="pick(opt.value)"
      >
        <span :class="opt.textClass || ''">{{ opt.label }}</span>
        <svg
          v-if="opt.value === value"
          viewBox="0 0 24 24"
          width="14"
          height="14"
          fill="none"
          stroke="#2347c8"
          stroke-width="2.4"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <polyline points="20 6 9 17 4 12" />
        </svg>
      </button>
    </div>
  </div>
</template>

<script>
export default {
  name: "CustomSelect",
  props: {
    value: { type: String, default: "" },
    options: { type: Array, default: () => [] },
    disabled: { type: Boolean, default: false },
    ariaLabel: { type: String, default: "เลือกตัวเลือก" },
    placeholder: { type: String, default: "เลือก…" },
    size: { type: String, default: "md" },
  },
  data() {
    return { open: false };
  },
  computed: {
    current() {
      return this.options.find((o) => o.value === this.value) || null;
    },
  },
  mounted() {
    document.addEventListener("mousedown", this.onOutside);
    document.addEventListener("keydown", this.onKey);
  },
  beforeDestroy() {
    document.removeEventListener("mousedown", this.onOutside);
    document.removeEventListener("keydown", this.onKey);
  },
  methods: {
    toggle() {
      if (this.disabled) return;
      this.open = !this.open;
    },
    pick(val) {
      this.$emit("input", val);
      this.$emit("change", val);
      this.open = false;
    },
    onOutside(e) {
      if (this.open && this.$refs.root && !this.$refs.root.contains(e.target)) {
        this.open = false;
      }
    },
    onKey(e) {
      if (e.key === "Escape" && this.open) this.open = false;
    },
  },
};
</script>

<style scoped>
.cs-root {
  position: relative;
  min-width: 0;
}

.cs-trigger {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: 1px solid rgba(0, 0, 0, 0.11);
  background: #ffffff;
  color: #14161c;
  font-weight: 500;
  cursor: pointer;
  outline: none;
  transition: border-color 150ms ease, box-shadow 150ms ease, background-color 150ms ease;
}

.cs-trigger:hover:not(:disabled) {
  border-color: rgba(0, 0, 0, 0.2);
}

.cs-trigger--open {
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}

.cs-trigger:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cs-trigger--sm {
  height: 34px;
  padding: 0 10px;
  border-radius: 8px;
  font-size: 12.5px;
}

.cs-trigger--md {
  height: 38px;
  padding: 0 12px;
  border-radius: 10px;
  font-size: 13.5px;
}

.cs-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cs-chevron {
  flex-shrink: 0;
  transition: transform 150ms ease;
}

.cs-chevron--open {
  transform: rotate(180deg);
}

.cs-menu {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  min-width: 100%;
  max-height: 220px;
  overflow-y: auto;
  z-index: 60;
  padding: 4px;
  border-radius: 12px;
  background: #ffffff;
  border: 1px solid rgba(0, 0, 0, 0.08);
  box-shadow: 0 12px 30px -6px rgba(15, 23, 42, 0.15), 0 4px 10px -2px rgba(15, 23, 42, 0.06);
}

.cs-option {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #14161c;
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 120ms ease, color 120ms ease;
}

.cs-option:hover {
  background: #f4f5f7;
}

.cs-option--active {
  background: #eef1fb;
  color: #2347c8;
  font-weight: 600;
}
</style>
