<template>
  <div class="iscan-card pa-5">
    <div class="d-flex align-center justify-space-between mb-3">
      <h3 class="font-weight-bold mb-0" style="font-size: 15px; color: #14161c">ข้อมูลผู้สมัคร</h3>
      <v-btn icon small title="คัดลอกข้อมูลทั้งหมด" @click="copyAll">
        <v-icon small :color="copiedKey === '__all__' ? 'success' : 'grey darken-1'">
          {{ copiedKey === '__all__' ? 'mdi-check' : 'mdi-content-copy' }}
        </v-icon>
      </v-btn>
    </div>

    <div class="d-flex flex-column flex-sm-row align-start" style="gap: 56px">
      <!-- 3x4 Photo Frame -->
      <div
        class="d-flex align-center justify-center flex-shrink-0 overflow-hidden"
        style="width: 112px; aspect-ratio: 3/4; border-radius: 12px; border: 1px solid #eef0f3; background: rgba(0,0,0,0.03)"
      >
        <img
          v-if="form && form.photo"
          :src="form.photo"
          alt="รูปผู้สมัคร"
          style="width: 100%; height: 100%; object-fit: cover"
        />
        <div v-else class="d-flex flex-column align-center" style="gap: 4px; color: #5d6270" title="ยังไม่มีรูปจากเรซูเม่">
          <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="8" r="5" />
            <path d="M20 21a8 8 0 0 0-16 0" />
          </svg>
          <span style="font-size: 11px">ไม่มีรูป</span>
        </div>
      </div>

      <!-- 2-Column 50/50 Candidate Info Grid -->
      <div class="info-grid flex-grow-1" style="width: 100%">
        <div v-for="row in mergedRows" :key="row.label" class="info-pair">
          <span class="info-label">{{ row.label }}</span>
          <span class="info-value">{{ row.value }}</span>
        </div>
      </div>
    </div>

    <!-- Education & Work History (full width below photo) -->
    <div v-if="form || profile || edits" class="mt-5 pt-4" style="border-top: 1px solid #eef0f3">
      <section v-if="profile || edits" class="mb-4">
        <h3 class="font-weight-bold mb-3" style="font-size: 15px; color: #14161c">ประวัติการศึกษา</h3>
        <div class="edu-rows">
          <div v-for="(row, idx) in eduRows" :key="idx" class="edu-row">
            <div class="edu-level">
              <div v-if="idx === 0" class="edu-head">ระดับ</div>
              <div class="edu-val">{{ row.level }}</div>
            </div>
            <div class="edu-left-pair">
              <div>
                <div v-if="idx === 0" class="edu-head">มหาวิทยาลัย</div>
                <div class="edu-val">{{ row.university }}</div>
              </div>
              <div>
                <div v-if="idx === 0" class="edu-head">คณะ/หลักสูตร</div>
                <div class="edu-val">{{ row.faculty }}</div>
              </div>
            </div>
            <div class="edu-right-pair">
              <div>
                <div v-if="idx === 0" class="edu-head">สาขาวิชา</div>
                <div class="edu-val">{{ row.major }}</div>
              </div>
              <div>
                <div v-if="idx === 0" class="edu-head">เกรด</div>
                <div class="edu-val tabular-nums">{{ row.gpax }}</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section
        v-if="form || edits"
        :class="profile || edits ? 'pt-4' : ''"
        :style="profile || edits ? 'border-top: 1px solid #eef0f3' : ''"
      >
        <h3 class="font-weight-bold mb-3" style="font-size: 15px; color: #14161c">ประวัติการทำงาน</h3>
        <p v-if="jobs.length === 0" class="mb-0 text-body-2 font-weight-medium">ไม่พบ</p>
        <div v-else class="work-rows">
          <div v-for="(pair, pIdx) in jobPairs" :key="pIdx" class="edu-row work-row-item">
            <div class="info-label tabular-nums">{{ periodText(pair[0].start, pair[0].end) }}</div>
            <div class="edu-left-pair">
              <div class="info-value">
                <div>{{ pair[0].position || "ไม่ระบุตำแหน่ง" }}</div>
                <div v-if="pair[0].company" style="color: #5d6270; font-weight: 400">{{ pair[0].company }}</div>
              </div>
              <div v-if="pair[1]" class="info-label tabular-nums">
                {{ periodText(pair[1].start, pair[1].end) }}
              </div>
            </div>
            <div v-if="pair[1]" class="info-value">
              <div>{{ pair[1].position || "ไม่ระบุตำแหน่ง" }}</div>
              <div v-if="pair[1].company" style="color: #5d6270; font-weight: 400">{{ pair[1].company }}</div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import {
  educationRows,
  mergeCandidateRows,
  periodText,
} from "@/utils/educationParser";

export default {
  name: "CandidateInfoCard",
  props: {
    info: { type: Array, default: () => [] },
    form: { type: Object, default: null },
    profile: { type: Object, default: null },
    /** What the candidate corrected on the /user page; shown instead of the scan when present. */
    edits: { type: Object, default: null },
  },
  data() {
    return {
      copiedKey: null,
    };
  },
  computed: {
    mergedRows() {
      if (this.edits) {
        return (this.edits.rows || []).map((r) => ({ label: r.label, value: r.value || "ไม่พบ" }));
      }
      return mergeCandidateRows(this.info, this.form);
    },
    eduRows() {
      if (this.edits) {
        return (this.edits.education || []).map((e) => ({
          level: e.level || "ไม่ระบุ",
          university: e.university || "ไม่ระบุ",
          faculty: e.faculty || "ไม่ระบุ",
          major: e.major || "ไม่ระบุ",
          gpax: e.gpax || "ไม่ระบุ",
        }));
      }
      return educationRows(this.profile);
    },
    jobs() {
      if (this.edits) return this.edits.work || [];
      return this.form?.work_history || [];
    },
    jobPairs() {
      const pairs = [];
      for (let i = 0; i < this.jobs.length; i += 2) {
        pairs.push([this.jobs[i], this.jobs[i + 1] || null]);
      }
      return pairs;
    },
  },
  methods: {
    periodText,
    async copyAll() {
      const text = this.mergedRows.map((r) => `${r.label}: ${r.value}`).join("\n");
      try {
        await navigator.clipboard.writeText(text);
        this.copiedKey = "__all__";
        setTimeout(() => {
          if (this.copiedKey === "__all__") this.copiedKey = null;
        }, 1500);
      } catch {
        // clipboard unavailable
      }
    },
  },
};
</script>

<style scoped>
.info-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px 28px;
  font-size: 14px;
}
@media (min-width: 960px) {
  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.info-pair {
  display: grid;
  grid-template-columns: 118px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}
.work-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.work-row-item {
  border-bottom: none !important;
  padding: 4px 0 !important;
}
.info-label {
  color: #5d6270;
}
.info-value {
  color: #14161c;
  font-weight: 500;
  word-break: break-word;
}
.edu-rows {
  display: flex;
  flex-direction: column;
}
.edu-row {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px 12px;
  padding: 10px 0;
  border-bottom: 1px solid rgba(238, 240, 243, 0.7);
  font-size: 14px;
}
.edu-row:first-child {
  padding-top: 0;
}
.edu-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}
@media (min-width: 960px) {
  .edu-row {
    grid-template-columns: 140px minmax(0, 1fr) minmax(0, 1fr);
    gap: 28px;
  }
}
.edu-left-pair {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr);
  gap: 12px 24px;
}
.edu-right-pair {
  display: grid;
  grid-template-columns: 185px auto;
  gap: 12px 24px;
}
.edu-head {
  color: #5d6270;
  margin-bottom: 2px;
}
.edu-val {
  color: #14161c;
  font-weight: 500;
  line-height: 1.55;
  word-break: break-word;
}
</style>
