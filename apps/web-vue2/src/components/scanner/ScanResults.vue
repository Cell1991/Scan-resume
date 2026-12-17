<template>
  <div>
    <div class="screen-only screen-stack">
      <!-- 1. DECISION HERO + SKILLS SIDE-BY-SIDE (matching Next.js) -->
      <div class="hero-skills-grid">
      <!-- HERO CARD -->
      <div class="iscan-card pa-6 d-flex flex-column justify-space-between" style="gap: 20px">
        <div
          class="d-flex flex-wrap align-center justify-space-between pb-4"
          style="border-bottom: 1px solid #eef0f3; gap: 12px"
        >
          <div style="min-width: 0">
            <div class="d-flex flex-wrap align-baseline" style="gap: 8px">
              <h2 class="mb-0 font-weight-bold" style="font-size: 20px; letter-spacing: -0.015em; color: #14161c">
                {{ candidateName }}
              </h2>
              <span v-if="candidateAge && candidateAge !== 'ไม่ระบุ'" style="font-size: 14px; font-weight: 500; color: #5d6270">
                {{ candidateAge }}
              </span>
            </div>
            <div class="d-flex flex-wrap align-center mt-1" style="gap: 8px; font-size: 13.5px; color: #5d6270">
              <span v-if="jobTitle" style="font-weight: 500; color: #2347c8">{{ jobTitle }}</span>
              <span v-if="jobTitle && candidateEmail && candidateEmail !== 'ไม่พบ'" aria-hidden="true">·</span>
              <span v-if="candidateEmail && candidateEmail !== 'ไม่พบ'">{{ candidateEmail }}</span>
            </div>
          </div>

          <div class="no-print d-flex flex-wrap align-center" style="gap: 8px">
            <button v-if="fileUrl" type="button" class="nx-btn" @click="previewOpen = true">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                <circle cx="12" cy="12" r="3" />
              </svg>
              ดูต้นฉบับ
            </button>

            <button
              type="button"
              class="nx-btn"
              title="สร้างและแก้ไขข้อความติดต่อผู้สมัคร"
              @click="inviteOpen = true"
            >
              <svg viewBox="0 0 24 24" width="14.5" height="14.5" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              </svg>
              ข้อความนัดสัมภาษณ์
            </button>

            <button
              type="button"
              class="nx-btn"
              style="width: 36px; padding: 0"
              title="พิมพ์หรือบันทึกเป็นไฟล์ PDF"
              aria-label="พิมพ์หรือบันทึกเป็นไฟล์ PDF"
              @click="printReport"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <polyline points="6 9 6 2 18 2 18 9" />
                <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
                <rect x="6" y="14" width="12" height="8" />
              </svg>
            </button>

            <button
              v-if="!readOnly"
              type="button"
              class="nx-btn"
              :class="saveState === 'shortlisted' ? 'nx-btn-ok' : 'nx-btn-primary'"
              style="padding: 0 16px"
              :disabled="saveState === 'saving' || saveState === 'shortlisted'"
              @click="handleSave"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />
                <polyline points="9 10 11 12 15 8" />
              </svg>
              {{
                saveState === "saving"
                  ? "กำลังบันทึก…"
                  : saveState === "shortlisted"
                  ? "คัดเลือกแล้ว"
                  : "คัดเลือกผู้สมัคร"
              }}
            </button>
          </div>
        </div>

        <!-- Duplicate Candidate Alert (from MongoDB history) -->
        <div
          v-if="!readOnly && duplicateMatch"
          class="no-print history-notice"
        >
          <div class="history-notice-main">
            <span class="history-notice-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="9" />
                <polyline points="12 7 12 12 15.5 14" />
              </svg>
            </span>
            <span class="history-notice-title">พบประวัติผู้สมัครรายนี้ในระบบแล้ว</span>
            <span class="history-notice-sep" aria-hidden="true">·</span>
            <span class="history-notice-job">{{ duplicateMatch.job_title || duplicateMatch.filename }}</span>
            <span
              class="history-status-pill"
              :class="`is-${duplicateMatch.status || 'new'}`"
            >
              {{ duplicateStatusLabel }}
            </span>
            <span v-if="duplicateMatch.notes" class="history-notice-note">
              “{{ duplicateMatch.notes }}”
            </span>
          </div>
          <router-link to="/history" class="history-notice-link">
            <span>ดูในประวัติ</span>
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <line x1="5" y1="12" x2="19" y2="12" />
              <polyline points="13 6 19 12 13 18" />
            </svg>
          </router-link>
        </div>

        <!-- Score Ring + Verdict + Summary + 3 Bars -->
        <div class="hero-score-row py-1">
          <div class="score-ring-wrap">
            <svg width="124" height="124" viewBox="0 0 124 124" role="img" :aria-label="`คะแนนรวม ${report.score} จาก 100`">
              <!-- Soft tinted center disk -->
              <circle cx="62" cy="62" r="45" :fill="verdictStyle.ringBg" />
              <!-- Clean minimal track -->
              <circle cx="62" cy="62" r="52" fill="none" stroke="#edf0f5" stroke-width="6" />
              <!-- Crisp Progress Arc -->
              <circle
                cx="62"
                cy="62"
                r="52"
                fill="none"
                :stroke="verdictStyle.ringColor"
                stroke-width="6"
                stroke-linecap="round"
                :stroke-dasharray="ringCirc"
                :stroke-dashoffset="ringCirc * (1 - (report.score || 0) / 100)"
                :style="{ opacity: (report.score || 0) > 0 ? 1 : 0 }"
                transform="rotate(-90 62 62)"
                class="score-ring-progress"
              />
            </svg>
            <div class="score-ring-center">
              <span class="tabular-nums font-weight-bold" style="font-size: 32px; line-height: 1; letter-spacing: -0.025em; color: #14161c">
                {{ report.score }}
              </span>
              <span style="margin-top: 3px; font-size: 11px; font-weight: 500; color: #6b7280">คะแนน</span>
            </div>
          </div>

          <div class="d-flex flex-column flex-grow-1" style="min-width: 0; gap: 12px">
            <div>
              <span
                class="verdict-pill"
                :style="{ backgroundColor: verdictStyle.bg, color: verdictStyle.color }"
              >
                {{ verdictStyle.label }}
              </span>
            </div>

            <p v-if="report.hrDecision && report.hrDecision.summary" class="mb-0" style="font-size: 15px; line-height: 1.6; color: #3a3f4b">
              {{ report.hrDecision.summary }}
            </p>

            <div class="hero-bars-grid">
              <div
                v-for="bar in heroBars"
                :key="bar.label"
                class="hero-bar-row"
              >
                <span style="color: #5d6270; white-space: nowrap">{{ bar.label }}</span>
                <div class="hero-bar-track">
                  <div class="hero-bar-fill" :style="{ width: `${bar.value}%` }" />
                </div>
                <span class="text-right font-weight-bold tabular-nums" style="color: #14161c">{{ bar.value }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Quiet Metadata Strip -->
        <div
          v-if="report.candidateProfile"
          class="d-flex flex-column flex-sm-row flex-wrap pt-4"
          style="border-top: 1px solid #eef0f3; gap: 12px 40px"
        >
          <div style="min-width: 0">
            <div style="font-size: 12px; color: #5d6270">ประสบการณ์</div>
            <div class="font-weight-bold mt-1" style="font-size: 14px; color: #14161c">
              {{ report.candidateProfile.experience_label }}
            </div>
            <div v-if="seniorityLabel" style="font-size: 12px; color: #5d6270">{{ seniorityLabel }}</div>
          </div>

          <div style="min-width: 0">
            <div style="font-size: 12px; color: #5d6270">ภาษา</div>
            <div class="font-weight-bold mt-1" style="font-size: 14px; color: #14161c">
              {{
                report.candidateProfile.languages && report.candidateProfile.languages.length
                  ? report.candidateProfile.languages.join(" · ")
                  : "ไม่ระบุ"
              }}
            </div>
          </div>

          <div style="min-width: 0">
            <div style="font-size: 12px; color: #5d6270">ลิงก์ผลงาน</div>
            <div v-if="hasLinks" class="d-flex flex-wrap align-center mt-1" style="gap: 6px 14px">
              <a
                v-if="report.candidateProfile.github_url"
                :href="report.candidateProfile.github_url"
                target="_blank"
                rel="noopener noreferrer"
                class="meta-link"
              >
                GitHub
                <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                  <polyline points="15 3 21 3 21 9" />
                  <line x1="10" y1="14" x2="21" y2="3" />
                </svg>
              </a>
              <a
                v-if="report.candidateProfile.linkedin_url"
                :href="report.candidateProfile.linkedin_url"
                target="_blank"
                rel="noopener noreferrer"
                class="meta-link"
              >
                LinkedIn
                <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                  <polyline points="15 3 21 3 21 9" />
                  <line x1="10" y1="14" x2="21" y2="3" />
                </svg>
              </a>
              <a
                v-for="url in (report.candidateProfile.portfolio_urls || []).slice(0, 1)"
                :key="url"
                :href="url"
                target="_blank"
                rel="noopener noreferrer"
                class="meta-link"
              >
                เว็บไซต์ผลงาน
                <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                  <polyline points="15 3 21 3 21 9" />
                  <line x1="10" y1="14" x2="21" y2="3" />
                </svg>
              </a>
            </div>
            <div v-else class="mt-1" style="font-size: 14px; color: #5d6270">—</div>
          </div>
        </div>
      </div>

      <!-- SKILLS CARD (TOP-RIGHT SIDE-BY-SIDE WITH HERO) -->
      <div class="iscan-card pa-6 d-flex flex-column" style="gap: 16px">
        <h3 class="mb-0 font-weight-bold" style="font-size: 19px; letter-spacing: -0.015em; color: #14161c">
          ทักษะเปรียบเทียบกับเกณฑ์
        </h3>

        <div v-if="skillTiers.length === 0" style="font-size: 13.5px; color: #5d6270">
          ยังไม่ได้กำหนดเกณฑ์ทักษะ
        </div>

        <div v-else class="d-flex flex-column" style="gap: 16px">
          <div
            v-for="(tier, idx) in skillTiers"
            :key="tier.title"
            :style="idx > 0 ? 'border-top: 1px solid #eef0f3; padding-top: 14px' : ''"
          >
            <div class="d-flex justify-space-between align-baseline mb-2">
              <span class="font-weight-bold" style="font-size: 13.5px; color: #14161c">
                {{ tier.title }}
              </span>
              <span class="tabular-nums" style="font-size: 12px; color: #5d6270">
                {{ tier.matched.length }}/{{ tier.matched.length + tier.missing.length }}
              </span>
            </div>

            <div class="d-flex flex-wrap" style="gap: 6px">
              <button
                v-for="s in tier.matched"
                :key="`m-${s}`"
                type="button"
                class="skill-chip skill-chip--ok"
                :class="{ 'skill-chip--selected': selectedSkill === s }"
                @click="toggleSkill(s)"
              >
                ✓ {{ s }}
              </button>
              <span
                v-for="s in tier.missing"
                :key="`x-${s}`"
                class="skill-chip"
                :class="tier.critical ? 'skill-chip--bad' : 'skill-chip--neutral'"
              >
                {{ tier.critical ? `ขาด ${s}` : s }}
              </span>
            </div>
          </div>

          <div v-if="activeEvidence" class="evidence-box">
            <div class="d-flex align-center justify-space-between mb-1">
              <span style="font-size: 12px; font-weight: 600; color: #2347c8">
                หลักฐาน “{{ activeEvidence.skill }}”
              </span>
              <button
                type="button"
                aria-label="ปิดข้อความอ้างอิง"
                style="border: none; background: transparent; cursor: pointer; color: #2347c8"
                @click="selectedSkill = null"
              >
                ×
              </button>
            </div>
            <div
              v-for="(sn, sIdx) in activeEvidence.snippets"
              :key="sIdx"
              class="mt-1 pa-2 rounded-lg"
              style="background: #ffffff; font-size: 12.5px; color: #3a3f4b"
            >
              “{{ sn }}”
            </div>
          </div>
        </div>
      </div>
      </div>

      <!-- SEGMENTED TABS -->
      <div class="no-print">
        <div role="tablist" aria-label="หมวดผลประเมิน" class="nx-tabs">
          <button
            type="button"
            role="tab"
            :aria-selected="tab === 0 ? 'true' : 'false'"
            class="nx-tab"
            :class="{ 'nx-tab--active': tab === 0 }"
            @click="tab = 0"
          >
            ข้อมูลผู้สมัคร
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="tab === 1 ? 'true' : 'false'"
            class="nx-tab"
            :class="{ 'nx-tab--active': tab === 1 }"
            @click="tab = 1"
          >
            แนวทางสัมภาษณ์
            <span v-if="questions.length > 0" class="tabular-nums" style="font-size: 12px; opacity: 0.7">
              {{ questions.length }}
            </span>
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="tab === 2 ? 'true' : 'false'"
            class="nx-tab"
            :class="{ 'nx-tab--active': tab === 2 }"
            @click="tab = 2"
          >
            โครงสร้างเอกสาร
            <span v-if="(report.tips || []).length > 0" class="tabular-nums" style="font-size: 12px; opacity: 0.7">
              {{ (report.tips || []).length }}
            </span>
          </button>
        </div>
      </div>

      <!-- TAB 1: FULL-WIDTH CANDIDATE INFO + RECOMMENDED JOBS -->
      <div v-if="tab === 0" class="d-flex flex-column" style="gap: 16px">
        <CandidateInfoCard
          :info="cleanInfo"
          :form="report.applicationForm"
          :profile="report.candidateProfile"
        />

        <!-- Recommended Jobs -->
        <div v-if="aiJobs.length > 0" class="iscan-card pa-5 d-flex flex-column" style="gap: 12px">
          <div class="d-flex flex-wrap align-center justify-space-between" style="gap: 8px">
            <h3 class="mb-0 font-weight-bold" style="font-size: 15px; color: #14161c">
              ตำแหน่งงานอื่นที่เหมาะกับผู้สมัครรายนี้
            </h3>
            <span v-if="!readOnly" style="font-size: 12px; color: #5d6270">คลิกเพื่อลองเทียบเกณฑ์</span>
          </div>

          <div class="rec-jobs-grid">
            <button
              v-for="(job, i) in aiJobs"
              :key="`${job.job_id}-${i}`"
              type="button"
              class="rec-job-card"
              :title="`ประเมินผู้สมัครในตำแหน่ง ${job.position}`"
              @click="$emit('select-recommended-job', job)"
            >
              <div style="min-width: 0; flex: 1; text-align: left">
                <div class="text-truncate font-weight-bold" style="font-size: 13.5px; color: #14161c">
                  {{ job.position }}
                </div>
                <div class="text-truncate mt-1" style="font-size: 12px; color: #5d6270">
                  {{ [job.must_summary, job.matched_preview].filter(Boolean).join(" · ") || "ตรงกับทักษะหลักของผู้สมัคร" }}
                </div>
              </div>
              <span
                class="tabular-nums font-weight-bold"
                style="flex-shrink: 0; border-radius: 8px; padding: 4px 10px; font-size: 12px"
                :style="
                  Math.round(job.final_score) >= 75
                    ? 'background: #e6f4ea; color: #1e6b34'
                    : 'background: #eef1fb; color: #2347c8'
                "
              >
                {{ Math.round(job.final_score) }}%
              </span>
            </button>
          </div>
        </div>
      </div>

      <!-- TAB 2: INTERVIEW GUIDE -->
      <div v-else-if="tab === 1" class="d-flex flex-column" style="gap: 16px">
        <div class="overview-two-col">
          <div class="iscan-card pa-5">
            <h3 class="mb-3 font-weight-bold" style="font-size: 15px; color: #14161c">จุดแข็งเด่น</h3>
            <ul class="pl-4 mb-0" style="font-size: 14px; line-height: 1.65; color: #3a3f4b">
              <li v-for="(s, i) in (report.hrDecision?.strengths || [])" :key="i" class="mb-2">{{ s }}</li>
              <li v-if="!(report.hrDecision?.strengths || []).length" style="color: #5d6270; list-style: none">—</li>
            </ul>
          </div>
          <div class="iscan-card pa-5">
            <h3 class="mb-3 font-weight-bold" style="font-size: 15px; color: #14161c">จุดสังเกตที่ควรถามเพิ่ม</h3>
            <ul class="pl-4 mb-0" style="font-size: 14px; line-height: 1.65; color: #3a3f4b">
              <li v-for="(f, i) in (report.hrDecision?.red_flags || [])" :key="i" class="mb-2">{{ f }}</li>
              <li v-if="!(report.hrDecision?.red_flags || []).length" style="color: #1e6b34; list-style: none">
                ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น
              </li>
            </ul>
          </div>
        </div>

        <div class="iscan-card pa-5">
          <h3 class="mb-3 font-weight-bold" style="font-size: 15px; color: #14161c">คำถามสัมภาษณ์แนะนำ</h3>
          <div v-if="questions.length === 0" style="font-size: 14px; color: #5d6270">—</div>
          <div
            v-for="(q, idx) in questions"
            :key="idx"
            class="py-3"
            :style="idx > 0 ? 'border-top: 1px solid #eef0f3' : ''"
          >
            <div class="d-flex flex-wrap align-center mb-1" style="gap: 8px; font-size: 12px; color: #5d6270">
              <span class="font-weight-bold tabular-nums" style="color: #14161c">#{{ idx + 1 }}</span>
              <span class="font-weight-medium" style="color: #2347c8">{{ q.tag }}</span>
              <span>· {{ q.topic }}</span>
            </div>
            <div style="font-size: 15px; font-weight: 500; line-height: 1.65; color: #14161c">{{ q.question }}</div>
            <div v-if="q.hint" class="mt-1" style="font-size: 13px; color: #5d6270">แนวทางฟังคำตอบ — {{ q.hint }}</div>
          </div>
        </div>
      </div>

      <!-- TAB 3: ATS STRUCTURE -->
      <div v-else class="iscan-card pa-5">
        <h3 class="mb-3 font-weight-bold" style="font-size: 15px; color: #14161c">
          โครงสร้างเอกสาร ({{ (report.tips || []).length }} รายการ)
        </h3>
        <div v-if="!(report.tips || []).length" style="font-size: 14px; color: #1e6b34">
          โครงสร้างเอกสารผ่านเกณฑ์มาตรฐานเรียบร้อยดี
        </div>
        <div
          v-for="(t, i) in (report.tips || [])"
          :key="i"
          class="py-3"
          :style="i > 0 ? 'border-top: 1px solid #eef0f3' : ''"
        >
          <div class="font-weight-bold" style="font-size: 14px; color: #14161c">{{ t.title }}</div>
          <div class="mt-1" style="font-size: 13.5px; color: #5d6270; line-height: 1.6">{{ t.body }}</div>
        </div>
      </div>

      <!-- FREE-FLOATING DRAGGABLE & RESIZABLE FILE PREVIEW -->
      <ResumePreviewWindow
        :open="previewOpen"
        :file-url="fileUrl || ''"
        :filename="filename"
        @close="previewOpen = false"
      />
    </div>

    <CandidatePrintReport
      :report="report"
      :candidate-name="candidateName"
      :candidate-age="candidateAge"
      :candidate-email="candidateEmail"
      :job-title="jobTitle"
      :clean-info="cleanInfo"
    />

    <InviteMessageModal
      :open="inviteOpen"
      :candidate-name="candidateName"
      :candidate-email="candidateEmail"
      :job-title="jobTitle"
      @close="inviteOpen = false"
    />
  </div>
</template>

<script>
import { listScanHistory, recommendJobsFromText, saveScanHistory } from "@/services/api";
import { normalizeInfoRows } from "@/utils/educationParser";
import { buildHeroBars, buildSkillTiers, getVerdictMeta } from "@/utils/scanner";
import CandidateInfoCard from "./CandidateInfoCard.vue";
import CandidatePrintReport from "./CandidatePrintReport.vue";
import InviteMessageModal from "./InviteMessageModal.vue";
import ResumePreviewWindow from "./ResumePreviewWindow.vue";

const SENIORITY_TH = {
  Senior: "ระดับอาวุโส",
  "Mid-Level": "ระดับกลาง",
  Junior: "ระดับเริ่มต้น",
};

export default {
  name: "ScanResults",
  components: { CandidateInfoCard, CandidatePrintReport, InviteMessageModal, ResumePreviewWindow },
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
      inviteOpen: false,
      selectedSkill: null,
      aiJobs: [],
      duplicateMatch: null,
      saveState: this.initialSaveStatus || "idle",
      ringCirc: 2 * Math.PI * 52,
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
    seniorityLabel() {
      const s = this.report?.candidateProfile?.seniority_level;
      return s ? SENIORITY_TH[s] || s : "";
    },
    hasLinks() {
      const p = this.report?.candidateProfile;
      return Boolean(p && (p.github_url || p.linkedin_url || (p.portfolio_urls && p.portfolio_urls.length > 0)));
    },
    verdictStyle() {
      return getVerdictMeta(this.report);
    },
    heroBars() {
      return buildHeroBars(this.report);
    },
    skillTiers() {
      return buildSkillTiers(this.report);
    },
    activeEvidence() {
      if (!this.selectedSkill) return null;
      const ev = this.report?.hrDecision?.skill_evidence || [];
      return ev.find((x) => x.skill.toLowerCase() === this.selectedSkill.toLowerCase()) || null;
    },
    questions() {
      return this.report?.hrDecision?.interview_questions || [];
    },
    duplicateStatusLabel() {
      const map = {
        new: "รอตรวจ",
        shortlisted: "คัดเลือกแล้ว",
        interview: "นัดสัมภาษณ์",
        rejected: "ไม่ผ่าน",
      };
      return map[this.duplicateMatch?.status] || "รอตรวจ";
    },
  },
  watch: {
    "report.extractedText": {
      immediate: true,
      handler(raw) {
        this.selectedSkill = null;
        this.loadRecommendations(raw);
        if (!this.readOnly) this.checkDuplicate();
      },
    },
    initialSaveStatus(val) {
      this.saveState = val || "idle";
    },
  },
  methods: {
    toggleSkill(s) {
      this.selectedSkill = this.selectedSkill === s ? null : s;
    },
    async loadRecommendations(raw) {
      if (!raw || raw.trim().length < 30) {
        this.aiJobs = [];
        return;
      }
      const res = await recommendJobsFromText(raw, 4, this.jobTitle);
      this.aiJobs = res.available ? res.items : [];
    },
    async checkDuplicate() {
      this.duplicateMatch = null;
      const email = (this.candidateEmail || "").trim().toLowerCase();
      const name = (this.candidateName || "").trim().toLowerCase();
      const q = email && email !== "ไม่พบ" ? email : name;
      if (!q || q === "ผู้สมัคร") return;
      try {
        const rows = await listScanHistory({ q, limit: 5 });
        const hit = (rows || []).find((r) => {
          const rEmail = (r.email || "").trim().toLowerCase();
          const rName = (r.candidate_name || "").trim().toLowerCase();
          if (email && email !== "ไม่พบ" && rEmail) return rEmail === email;
          return name && rName === name;
        });
        this.duplicateMatch = hit || null;
      } catch {
        this.duplicateMatch = null;
      }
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

<style scoped>
.screen-stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.hero-score-row {
  display: grid;
  grid-template-columns: 1fr;
  gap: 20px;
  align-items: center;
}

@media (min-width: 560px) {
  .hero-score-row {
    grid-template-columns: 124px minmax(0, 1fr);
    gap: 28px;
  }
}

.score-ring-wrap {
  position: relative;
  width: 124px;
  height: 124px;
  flex-shrink: 0;
}

.score-ring-progress {
  transition: stroke-dashoffset 220ms cubic-bezier(0.22, 1, 0.36, 1), stroke 180ms ease, opacity 180ms ease;
}

.score-ring-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.verdict-pill {
  display: inline-flex;
  align-items: center;
  border-radius: 9999px;
  padding: 4px 12px;
  font-size: 12px;
  font-weight: 600;
}

.hero-bars-grid {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr) 36px;
  row-gap: 8px;
  column-gap: 14px;
  align-items: center;
  padding-right: 12px;
  font-size: 13px;
}

.hero-bar-row {
  display: contents;
}

.hero-bar-track {
  height: 6px;
  overflow: hidden;
  border-radius: 9999px;
  background: #e9ecf4;
}

.hero-bar-fill {
  height: 100%;
  border-radius: 9999px;
  background: rgba(20, 22, 28, 0.85);
  transition: width 500ms cubic-bezier(0.16, 1, 0.3, 1);
}

.meta-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
  font-size: 14px;
  font-weight: 500;
  color: #2347c8;
  text-decoration: none;
}

.meta-link:hover {
  text-decoration: underline;
}

.hero-skills-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
  align-items: stretch;
}

@media (min-width: 1200px) {
  .hero-skills-grid {
    grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.85fr);
  }
}

.overview-two-col {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
}

@media (min-width: 768px) {
  .overview-two-col {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.skill-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 8px;
  padding: 4px 10px;
  font-size: 12.5px;
  font-weight: 500;
  border: 1px solid transparent;
}

.skill-chip--ok {
  background: #e6f4ea;
  color: #1e6b34;
  cursor: pointer;
}

.skill-chip--ok:hover {
  border-color: rgba(30, 107, 52, 0.3);
}

.skill-chip--selected {
  border-color: #2347c8 !important;
  box-shadow: 0 0 0 2px rgba(35, 71, 200, 0.16);
}

.skill-chip--bad {
  background: #fdecec;
  color: #b42318;
}

.skill-chip--neutral {
  background: #f4f5f7;
  color: #5d6270;
}

.evidence-box {
  border-radius: 12px;
  background: #f4f7ff;
  padding: 12px;
  border: 1px solid rgba(35, 71, 200, 0.2);
}

.rec-jobs-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

@media (min-width: 640px) {
  .rec-jobs-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.rec-job-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(244, 245, 247, 0.6);
  border: 1px solid rgba(0, 0, 0, 0.04);
  cursor: pointer;
  transition: background-color 150ms ease, border-color 150ms ease;
}

.rec-job-card:hover {
  background: #edf2ff;
  border-color: rgba(35, 71, 200, 0.35);
}

.history-notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  padding: 10px 14px;
  border-radius: 12px;
  background: #f8f9fc;
  border: 1px solid #e6e9f0;
  font-size: 13px;
  color: #4b5563;
}

.history-notice-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  min-width: 0;
}

.history-notice-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  flex-shrink: 0;
}

.history-notice-title {
  font-weight: 600;
  color: #14161c;
}

.history-notice-sep {
  color: #cbd5e1;
}

.history-notice-job {
  color: #5d6270;
}

.history-status-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 9999px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.5;
  background: #edf0f5;
  color: #475569;
}

.history-status-pill.is-shortlisted {
  background: #ecfdf5;
  color: #047857;
}

.history-status-pill.is-interview {
  background: #eef2ff;
  color: #2347c8;
}

.history-status-pill.is-rejected {
  background: #fef2f2;
  color: #b91c1c;
}

.history-notice-note {
  color: #64748b;
  font-size: 12.5px;
}

.history-notice-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 12.5px;
  font-weight: 600;
  color: #2347c8;
  text-decoration: none;
  transition: background-color 150ms ease, transform 150ms ease;
}

.history-notice-link:hover {
  background: #eef2ff;
}

.history-notice-link:hover svg {
  transform: translateX(2px);
}

.history-notice-link svg {
  transition: transform 150ms ease;
}
</style>
