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
            v-for="item in items"
            :key="item.id"
            class="hist-row"
            :class="{ 'hist-row--active': selectedId === item.id }"
            @click="openDetail(item.id)"
          >
            <div class="d-flex justify-space-between align-center mb-1" style="gap: 8px">
              <span
                class="font-weight-bold text-truncate"
                :style="{ fontSize: '14px', color: selectedId === item.id ? '#16308f' : '#14161c' }"
              >
                {{ item.candidate_name }}
              </span>
              <span
                class="hist-score tabular-nums"
                :style="scorePillStyle(item.score, selectedId === item.id)"
              >
                {{ item.score }}
              </span>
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
  </div>
</template>

<script>
import ScanResults from "@/components/scanner/ScanResults.vue";
import CustomSelect from "@/components/ui/CustomSelect.vue";
import {
  deleteScanHistory,
  getScanHistoryDetail,
  listScanHistory,
  updateScanHistory,
} from "@/services/api";

const STATUS_META = {
  new: { label: "รอตรวจ", color: "#5d6270" },
  shortlisted: { label: "คัดเลือกแล้ว", color: "#2347c8" },
  interview: { label: "นัดสัมภาษณ์", color: "#1e6b34" },
  rejected: { label: "ไม่ผ่าน", color: "#b42318" },
};

export default {
  name: "HistoryView",
  components: { ScanResults, CustomSelect },
  data() {
    return {
      query: "",
      statusFilter: "",
      items: [],
      loading: false,
      selectedId: null,
      detail: null,
      timer: null,
      statusFilters: [
        { value: "", label: "ทุกสถานะ" },
        { value: "new", label: "รอตรวจ" },
        { value: "shortlisted", label: "คัดเลือกแล้ว" },
        { value: "interview", label: "นัดสัมภาษณ์" },
        { value: "rejected", label: "ไม่ผ่าน" },
      ],
      pipelineOptions: [
        { value: "new", label: "รอตรวจ" },
        { value: "shortlisted", label: "คัดเลือกแล้ว" },
        { value: "interview", label: "นัดสัมภาษณ์" },
        { value: "rejected", label: "ไม่ผ่าน" },
      ],
    };
  },
  created() {
    this.loadList();
  },
  methods: {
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
    async openDetail(id) {
      this.selectedId = id;
      this.detail = await getScanHistoryDetail(id);
    },
    async saveMeta() {
      if (!this.detail) return;
      await updateScanHistory(this.detail.id, {
        status: this.detail.status,
        notes: this.detail.notes,
      });
      await this.loadList();
    },
    async removeCurrent() {
      if (!this.detail) return;
      await deleteScanHistory(this.detail.id);
      this.detail = null;
      this.selectedId = null;
      await this.loadList();
    },
    statusMeta(status) {
      return STATUS_META[status] || STATUS_META.new;
    },
    scorePillStyle(score, selected) {
      if (score >= 75) {
        return selected
          ? { background: "#1e6b34", color: "#ffffff" }
          : { background: "#e6f4ea", color: "#1e6b34" };
      }
      if (score >= 55) {
        return selected
          ? { background: "#2347c8", color: "#ffffff" }
          : { background: "#eef1fb", color: "#2347c8" };
      }
      return selected
        ? { background: "#9a4a06", color: "#ffffff" }
        : { background: "#fff1e5", color: "#9a4a06" };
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
.filter-pill {
  padding: 5px 11px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: #f4f5f7;
  color: #3a3f4b;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease;
}
.filter-pill:hover {
  background: #eaecf1;
}
.filter-pill--active {
  background: #2347c8;
  color: #ffffff;
  font-weight: 600;
}
.hist-row {
  padding: 12px;
  border-radius: 12px;
  background: #fafbfd;
  border: 1px solid #eef0f3;
  cursor: pointer;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.hist-row:hover {
  background: #f4f5f7;
}
.hist-row--active {
  background: #eef1fb;
  border-color: rgba(35, 71, 200, 0.3);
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
