<template>
  <div>
    <h1 class="no-print font-weight-bold mb-5" style="font-size: 24px; letter-spacing: -0.02em; color: #14161c">
      ประวัติ
    </h1>

    <div class="history-layout">
      <!-- LEFT LIST -->
      <aside class="no-print iscan-card pa-4 d-flex flex-column" style="gap: 12px">
        <div class="search-box">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="#5d6270" stroke-width="2" aria-hidden="true">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            v-model="query"
            type="text"
            placeholder="ค้นหาชื่อ อีเมล หรือตำแหน่ง…"
            class="search-input"
            @input="debouncedLoad"
          />
          <button
            v-if="query"
            type="button"
            class="clear-search-btn"
            aria-label="ล้างคำค้นหา"
            @click="query = ''; loadList()"
          >
            ×
          </button>
        </div>

        <div class="d-flex align-center" style="gap: 8px">
          <CustomSelect
            v-model="statusFilter"
            :options="statusFilters"
            size="sm"
            aria-label="กรองตามสถานะการคัดเลือก"
            class="flex-grow-1"
            @change="selectFilter"
          />
          <button
            type="button"
            class="nx-btn flex-shrink-0"
            style="height: 34px; padding: 0 10px; font-size: 12.5px"
            :disabled="items.length === 0"
            title="ส่งออกรายชื่อเป็นไฟล์ CSV สำหรับ Excel"
            @click="exportCsv"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#2347c8" stroke-width="2" aria-hidden="true">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7 10 12 15 17 10" />
              <line x1="12" y1="15" x2="12" y2="3" />
            </svg>
            ส่งออก CSV
          </button>
        </div>

        <div v-if="loading" class="text-center py-8" style="font-size: 13.5px; color: #5d6270">
          กำลังโหลด…
        </div>

        <div v-else-if="items.length === 0" class="d-flex flex-column align-center text-center py-8 px-2" style="gap: 10px">
          <div class="font-weight-bold" style="font-size: 14px; color: #14161c">
            {{ statusFilter ? "ไม่พบผู้สมัครในสถานะนี้" : "ยังไม่มีรายชื่อที่บันทึกไว้" }}
          </div>
          <p v-if="!statusFilter" class="mb-0" style="font-size: 12.5px; line-height: 1.6; color: #5d6270; max-width: 230px">
            สแกนเรซูเม่แล้วกดคัดเลือกผู้สมัคร เพื่อเก็บประวัติไว้ดูย้อนหลังที่นี่
          </p>
          <router-link
            v-if="!statusFilter"
            to="/"
            class="nx-btn nx-btn-primary text-decoration-none mt-1"
            style="width: 100%; height: 42px; font-size: 14.5px; border-radius: 12px"
          >
            ไปหน้าสแกนเรซูเม่
          </router-link>
        </div>

        <div v-else class="d-flex flex-column" style="gap: 8px; max-height: 64vh; overflow-y: auto; padding: 2px">
          <div
            v-for="(item, idx) in items"
            :key="item.id"
            role="button"
            tabindex="0"
            class="hist-row"
            :class="{ 'hist-row--active': isHighlighted(item.id) }"
            @click="handleCardClick($event, item.id)"
            @keydown.enter.prevent="selectSingle(item.id)"
          >
            <div class="d-flex justify-space-between align-center mb-1" style="gap: 8px">
              <div class="d-flex align-center flex-grow-1" style="gap: 8px; min-width: 0">
                <button
                  v-if="items.length >= 2"
                  type="button"
                  class="rank-badge"
                  :class="{
                    'rank-badge--multi': isMultiChecked(item.id),
                    'rank-badge--active': !isMultiChecked(item.id) && isHighlighted(item.id),
                  }"
                  :aria-label="`เลือก ${item.candidate_name}`"
                  :aria-pressed="isMultiChecked(item.id) ? 'true' : 'false'"
                  title="คลิกเพื่อเลือกหลายรายการ"
                  @click.stop.prevent="handleBadgeClick($event, item.id)"
                >
                  {{ idx + 1 }}
                </button>
                <span
                  class="font-weight-bold text-truncate"
                  :style="{ fontSize: '14px', color: isHighlighted(item.id) ? '#16308f' : '#14161c' }"
                >
                  {{ item.candidate_name }}
                </span>
              </div>
              <div class="d-flex align-center flex-shrink-0" style="gap: 6px">
                <span
                  class="hist-score tabular-nums"
                  :style="scorePillStyle(item.score, isHighlighted(item.id))"
                >
                  {{ item.score }}
                </span>
                <button
                  type="button"
                  class="hist-remove-btn"
                  :aria-label="
                    isMultiChecked(item.id) && activeMultiIds.length >= 2
                      ? `ลบที่เลือก ${activeMultiIds.length} รายการ`
                      : `ลบ ${item.candidate_name}`
                  "
                  @click.stop="removeItemOrSelected(item.id)"
                >
                  <svg viewBox="0 0 24 24" width="13.5" height="13.5" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              </div>
            </div>
            <div class="d-flex align-center" style="gap: 6px; font-size: 12px">
              <span class="text-truncate" style="font-weight: 500; color: #2347c8">
                {{ item.job_title || item.filename }}
              </span>
              <span style="color: #5d6270" aria-hidden="true">·</span>
              <span class="flex-shrink-0" :style="{ fontWeight: 500, color: statusMeta(item.status).color }">
                {{ statusMeta(item.status).label }}
              </span>
            </div>
            <div v-if="item.created_at" class="text-truncate mt-1" style="font-size: 11px; color: #5d6270">
              {{ formatDate(item.created_at) }}
            </div>
          </div>
        </div>
      </aside>

      <!-- RIGHT DETAIL -->
      <section style="min-width: 0">
        <div
          v-if="!detail"
          class="iscan-card d-flex flex-column align-center justify-center text-center pa-12"
          style="min-height: 320px; font-size: 14px; color: #5d6270"
        >
          เลือกรายชื่อผู้สมัครจากด้านซ้ายเพื่อดูรายละเอียด
        </div>
        <div v-else>
          <div class="no-print iscan-card pa-4 mb-4 d-flex flex-wrap flex-sm-nowrap align-center" style="gap: 10px">
            <CustomSelect
              v-model="detail.status"
              :options="pipelineOptions"
              aria-label="สถานะการคัดเลือก"
              style="width: 165px; flex-shrink: 0"
              @change="saveMeta"
            />
            <input
              v-model="detail.notes"
              type="text"
              placeholder="บันทึกหมายเหตุ HR…"
              class="nx-input"
              style="width: auto; flex: 1 1 180px; min-width: 0; height: 38px; font-size: 13.5px"
              @change="saveMeta"
            />
            <button
              type="button"
              class="nx-btn nx-btn-ghost flex-shrink-0"
              style="height: 38px; color: #b42318"
              @click="removeCurrent"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                <path d="M10 11v6M14 11v6" />
              </svg>
              ลบรายการนี้
            </button>
          </div>

          <ScanResults
            :report="detail.report"
            :filename="detail.filename"
            :job-title="detail.job_title"
            read-only
          />
        </div>
      </section>
    </div>

    <ConfirmDialog
      :open="confirmState.open"
      :title="confirmState.title"
      :message="confirmState.message"
      :highlight="confirmState.highlight"
      :confirm-text="confirmState.confirmText"
      @cancel="confirmState.open = false"
      @confirm="executeConfirm"
    />
  </div>
</template>

<script>
import ScanResults from "@/components/scanner/ScanResults.vue";
import ConfirmDialog from "@/components/ui/ConfirmDialog.vue";
import CustomSelect from "@/components/ui/CustomSelect.vue";
import { downloadCsvFile } from "@/utils/exportTable";
import {
  deleteScanHistory,
  getScanHistoryDetail,
  listScanHistory,
  updateScanHistory,
} from "@/services/api";
import {
  computeRangeIds,
  computeToggleIds,
  isEditableTarget,
  isSelectAllShortcut,
} from "@/utils/multiSelect";
import { scorePillStyle } from "@/utils/scanner";

const STATUS_META = {
  new: { label: "รอตรวจ", color: "#5d6270" },
  shortlisted: { label: "คัดเลือกแล้ว", color: "#2347c8" },
  interview: { label: "นัดสัมภาษณ์", color: "#1e6b34" },
  rejected: { label: "ไม่ผ่าน", color: "#b42318" },
};

const PIPELINE_OPTIONS = [
  { value: "new", label: "รอตรวจ" },
  { value: "shortlisted", label: "คัดเลือกแล้ว" },
  { value: "interview", label: "นัดสัมภาษณ์" },
  { value: "rejected", label: "ไม่ผ่าน" },
];

export default {
  name: "HistoryView",
  components: { ScanResults, ConfirmDialog, CustomSelect },
  data() {
    return {
      query: "",
      statusFilter: "",
      items: [],
      loading: false,
      selectedId: null,
      detail: null,
      multiSelectedIds: [],
      lastAnchorId: null,
      timer: null,
      confirmState: {
        open: false,
        title: "",
        message: "",
        highlight: "",
        confirmText: "ยืนยันลบ",
        onConfirm: null,
      },
      statusFilters: [{ value: "", label: "ทุกสถานะ" }, ...PIPELINE_OPTIONS],
      pipelineOptions: PIPELINE_OPTIONS,
    };
  },
  computed: {
    activeMultiIds() {
      const ids = new Set(this.items.map((it) => it.id));
      return this.multiSelectedIds.filter((id) => ids.has(id));
    },
  },
  created() {
    this.loadList();
  },
  mounted() {
    document.addEventListener("keydown", this.onGlobalKeyDown, true);
  },
  beforeDestroy() {
    clearTimeout(this.timer);
    document.removeEventListener("keydown", this.onGlobalKeyDown, true);
  },
  methods: {
    scorePillStyle,
    async loadList() {
      this.loading = true;
      try {
        this.items = await listScanHistory({
          q: this.query || "",
          status: this.statusFilter,
        });
      } finally {
        this.loading = false;
      }
    },
    debouncedLoad() {
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.loadList(), 250);
    },
    selectFilter(val) {
      this.statusFilter = val;
      this.loadList();
    },
    isMultiChecked(id) {
      return this.activeMultiIds.includes(id);
    },
    isHighlighted(id) {
      if (this.isMultiChecked(id)) return true;
      return this.activeMultiIds.length === 0 && this.selectedId === id;
    },
    selectSingle(id) {
      this.multiSelectedIds = [];
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    selectRange(targetId) {
      const anchor = this.lastAnchorId || this.selectedId || this.items[0]?.id;
      const range = computeRangeIds(
        this.items.map((it) => it.id),
        anchor,
        targetId
      );
      if (!range) return false;
      this.multiSelectedIds = range;
      this.openDetail(targetId);
      return true;
    },
    toggleMulti(id) {
      this.multiSelectedIds = computeToggleIds(this.activeMultiIds, id, this.selectedId, true);
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    handleBadgeClick(e, id) {
      if (e.shiftKey && this.selectRange(id)) return;
      this.multiSelectedIds = computeToggleIds(this.activeMultiIds, id, this.selectedId, false);
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    handleCardClick(e, id) {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        this.toggleMulti(id);
        return;
      }
      if (e.shiftKey) {
        e.preventDefault();
        if (this.selectRange(id)) return;
      }
      this.selectSingle(id);
    },
    onGlobalKeyDown(e) {
      if (this.items.length < 1) return;
      if (e.key === "Escape" && this.activeMultiIds.length > 0) {
        this.multiSelectedIds = [];
        return;
      }
      if (isSelectAllShortcut(e) && this.items.length >= 2 && !isEditableTarget(e.target)) {
        e.preventDefault();
        e.stopPropagation();
        if (window.getSelection) window.getSelection().removeAllRanges();
        this.multiSelectedIds =
          this.activeMultiIds.length === this.items.length ? [] : this.items.map((it) => it.id);
      }
    },
    async openDetail(id) {
      this.selectedId = id;
      this.detail = await getScanHistoryDetail(id);
    },
    exportCsv() {
      const multiSet = new Set(this.activeMultiIds);
      const source =
        this.activeMultiIds.length >= 2
          ? this.items.filter((it) => multiSet.has(it.id))
          : this.items;
      const headers = [
        "ชื่อผู้สมัคร",
        "อีเมล",
        "ตำแหน่งที่พิจารณา",
        "คะแนน",
        "สถานะ",
        "หมายเหตุ HR",
        "ไฟล์",
        "วันที่บันทึก",
      ];
      const rows = source.map((it) => [
        it.candidate_name,
        it.email || "—",
        it.job_title || "—",
        it.score,
        this.statusMeta(it.status).label,
        it.notes || "",
        it.filename || "",
        this.formatDate(it.created_at),
      ]);
      downloadCsvFile(headers, rows, "iscan-candidates.csv");
    },
    async saveMeta() {
      if (!this.detail) return;
      const targets =
        this.activeMultiIds.length >= 2 && this.activeMultiIds.includes(this.detail.id)
          ? this.activeMultiIds
          : [this.detail.id];
      await Promise.all(
        targets.map((id) =>
          updateScanHistory(id, {
            status: this.detail.status,
            notes: id === this.detail.id ? this.detail.notes : undefined,
          })
        )
      );
      await this.loadList();
    },
    async deleteIds(ids) {
      if (!ids.length) return;
      await Promise.all(ids.map((id) => deleteScanHistory(id)));
      const delSet = new Set(ids);
      this.multiSelectedIds = this.multiSelectedIds.filter((id) => !delSet.has(id));
      if (this.detail && delSet.has(this.detail.id)) {
        this.detail = null;
        this.selectedId = null;
      }
      await this.loadList();
    },
    executeConfirm() {
      const fn = this.confirmState.onConfirm;
      this.confirmState.open = false;
      this.confirmState.onConfirm = null;
      if (typeof fn === "function") fn();
    },
    confirmDeleteIds(ids) {
      if (!ids.length) return;
      const count = ids.length;
      const firstItem = this.items.find((it) => it.id === ids[0]);
      const name = count === 1 && firstItem ? firstItem.candidate_name : "";
      const msg = name
        ? `คุณต้องการลบประวัติของ ${name} 1 รายการ ถาวรใช่หรือไม่?`
        : `คุณต้องการลบประวัติผู้สมัครที่เลือกทั้งหมด ${count} รายการ ถาวรใช่หรือไม่?`;
      this.confirmState = {
        open: true,
        title: "ยืนยันการลบประวัติ",
        message: msg,
        highlight: name,
        confirmText: `ลบ ${count} รายการ`,
        onConfirm: () => this.deleteIds(ids),
      };
    },
    async removeItemOrSelected(id) {
      if (this.activeMultiIds.length >= 2 && this.activeMultiIds.includes(id)) {
        this.confirmDeleteIds([...this.activeMultiIds]);
      } else {
        this.confirmDeleteIds([id]);
      }
    },
    async removeCurrent() {
      if (!this.detail) return;
      await this.removeItemOrSelected(this.detail.id);
    },
    statusMeta(status) {
      return STATUS_META[status] || STATUS_META.new;
    },
    formatDate(iso) {
      try {
        return new Date(iso).toLocaleString("th-TH", {
          dateStyle: "medium",
          timeStyle: "short",
        });
      } catch {
        return iso;
      }
    },
  },
};
</script>

<style scoped>
.history-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  align-items: start;
}
@media (min-width: 1100px) {
  .history-layout {
    grid-template-columns: 380px minmax(0, 1fr);
  }
}
@media print {
  .history-layout {
    display: block;
  }
}

.search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 11px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.1);
  background: #ffffff;
}
.search-box:focus-within {
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}
.search-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  font-size: 13.5px;
  color: #14161c;
  background: transparent;
}
.clear-search-btn {
  border: none;
  background: transparent;
  color: #5d6270;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
}
.hist-row {
  padding: 12px;
  border-radius: 12px;
  background: #f8f9fb;
  border: 1px solid transparent;
  cursor: pointer;
  user-select: none;
  transition: background-color 150ms ease;
}
.hist-row:hover {
  background: #f1f3f7;
}
.hist-row--active {
  background: #eef2ff !important;
  border-color: transparent !important;
  box-shadow: none !important;
}
.rank-badge {
  display: flex;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: rgba(0, 0, 0, 0.05);
  color: #5d6270;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease;
}
.rank-badge:hover {
  background: rgba(35, 71, 200, 0.15);
  color: #16308f;
}
.rank-badge--active {
  background: rgba(35, 71, 200, 0.15);
  color: #16308f;
}
.rank-badge--multi {
  background: #2347c8 !important;
  color: #ffffff !important;
}
.hist-remove-btn {
  display: flex;
  width: 22px;
  height: 22px;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #5d6270;
  cursor: pointer;
}
.hist-remove-btn:hover {
  background: #fdecec;
  color: #b42318;
}
.hist-score {
  flex-shrink: 0;
  border-radius: 6px;
  background: #eef1fb;
  color: #2347c8;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 700;
}
</style>
