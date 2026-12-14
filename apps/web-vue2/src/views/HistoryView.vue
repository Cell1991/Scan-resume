<template>
  <div>
    <h1 class="no-print font-weight-bold mb-5" style="font-size: 24px; color: #14161c">ประวัติ</h1>

    <div class="history-layout">
      <!-- LEFT LIST -->
      <aside class="no-print iscan-card pa-4">
        <v-text-field
          v-model="query"
          outlined
          dense
          clearable
          hide-details
          prepend-inner-icon="mdi-magnify"
          placeholder="ค้นหาชื่อ อีเมล ตำแหน่ง..."
          class="mb-3"
          @input="debouncedLoad"
        />

        <div class="d-flex flex-wrap mb-3" style="gap: 6px">
          <v-chip
            v-for="opt in statusFilters"
            :key="opt.value"
            small
            :color="statusFilter === opt.value ? 'primary' : '#f4f5f7'"
            :text-color="statusFilter === opt.value ? 'white' : '#3a3f4b'"
            class="font-weight-medium"
            @click="selectFilter(opt.value)"
          >
            {{ opt.label }}
          </v-chip>
        </div>

        <div v-if="loading" class="text-center py-8 text-body-2" style="color: #5d6270">
          กำลังโหลด…
        </div>

        <div v-else-if="items.length === 0" class="d-flex flex-column align-center text-center py-8 px-2">
          <div class="font-weight-bold mb-1" style="font-size: 14px">
            {{ statusFilter ? "ไม่พบผู้สมัครในสถานะนี้" : "ยังไม่มีรายชื่อที่บันทึกไว้" }}
          </div>
          <p v-if="!statusFilter" class="text-caption mb-3" style="color: #5d6270; max-width: 230px">
            สแกนเรซูเม่แล้วกดคัดเลือกผู้สมัคร เพื่อเก็บประวัติไว้ดูย้อนหลังที่นี่
          </p>
          <v-btn
            v-if="!statusFilter"
            to="/"
            block
            height="44"
            depressed
            color="primary"
            class="rounded-xl text-none font-weight-semibold"
            style="font-size: 15px"
          >
            ไปหน้าสแกนเรซูเม่
          </v-btn>
        </div>

        <div v-else class="d-flex flex-column" style="gap: 8px; max-height: 64vh; overflow-y: auto">
          <div
            v-for="item in items"
            :key="item.id"
            class="pa-3 rounded-xl"
            :style="selectedId === item.id
              ? 'background: #eef1fb; border: 1px solid rgba(35,71,200,0.28); cursor: pointer'
              : 'background: #fafbfd; border: 1px solid #eef0f3; cursor: pointer'"
            @click="openDetail(item.id)"
          >
            <div class="d-flex justify-space-between align-center mb-1">
              <span class="font-weight-bold text-truncate" style="font-size: 14px">{{ item.candidate_name }}</span>
              <v-chip x-small label color="#eef1fb" text-color="#2347c8" class="font-weight-bold tabular-nums">
                {{ item.score }}
              </v-chip>
            </div>
            <div class="text-caption text-truncate" style="color: #5d6270">
              {{ item.job_title || item.filename }}
            </div>
          </div>
        </div>
      </aside>

      <!-- RIGHT DETAIL -->
      <section style="min-width: 0">
        <div
          v-if="!detail"
          class="iscan-card d-flex flex-column align-center justify-center text-center pa-12"
          style="min-height: 320px; color: #5d6270"
        >
          เลือกรายชื่อผู้สมัครจากด้านซ้ายเพื่อดูรายละเอียด
        </div>
        <div v-else>
          <div class="no-print iscan-card pa-4 mb-4 d-flex flex-wrap align-center justify-space-between" style="gap: 12px">
            <div class="d-flex align-center flex-wrap" style="gap: 10px">
              <v-select
                v-model="detail.status"
                :items="pipelineOptions"
                item-text="label"
                item-value="value"
                outlined
                dense
                hide-details
                style="max-width: 180px"
                @change="saveMeta"
              />
              <v-text-field
                v-model="detail.notes"
                outlined
                dense
                hide-details
                placeholder="บันทึกหมายเหตุ HR..."
                style="min-width: 240px"
                @change="saveMeta"
              />
            </div>
            <v-btn text small color="error" class="text-none" @click="removeCurrent">
              <v-icon left small>mdi-delete-outline</v-icon> ลบรายการนี้
            </v-btn>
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
import {
  deleteScanHistory,
  getScanHistoryDetail,
  listScanHistory,
  updateScanHistory,
} from "@/services/api";

export default {
  name: "HistoryView",
  components: { ScanResults },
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
        { value: "", label: "ทั้งหมด" },
        { value: "shortlisted", label: "คัดเลือกแล้ว" },
        { value: "interview", label: "นัดสัมภาษณ์" },
        { value: "rejected", label: "ไม่ผ่าน" },
      ],
      pipelineOptions: [
        { value: "new", label: "รอพิจารณา" },
        { value: "shortlisted", label: "คัดเลือกแล้ว" },
        { value: "interview", label: "นัดสัมภาษณ์" },
        { value: "rejected", label: "ไม่ผ่านเกณฑ์" },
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
</style>
