<template>
  <div ref="root" :class="['tw-page relative', className]">
    <button
      ref="button"
      type="button"
      :disabled="disabled"
      :aria-label="ariaLabel"
      aria-haspopup="listbox"
      :aria-expanded="open ? 'true' : 'false'"
      :class="[
        'flex w-full cursor-pointer items-center justify-between gap-2 border text-left font-medium transition-all outline-none disabled:cursor-not-allowed disabled:opacity-50',
        triggerSize,
        triggerStyle,
      ]"
      @click="toggle"
    >
      <span :class="['truncate', current ? '' : 'text-muted']">{{ current ? current.label : placeholder }}</span>
      <ChevronDown
        :class="['size-3.5 shrink-0 text-muted transition-transform duration-150', open ? 'rotate-180 text-accent' : '']"
        aria-hidden="true"
      />
    </button>

    <div
      v-if="open && menuPos"
      ref="menu"
      :style="menuStyle"
      class="tw-page z-[90] flex flex-col overflow-hidden rounded-xl border border-black/10 bg-white shadow-[0_14px_34px_rgba(15,23,42,0.14)]"
    >
      <div v-if="isSearchable" class="flex flex-col gap-2 border-b border-line-soft p-2">
        <div class="relative flex items-center">
          <Search class="pointer-events-none absolute left-2.5 size-3.5 text-muted" aria-hidden="true" />
          <input
            ref="search"
            v-model="searchQuery"
            :placeholder="searchPlaceholder"
            class="box-border h-8 w-full rounded-lg border border-black/10 bg-page/55 pr-7 pl-8 text-xs text-ink outline-none focus:border-accent focus:bg-white focus:ring-2 focus:ring-accent/15"
          />
          <button
            v-if="searchQuery"
            type="button"
            aria-label="ล้างคำค้นหา"
            class="absolute right-1.5 flex size-5 cursor-pointer items-center justify-center rounded text-muted hover:bg-black/5 hover:text-ink"
            @click="clearSearch"
          >
            <X class="size-3" aria-hidden="true" />
          </button>
        </div>

        <div v-if="hasGroups" class="flex items-center gap-1 overflow-x-auto pb-0.5">
          <button
            type="button"
            :class="[
              'shrink-0 cursor-pointer rounded-md px-2 py-1 text-[11px] font-semibold transition-colors',
              activeGroup === '' ? 'bg-accent text-white' : 'bg-page text-ink-2 hover:bg-line',
            ]"
            @click="activeGroup = ''"
          >
            ทั้งหมด ({{ options.length }})
          </button>
          <button
            v-for="g in availableGroups"
            :key="g.name"
            type="button"
            :title="g.name"
            :class="[
              'shrink-0 cursor-pointer rounded-md px-2 py-1 text-[11px] font-medium transition-colors tabular-nums',
              activeGroup === g.name ? 'bg-accent text-white' : 'bg-page text-ink-2 hover:bg-line',
            ]"
            @click="activeGroup = activeGroup === g.name ? '' : g.name"
          >
            {{ (groupShortLabels && groupShortLabels[g.name]) || g.name }} ({{ g.count }})
          </button>
        </div>
      </div>

      <div
        ref="list"
        role="listbox"
        :style="{ maxHeight: VIEWPORT_MAX_HEIGHT + 'px' }"
        class="overflow-y-auto p-1.5"
        @scroll="scrollTop = $event.currentTarget.scrollTop"
      >
        <div v-if="layout.rows.length === 0" class="px-3 py-5 text-center text-xs text-muted">ไม่พบตำแหน่งที่ค้นหา</div>
        <div v-else :style="{ height: layout.totalHeight + 'px', position: 'relative' }">
          <template v-for="row in visibleRows">
            <div
              v-if="row.kind === 'header'"
              :key="row.key"
              :style="rowStyle(row)"
              class="flex items-center justify-between px-2.5 text-[11px] font-semibold text-muted"
            >
              <span class="truncate">{{ row.label }}</span>
              <span class="shrink-0 tabular-nums">{{ row.count }}</span>
            </div>
            <button
              v-else
              :key="row.key"
              type="button"
              role="option"
              :aria-selected="row.opt.value === value ? 'true' : 'false'"
              :title="row.opt.label"
              :style="rowStyle(row)"
              :class="[
                'flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 text-left text-xs transition-colors',
                row.opt.value === value
                  ? 'bg-accent-soft font-semibold text-accent'
                  : 'font-medium text-ink-2 hover:bg-page hover:text-ink',
              ]"
              @click="pick(row.opt.value)"
            >
              <span class="truncate">{{ row.opt.label }}</span>
              <Check v-if="row.opt.value === value" class="size-3.5 shrink-0 text-accent" aria-hidden="true" />
            </button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { Check, ChevronDown, Search, X } from "lucide-vue";

const HEADER_HEIGHT = 28;
const OPTION_HEIGHT = 36;
const VIEWPORT_MAX_HEIGHT = 288;
const OVERSCAN_PX = 180;

export default {
  name: "TwSelect",
  components: { Check, ChevronDown, Search, X },
  props: {
    value: { type: String, default: "" },
    /** [{ value, label, group? }] */
    options: { type: Array, default: () => [] },
    disabled: { type: Boolean, default: false },
    ariaLabel: { type: String, default: undefined },
    size: { type: String, default: "md" },
    tone: { type: String, default: "outline" },
    selectedCard: { type: Boolean, default: false },
    searchable: { type: Boolean, default: undefined },
    searchPlaceholder: { type: String, default: "ค้นหาตำแหน่งหรือสายงาน…" },
    placeholder: { type: String, default: "" },
    groupOrder: { type: Array, default: null },
    groupShortLabels: { type: Object, default: null },
    className: { type: String, default: "" },
  },
  data() {
    return {
      VIEWPORT_MAX_HEIGHT,
      open: false,
      searchQuery: "",
      activeGroup: "",
      scrollTop: 0,
      menuPos: null,
    };
  },
  computed: {
    isSearchable() {
      return this.searchable === undefined ? this.options.length > 8 : this.searchable;
    },
    availableGroups() {
      const counts = new Map();
      for (const opt of this.options) {
        if (!opt.group) continue;
        counts.set(opt.group, (counts.get(opt.group) || 0) + 1);
      }
      if (counts.size <= 1) return [];
      const ordered = [];
      for (const name of this.groupOrder || []) {
        const count = counts.get(name);
        if (count) {
          ordered.push({ name, count });
          counts.delete(name);
        }
      }
      for (const [name, count] of counts.entries()) ordered.push({ name, count });
      return ordered;
    },
    hasGroups() {
      return this.availableGroups.length > 1;
    },
    layout() {
      const q = this.searchQuery.trim().toLowerCase();
      let pool = this.activeGroup ? this.options.filter((o) => o.group === this.activeGroup) : this.options;
      if (q) {
        const starts = [];
        const contains = [];
        const groupHit = [];
        for (const opt of pool) {
          const low = opt.label.toLowerCase();
          if (low.startsWith(q)) starts.push(opt);
          else if (low.includes(q)) contains.push(opt);
          else if (opt.group && opt.group.toLowerCase().includes(q)) groupHit.push(opt);
        }
        pool = [...starts, ...contains, ...groupHit];
      }

      const rows = [];
      let y = 0;
      let selectedRowY = null;
      const pushOption = (opt) => {
        if (opt.value === this.value && selectedRowY === null) selectedRowY = y;
        rows.push({ kind: "option", key: `o:${opt.value}`, opt, y, h: OPTION_HEIGHT });
        y += OPTION_HEIGHT;
      };

      if (this.hasGroups && !this.activeGroup && !q) {
        const buckets = new Map();
        for (const opt of pool) {
          const g = opt.group || "อื่นๆ";
          if (!buckets.has(g)) buckets.set(g, []);
          buckets.get(g).push(opt);
        }
        const orderedNames = this.availableGroups.map((g) => g.name);
        for (const g of buckets.keys()) if (!orderedNames.includes(g)) orderedNames.push(g);
        for (const gName of orderedNames) {
          const items = buckets.get(gName);
          if (!items || items.length === 0) continue;
          rows.push({ kind: "header", key: `hdr:${gName}`, label: gName, count: items.length, y, h: HEADER_HEIGHT });
          y += HEADER_HEIGHT;
          items.forEach(pushOption);
        }
      } else {
        pool.forEach(pushOption);
      }
      return { rows, totalHeight: y, selectedRowY };
    },
    visibleRows() {
      const minY = Math.max(0, this.scrollTop - OVERSCAN_PX);
      const maxY = this.scrollTop + VIEWPORT_MAX_HEIGHT + OVERSCAN_PX;
      const out = [];
      for (const r of this.layout.rows) {
        if (r.y + r.h < minY) continue;
        if (r.y > maxY) break;
        out.push(r);
      }
      return out;
    },
    current() {
      return this.options.find((o) => o.value === this.value) || this.options[0] || null;
    },
    triggerSize() {
      return this.size === "sm" ? "h-8 rounded-lg px-2.5 text-xs" : "h-10 rounded-xl px-3.5 text-sm";
    },
    triggerStyle() {
      if (this.tone === "tonal") {
        if (this.open) return "border-transparent bg-accent/12 text-accent-dark ring-1.5 ring-accent/30";
        return this.selectedCard
          ? "border-transparent bg-accent/[0.08] text-ink hover:bg-accent/[0.13]"
          : "border-transparent bg-black/[0.045] text-ink-2 hover:bg-black/[0.08] hover:text-ink";
      }
      return this.open
        ? "border-accent bg-white text-ink ring-2 ring-accent/15"
        : "border-black/10 bg-white text-ink hover:border-black/20 hover:bg-[#FAFBFD]";
    },
    menuStyle() {
      const p = this.menuPos;
      return {
        position: "fixed",
        top: p.top + "px",
        left: p.left + "px",
        width: p.width + "px",
        transform: p.openUp ? "translateY(-100%)" : undefined,
      };
    },
  },
  watch: {
    searchQuery() {
      this.resetScroll();
    },
    activeGroup() {
      this.resetScroll();
    },
  },
  beforeDestroy() {
    this.removeListeners();
    const el = this.$refs.menu;
    if (el && el.parentNode) el.parentNode.removeChild(el);
  },
  methods: {
    rowStyle(row) {
      return { position: "absolute", top: row.y + "px", left: 0, right: 0, height: row.h + "px" };
    },
    toggle() {
      if (this.disabled) return;
      if (this.open) this.close();
      else this.show();
    },
    show() {
      this.open = true;
      this.updatePosition();
      this.addListeners();
      this.$nextTick(() => {
        const el = this.$refs.menu;
        if (el && el.parentNode !== document.body) document.body.appendChild(el);
        window.requestAnimationFrame(() => {
          if (this.isSearchable && this.$refs.search) this.$refs.search.focus();
          const list = this.$refs.list;
          if (list && this.layout.selectedRowY !== null) {
            const target = Math.max(0, this.layout.selectedRowY - 96);
            list.scrollTop = target;
            this.scrollTop = target;
          }
        });
      });
    },
    close() {
      this.open = false;
      this.menuPos = null;
      this.searchQuery = "";
      this.activeGroup = "";
      this.scrollTop = 0;
      this.removeListeners();
    },
    pick(val) {
      this.$emit("change", val);
      this.$emit("input", val);
      this.close();
    },
    clearSearch() {
      this.searchQuery = "";
      if (this.$refs.search) this.$refs.search.focus();
    },
    resetScroll() {
      if (!this.open) return;
      if (this.$refs.list) this.$refs.list.scrollTop = 0;
      this.scrollTop = 0;
    },
    updatePosition(evt) {
      if (evt && evt.target instanceof Node && this.$refs.menu && this.$refs.menu.contains(evt.target)) return;
      const btn = this.$refs.button;
      if (!btn) return;
      const rect = btn.getBoundingClientRect();
      const estimatedMenuHeight = this.isSearchable
        ? this.hasGroups
          ? 392
          : 344
        : Math.min(260, this.options.length * OPTION_HEIGHT + 16);
      const spaceBelow = window.innerHeight - rect.bottom;
      const openUp = spaceBelow < estimatedMenuHeight && rect.top > spaceBelow;
      const width = Math.min(Math.max(rect.width, 180), window.innerWidth - 24);
      const maxLeft = Math.max(12, window.innerWidth - width - 12);
      this.menuPos = {
        top: openUp ? rect.top - 6 : rect.bottom + 6,
        left: Math.min(rect.left, maxLeft),
        width,
        openUp,
      };
    },
    onPointerDown(e) {
      const t = e.target;
      if ((this.$refs.root && this.$refs.root.contains(t)) || (this.$refs.menu && this.$refs.menu.contains(t))) return;
      this.close();
    },
    onKeyDown(e) {
      if (e.key === "Escape") this.close();
    },
    addListeners() {
      window.addEventListener("scroll", this.updatePosition, true);
      window.addEventListener("resize", this.updatePosition);
      document.addEventListener("mousedown", this.onPointerDown);
      document.addEventListener("keydown", this.onKeyDown);
    },
    removeListeners() {
      window.removeEventListener("scroll", this.updatePosition, true);
      window.removeEventListener("resize", this.updatePosition);
      document.removeEventListener("mousedown", this.onPointerDown);
      document.removeEventListener("keydown", this.onKeyDown);
    },
  },
};
</script>
