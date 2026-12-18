<template>
  <div class="user-page">
    <h1 class="mb-1 font-weight-bold text-center" style="font-size: 24px; letter-spacing: -0.02em; color: #14161c">
      ตรวจข้อมูลเรซูเม่ของคุณ
    </h1>
    <p class="mb-5 text-center" style="font-size: 14px; color: #5d6270">
      เลือกตำแหน่งที่สนใจ แล้วอัปโหลดเรซูเม่ ระบบจะแสดงข้อมูลที่อ่านได้ให้คุณตรวจก่อนสมัคร
    </p>

    <!-- STEP: choose position + upload -->
    <section v-if="!report" class="iscan-card pa-5 d-flex flex-column" style="gap: 18px; max-width: 640px; margin: 0 auto">
      <div class="d-flex flex-column" style="gap: 6px">
        <span class="step-label">1. ตำแหน่งที่สนใจ</span>
        <RolePicker
          :value="selectedId"
          :options="positionOptions"
          hide-all-category
          :disabled="scanning || profiles.length === 0"
          aria-label="เลือกตำแหน่งที่สนใจ"
          placeholder="กำลังโหลดตำแหน่งงาน…"
          @change="selectedId = $event"
        />
      </div>

      <div class="d-flex flex-column" style="gap: 6px">
        <span class="step-label">2. เรซูเม่</span>
        <div
          class="dropzone"
          :class="{ 'dropzone--active': dragging, 'dropzone--busy': scanning }"
          role="button"
          tabindex="0"
          @dragenter.prevent="dragging = true"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
          @click="pickFile"
          @keydown.enter.prevent="pickFile"
        >
          <template v-if="scanning">
            <v-progress-circular indeterminate size="28" width="3" color="#2347c8" />
            <div class="mt-3" style="font-size: 13.5px; font-weight: 600; color: #14161c">
              กำลังอ่าน {{ fileName }}…
            </div>
            <div style="font-size: 12px; color: #5d6270; margin-top: 3px">อาจใช้เวลาสักครู่</div>
          </template>
          <template v-else>
            <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="#5d6270" stroke-width="1.8"
              stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 8px" aria-hidden="true">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            <div style="font-size: 13.5px; font-weight: 600; color: #14161c">เลือกหรือวางไฟล์เรซูเม่</div>
            <div style="font-size: 12px; color: #5d6270; margin-top: 3px">PDF, DOCX หรือรูปภาพ · 1 ไฟล์</div>
          </template>
        </div>
        <input ref="fileInput" type="file" :accept="acceptAttr" hidden @change="onFileInput" />
      </div>

      <div v-if="error" class="user-error" role="alert">{{ error }}</div>
    </section>

    <!-- RESULT -->
    <div v-else class="d-flex flex-column" style="gap: 16px">
      <div class="iscan-card pa-4 d-flex flex-wrap align-center justify-space-between" style="gap: 12px">
        <div class="d-flex flex-column" style="gap: 6px; min-width: 0; flex: 1; max-width: 420px">
          <span style="font-size: 12px; color: #5d6270">ตำแหน่งที่สนใจ</span>
          <RolePicker
            :value="selectedId"
            :options="positionOptions"
            hide-all-category
            aria-label="เปลี่ยนตำแหน่งที่สนใจ"
            @change="selectedId = $event"
          />
          <span class="text-truncate" style="font-size: 12.5px; color: #5d6270">ไฟล์: {{ fileName }}</span>
        </div>
        <div class="d-flex flex-wrap align-center" style="gap: 8px">
          <button
            v-if="canPreview"
            type="button"
            class="nx-btn nx-btn-soft"
            style="height: 38px"
            @click="previewOpen = true"
          >
            ดูไฟล์เรซูเม่
          </button>
          <span v-else-if="file" style="font-size: 12px; color: #5d6270">ไฟล์ Word ดูตัวอย่างในเว็บไม่ได้</span>
          <button type="button" class="nx-btn nx-btn-soft" style="height: 38px" @click="reset">
            อัปโหลดไฟล์ใหม่
          </button>
        </div>
      </div>

      <p class="mb-0" style="font-size: 13.5px; color: #5d6270">
        ตรวจดูว่าข้อมูลด้านล่างถูกต้องหรือไม่ ถ้าช่องไหนว่างหรือผิด แก้ในช่องได้เลย
      </p>

      <CandidateEditForm v-model="candidate" :form="report.applicationForm" />

      <div class="save-bar">
        <div style="min-width: 0">
          <div v-if="saveState === 'saved'" style="font-size: 14px; font-weight: 600; color: #1e6b34" role="status">
            บันทึกแล้ว HR จะเห็นใบสมัครของคุณในตำแหน่ง {{ savedJobTitle }}
            <div v-if="fileWarning" style="font-size: 12.5px; font-weight: 400; color: #9a4a06">{{ fileWarning }}</div>
          </div>
          <div v-else-if="saveError" class="user-error" role="alert">{{ saveError }}</div>
          <div v-else style="font-size: 13px; color: #5d6270">
            ตรวจข้อมูลเรียบร้อยแล้ว กดบันทึกเพื่อส่งใบสมัครให้ HR
          </div>
        </div>
        <button
          type="button"
          class="nx-btn"
          :class="saveState === 'saved' ? 'nx-btn-ok' : 'nx-btn-primary'"
          style="height: 42px; min-width: 132px; font-size: 14.5px"
          :disabled="saveState === 'saving' || saveState === 'saved'"
          @click="save"
        >
          {{ saveState === "saving" ? "กำลังบันทึก…" : saveState === "saved" ? "บันทึกแล้ว" : "บันทึก" }}
        </button>
      </div>
    </div>

    <ResumePreviewWindow
      :open="previewOpen && canPreview"
      :file-url="previewUrl"
      :filename="fileName"
      @close="previewOpen = false"
    />
  </div>
</template>

<script>
import { mapState } from "vuex";
import RolePicker from "@/components/ui/RolePicker.vue";
import ResumePreviewWindow from "@/components/scanner/ResumePreviewWindow.vue";
import CandidateEditForm, { DOB_LABEL, buildEditableCandidate } from "@/components/scanner/CandidateEditForm.vue";
import { reevaluateScanReport, saveScanHistory, scanResume, uploadScanFile } from "@/services/api";
import { formatDob, normalizeInfoRows } from "@/utils/educationParser";
import { ACCEPTED_EXTENSIONS, ACCEPTED_FILE_ATTR, profileOptions } from "@/utils/scanner";

// Report labels that the page shows under a friendlier name (same map as normalizeInfoRows)
const SHOWN_AS = { ชื่อผู้สมัคร: "ชื่อ-นามสกุล", เบอร์โทร: "เบอร์โทรศัพท์", ภาษาเอกสาร: "ภาษาที่ใช้" };

// The draft survives a page reload but not closing the tab (sessionStorage), since it holds personal data.
const DRAFT_KEY = "user-scan-draft";
const FILE_KEY = "user-scan-file";

function readDraft() {
  try {
    return JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null");
  } catch {
    return null;
  }
}

function writeSession(key, value) {
  try {
    if (value == null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
    return true;
  } catch {
    // Quota exceeded (large report or file): keep going without the saved copy
    sessionStorage.removeItem(key);
    return false;
  }
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

async function dataUrlToFile(dataUrl, name) {
  const blob = await (await fetch(dataUrl)).blob();
  return new File([blob], name, { type: blob.type });
}

/** Report to save: the candidate's corrections attached, and name/email/phone updated for HR history. */
function withCandidateEdits(report, candidate) {
  const edits = JSON.parse(JSON.stringify(candidate));
  // HR sees the birth date in the same format as scanned ones: "15/03/1995 (พ.ศ. 2538)"
  for (const row of edits.rows) {
    if (row.label === DOB_LABEL) row.value = formatDob(row.value) || "";
  }
  const edited = new Map(edits.rows.map((r) => [r.label, r.value.trim()]));
  const info = (report.info || []).map((row) => {
    const shown = SHOWN_AS[row.label] || row.label;
    return edited.has(shown) ? { ...row, value: edited.get(shown) || "ไม่พบ" } : row;
  });
  return { ...report, info, candidateEdits: edits };
}

export default {
  name: "UserView",
  components: { RolePicker, CandidateEditForm, ResumePreviewWindow },
  data() {
    return {
      selectedId: "",
      dragging: false,
      scanning: false,
      fileName: "",
      error: "",
      report: null,
      candidate: null,
      file: null,
      previewUrl: "",
      previewOpen: false,
      fileWarning: "",
      scannedProfileId: "",
      saveState: "idle",
      saveError: "",
      savedJobTitle: "",
      acceptAttr: ACCEPTED_FILE_ATTR,
    };
  },
  computed: {
    ...mapState(["profiles"]),
    positionOptions() {
      return profileOptions(this.profiles);
    },
    /** PDF and images open in the browser; Word files do not. */
    canPreview() {
      return Boolean(this.previewUrl) && !/\.docx$/i.test(this.fileName || "");
    },
    selectedProfile() {
      return this.profiles.find((p) => p.id === this.selectedId) || null;
    },
    /** What is kept across a reload. */
    draft() {
      return {
        selectedId: this.selectedId,
        fileName: this.report ? this.fileName : "",
        report: this.report,
        candidate: this.candidate,
        scannedProfileId: this.scannedProfileId,
        saveState: this.saveState === "saved" ? "saved" : "idle",
        savedJobTitle: this.savedJobTitle,
        fileWarning: this.fileWarning,
      };
    },
  },
  created() {
    this.restoreDraft();
  },
  beforeDestroy() {
    if (this.previewUrl) URL.revokeObjectURL(this.previewUrl);
  },
  watch: {
    file(next) {
      if (this.previewUrl) URL.revokeObjectURL(this.previewUrl);
      this.previewUrl = next ? URL.createObjectURL(next) : "";
      if (!next) this.previewOpen = false;
    },
    draft: {
      deep: true,
      handler(value) {
        writeSession(DRAFT_KEY, JSON.stringify(value));
      },
    },
    profiles: {
      immediate: true,
      handler(list) {
        if (!this.selectedId && list.length) this.selectedId = list[0].id;
      },
    },
  },
  methods: {
    async restoreDraft() {
      const draft = readDraft();
      if (!draft) return;
      Object.assign(this, draft);
      const dataUrl = sessionStorage.getItem(FILE_KEY);
      if (draft.report && dataUrl) {
        try {
          this.file = await dataUrlToFile(dataUrl, draft.fileName || "resume");
        } catch {
          this.file = null;
        }
      }
    },
    async rememberFile(file) {
      try {
        writeSession(FILE_KEY, await fileToDataUrl(file));
      } catch {
        writeSession(FILE_KEY, null);
      }
    },
    pickFile() {
      if (!this.scanning) this.$refs.fileInput.click();
    },
    onDrop(e) {
      this.dragging = false;
      this.handleFile(e.dataTransfer?.files?.[0]);
    },
    onFileInput(e) {
      this.handleFile(e.target.files?.[0]);
      e.target.value = "";
    },
    async handleFile(file) {
      if (!file || this.scanning) return;
      const ext = `.${file.name.split(".").pop() || ""}`.toLowerCase();
      if (!ACCEPTED_EXTENSIONS.includes(ext)) {
        this.error = "รองรับเฉพาะไฟล์ PDF, DOCX, PNG, JPG และ WEBP";
        return;
      }
      if (!this.selectedProfile) {
        this.error = "กรุณาเลือกตำแหน่งที่สนใจก่อน";
        return;
      }
      this.error = "";
      this.fileName = file.name;
      this.scanning = true;
      try {
        const report = await scanResume(file, this.selectedProfile);
        this.candidate = buildEditableCandidate({
          info: normalizeInfoRows(report.info || []),
          form: report.applicationForm,
          profile: report.candidateProfile,
        });
        this.report = report;
        this.file = file;
        this.rememberFile(file);
        this.scannedProfileId = this.selectedProfile.id;
        this.saveState = "idle";
        this.saveError = "";
      } catch (err) {
        this.error = err.message || "อ่านไฟล์ไม่สำเร็จ ลองใหม่อีกครั้ง";
      } finally {
        this.scanning = false;
      }
    },
    async save() {
      const profile = this.selectedProfile;
      const nameRow = (this.candidate?.rows || []).find((r) => r.label === "ชื่อ-นามสกุล");
      if (!profile) {
        this.saveError = "กรุณาเลือกตำแหน่งที่สนใจก่อนบันทึก";
        return;
      }
      if (nameRow && !nameRow.value.trim()) {
        this.saveError = "กรุณากรอกชื่อ-นามสกุลก่อนบันทึก";
        return;
      }
      this.saveError = "";
      this.saveState = "saving";
      try {
        // The score must belong to the position being applied for
        if (profile.id !== this.scannedProfileId) {
          this.report = await reevaluateScanReport(this.report, profile);
          this.scannedProfileId = profile.id;
        }
        const saved = await saveScanHistory({
          filename: this.fileName,
          job_title: profile.jobTitle,
          status: "new",
          report: withCandidateEdits(this.report, this.candidate),
        });
        this.savedJobTitle = profile.jobTitle;
        this.saveState = "saved";
        this.fileWarning = "";
        try {
          if (this.file) await uploadScanFile(saved.id, this.file);
        } catch {
          this.fileWarning = "แต่แนบไฟล์เรซูเม่ไม่สำเร็จ HR จะเห็นเฉพาะข้อมูลที่กรอก";
        }
      } catch (err) {
        this.saveError = err.message || "บันทึกไม่สำเร็จ ลองใหม่อีกครั้ง";
        this.saveState = "idle";
      }
    },
    reset() {
      this.report = null;
      this.candidate = null;
      this.scannedProfileId = "";
      this.file = null;
      this.fileWarning = "";
      this.saveState = "idle";
      this.saveError = "";
      this.fileName = "";
      this.error = "";
      writeSession(FILE_KEY, null);
    },
  },
};
</script>

<style scoped>
.user-page {
  max-width: 1100px;
  margin: 0 auto;
}

.step-label {
  font-size: 13px;
  font-weight: 600;
  color: #3a3f4b;
}

.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-height: 150px;
  padding: 28px 16px;
  border-radius: 14px;
  border: 1.5px dashed rgba(0, 0, 0, 0.16);
  background: rgba(244, 245, 247, 0.45);
  cursor: pointer;
  transition: border-color 150ms ease, background-color 150ms ease;
}

.dropzone:hover,
.dropzone:focus-visible,
.dropzone--active {
  border-color: #2347c8;
  background: rgba(238, 241, 251, 0.65);
  outline: none;
}

.dropzone--busy {
  cursor: progress;
}

.save-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px 16px;
  padding: 16px 20px;
  border-radius: 14px;
  background: #ffffff;
  border: 1px solid #e3e5ea;
}

.user-error {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fdecec;
  color: #a32020;
  font-size: 13.5px;
}

</style>
