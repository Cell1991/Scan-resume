<template>
  <v-menu
    v-model="menu"
    :close-on-content-click="false"
    offset-y
    nudge-bottom="6"
    min-width="auto"
    transition="scale-transition"
    origin="top left"
    content-class="bdp-menu"
  >
    <template #activator="{ on, attrs }">
      <button
        type="button"
        class="bdp-trigger"
        :class="{ 'bdp-trigger--open': menu, 'bdp-trigger--empty': !value }"
        :aria-label="value ? `วันเกิด ${displayText} กดเพื่อเปลี่ยน` : 'เลือกวันเกิดจากปฏิทิน'"
        v-bind="attrs"
        v-on="on"
      >
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" class="bdp-icon" aria-hidden="true">
          <rect x="3" y="4" width="18" height="18" rx="2" />
          <line x1="16" y1="2" x2="16" y2="6" />
          <line x1="8" y1="2" x2="8" y2="6" />
          <line x1="3" y1="10" x2="21" y2="10" />
        </svg>
        <span class="bdp-text">{{ value ? displayText : "เลือกวันเกิด" }}</span>
      </button>
    </template>

    <v-date-picker
      :value="value || null"
      :active-picker.sync="activePicker"
      :min="min"
      :max="max"
      :locale="locale"
      color="primary"
      header-color="primary"
      first-day-of-week="0"
      no-title
      @change="pick"
    >
      <div class="bdp-actions">
        <span class="bdp-hint">{{ stepHint }}</span>
        <div class="d-flex" style="gap: 6px">
          <button v-if="value" type="button" class="bdp-btn bdp-btn--ghost" @click="clear">ล้าง</button>
          <button type="button" class="bdp-btn" @click="menu = false">ปิด</button>
        </div>
      </div>
    </v-date-picker>
  </v-menu>
</template>

<script>
// Thai month and day names, Gregorian (ค.ศ.) years
const LOCALE = "th-TH-u-ca-gregory";

export default {
  name: "BirthDatePicker",
  props: {
    value: { type: String, default: "" }, // ISO yyyy-mm-dd, or ""
    min: { type: String, default: undefined },
    max: { type: String, default: undefined },
  },
  data() {
    return { menu: false, activePicker: null, locale: LOCALE };
  },
  computed: {
    displayText() {
      const [y, m, d] = (this.value || "").split("-").map(Number);
      if (!y || !m || !d) return "";
      return new Date(y, m - 1, d).toLocaleDateString(LOCALE, { day: "numeric", month: "long", year: "numeric" });
    },
    stepHint() {
      if (this.activePicker === "YEAR") return "เลือกปีเกิด";
      if (this.activePicker === "MONTH") return "เลือกเดือน";
      return "เลือกวัน";
    },
  },
  watch: {
    // Birth dates are decades back: start from the year list when nothing is picked yet
    menu(open) {
      if (open) this.$nextTick(() => (this.activePicker = this.value ? "DATE" : "YEAR"));
    },
  },
  methods: {
    pick(iso) {
      this.$emit("input", iso);
      this.$emit("change", iso);
      this.menu = false;
    },
    clear() {
      this.$emit("input", "");
      this.$emit("change", "");
      this.menu = false;
    },
  },
};
</script>

<style scoped>
.bdp-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-width: 0;
  height: 36px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid #dfe2e8;
  background: #ffffff;
  font-family: inherit;
  font-size: 14px;
  font-weight: 500;
  color: #14161c;
  text-align: left;
  cursor: pointer;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}
.bdp-trigger:hover {
  border-color: #c5cad4;
}
.bdp-trigger:focus-visible,
.bdp-trigger--open {
  outline: none;
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}
.bdp-trigger--empty .bdp-text {
  color: #a3a8b3;
  font-weight: 400;
}
.bdp-icon {
  flex-shrink: 0;
  color: #2347c8;
}
.bdp-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.bdp-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  padding: 2px 6px 4px;
}
.bdp-hint {
  font-size: 12px;
  color: #5d6270;
}
.bdp-btn {
  height: 30px;
  padding: 0 12px;
  border: none;
  border-radius: 8px;
  background: #eef1fb;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  color: #2347c8;
  cursor: pointer;
}
.bdp-btn:hover {
  background: #e1e7fa;
}
.bdp-btn--ghost {
  background: transparent;
  color: #5d6270;
}
.bdp-btn--ghost:hover {
  background: #f4f5f7;
}
</style>

<style>
/* The menu is rendered at <body>, so these styles cannot be scoped */
.bdp-menu {
  border-radius: 16px !important;
  box-shadow: 0 16px 40px rgba(20, 22, 28, 0.16), 0 2px 8px rgba(20, 22, 28, 0.08) !important;
  border: 1px solid #e6e8ec;
}
.bdp-menu .v-picker {
  border-radius: 16px;
  font-family: inherit;
}
.bdp-menu .v-date-picker-header {
  padding: 8px 12px 2px;
}
.bdp-menu .v-date-picker-header__value button {
  font-size: 15px;
  font-weight: 700;
  color: #14161c;
}
.bdp-menu .v-date-picker-header .v-btn--icon {
  color: #5d6270 !important;
}
.bdp-menu .v-date-picker-table {
  height: auto;
  padding: 0 10px 6px;
}
.bdp-menu .v-date-picker-table th {
  font-size: 12px;
  font-weight: 600;
  color: #8a8f9c;
}
.bdp-menu .v-date-picker-table .v-btn {
  font-size: 13.5px;
  font-weight: 500;
  border-radius: 10px;
}
.bdp-menu .v-date-picker-table--date .v-btn {
  width: 36px;
  height: 36px;
}
.bdp-menu .v-date-picker-table--month td {
  height: 52px;
}
.bdp-menu .v-date-picker-table--month .v-btn {
  border-radius: 10px;
  font-weight: 600;
}
.bdp-menu .v-date-picker-table .v-btn--active {
  box-shadow: 0 2px 8px rgba(35, 71, 200, 0.3);
}
.bdp-menu .v-date-picker-years {
  height: 290px;
  padding: 6px 0;
}
.bdp-menu .v-date-picker-years li {
  padding: 7px 0;
  font-size: 15px;
  font-weight: 500;
  color: #3a3f4b;
  border-radius: 10px;
  margin: 0 12px;
  transition: background-color 120ms ease;
}
.bdp-menu .v-date-picker-years li:hover {
  background: #f4f5f7;
}
.bdp-menu .v-date-picker-years li.active {
  font-size: 22px;
  font-weight: 700;
  padding: 8px 0;
  background: #eef1fb;
}
.bdp-menu .v-picker__actions {
  padding: 6px 8px 8px;
  border-top: 1px solid #eef0f3;
}
</style>
