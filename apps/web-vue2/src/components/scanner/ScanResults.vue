<template>
  <div>
    <div class="screen-only">
      <!-- TOP ROW: HERO CARD + SKILLS CARD SIDE-BY-SIDE -->
      <v-row>
        <v-col cols="12" lg="7">
          <div class="iscan-card pa-6 fill-height d-flex flex-column justify-space-between">
            <div>
              <!-- Header -->
              <div class="d-flex flex-wrap align-start justify-space-between pb-4 mb-4" style="border-bottom: 1px solid #eef0f3; gap: 12px">
                <div>
                  <div class="d-flex align-baseline flex-wrap" style="gap: 8px">
                    <h2 class="font-weight-bold mb-0" style="font-size: 20px; color: #14161c">
                      {{ candidateName }}
                    </h2>
                    <span v-if="candidateAge && candidateAge !== 'ไม่ระบุ'" class="text-body-2" style="color: #5d6270">
                      {{ candidateAge }}
                    </span>
                  </div>
                  <div class="text-body-2 mt-1" style="color: #5d6270">
                    <span v-if="jobTitle" class="font-weight-medium" style="color: #2347c8">{{ jobTitle }}</span>
                    <span v-if="jobTitle && candidateEmail && candidateEmail !== 'ไม่พบ'"> · </span>
                    <span v-if="candidateEmail && candidateEmail !== 'ไม่พบ'">{{ candidateEmail }}</span>
                  </div>
                </div>

                <div class="d-flex align-center no-print" style="gap: 8px">
                  <v-btn
                    v-if="fileUrl"
                    outlined
                    small
                    height="36"
                    class="rounded-lg text-none"
                    @click="previewOpen = true"
                  >
                    <v-icon left small>mdi-eye-outline</v-icon>
                    ดูต้นฉบับ
                  </v-btn>
                  <v-btn
                    outlined
                    small
                    height="36"
                    min-width="36"
                    class="rounded-lg px-2"
                    title="พิมพ์หรือ Export PDF"
                    @click="printReport"
                  >
                    <v-icon small>mdi-printer</v-icon>
                  </v-btn>
                  <v-btn
                    v-if="!readOnly"
                    depressed
                    height="36"
                    class="rounded-lg text-none font-weight-semibold"
                    :color="saveState === 'shortlisted' ? '#e6f4ea' : 'primary'"
                    :disabled="saveState === 'saving' || saveState === 'shortlisted'"
                    @click="handleSave"
                  >
                    <v-icon left small :color="saveState === 'shortlisted' ? '#1e6b34' : 'white'">
                      mdi-bookmark-check-outline
                    </v-icon>
                    <span :style="saveState === 'shortlisted' ? 'color: #1e6b34' : 'color: white'">
                      {{ saveState === 'saving' ? 'กำลังบันทึก…' : saveState === 'shortlisted' ? 'คัดเลือกแล้ว' : 'คัดเลือกผู้สมัคร' }}
                    </span>
                  </v-btn>
                </div>
              </div>

              <!-- Score Ring + Verdict + Bars -->
              <div class="d-flex flex-wrap align-center py-2" style="gap: 28px">
                <v-progress-circular
                  :value="report.score"
                  :size="120"
                  :width="10"
                  :rotate="-90"
                  :color="verdictStyle.color"
                  style="flex-shrink: 0"
                >
                  <div class="text-center">
                    <div class="font-weight-bold tabular-nums" style="font-size: 32px; line-height: 1; color: #14161c">
                      {{ report.score }}
                    </div>
                    <div style="font-size: 12px; color: #5d6270; margin-top: 4px">คะแนน</div>
                  </div>
                </v-progress-circular>

                <div class="flex-grow-1" style="min-width: 240px">
                  <v-chip
                    small
                    label
                    class="font-weight-bold mb-2"
                    :color="verdictStyle.bg"
                    :text-color="verdictStyle.color"
                  >
                    {{ verdictStyle.label }}
                  </v-chip>
                  <p v-if="report.hrDecision && report.hrDecision.summary" class="mb-3" style="font-size: 14.5px; color: #3a3f4b; line-height: 1.55">
                    {{ report.hrDecision.summary }}
                  </p>
                  <div v-for="bar in heroBars" :key="bar.label" class="d-flex align-center mb-2" style="gap: 12px; font-size: 13px">
                    <span style="width: 120px; color: #5d6270">{{ bar.label }}</span>
                    <v-progress-linear
                      :value="bar.value"
                      height="6"
                      rounded
                      color="#14161c"
                      background-color="#e9ecf4"
                      class="flex-grow-1"
                    />
                    <span class="font-weight-bold tabular-nums" style="width: 30px; text-align: right">{{ bar.value }}</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Metadata Strip -->
            <div v-if="report.candidateProfile" class="d-flex flex-wrap pt-4 mt-3" style="border-top: 1px solid #eef0f3; gap: 16px 36px">
              <div>
                <div style="font-size: 12px; color: #5d6270">ประสบการณ์</div>
                <div class="font-weight-bold" style="font-size: 14px">{{ report.candidateProfile.experience_label }}</div>
              </div>
              <div>
                <div style="font-size: 12px; color: #5d6270">ภาษา</div>
                <div class="font-weight-bold" style="font-size: 14px">
                  {{ report.candidateProfile.languages && report.candidateProfile.languages.length ? report.candidateProfile.languages.join(" · ") : "ไม่ระบุ" }}
                </div>
              </div>
              <div>
                <div style="font-size: 12px; color: #5d6270">ลิงก์ผลงาน</div>
                <div class="d-flex align-center" style="gap: 12px; font-size: 14px">
                  <a v-if="report.candidateProfile.github_url" :href="report.candidateProfile.github_url" target="_blank" class="font-weight-medium">GitHub</a>
                  <a v-if="report.candidateProfile.linkedin_url" :href="report.candidateProfile.linkedin_url" target="_blank" class="font-weight-medium">LinkedIn</a>
                  <span v-if="!report.candidateProfile.github_url && !report.candidateProfile.linkedin_url" style="color: #5d6270">—</span>
                </div>
              </div>
            </div>
          </div>
        </v-col>

        <!-- RIGHT: SKILLS CARD -->
        <v-col cols="12" lg="5">
          <div class="iscan-card pa-6 fill-height">
            <h3 class="font-weight-bold mb-4" style="font-size: 20px; color: #14161c">
              ทักษะเปรียบเทียบกับเกณฑ์
            </h3>

            <div v-for="(tier, idx) in skillTiers" :key="tier.title" :class="idx > 0 ? 'pt-3 mt-3' : ''" :style="idx > 0 ? 'border-top: 1px solid #eef0f3' : ''">
              <div class="d-flex justify-space-between align-baseline mb-2">
                <span class="font-weight-bold" style="font-size: 14px">{{ tier.title }}</span>
                <span class="tabular-nums" style="font-size: 12px; color: #5d6270">
                  {{ tier.matched.length }}/{{ tier.matched.length + tier.missing.length }}
                </span>
              </div>
              <div class="d-flex flex-wrap" style="gap: 6px">
                <v-chip
                  v-for="s in tier.matched"
                  :key="`m-${s}`"
                  small
                  label
                  color="#e6f4ea"
                  text-color="#1e6b34"
                  class="font-weight-medium"
                >
                  {{ s }}
                </v-chip>
                <v-chip
                  v-for="s in tier.missing"
                  :key="`x-${s}`"
                  small
                  label
                  :color="tier.critical ? '#fdecec' : '#f4f5f7'"
                  :text-color="tier.critical ? '#b42318' : '#5d6270'"
                  class="font-weight-medium"
                >
                  {{ tier.critical ? `ขาด ${s}` : s }}
                </v-chip>
              </div>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- SEGMENTED TABS -->
      <v-tabs v-model="tab" background-color="transparent" color="primary" class="mt-3 mb-4 no-print">
        <v-tab class="text-none font-weight-semibold">ข้อมูลผู้สมัคร</v-tab>
        <v-tab class="text-none font-weight-semibold">แนวทางสัมภาษณ์ ({{ questions.length }})</v-tab>
        <v-tab class="text-none font-weight-semibold">โครงสร้างเอกสาร ({{ (report.tips || []).length }})</v-tab>
      </v-tabs>

      <v-tabs-items v-model="tab" style="background: transparent">
        <!-- TAB 1: PROFILE + RECOMMENDED JOBS -->
        <v-tab-item>
          <CandidateInfoCard
            :info="cleanInfo"
            :form="report.applicationForm"
            :profile="report.candidateProfile"
          />

          <div v-if="aiJobs.length > 0" class="iscan-card pa-5 mt-4">
            <div class="d-flex justify-space-between align-center mb-3">
              <h3 class="font-weight-bold mb-0" style="font-size: 15px">ตำแหน่งงานอื่นที่เหมาะกับผู้สมัครรายนี้</h3>
              <span v-if="!readOnly" style="font-size: 12px; color: #5d6270">คลิกเพื่อลองเทียบเกณฑ์</span>
            </div>
            <v-row dense>
              <v-col v-for="(job, i) in aiJobs" :key="i" cols="12" sm="6" lg="3">
                <v-card
                  outlined
                  class="pa-3 rounded-xl d-flex align-center justify-space-between"
                  style="background: #f8f9fc; border-color: rgba(0,0,0,0.06); cursor: pointer"
                  @click="$emit('select-recommended-job', job)"
                >
                  <div style="min-width: 0; flex: 1">
                    <div class="text-truncate font-weight-bold" style="font-size: 13.5px">{{ job.position }}</div>
                    <div class="text-truncate" style="font-size: 12px; color: #5d6270">{{ job.must_summary || job.matched_preview }}</div>
                  </div>
                  <v-chip
                    small
                    label
                    class="ml-2 font-weight-bold tabular-nums"
                    :color="Math.round(job.final_score) >= 75 ? '#e6f4ea' : '#eef1fb'"
                    :text-color="Math.round(job.final_score) >= 75 ? '#1e6b34' : '#2347c8'"
                  >
                    {{ Math.round(job.final_score) }}%
                  </v-chip>
                </v-card>
              </v-col>
            </v-row>
          </div>
        </v-tab-item>

        <!-- TAB 2: INTERVIEW GUIDE -->
        <v-tab-item>
          <v-row>
            <v-col cols="12" md="6">
              <div class="iscan-card pa-5 fill-height">
                <h3 class="font-weight-bold mb-3" style="font-size: 15px">จุดแข็งเด่น</h3>
                <ul class="pl-4 mb-0">
                  <li v-for="(s, i) in (report.hrDecision?.strengths || [])" :key="i" class="mb-2 text-body-2">{{ s }}</li>
                </ul>
              </div>
            </v-col>
            <v-col cols="12" md="6">
              <div class="iscan-card pa-5 fill-height">
                <h3 class="font-weight-bold mb-3" style="font-size: 15px">จุดสังเกตที่ควรถามเพิ่ม</h3>
                <ul class="pl-4 mb-0">
                  <li v-for="(f, i) in (report.hrDecision?.red_flags || [])" :key="i" class="mb-2 text-body-2">{{ f }}</li>
                  <li v-if="!(report.hrDecision?.red_flags || []).length" style="color: #1e6b34" class="text-body-2">ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น</li>
                </ul>
              </div>
            </v-col>
          </v-row>

          <div class="iscan-card pa-5 mt-4">
            <h3 class="font-weight-bold mb-3" style="font-size: 15px">คำถามสัมภาษณ์แนะนำ</h3>
            <div v-for="(q, idx) in questions" :key="idx" class="py-3" style="border-top: 1px solid #eef0f3">
              <div class="font-weight-bold text-body-2 mb-1">{{ idx + 1 }}. [{{ q.tag }}] {{ q.question }}</div>
              <div style="font-size: 13px; color: #5d6270">แนวทางฟังคำตอบ: {{ q.hint }}</div>
            </div>
          </div>
        </v-tab-item>

        <!-- TAB 3: ATS STRUCTURE -->
        <v-tab-item>
          <div class="iscan-card pa-5">
            <h3 class="font-weight-bold mb-3" style="font-size: 15px">โครงสร้างเอกสาร ({{ (report.tips || []).length }} รายการ)</h3>
            <div v-for="(t, i) in (report.tips || [])" :key="i" class="py-3" style="border-top: 1px solid #eef0f3">
              <div class="font-weight-bold text-body-2">{{ t.title }}</div>
              <div class="text-body-2 mt-1" style="color: #565B67">{{ t.body }}</div>
            </div>
          </div>
        </v-tab-item>
      </v-tabs-items>

      <!-- FILE PREVIEW DIALOG -->
      <v-dialog v-model="previewOpen" max-width="900">
        <v-card class="rounded-xl">
          <v-card-title class="d-flex justify-space-between">
            <span>{{ filename }}</span>
            <v-btn icon @click="previewOpen = false"><v-icon>mdi-close</v-icon></v-btn>
          </v-card-title>
          <v-card-text style="height: 75vh">
            <iframe v-if="fileUrl" :src="fileUrl" style="width: 100%; height: 100%; border: none" />
          </v-card-text>
        </v-card>
      </v-dialog>
    </div>

    <CandidatePrintReport
      :report="report"
      :candidate-name="candidateName"
      :candidate-age="candidateAge"
      :candidate-email="candidateEmail"
      :job-title="jobTitle"
      :clean-info="cleanInfo"
    />
  </div>
</template>

<script>
import { recommendJobsFromText, saveScanHistory } from "@/services/api";
import { normalizeInfoRows } from "@/utils/educationParser";
import CandidateInfoCard from "./CandidateInfoCard.vue";
import CandidatePrintReport from "./CandidatePrintReport.vue";

const VERDICT_STYLE = {
  strong_match: { bg: "#e6f4ea", color: "#1e6b34", label: "แนะนำสัมภาษณ์" },
  consider: { bg: "#eef1fb", color: "#2347c8", label: "น่าสนใจ" },
  not_recommended: { bg: "#fff1e5", color: "#9a4a06", label: "ยังไม่ตรงเกณฑ์" },
};

export default {
  name: "ScanResults",
  components: { CandidateInfoCard, CandidatePrintReport },
  props: {
    report: { type: Object, required: true },
    filename: { type: String, default: "" },
    jobTitle: { type: String, default: "" },
    fileUrl: { type: String, default: null },
    readOnly: { type: Boolean, default: false },
    initialSaveStatus: { type: String, default: "idle" },
  },
  data() {
    return {
      tab: 0,
      previewOpen: false,
      aiJobs: [],
      saveState: this.initialSaveStatus || "idle",
    };
  },
  computed: {
    cleanInfo() {
      return normalizeInfoRows(this.report?.info || []);
    },
    candidateName() {
      const row = (this.report?.info || []).find((r) => r.label === "ชื่อผู้สมัคร");
      return row?.value || this.filename || "ผู้สมัคร";
    },
    candidateAge() {
      return (this.report?.info || []).find((r) => r.label === "อายุ")?.value || "";
    },
    candidateEmail() {
      return (this.report?.info || []).find((r) => r.label === "อีเมล")?.value || "";
    },
    verdictStyle() {
      const v = this.report?.hrDecision?.verdict;
      if (v && VERDICT_STYLE[v]) return VERDICT_STYLE[v];
      if ((this.report?.score || 0) >= 75) return VERDICT_STYLE.strong_match;
      if ((this.report?.score || 0) >= 55) return VERDICT_STYLE.consider;
      return VERDICT_STYLE.not_recommended;
    },
    heroBars() {
      const d = this.report?.hrDecision;
      const bars = [];
      if (d) {
        const mt = (d.must_have_matched?.length || 0) + (d.must_have_missing?.length || 0);
        if (mt > 0) bars.push({ label: "ทักษะหลัก", value: Math.round((100 * d.must_have_matched.length) / mt) });
        const nt = (d.nice_to_have_matched?.length || 0) + (d.nice_to_have_missing?.length || 0);
        if (nt > 0) bars.push({ label: "ทักษะเสริม", value: Math.round((100 * d.nice_to_have_matched.length) / nt) });
      }
      const s = this.report?.softSkills;
      if (s) {
        const st = (s.matched?.length || 0) + (s.missing?.length || 0);
        if (st > 0) bars.push({ label: "ทักษะการเข้าสังคม", value: Math.round((100 * s.matched.length) / st) });
      }
      return bars;
    },
    skillTiers() {
      const d = this.report?.hrDecision;
      const s = this.report?.softSkills;
      const tiers = [];
      if (d && ((d.must_have_matched?.length || 0) + (d.must_have_missing?.length || 0)) > 0) {
        tiers.push({ title: "ทักษะหลักที่ต้องมี", matched: d.must_have_matched || [], missing: d.must_have_missing || [], critical: true });
      }
      if (d && ((d.nice_to_have_matched?.length || 0) + (d.nice_to_have_missing?.length || 0)) > 0) {
        tiers.push({ title: "ทักษะเสริม", matched: d.nice_to_have_matched || [], missing: d.nice_to_have_missing || [], critical: false });
      }
      if (s && ((s.matched?.length || 0) + (s.missing?.length || 0)) > 0) {
        tiers.push({ title: "ทักษะการเข้าสังคม", matched: s.matched || [], missing: s.missing || [], critical: false });
      }
      return tiers;
    },
    questions() {
      return this.report?.hrDecision?.interview_questions || [];
    },
  },
  watch: {
    "report.extractedText": {
      immediate: true,
      handler(raw) {
        this.loadRecommendations(raw);
      },
    },
    initialSaveStatus(val) {
      this.saveState = val || "idle";
    },
  },
  methods: {
    async loadRecommendations(raw) {
      if (!raw || raw.trim().length < 30) {
        this.aiJobs = [];
        return;
      }
      const res = await recommendJobsFromText(raw, 4, this.jobTitle);
      this.aiJobs = res.available ? res.items : [];
    },
    async handleSave() {
      this.saveState = "saving";
      try {
        await saveScanHistory({
          filename: this.filename,
          job_title: this.jobTitle,
          status: "shortlisted",
          report: this.report,
        });
        this.saveState = "shortlisted";
        this.$emit("saved", "shortlisted");
      } catch {
        this.saveState = "idle";
      }
    },
    printReport() {
      window.print();
    },
  },
};
</script>
