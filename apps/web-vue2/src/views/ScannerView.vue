<template>
  <div>
    <h1 class="no-print font-weight-bold mb-5" style="font-size: 24px; color: #14161c">
      สแกนเอกสารประวัติผู้สมัครงาน
    </h1>

    <div class="scanner-layout">
      <!-- LEFT SIDEBAR -->
      <aside class="no-print iscan-card pa-4">
        <!-- Empty state -->
        <div v-if="entries.length === 0">
          <div
            class="d-flex flex-column align-center justify-center text-center pa-6"
            style="border: 1.5px dashed #cdd1da; border-radius: 14px; background: #fafbfd; cursor: pointer"
            @dragover.prevent
            @drop.prevent="onDrop"
            @click="$refs.fileInput.click()"
          >
            <v-icon size="32" color="primary" class="mb-2">mdi-upload-outline</v-icon>
            <div class="font-weight-bold" style="font-size: 14px">ลากไฟล์มาวาง หรือคลิกเพื่อเลือก</div>
            <div style="font-size: 12px; color: #5d6270" class="mt-1">
              PDF, DOCX หรือรูปภาพ · สูงสุด 30 ไฟล์
            </div>
          </div>

          <div class="mt-4">
            <div class="text-caption font-weight-medium mb-1" style="color: #5d6270">ตำแหน่งที่ใช้สแกนเริ่มต้น</div>
            <v-autocomplete
              v-model="defaultProfileId"
              :items="profiles"
              item-text="jobTitle"
              item-value="id"
              outlined
              dense
              hide-details
              placeholder="เลือกตำแหน่งงาน..."
            />
          </div>
        </div>

        <!-- Populated list -->
        <div v-else>
          <div class="d-flex align-center mb-3" style="gap: 6px">
            <v-btn outlined small class="flex-grow-1 rounded-lg text-none" @click="$refs.fileInput.click()">
              <v-icon left small>mdi-plus</v-icon> เพิ่มไฟล์
            </v-btn>
            <v-btn outlined small class="rounded-lg text-none" @click="$store.commit('SORT_BY_SCORE')">
              <v-icon left small color="primary">mdi-sort-descending</v-icon> เรียงคะแนน
            </v-btn>
            <v-btn text small color="grey darken-1" class="text-none" @click="$store.commit('CLEAR_ALL')">
              ล้าง
            </v-btn>
          </div>

          <div class="d-flex flex-column" style="gap: 8px; max-height: 64vh; overflow-y: auto">
            <div
              v-for="(entry, idx) in entries"
              :key="entry.id"
              class="pa-3 rounded-xl"
              :style="selectedEntry && selectedEntry.id === entry.id
                ? 'background: #eef1fb; border: 1px solid rgba(35,71,200,0.28); cursor: pointer'
                : 'background: #fafbfd; border: 1px solid #eef0f3; cursor: pointer'"
              @click="$store.commit('SET_SELECTED_ID', entry.id)"
            >
              <div class="d-flex align-center justify-space-between mb-2" style="gap: 8px">
                <div class="d-flex align-center" style="min-width: 0; flex: 1; gap: 6px">
                  <span class="text-caption font-weight-bold" style="color: #5d6270">{{ idx + 1 }}</span>
                  <span class="text-truncate font-weight-semibold" style="font-size: 13.5px">
                    {{ displayName(entry) }}
                  </span>
                </div>
                <v-chip
                  v-if="entry.status === 'done' && entry.report"
                  x-small
                  label
                  class="font-weight-bold tabular-nums"
                  :color="scoreChipBg(entry.report.score)"
                  :text-color="scoreChipText(entry.report.score)"
                >
                  {{ entry.report.score }}
                </v-chip>
                <v-progress-circular v-else-if="entry.status === 'scanning'" indeterminate size="16" width="2" color="primary" />
                <v-btn icon x-small @click.stop="$store.commit('REMOVE_ENTRY', entry.id)">
                  <v-icon x-small>mdi-close</v-icon>
                </v-btn>
              </div>

              <v-autocomplete
                :value="entry.criteriaId"
                :items="profiles"
                item-text="jobTitle"
                item-value="id"
                outlined
                dense
                hide-details
                background-color="#ffffff"
                @click.stop
                @change="(pid) => onChangeEntryCriteria(entry.id, pid)"
              />
            </div>
          </div>

          <v-btn
            block
            outlined
            class="mt-3 rounded-xl text-none font-weight-medium"
            :loading="isScanningAny"
            @click="$store.dispatch('rescanAll')"
          >
            <v-icon left small>mdi-refresh</v-icon> สแกนซ้ำ
          </v-btn>
        </div>

        <input
          ref="fileInput"
          type="file"
          multiple
          accept=".pdf,.docx,.png,.jpg,.jpeg,.webp"
          style="display: none"
          @change="onFilePick"
        />

        <v-alert v-if="fileError" type="error" dense text class="mt-3 mb-0">
          {{ fileError }}
        </v-alert>
      </aside>

      <!-- RIGHT PANEL -->
      <section style="min-width: 0">
        <div
          v-if="!selectedEntry"
          class="iscan-card d-flex flex-column align-center justify-center text-center pa-12"
          style="min-height: 360px"
        >
          <v-icon size="42" color="#cdd1da" class="mb-3">mdi-file-search-outline</v-icon>
          <div class="font-weight-bold mb-1" style="font-size: 16px">พร้อมวิเคราะห์เรซูเม่</div>
          <div class="text-body-2" style="color: #5d6270">
            เลือกไฟล์เรซูเม่จากด้านซ้าย ระบบจะสแกนข้อมูล ดึงรูป และเทียบเกณฑ์ให้อัตโนมัติ
          </div>
        </div>

        <div
          v-else-if="selectedEntry.status === 'scanning' || selectedEntry.status === 'pending'"
          class="iscan-card d-flex flex-column align-center justify-center pa-12"
          style="min-height: 320px"
        >
          <v-progress-circular indeterminate color="primary" size="36" class="mb-3" />
          <div class="text-body-2 font-weight-medium">กำลังวิเคราะห์ {{ selectedEntry.name }}…</div>
        </div>

        <v-alert v-else-if="selectedEntry.status === 'error'" type="error" outlined class="rounded-xl">
          ไม่สามารถวิเคราะห์ {{ selectedEntry.name }} ได้: {{ selectedEntry.error }}
        </v-alert>

        <ScanResults
          v-else-if="selectedEntry.status === 'done' && selectedEntry.report"
          :key="selectedEntry.id"
          :report="selectedEntry.report"
          :filename="selectedEntry.name"
          :job-title="selectedEntry.jobTitle"
          :file-url="getFileUrl(selectedEntry.id)"
          :initial-save-status="selectedEntry.saveStatus"
          @saved="(st) => $store.commit('UPDATE_ENTRY', { id: selectedEntry.id, patch: { saveStatus: st } })"
          @select-recommended-job="onSelectRecommendedJob"
        />
      </section>
    </div>
  </div>
</template>

<script>
import ScanResults from "@/components/scanner/ScanResults.vue";

export default {
  name: "ScannerView",
  components: { ScanResults },
  computed: {
    profiles() {
      return this.$store.state.profiles;
    },
    defaultProfileId: {
      get() {
        return this.$store.state.defaultProfileId;
      },
      set(val) {
        this.$store.commit("SET_DEFAULT_PROFILE_ID", val);
      },
    },
    entries() {
      return this.$store.state.entries;
    },
    selectedEntry() {
      return this.$store.getters.selectedEntry;
    },
    isScanningAny() {
      return this.$store.getters.isScanningAny;
    },
    fileError() {
      return this.$store.state.fileError;
    },
  },
  methods: {
    getFileUrl(id) {
      return this.$store.getters.getFileUrl(id);
    },
    displayName(entry) {
      const row = entry.report?.info?.find((r) => r.label === "ชื่อผู้สมัคร");
      if (row?.value && row.value !== "ไม่พบในส่วนหัว") return row.value;
      return entry.name;
    },
    scoreChipBg(score) {
      if (score >= 75) return "#e6f4ea";
      if (score >= 55) return "#eef1fb";
      return "#fff1e5";
    },
    scoreChipText(score) {
      if (score >= 75) return "#1e6b34";
      if (score >= 55) return "#2347c8";
      return "#9a4a06";
    },
    onFilePick(e) {
      const files = e.target.files;
      if (files && files.length) {
        this.$store.dispatch("addAndScanFiles", files);
      }
      e.target.value = "";
    },
    onDrop(e) {
      const files = e.dataTransfer?.files;
      if (files && files.length) {
        this.$store.dispatch("addAndScanFiles", files);
      }
    },
    onChangeEntryCriteria(entryId, profileId) {
      const prof = this.profiles.find((p) => p.id === profileId);
      if (prof) {
        this.$store.dispatch("setEntryCriteria", { entryId, profile: prof });
      }
    },
    onSelectRecommendedJob(job) {
      if (!this.selectedEntry) return;
      const target =
        this.profiles.find((p) => p.id === job.job_id) ||
        this.profiles.find(
          (p) => p.jobTitle.trim().toLowerCase() === (job.position || "").trim().toLowerCase()
        );
      if (target) {
        this.$store.dispatch("setEntryCriteria", {
          entryId: this.selectedEntry.id,
          profile: target,
        });
      }
    },
  },
};
</script>

<style scoped>
.scanner-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  align-items: start;
}
@media (min-width: 1100px) {
  .scanner-layout {
    grid-template-columns: 380px minmax(0, 1fr);
  }
}
@media print {
  .scanner-layout {
    display: block;
  }
}
</style>
