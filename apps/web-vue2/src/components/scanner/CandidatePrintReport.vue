<template>
  <article class="print-only" style="display: none; background: #fff; color: #14161c">
    <table style="width: 100%; border-collapse: collapse">
      <thead>
        <tr>
          <td style="height: 11mm"></td>
        </tr>
      </thead>
      <tfoot>
        <tr>
          <td style="height: 11mm"></td>
        </tr>
      </tfoot>
      <tbody>
        <tr>
          <td style="padding: 0 15mm; vertical-align: top">
            <!-- HEADER -->
            <header
              style="display: flex; align-items: flex-end; justify-content: space-between; border-bottom: 2px solid #14161c; padding-bottom: 10px; margin-bottom: 16px"
            >
              <div style="display: flex; align-items: center; gap: 10px">
                <svg viewBox="0 0 64 64" width="30" height="30" fill="none" aria-hidden="true">
                  <ellipse cx="26.5" cy="55" rx="1.8" ry="1.15" transform="rotate(-14 26.5 55)" fill="#38A822" />
                  <ellipse cx="15.2" cy="44.2" rx="2.35" ry="1.85" transform="rotate(-30 15.2 44.2)" fill="#48B824" />
                  <ellipse cx="13.8" cy="19.5" rx="3.25" ry="3.05" transform="rotate(10 13.8 19.5)" fill="#5FD02D" />
                  <ellipse cx="26.5" cy="13.5" rx="3.9" ry="3.65" transform="rotate(20 26.5 13.5)" fill="#5FD02D" />
                  <path
                    d="M36 21H33.5C31.84 21 30.5 22.34 30.5 24V27M50 21H52.5C54.16 21 55.5 22.34 55.5 24V27M36 45H33.5C31.84 45 30.5 43.66 30.5 42V39M50 45H52.5C54.16 45 55.5 43.66 55.5 42V39"
                    stroke="#5A6068"
                    stroke-width="3"
                    stroke-linecap="round"
                  />
                  <rect x="28.5" y="31.8" width="29" height="2.5" rx="1.25" fill="#48B824" />
                </svg>
                <div>
                  <div style="font-size: 9.5px; font-weight: 700; letter-spacing: 0.12em; color: #5d6270; text-transform: uppercase">
                    <span style="color: #38A822">i</span>Scan · Candidate Assessment Report
                  </div>
                  <h1 style="margin: 2px 0 0; font-size: 18px; font-weight: 700; color: #14161c">
                    แบบสรุปผลการประเมินผู้สมัครงาน
                  </h1>
                </div>
              </div>
              <div style="text-align: right; font-size: 11px; color: #3a3f4b">
                <div v-if="jobTitle" style="font-weight: 700; color: #14161c">
                  ตำแหน่งที่พิจารณา {{ jobTitle }}
                </div>
                <div style="color: #5d6270">วันที่ประเมิน {{ todayThai }}</div>
              </div>
            </header>

            <!-- HERO SUMMARY -->
            <section
              class="print-avoid-break"
              style="margin-bottom: 16px; border: 1px solid #e3e5ea; border-radius: 8px; background: #fafbfc; padding: 14px"
            >
              <div style="display: flex; align-items: flex-start; justify-content: space-between; gap: 16px">
                <img
                  v-if="report.applicationForm && report.applicationForm.photo"
                  :src="report.applicationForm.photo"
                  alt="รูปผู้สมัคร"
                  style="width: 66px; aspect-ratio: 3/4; border-radius: 6px; border: 1px solid #cfd4de; object-fit: cover; flex-shrink: 0"
                />
                <div style="flex: 1; min-width: 0">
                  <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 8px">
                    <h2 style="margin: 0; font-size: 18px; font-weight: 700">{{ candidateName }}</h2>
                    <span v-if="candidateAge && candidateAge !== 'ไม่ระบุ'" style="font-size: 12px; color: #5d6270">
                      อายุ {{ candidateAge }}
                    </span>
                    <span
                      :style="`font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px; border: 1px solid ${verdict.borderHex}; background: ${verdict.bg}; color: ${verdict.accent}`"
                    >
                      {{ verdict.label }}
                    </span>
                  </div>
                  <div style="margin-top: 4px; font-size: 11.5px; color: #3a3f4b">
                    <span v-if="candidateEmail && candidateEmail !== 'ไม่พบ'">อีเมล {{ candidateEmail }} · </span>
                    <span v-if="phoneVal && phoneVal !== 'ไม่พบ'">โทร {{ phoneVal }} · </span>
                    <span v-if="report.candidateProfile">ประสบการณ์ {{ report.candidateProfile.experience_label }}</span>
                  </div>
                  <p v-if="report.hrDecision && report.hrDecision.summary" style="margin: 8px 0 0; font-size: 12px; line-height: 1.55">
                    {{ report.hrDecision.summary }}
                  </p>
                </div>

                <div
                  :style="`width: 90px; flex-shrink: 0; text-align: center; background: #fff; border: 2px solid ${verdict.accent}; border-radius: 8px; padding: 8px`"
                >
                  <div style="font-size: 9.5px; font-weight: 600; color: #5d6270">คะแนนประเมิน</div>
                  <div :style="`font-size: 28px; font-weight: 800; line-height: 1.1; color: ${verdict.accent}`">
                    {{ report.score }}
                  </div>
                  <div style="font-size: 10px; color: #5d6270">เต็ม 100</div>
                </div>
              </div>
            </section>

            <!-- SKILLS MATRIX -->
            <section v-if="skillRows.length > 0" class="print-avoid-break" style="margin-bottom: 16px">
              <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700">
                ทักษะเปรียบเทียบกับเกณฑ์
              </h3>
              <table style="width: 100%; border-collapse: collapse; border: 1px solid #cfd4de; font-size: 11px">
                <thead>
                  <tr style="background: #f1f3f7; text-align: left">
                    <th style="width: 135px; border: 1px solid #cfd4de; padding: 6px 8px">หมวดทักษะ</th>
                    <th style="border: 1px solid #cfd4de; padding: 6px 8px">ทักษะที่ตรงตามเกณฑ์</th>
                    <th style="width: 34%; border: 1px solid #cfd4de; padding: 6px 8px">ทักษะที่ยังไม่พบ</th>
                    <th style="width: 58px; border: 1px solid #cfd4de; padding: 6px; text-align: center">สัดส่วน</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="sr in skillRows" :key="sr.label">
                    <td style="border: 1px solid #cfd4de; background: #f8f9fc; padding: 6px 8px; font-weight: 600">{{ sr.label }}</td>
                    <td style="border: 1px solid #cfd4de; padding: 6px 8px; color: #1e6b34; font-weight: 500">
                      {{ sr.matched.length ? sr.matched.join(", ") : "—" }}
                    </td>
                    <td
                      :style="`border: 1px solid #cfd4de; padding: 6px 8px; color: ${sr.critical && sr.missing.length ? '#b42318' : '#5d6270'}`"
                    >
                      {{ sr.missing.length ? sr.missing.join(", ") : "ครบถ้วน" }}
                    </td>
                    <td style="border: 1px solid #cfd4de; padding: 6px; text-align: center; font-weight: 700">
                      {{ sr.matched.length }}/{{ sr.matched.length + sr.missing.length }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </section>

            <!-- PERSONAL INFO -->
            <section v-if="profileRows.length > 0" class="print-avoid-break" style="margin-bottom: 14px">
              <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700">
                ข้อมูลผู้สมัครและรายละเอียดการสมัครงาน
              </h3>
              <div style="display: grid; grid-template-columns: repeat(2, 1fr); border-top: 1px solid #cfd4de; border-left: 1px solid #cfd4de; font-size: 11px">
                <div
                  v-for="r in profileRows"
                  :key="r.label"
                  style="display: grid; grid-template-columns: 105px 1fr; border-right: 1px solid #cfd4de; border-bottom: 1px solid #cfd4de"
                >
                  <span style="background: #f8f9fc; padding: 5px 8px; color: #5d6270; font-weight: 500">{{ r.label }}</span>
                  <span style="padding: 5px 8px; color: #14161c; font-weight: 500; word-break: break-word">{{ r.value }}</span>
                </div>
              </div>
            </section>

            <!-- PAGE 2 -->
            <div v-if="eduList.length || jobs.length || questions.length" class="print-break-before">
              <section v-if="eduList.length || jobs.length" class="print-avoid-break" style="margin-bottom: 16px">
                <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700">
                  ประวัติการศึกษาและประวัติการทำงาน
                </h3>
                <table v-if="eduList.length" style="width: 100%; border-collapse: collapse; border: 1px solid #cfd4de; font-size: 11px; margin-bottom: 12px">
                  <thead>
                    <tr style="background: #f1f3f7; text-align: left">
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px">ระดับ</th>
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px">มหาวิทยาลัย</th>
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px">คณะ/หลักสูตร</th>
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px">สาขาวิชา</th>
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px; text-align: right">เกรด</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(e, idx) in eduList" :key="idx">
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">{{ e.level }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">{{ e.university }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">{{ e.faculty }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">{{ e.major }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px; text-align: right; font-weight: 600">{{ e.gpax }}</td>
                    </tr>
                  </tbody>
                </table>

                <table v-if="jobs.length" style="width: 100%; border-collapse: collapse; border: 1px solid #cfd4de; font-size: 11px">
                  <thead>
                    <tr style="background: #f1f3f7; text-align: left">
                      <th style="width: 128px; border: 1px solid #cfd4de; padding: 6px 8px">ช่วงเวลา</th>
                      <th style="border: 1px solid #cfd4de; padding: 6px 8px">ตำแหน่งงาน และองค์กร</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(w, i) in jobs" :key="i">
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px; color: #5d6270">{{ periodText(w.start, w.end) }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">
                        <strong>{{ w.position || "ไม่ระบุตำแหน่ง" }}</strong>
                        <span v-if="w.company" style="color: #5d6270"> — {{ w.company }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </section>

              <section v-if="questions.length" class="print-avoid-break" style="margin-bottom: 14px">
                <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700">
                  แนวทางคำถามสัมภาษณ์แนะนำ
                </h3>
                <table style="width: 100%; border-collapse: collapse; border: 1px solid #cfd4de; font-size: 11px">
                  <tbody>
                    <tr v-for="(q, idx) in questions.slice(0, 5)" :key="idx">
                      <td style="width: 30px; border: 1px solid #cfd4de; padding: 6px; text-align: center; font-weight: 600">{{ idx + 1 }}</td>
                      <td style="width: 110px; border: 1px solid #cfd4de; padding: 6px 8px; font-weight: 600">{{ q.tag }}</td>
                      <td style="border: 1px solid #cfd4de; padding: 6px 8px">
                        <div style="font-weight: 500">{{ q.question }}</div>
                        <div v-if="q.hint" style="color: #5d6270; font-size: 10.5px">แนวทางประเมิน: {{ q.hint }}</div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </section>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </article>
</template>

<script>
import {
  educationRows,
  mergeCandidateRows,
  periodText,
} from "@/utils/educationParser";

const VERDICT_MAP = {
  strong_match: { accent: "#1e6b34", bg: "#e6f4ea", borderHex: "#b7dfc2", label: "แนะนำสัมภาษณ์" },
  consider: { accent: "#2347c8", bg: "#eef1fb", borderHex: "#c7d2f5", label: "น่าสนใจ" },
  not_recommended: { accent: "#9a4a06", bg: "#fff1e5", borderHex: "#f3cfa9", label: "ยังไม่ตรงเกณฑ์" },
};

export default {
  name: "CandidatePrintReport",
  props: {
    report: { type: Object, required: true },
    candidateName: { type: String, default: "ผู้สมัคร" },
    candidateAge: { type: String, default: "" },
    candidateEmail: { type: String, default: "" },
    jobTitle: { type: String, default: "" },
    cleanInfo: { type: Array, default: () => [] },
  },
  computed: {
    verdict() {
      const v = this.report?.hrDecision?.verdict;
      if (v && VERDICT_MAP[v]) return VERDICT_MAP[v];
      if ((this.report?.score || 0) >= 75) return VERDICT_MAP.strong_match;
      if ((this.report?.score || 0) >= 55) return VERDICT_MAP.consider;
      return VERDICT_MAP.not_recommended;
    },
    todayThai() {
      return new Intl.DateTimeFormat("th-TH", {
        day: "2-digit",
        month: "long",
        year: "numeric",
      }).format(new Date());
    },
    phoneVal() {
      return this.cleanInfo.find((r) => r.label === "เบอร์โทรศัพท์")?.value || "";
    },
    profileRows() {
      return mergeCandidateRows(this.cleanInfo, this.report?.applicationForm).filter(
        (r) =>
          r.label !== "ความยาวเอกสาร" &&
          r.label !== "ชื่อ-นามสกุล" &&
          r.value &&
          r.value !== "ไม่พบ" &&
          r.value !== "ไม่ระบุ"
      );
    },
    eduList() {
      return educationRows(this.report?.candidateProfile);
    },
    jobs() {
      return this.report?.applicationForm?.work_history || [];
    },
    questions() {
      return this.report?.hrDecision?.interview_questions || [];
    },
    skillRows() {
      const d = this.report?.hrDecision;
      const s = this.report?.softSkills;
      const out = [];
      if (d && (d.must_have_matched?.length || d.must_have_missing?.length)) {
        out.push({
          label: "ทักษะหลักที่ต้องมี",
          matched: d.must_have_matched || [],
          missing: d.must_have_missing || [],
          critical: true,
        });
      }
      if (d && (d.nice_to_have_matched?.length || d.nice_to_have_missing?.length)) {
        out.push({
          label: "ทักษะเสริม",
          matched: d.nice_to_have_matched || [],
          missing: d.nice_to_have_missing || [],
          critical: false,
        });
      }
      if (s && (s.matched?.length || s.missing?.length)) {
        out.push({
          label: "ทักษะการเข้าสังคม",
          matched: s.matched || [],
          missing: s.missing || [],
          critical: false,
        });
      }
      return out;
    },
  },
  methods: {
    periodText,
  },
};
</script>
