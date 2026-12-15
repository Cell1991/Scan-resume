<template>
  <article class="print-only" style="background: #fff; color: #14161c">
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
            <!-- PAGE 1 HEADER -->
            <header
              style="display: flex; align-items: flex-end; justify-content: space-between; border-bottom: 2px solid #14161c; padding-bottom: 10px; margin-bottom: 16px"
            >
              <div style="display: flex; align-items: center; gap: 10px">
                <svg viewBox="0 0 64 64" width="30" height="30" fill="none" style="flex-shrink: 0" aria-hidden="true">
                  <ellipse cx="26.5" cy="55" rx="1.8" ry="1.15" transform="rotate(-14 26.5 55)" fill="#38A822" />
                  <ellipse cx="20.5" cy="50.5" rx="2.05" ry="1.45" transform="rotate(-24 20.5 50.5)" fill="#38A822" />
                  <ellipse cx="15.2" cy="44.2" rx="2.35" ry="1.85" transform="rotate(-30 15.2 44.2)" fill="#48B824" />
                  <ellipse cx="11.8" cy="36.5" rx="2.65" ry="2.25" transform="rotate(-18 11.8 36.5)" fill="#48B824" />
                  <ellipse cx="11.2" cy="28" rx="2.95" ry="2.65" transform="rotate(-6 11.2 28)" fill="#5FD02D" />
                  <ellipse cx="13.8" cy="19.5" rx="3.25" ry="3.05" transform="rotate(10 13.8 19.5)" fill="#5FD02D" />
                  <ellipse cx="34.5" cy="57" rx="1.8" ry="1.15" transform="rotate(-10 34.5 57)" fill="#38A822" />
                  <ellipse cx="29" cy="53" rx="2.1" ry="1.5" transform="rotate(-18 29 53)" fill="#38A822" />
                  <ellipse cx="24" cy="47.2" rx="2.45" ry="1.95" transform="rotate(-22 24 47.2)" fill="#48B824" />
                  <ellipse cx="20.8" cy="39.8" rx="2.8" ry="2.4" transform="rotate(-12 20.8 39.8)" fill="#48B824" />
                  <ellipse cx="20" cy="31.5" rx="3.15" ry="2.85" transform="rotate(-2 20 31.5)" fill="#5FD02D" />
                  <ellipse cx="21.8" cy="22.5" rx="3.5" ry="3.25" transform="rotate(10 21.8 22.5)" fill="#5FD02D" />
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
                  <h1 style="margin: 2px 0 0; font-size: 18px; font-weight: 700; line-height: 1.2; color: #14161c">
                    แบบสรุปผลการประเมินผู้สมัครงาน
                  </h1>
                </div>
              </div>
              <div style="text-align: right; font-size: 11px; line-height: 1.4; color: #3a3f4b">
                <div v-if="jobTitle" style="font-weight: 700; color: #14161c">
                  ตำแหน่งที่พิจารณา {{ jobTitle }}
                </div>
                <div style="color: #5d6270">วันที่ประเมิน {{ todayThai }}</div>
              </div>
            </header>

            <!-- 1. EXECUTIVE SUMMARY & SCORE -->
            <section
              class="print-avoid-break"
              style="margin-bottom: 18px; border: 1px solid #e3e5ea; border-radius: 8px; background: #fafbfc; padding: 14px"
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
                    <h2 style="margin: 0; font-size: 18px; font-weight: 700; color: #14161c">{{ candidateName }}</h2>
                    <span v-if="candidateAge && candidateAge !== 'ไม่ระบุ'" style="font-size: 12px; color: #5d6270">
                      อายุ {{ candidateAge }}
                    </span>
                    <span
                      :style="`font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px; border: 1px solid ${verdict.borderHex}; background: ${verdict.bg}; color: ${verdict.accent}`"
                    >
                      {{ verdict.label }}
                    </span>
                  </div>

                  <div style="margin-top: 4px; display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 11.5px; color: #3a3f4b">
                    <span v-if="candidateEmail && candidateEmail !== 'ไม่พบ'">อีเมล {{ candidateEmail }}</span>
                    <span v-if="phoneVal && phoneVal !== 'ไม่พบ'">โทร {{ phoneVal }}</span>
                    <span v-if="report.candidateProfile">
                      ประสบการณ์ {{ report.candidateProfile.experience_label }}
                    </span>
                  </div>

                  <p v-if="report.hrDecision && report.hrDecision.summary" style="margin: 8px 0 0; font-size: 12px; line-height: 1.6; color: #14161c">
                    {{ report.hrDecision.summary }}
                  </p>
                </div>

                <!-- Formal Score Box -->
                <div
                  :style="`width: 92px; flex-shrink: 0; text-align: center; background: #fff; border: 2px solid ${verdict.accent}; border-radius: 8px; padding: 8px`"
                >
                  <div style="font-size: 9.5px; font-weight: 600; color: #5d6270; letter-spacing: 0.04em">คะแนนประเมิน</div>
                  <div :style="`font-size: 28px; font-weight: 800; line-height: 1.1; margin-top: 2px; color: ${verdict.accent}`" class="tabular-nums">
                    {{ report.score }}
                  </div>
                  <div style="font-size: 10px; color: #5d6270; margin-top: 2px">เต็ม 100</div>
                </div>
              </div>

              <!-- Sub-metrics Strip -->
              <div
                v-if="heroBars.length > 0"
                style="margin-top: 12px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; border-top: 1px solid #e3e5ea; padding-top: 10px"
              >
                <div v-for="m in heroBars" :key="m.label">
                  <div style="display: flex; justify-content: space-between; align-items: baseline; font-size: 11px">
                    <span style="color: #5d6270">{{ m.label }}</span>
                    <span class="tabular-nums" style="font-weight: 700; color: #14161c">{{ m.value }}%</span>
                  </div>
                  <div style="margin-top: 4px; height: 5px; width: 100%; overflow: hidden; background: #e3e5ea">
                    <div :style="{ width: `${m.value}%`, height: '100%', background: '#14161c' }" />
                  </div>
                </div>
              </div>

              <!-- Languages & Portfolio Links -->
              <div
                v-if="report.candidateProfile"
                style="margin-top: 10px; display: flex; flex-wrap: wrap; gap: 4px 20px; border-top: 1px solid #e3e5ea; padding-top: 8px; font-size: 11px; color: #3a3f4b"
              >
                <span>
                  <strong style="font-weight: 600; color: #14161c">ภาษา</strong>
                  {{
                    report.candidateProfile.languages && report.candidateProfile.languages.length
                      ? report.candidateProfile.languages.join(" · ")
                      : "ไม่ระบุ"
                  }}
                </span>
                <span>
                  <strong style="font-weight: 600; color: #14161c">ลิงก์ผลงาน</strong>
                  {{ portfolioLinks.length ? portfolioLinks.join(" · ") : "—" }}
                </span>
              </div>
            </section>

            <!-- 2. SKILLS ASSESSMENT MATRIX -->
            <section v-if="skillRows.length > 0" class="print-avoid-break" style="margin-bottom: 18px">
              <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700; color: #14161c">
                1. ผลการประเมินทักษะเทียบกับเกณฑ์ตำแหน่ง
              </h3>
              <table style="width: 100%; border-collapse: collapse; font-size: 11px">
                <thead>
                  <tr style="border-bottom: 1px solid #cfd4de; background: #f6f7fa; text-align: left; color: #5d6270">
                    <th style="width: 125px; padding: 6px 10px; font-weight: 600">หมวดทักษะ</th>
                    <th style="padding: 6px 10px; font-weight: 600">ทักษะที่ตรงตามเกณฑ์</th>
                    <th style="width: 34%; padding: 6px 10px; font-weight: 600">ทักษะที่ยังไม่พบ</th>
                    <th style="width: 60px; padding: 6px 10px; text-align: right; font-weight: 600">สัดส่วน</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="sr in skillRows" :key="sr.label" style="border-bottom: 1px solid #eef0f3">
                    <td style="padding: 6px 10px; font-weight: 600; color: #14161c; vertical-align: top">{{ sr.label }}</td>
                    <td style="padding: 6px 10px; color: #1e6b34; font-weight: 500; vertical-align: top">
                      {{ sr.matched.length ? sr.matched.join(", ") : "—" }}
                    </td>
                    <td
                      :style="`padding: 6px 10px; vertical-align: top; color: ${sr.critical && sr.missing.length ? '#b42318' : '#5d6270'}`"
                    >
                      {{ sr.missing.length ? sr.missing.join(", ") : "ครบถ้วน" }}
                    </td>
                    <td class="tabular-nums" style="padding: 6px 10px; text-align: right; font-weight: 700; vertical-align: top">
                      {{ sr.matched.length }}/{{ sr.matched.length + sr.missing.length }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </section>

            <!-- 3. CANDIDATE PERSONAL & APPLICATION DETAILS -->
            <section v-if="profileRows.length > 0" class="print-avoid-break" style="margin-bottom: 14px">
              <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700; color: #14161c">
                2. ข้อมูลผู้สมัครและรายละเอียดการสมัครงาน
              </h3>
              <div style="display: grid; grid-template-columns: repeat(2, 1fr); column-gap: 28px; font-size: 11px">
                <div
                  v-for="r in profileRows"
                  :key="r.label"
                  style="display: grid; grid-template-columns: 105px minmax(0, 1fr); border-bottom: 1px solid #eef0f3; padding: 5px 0"
                >
                  <span style="color: #5d6270">{{ r.label }}</span>
                  <span style="color: #14161c; font-weight: 500; word-break: break-word">{{ r.value }}</span>
                </div>
              </div>
            </section>

            <!-- PAGE 2: EDUCATION, WORK HISTORY, HR DECISION & INTERVIEW GUIDE -->
            <div v-if="hasPage2" class="print-break-before">
              <!-- Compact Page 2 Running Header -->
              <div
                style="margin-bottom: 14px; display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #cfd4de; padding-bottom: 6px; font-size: 10.5px; color: #5d6270"
              >
                <span>
                  <strong style="font-weight: 700; color: #14161c">{{ candidateName }}</strong>
                  {{ jobTitle ? ` · ${jobTitle}` : "" }}
                </span>
                <span>ประวัติการทำงานและแนวทางสัมภาษณ์ (หน้า 2)</span>
              </div>

              <!-- 4. EDUCATION & WORK HISTORY -->
              <section v-if="eduList.length || jobs.length" class="print-avoid-break" style="margin-bottom: 18px">
                <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700; color: #14161c">
                  3. ประวัติการศึกษาและประวัติการทำงาน
                </h3>

                <table v-if="eduList.length" style="width: 100%; border-collapse: collapse; font-size: 11px; margin-bottom: 12px">
                  <thead>
                    <tr style="border-bottom: 1px solid #cfd4de; background: #f6f7fa; text-align: left; color: #5d6270">
                      <th style="width: 86px; padding: 6px 10px; font-weight: 600">ระดับ</th>
                      <th style="padding: 6px 10px; font-weight: 600">มหาวิทยาลัย</th>
                      <th style="padding: 6px 10px; font-weight: 600">คณะ/หลักสูตร</th>
                      <th style="padding: 6px 10px; font-weight: 600">สาขาวิชา</th>
                      <th style="width: 54px; padding: 6px 10px; text-align: right; font-weight: 600">เกรด</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(e, idx) in eduList" :key="idx" style="border-bottom: 1px solid #eef0f3">
                      <td style="padding: 6px 10px; font-weight: 500; vertical-align: top">{{ e.level }}</td>
                      <td style="padding: 6px 10px; font-weight: 500; vertical-align: top">{{ e.university }}</td>
                      <td style="padding: 6px 10px; vertical-align: top">{{ e.faculty }}</td>
                      <td style="padding: 6px 10px; vertical-align: top">{{ e.major }}</td>
                      <td class="tabular-nums" style="padding: 6px 10px; text-align: right; font-weight: 600; vertical-align: top">{{ e.gpax }}</td>
                    </tr>
                  </tbody>
                </table>

                <table v-if="jobs.length" style="width: 100%; border-collapse: collapse; font-size: 11px">
                  <thead>
                    <tr style="border-bottom: 1px solid #cfd4de; background: #f6f7fa; text-align: left; color: #5d6270">
                      <th style="width: 128px; padding: 6px 10px; font-weight: 600">ช่วงเวลา</th>
                      <th style="padding: 6px 10px; font-weight: 600">ตำแหน่งงาน และองค์กร</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(w, i) in jobs" :key="i" style="border-bottom: 1px solid #eef0f3">
                      <td class="tabular-nums" style="padding: 7px 10px; color: #5d6270; vertical-align: top">{{ periodText(w.start, w.end) }}</td>
                      <td style="padding: 7px 10px; vertical-align: top">
                        <div style="font-weight: 600; color: #14161c">
                          {{ w.position || "ไม่ระบุตำแหน่ง" }}
                          <span v-if="w.company" style="font-weight: 400; color: #5d6270"> — {{ w.company }}</span>
                        </div>
                        <ul v-if="w.responsibilities && w.responsibilities.length" style="margin: 4px 0 0; padding-left: 16px; font-size: 10.5px; color: #3a3f4b">
                          <li v-for="(resp, rIdx) in w.responsibilities.slice(0, 2)" :key="rIdx">{{ resp }}</li>
                        </ul>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </section>

              <!-- 5. HR STRENGTHS & CONCERNS -->
              <section v-if="strengths.length || redFlags.length" class="print-avoid-break" style="margin-bottom: 18px">
                <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700; color: #14161c">
                  4. สรุปจุดแข็งและข้อสังเกตประกอบการพิจารณา
                </h3>
                <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; font-size: 11px">
                  <div style="border-radius: 6px; background: #fafbfc; border: 1px solid #eef0f3; padding: 10px 12px">
                    <div style="margin-bottom: 6px; font-weight: 700; color: #1e6b34">จุดแข็งเด่น</div>
                    <ul style="margin: 0; padding-left: 14px; line-height: 1.5; color: #3a3f4b">
                      <li v-for="(s, i) in strengths" :key="i" style="margin-bottom: 3px">{{ s }}</li>
                      <li v-if="strengths.length === 0" style="list-style: none; color: #5d6270">—</li>
                    </ul>
                  </div>
                  <div style="border-radius: 6px; background: #fafbfc; border: 1px solid #eef0f3; padding: 10px 12px">
                    <div style="margin-bottom: 6px; font-weight: 700; color: #9a4a06">จุดสังเกตที่ควรตรวจสอบเพิ่มเติม</div>
                    <ul style="margin: 0; padding-left: 14px; line-height: 1.5; color: #3a3f4b">
                      <li v-for="(flag, i) in redFlags" :key="i" style="margin-bottom: 3px">{{ flag }}</li>
                      <li v-if="redFlags.length === 0" style="list-style: none; color: #1e6b34">ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น</li>
                    </ul>
                  </div>
                </div>
              </section>

              <!-- 6. INTERVIEW GUIDE -->
              <section v-if="questions.length" class="print-avoid-break" style="margin-bottom: 14px">
                <h3 style="margin: 0 0 8px; border-left: 3px solid #14161c; padding-left: 8px; font-size: 12.5px; font-weight: 700; color: #14161c">
                  5. แนวทางคำถามสัมภาษณ์แนะนำ
                </h3>
                <table style="width: 100%; border-collapse: collapse; font-size: 11px">
                  <thead>
                    <tr style="border-bottom: 1px solid #cfd4de; background: #f6f7fa; text-align: left; color: #5d6270">
                      <th style="width: 32px; padding: 6px 8px; text-align: center; font-weight: 600">#</th>
                      <th style="width: 105px; padding: 6px 10px; font-weight: 600">หัวข้อ</th>
                      <th style="padding: 6px 10px; font-weight: 600">คำถามและแนวทางประเมินคำตอบ</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(q, idx) in questions.slice(0, 5)" :key="idx" style="border-bottom: 1px solid #eef0f3">
                      <td class="tabular-nums" style="padding: 7px 8px; text-align: center; font-weight: 600; color: #5d6270; vertical-align: top">
                        {{ idx + 1 }}
                      </td>
                      <td style="padding: 7px 10px; font-weight: 600; color: #14161c; vertical-align: top">{{ q.tag }}</td>
                      <td style="padding: 7px 10px; line-height: 1.5; vertical-align: top">
                        <div style="font-weight: 500; color: #14161c">{{ q.question }}</div>
                        <div v-if="q.hint" style="color: #5d6270; font-size: 10.5px; margin-top: 2px">แนวทางประเมิน: {{ q.hint }}</div>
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
    portfolioLinks() {
      const p = this.report?.candidateProfile;
      if (!p) return [];
      const out = [];
      if (p.github_url) out.push("GitHub");
      if (p.linkedin_url) out.push("LinkedIn");
      if (p.portfolio_urls && p.portfolio_urls.length) out.push("Portfolio");
      return out;
    },
    heroBars() {
      const d = this.report?.hrDecision;
      const s = this.report?.softSkills;
      const h = this.report?.hardSkills;
      const bars = [];
      const mustTotal = d ? (d.must_have_matched?.length || 0) + (d.must_have_missing?.length || 0) : 0;
      if (mustTotal > 0) {
        bars.push({ label: "ทักษะหลัก", value: Math.round((100 * d.must_have_matched.length) / mustTotal) });
      } else if (h) {
        const ht = (h.matched?.length || 0) + (h.missing?.length || 0);
        if (ht > 0) bars.push({ label: "ทักษะหลัก", value: Math.round((100 * h.matched.length) / ht) });
      }
      const niceTotal = d ? (d.nice_to_have_matched?.length || 0) + (d.nice_to_have_missing?.length || 0) : 0;
      if (niceTotal > 0) {
        bars.push({ label: "ทักษะเสริม", value: Math.round((100 * d.nice_to_have_matched.length) / niceTotal) });
      }
      if (s) {
        const st = (s.matched?.length || 0) + (s.missing?.length || 0);
        if (st > 0) bars.push({ label: "ทักษะการเข้าสังคม", value: Math.round((100 * s.matched.length) / st) });
      }
      return bars;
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
    strengths() {
      return this.report?.hrDecision?.strengths || [];
    },
    redFlags() {
      return this.report?.hrDecision?.red_flags || [];
    },
    questions() {
      return this.report?.hrDecision?.interview_questions || [];
    },
    hasPage2() {
      return (
        this.eduList.length > 0 ||
        this.jobs.length > 0 ||
        this.strengths.length > 0 ||
        this.redFlags.length > 0 ||
        this.questions.length > 0
      );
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
