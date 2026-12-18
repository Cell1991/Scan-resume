<template>
  <div ref="wrapper" class="rp-wrapper" :class="customClass">
    <button
      type="button"
      :disabled="disabled"
      :aria-label="ariaLabel"
      aria-haspopup="dialog"
      :aria-expanded="open ? 'true' : 'false'"
      class="rp-trigger"
      :class="[
        size === 'sm' ? 'rp-trigger--sm' : 'rp-trigger--md',
        tone === 'tonal'
          ? open
            ? 'rp-trigger--tonal-open'
            : selectedCard
            ? 'rp-trigger--tonal-selected'
            : 'rp-trigger--tonal'
          : open
          ? 'rp-trigger--outline-open'
          : 'rp-trigger--outline',
      ]"
      @click="openPicker"
    >
      <span class="rp-trigger-label" :class="{ 'rp-trigger-label--muted': !current }">
        {{ current ? current.label : placeholder }}
      </span>
      <svg
        viewBox="0 0 24 24"
        width="14"
        height="14"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        class="rp-chevron"
        :class="{ 'rp-chevron--open': open }"
        aria-hidden="true"
      >
        <polyline points="6 9 12 15 18 9" />
      </svg>
    </button>

    <div v-if="mounted && coords" ref="portalHost" class="rp-portal-root">
      <div
        class="rp-backdrop"
        aria-hidden="true"
        @click="closePicker"
      />
      <div
        ref="panel"
        role="dialog"
        aria-modal="false"
        :aria-label="ariaLabel || 'เลือกตำแหน่งงาน'"
        class="rp-panel"
        :class="shown ? 'rp-panel--open' : 'rp-panel--closed'"
        :style="panelStyle"
        @click.stop
      >
        <!-- TOP: Search Bar -->
        <div class="rp-search-row">
          <svg
            viewBox="0 0 24 24"
            width="16"
            height="16"
            fill="none"
            stroke="#5d6270"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            style="flex-shrink: 0"
            aria-hidden="true"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            ref="searchInput"
            v-model="searchQuery"
            type="text"
            placeholder="ค้นหาตำแหน่งงาน หรือสายงาน…"
            class="rp-search-input"
            @keydown="handleSearchKeyDown"
          />
          <button
            v-if="searchQuery"
            type="button"
            class="rp-icon-btn"
            aria-label="ล้างคำค้นหา"
            @click="clearSearch"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
          <button
            type="button"
            class="rp-icon-btn"
            aria-label="ปิดหน้าต่างเลือกตำแหน่ง"
            @click="closePicker"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        <!-- BODY: Two-Pane Layout -->
        <div class="rp-body">
          <!-- LEFT: Categories -->
          <div class="rp-cats">
            <button
              v-if="!hideAllCategory"
              type="button"
              class="rp-cat-btn"
              :class="{ 'rp-cat-btn--active': activeCategory === '' }"
              @click="selectCategory('')"
            >
              <span class="rp-cat-name">ทั้งหมด</span>
              <span class="rp-cat-count" :class="{ 'rp-cat-count--active': activeCategory === '' }">
                {{ options.length }}
              </span>
            </button>

            <button
              v-for="cat in categories"
              :key="cat.name"
              type="button"
              class="rp-cat-btn"
              :class="{ 'rp-cat-btn--active': activeCategory === cat.name }"
              @click="selectCategory(cat.name)"
            >
              <span class="rp-cat-name">{{ cat.name }}</span>
              <span class="rp-cat-count" :class="{ 'rp-cat-count--active': activeCategory === cat.name }">
                {{ cat.count }}
              </span>
            </button>
          </div>

          <!-- RIGHT: Roles -->
          <div ref="listRef" role="listbox" class="rp-list">
            <div v-if="filteredOptions.length === 0" class="rp-empty">
              <div style="font-size: 14px; font-weight: 500; color: #3a3f4b">ไม่พบตำแหน่งงานที่ค้นหา</div>
              <button
                v-if="activeCategory && !hideAllCategory"
                type="button"
                class="rp-empty-reset"
                @click="selectCategory('')"
              >
                ค้นหาในทุกสายงาน
              </button>
            </div>
            <button
              v-for="(opt, idx) in filteredOptions"
              v-else
              :key="opt.value"
              type="button"
              role="option"
              :aria-selected="opt.value === value ? 'true' : 'false'"
              :title="opt.label"
              class="rp-option"
              :class="{
                'rp-option--active': opt.value === value,
                'rp-option--kb': idx === highlightedIndex && opt.value !== value,
              }"
              @mouseenter="highlightedIndex = idx"
              @click="pickOption(opt.value)"
            >
              <span class="rp-option-label">{{ opt.label }}</span>
              <span class="rp-option-meta">
                <span v-if="!activeCategory || searchQuery.trim()" class="rp-option-cat">
                  {{ opt.category }}
                </span>
                <svg
                  v-if="opt.value === value"
                  viewBox="0 0 24 24"
                  width="15"
                  height="15"
                  fill="none"
                  stroke="#2347c8"
                  stroke-width="2.4"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <polyline points="20 6 9 17 4 12" />
                </svg>
              </span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { JOB_CATEGORY_ORDER } from "@/utils/scanner";

const PANEL_MAX_WIDTH = 560;

function computeAnchoredPosition(rect) {
  const vw = window.innerWidth;
  const scrollX = window.scrollX || window.pageXOffset || 0;
  const scrollY = window.scrollY || window.pageYOffset || 0;
  const width = Math.min(PANEL_MAX_WIDTH, vw - 24);
  const margin = 12;
  let left = rect.left + scrollX;
  if (left + width > scrollX + vw - margin) {
    left = Math.max(scrollX + margin, scrollX + vw - width - margin);
  }
  if (left < scrollX + margin) left = scrollX + margin;

  const top = rect.bottom + scrollY + 6;
  return {
    top,
    left,
    width,
  };
}

export default {
  name: "RolePicker",
  props: {
    value: { type: String, default: "" },
    options: { type: Array, default: () => [] },
    disabled: { type: Boolean, default: false },
    ariaLabel: { type: String, default: "เลือกตำแหน่ง" },
    size: { type: String, default: "md" },
    tone: { type: String, default: "outline" },
    selectedCard: { type: Boolean, default: false },
    placeholder: { type: String, default: "เลือกตำแหน่ง…" },
    customClass: { type: String, default: "" },
    /** Hide the "ทั้งหมด" category; a category is always selected instead. */
    hideAllCategory: { type: Boolean, default: false },
    /** Show the placeholder when value matches no option, instead of the first option. */
    noFallback: { type: Boolean, default: false },
  },
  data() {
    return {
      open: false,
      mounted: false,
      shown: false,
      coords: null,
      searchQuery: "",
      activeCategory: "",
      highlightedIndex: -1,
      closeTimer: null,
    };
  },
  computed: {
    current() {
      const found = this.options.find((o) => o.value === this.value);
      if (found || this.noFallback) return found || null;
      return this.options[0] || null;
    },
    categories() {
      const counts = new Map();
      for (const opt of this.options) {
        const cat = opt.category || "อื่นๆ";
        counts.set(cat, (counts.get(cat) || 0) + 1);
      }
      const ordered = [];
      for (const name of JOB_CATEGORY_ORDER) {
        const count = counts.get(name);
        if (count) {
          ordered.push({ name, count });
          counts.delete(name);
        }
      }
      for (const [name, count] of counts.entries()) {
        ordered.push({ name, count });
      }
      return ordered;
    },
    filteredOptions() {
      const q = this.searchQuery.trim().toLowerCase();
      const pool = q
        ? this.options
        : this.activeCategory
        ? this.options.filter((o) => (o.category || "อื่นๆ") === this.activeCategory)
        : this.options;
      if (!q) return pool;
      const starts = [];
      const contains = [];
      const catHits = [];
      for (const opt of pool) {
        const low = opt.label.toLowerCase();
        if (low.startsWith(q)) starts.push(opt);
        else if (low.includes(q)) contains.push(opt);
        else if ((opt.category || "").toLowerCase().includes(q)) catHits.push(opt);
      }
      return [...starts, ...contains, ...catHits];
    },
    panelStyle() {
      if (!this.coords) return {};
      return {
        position: "absolute",
        top: `${this.coords.top}px`,
        left: `${this.coords.left}px`,
        width: `${this.coords.width}px`,
        zIndex: 1501, // above the side drawers (up to 1400)
        transformOrigin: "top left",
      };
    },
  },
  beforeDestroy() {
    this.cleanupListeners();
    if (this.closeTimer) window.clearTimeout(this.closeTimer);
    const host = this.$refs.portalHost;
    if (host && host.parentNode === document.body) {
      document.body.removeChild(host);
    }
  },
  methods: {
    updatePosition() {
      const el = this.$refs.wrapper;
      if (!el) return;
      this.coords = computeAnchoredPosition(el.getBoundingClientRect());
    },
    openPicker() {
      if (this.disabled) return;
      if (this.closeTimer) {
        window.clearTimeout(this.closeTimer);
        this.closeTimer = null;
      }
      this.updatePosition();
      if (this.current && this.current.category) {
        this.activeCategory = this.current.category;
      } else if (this.hideAllCategory && this.categories.length) {
        this.activeCategory = this.categories[0].name;
      }
      this.mounted = true;
      this.open = true;

      this.$nextTick(() => {
        const host = this.$refs.portalHost;
        if (host && host.parentNode !== document.body) {
          document.body.appendChild(host);
        }
        window.requestAnimationFrame(() => {
          this.shown = true;
          this.scrollToActive();
          window.requestAnimationFrame(() => {
            if (this.$refs.searchInput) this.$refs.searchInput.focus({ preventScroll: true });
          });
        });
      });

      this.attachListeners();
    },
    closePicker() {
      this.open = false;
      this.shown = false;
      this.cleanupListeners();
      if (this.closeTimer) window.clearTimeout(this.closeTimer);
      this.closeTimer = window.setTimeout(() => {
        const host = this.$refs.portalHost;
        if (host && host.parentNode === document.body) {
          document.body.removeChild(host);
        }
        this.mounted = false;
        this.searchQuery = "";
        this.activeCategory = "";
        this.highlightedIndex = -1;
      }, 130);
    },
    selectCategory(name) {
      this.activeCategory = name;
      this.$nextTick(() => this.scrollToActive());
    },
    clearSearch() {
      this.searchQuery = "";
      this.$nextTick(() => {
        if (this.$refs.searchInput) this.$refs.searchInput.focus();
      });
    },
    pickOption(val) {
      this.$emit("input", val);
      this.$emit("change", val);
      this.closePicker();
    },
    scrollToActive() {
      const el = this.$refs.listRef;
      if (!el) return;
      const idx = this.filteredOptions.findIndex((o) => o.value === this.value);
      this.highlightedIndex = idx;
      el.scrollTop = idx > 3 ? Math.max(0, idx * 38 - 114) : 0;
    },
    handleSearchKeyDown(e) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (!this.filteredOptions.length) return;
        this.highlightedIndex = Math.min(this.filteredOptions.length - 1, this.highlightedIndex + 1);
        this.ensureIndexVisible(this.highlightedIndex);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (!this.filteredOptions.length) return;
        this.highlightedIndex = Math.max(0, this.highlightedIndex - 1);
        this.ensureIndexVisible(this.highlightedIndex);
      } else if (e.key === "Enter" && this.filteredOptions.length > 0) {
        e.preventDefault();
        const target =
          this.highlightedIndex >= 0 && this.highlightedIndex < this.filteredOptions.length
            ? this.filteredOptions[this.highlightedIndex]
            : this.filteredOptions[0];
        this.pickOption(target.value);
      }
    },
    ensureIndexVisible(idx) {
      const el = this.$refs.listRef;
      if (!el || idx < 0) return;
      const itemTop = idx * 38;
      const itemBottom = itemTop + 38;
      if (itemTop < el.scrollTop) el.scrollTop = itemTop;
      else if (itemBottom > el.scrollTop + 340) el.scrollTop = itemBottom - 340;
    },
    onDocumentKeyDown(e) {
      if (e.key === "Escape" && this.open) {
        e.preventDefault();
        this.closePicker();
      }
    },
    attachListeners() {
      document.addEventListener("keydown", this.onDocumentKeyDown);
    },
    cleanupListeners() {
      document.removeEventListener("keydown", this.onDocumentKeyDown);
    },
  },
};
</script>

<style scoped>
.rp-wrapper {
  position: relative;
  min-width: 0;
}

.rp-trigger {
  display: flex;
  width: 100%;
  cursor: pointer;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: 1px solid transparent;
  text-align: left;
  font-weight: 500;
  outline: none;
  transition: background-color 150ms ease, border-color 150ms ease, box-shadow 150ms ease, color 150ms ease;
}

.rp-trigger:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.rp-trigger--sm {
  height: 32px;
  border-radius: 8px;
  padding: 0 10px;
  font-size: 12px;
}

.rp-trigger--md {
  height: 40px;
  border-radius: 12px;
  padding: 0 14px;
  font-size: 13.5px;
}

.rp-trigger--outline {
  border-color: rgba(0, 0, 0, 0.11);
  background: #ffffff;
  color: #14161c;
}

.rp-trigger--outline:hover:not(:disabled) {
  border-color: rgba(0, 0, 0, 0.22);
  background: #fafbfd;
}

.rp-trigger--outline-open {
  border-color: #2347c8;
  background: #ffffff;
  color: #14161c;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.14);
}

.rp-trigger--tonal {
  background: rgba(0, 0, 0, 0.045);
  color: #3a3f4b;
}

.rp-trigger--tonal:hover:not(:disabled) {
  background: rgba(0, 0, 0, 0.08);
  color: #14161c;
}

.rp-trigger--tonal-selected {
  background: rgba(35, 71, 200, 0.08);
  color: #16308f;
}

.rp-trigger--tonal-selected:hover:not(:disabled) {
  background: rgba(35, 71, 200, 0.13);
}

.rp-trigger--tonal-open {
  background: rgba(35, 71, 200, 0.14);
  color: #16308f;
  box-shadow: 0 0 0 1.5px rgba(35, 71, 200, 0.35);
}

.rp-trigger-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-trigger-label--muted {
  color: #5d6270;
}

.rp-chevron {
  flex-shrink: 0;
  color: #5d6270;
  transition: transform 150ms ease, color 150ms ease;
}

.rp-chevron--open {
  transform: rotate(180deg);
  color: #2347c8;
}

.rp-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1500;
  background: transparent;
}

.rp-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 14px;
  background: #ffffff;
  box-shadow: 0 14px 36px -8px rgba(15, 23, 42, 0.16), 0 4px 12px -2px rgba(15, 23, 42, 0.06),
    0 0 0 1px rgba(15, 23, 42, 0.08);
  transition: transform 150ms cubic-bezier(0.16, 1, 0.3, 1), opacity 150ms cubic-bezier(0.16, 1, 0.3, 1);
  will-change: transform, opacity;
}

.rp-panel--open {
  opacity: 1;
  transform: translateY(0) scale(1);
}

.rp-panel--closed {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
  transition: transform 110ms ease-in, opacity 110ms ease-in;
}

.rp-search-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid #eef0f3;
}

.rp-search-input {
  flex: 1;
  min-width: 0;
  height: 32px;
  border: none;
  background: transparent;
  font-size: 13.5px;
  color: #14161c;
  outline: none;
}

.rp-search-input::placeholder {
  color: #5d6270;
}

.rp-icon-btn {
  display: flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #5d6270;
  cursor: pointer;
}

.rp-icon-btn:hover {
  background: #f4f5f7;
  color: #14161c;
}

.rp-body {
  display: grid;
  grid-template-columns: 1fr;
}

@media (min-width: 640px) {
  .rp-body {
    grid-template-columns: 224px minmax(0, 1fr);
  }
}

.rp-cats {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 160px;
  overflow-y: auto;
  padding: 8px;
  background: rgba(244, 245, 247, 0.5);
  border-bottom: 1px solid #eef0f3;
}

@media (min-width: 640px) {
  .rp-cats {
    max-height: 340px;
    border-bottom: none;
    border-right: 1px solid #eef0f3;
  }
}

.rp-cat-btn {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  text-align: left;
  font-size: 12px;
  font-weight: 500;
  color: #3a3f4b;
  cursor: pointer;
}

.rp-cat-btn:hover {
  background: rgba(255, 255, 255, 0.85);
  color: #14161c;
}

.rp-cat-btn--active {
  background: #edf2ff !important;
  color: #16308f !important;
  font-weight: 600;
}

.rp-cat-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-cat-count {
  flex-shrink: 0;
  border-radius: 9999px;
  padding: 1px 7px;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  color: #5d6270;
}

.rp-cat-count--active {
  background: rgba(35, 71, 200, 0.14);
  color: #16308f;
}

.rp-list {
  height: 340px;
  overflow-y: auto;
  padding: 6px;
}

.rp-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  gap: 6px;
}

.rp-empty-reset {
  border: none;
  background: transparent;
  color: #2347c8;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.rp-empty-reset:hover {
  text-decoration: underline;
}

.rp-option {
  display: flex;
  width: 100%;
  height: 38px;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 0 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  text-align: left;
  font-size: 13px;
  font-weight: 500;
  color: #14161c;
  cursor: pointer;
}

.rp-option:hover,
.rp-option--kb {
  background: #f4f5f7;
}

.rp-option--active {
  background: #eef1fb !important;
  color: #2347c8 !important;
  font-weight: 600;
}

.rp-option-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rp-option-meta {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 8px;
}

.rp-option-cat {
  display: none;
  border-radius: 6px;
  background: #f4f5f7;
  padding: 2px 6px;
  font-size: 11px;
  color: #5d6270;
}

@media (min-width: 640px) {
  .rp-option-cat {
    display: inline-block;
  }
}
</style>
