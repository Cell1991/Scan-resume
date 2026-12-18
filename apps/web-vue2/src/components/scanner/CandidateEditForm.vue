<template>
  <div class="iscan-card pa-5">
    <h3 class="font-weight-bold mb-3" style="font-size: 15px; color: #14161c">ข้อมูลผู้สมัคร</h3>

    <div class="d-flex flex-column flex-sm-row align-start" style="gap: 40px">
      <div class="photo-frame flex-shrink-0">
        <img v-if="form && form.photo" :src="form.photo" alt="รูปผู้สมัคร" />
        <div v-else class="d-flex flex-column align-center" style="gap: 4px; color: #5d6270">
          <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.25"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="8" r="5" />
            <path d="M20 21a8 8 0 0 0-16 0" />
          </svg>
          <span style="font-size: 11px">ไม่มีรูป</span>
        </div>
      </div>

      <div class="info-grid flex-grow-1" style="width: 100%">
        <label v-for="(row, i) in value.rows" :key="row.label" class="field">
          <span class="field-label">{{ row.label }}</span>
          <BirthDatePicker
            v-if="row.label === DOB_LABEL"
            v-model="value.rows[i].value"
            :min="minDob"
            :max="maxDob"
            @change="syncAge"
          />
          <CustomSelect
            v-else-if="SELECT_FIELDS[row.label]"
            v-model="value.rows[i].value"
            :options="selectOptions(row.label, row.value)"
            :disabled="row.label === MILITARY_LABEL && isFemale"
            :placeholder="`เลือก${row.label}`"
            :aria-label="row.label"
            size="sm"
          />
          <input
            v-else
            v-model="value.rows[i].value"
            class="field-input"
            :placeholder="`ไม่พบ ${row.label}`" type="text" :title="value.rows[i].value" />
        </label>
      </div>
    </div>

    <section class="mt-5 pt-4" style="border-top: 1px solid #eef0f3">
      <div class="section-head">
        <h3 class="font-weight-bold mb-0" style="font-size: 15px; color: #14161c">ประวัติการศึกษา</h3>
        <button type="button" class="nx-btn nx-btn-ghost add-btn" @click="addEducation">+ เพิ่มการศึกษา</button>
      </div>
      <p v-if="value.education.length === 0" class="empty">ไม่พบ กด "เพิ่มการศึกษา" เพื่อกรอกเอง</p>
      <div v-for="(edu, i) in value.education" :key="`edu-${i}`" class="entry">
        <div class="entry-grid entry-grid--edu">
          <label class="field-stack">
            <span class="field-label">ระดับ</span>
            <input v-model="edu.level" class="field-input" placeholder="เช่น ปริญญาตรี" type="text" :title="edu.level" />
          </label>
          <label class="field-stack">
            <span class="field-label">มหาวิทยาลัย</span>
            <input v-model="edu.university" class="field-input" type="text" :title="edu.university" />
          </label>
          <label class="field-stack">
            <span class="field-label">คณะ/หลักสูตร</span>
            <input v-model="edu.faculty" class="field-input" type="text" :title="edu.faculty" />
          </label>
          <label class="field-stack">
            <span class="field-label">สาขาวิชา</span>
            <input v-model="edu.major" class="field-input" type="text" :title="edu.major" />
          </label>
          <label class="field-stack">
            <span class="field-label">เกรด</span>
            <input v-model="edu.gpax" class="field-input tabular-nums" placeholder="เช่น 3.25" type="text" :title="edu.gpax" />
          </label>
        </div>
        <button type="button" class="remove-btn" :aria-label="`ลบการศึกษาลำดับที่ ${i + 1}`" @click="value.education.splice(i, 1)">
          ลบ
        </button>
      </div>
    </section>

    <section class="mt-5 pt-4" style="border-top: 1px solid #eef0f3">
      <div class="section-head">
        <h3 class="font-weight-bold mb-0" style="font-size: 15px; color: #14161c">ประวัติการทำงาน</h3>
        <button type="button" class="nx-btn nx-btn-ghost add-btn" @click="addJob">+ เพิ่มงาน</button>
      </div>
      <p v-if="value.work.length === 0" class="empty">ไม่พบ กด "เพิ่มงาน" เพื่อกรอกเอง</p>
      <div v-for="(job, i) in value.work" :key="`job-${i}`" class="entry">
        <div class="entry-grid entry-grid--work">
          <label class="field-stack">
            <span class="field-label">ตำแหน่ง</span>
            <input v-model="job.position" class="field-input" type="text" :title="job.position" />
          </label>
          <label class="field-stack">
            <span class="field-label">บริษัท</span>
            <input v-model="job.company" class="field-input" type="text" :title="job.company" />
          </label>
          <label class="field-stack">
            <span class="field-label">เริ่ม</span>
            <input v-model="job.start" class="field-input tabular-nums" placeholder="เช่น 06/2021" type="text" :title="job.start" />
          </label>
          <label class="field-stack">
            <span class="field-label">สิ้นสุด</span>
            <input v-model="job.end" class="field-input tabular-nums" placeholder="เช่น ปัจจุบัน" type="text" :title="job.end" />
          </label>
        </div>
        <button type="button" class="remove-btn" :aria-label="`ลบงานลำดับที่ ${i + 1}`" @click="value.work.splice(i, 1)">
          ลบ
        </button>
      </div>
    </section>
  </div>
</template>

<script>
import BirthDatePicker from "@/components/ui/BirthDatePicker.vue";
import CustomSelect from "@/components/ui/CustomSelect.vue";
import { educationRows, mergeCandidateRows } from "@/utils/educationParser";

export const DOB_LABEL = "วันเกิด";
export const GENDER_LABEL = "เพศ";
export const MILITARY_LABEL = "การเกณฑ์ทหาร";
/**
 * Fields picked from a list. The leading values are what the scanner itself produces
 * (application_form._normalize_gender / _normalize_military). Not "ไม่ระบุ": it counts as missing.
 */
export const SELECT_FIELDS = {
  [GENDER_LABEL]: ["ชาย", "หญิง", "ไม่ประสงค์ระบุ"],
  [MILITARY_LABEL]: [
    "ผ่านการเกณฑ์ทหารแล้ว",
    "ได้รับการยกเว้น (เรียน ร.ด.)",
    "ได้รับการยกเว้น",
    "ได้รับการผ่อนผัน",
    "อยู่ระหว่างรับราชการทหาร",
    "ยังไม่ได้เกณฑ์ทหาร",
    "ไม่ต้องเกณฑ์ทหาร (เพศหญิง)",
  ],
};
export const FEMALE_MILITARY = "ไม่ต้องเกณฑ์ทหาร (เพศหญิง)";

/**
 * Military status must agree with gender: women get FEMALE_MILITARY only,
 * men can never have it. Mutates the rows and returns them.
 */
export function enforceMilitaryByGender(rows) {
  const gender = rows.find((r) => r.label === GENDER_LABEL)?.value;
  const military = rows.find((r) => r.label === MILITARY_LABEL);
  if (!military) return rows;
  if (gender === "หญิง") military.value = FEMALE_MILITARY;
  else if (gender === "ชาย" && military.value === FEMALE_MILITARY) military.value = "";
  return rows;
}
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const toIso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** Whole years from an ISO birth date to today, or null. */
export function ageFromIso(iso) {
  if (!ISO_DATE_RE.test(iso || "")) return null;
  const [y, m, d] = iso.split("-").map(Number);
  const now = new Date();
  let age = now.getFullYear() - y;
  if (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d)) age -= 1;
  return age >= 0 && age < 120 ? age : null;
}

const MISSING = new Set(["", "-", "ไม่พบ", "ไม่ระบุ", "ไม่ระบุตำแหน่ง", "ไม่ระบุชื่อ"]);
const clean = (v) => {
  const s = v == null ? "" : String(v).trim();
  return MISSING.has(s) ? "" : s;
};

/** Editable copy of what the scan read; parents keep it with v-model. */
export function buildEditableCandidate({ info, form, profile }) {
  const hasEdu = Boolean(profile && ((profile.education_entries || []).length || profile.university || profile.faculty || profile.education));
  const rows = mergeCandidateRows(info, form).map((r) => ({ label: r.label, value: clean(r.value) }));
  // The date field needs an ISO date; a year-only birth date cannot be shown, so it starts empty
  const dobIso = ISO_DATE_RE.test(form?.date_of_birth || "") ? form.date_of_birth : "";
  const dobRow = rows.find((r) => r.label === DOB_LABEL);
  if (dobRow) {
    dobRow.value = dobIso;
  } else {
    const ageIdx = rows.findIndex((r) => r.label === "อายุ");
    rows.splice(ageIdx === -1 ? 1 : ageIdx + 1, 0, { label: DOB_LABEL, value: dobIso });
  }
  if (!rows.some((r) => r.label === GENDER_LABEL)) {
    const after = rows.findIndex((r) => r.label === DOB_LABEL);
    rows.splice(after + 1, 0, { label: GENDER_LABEL, value: "" });
  }
  if (!rows.some((r) => r.label === MILITARY_LABEL)) {
    const after = ["สถานภาพ", "สัญชาติ", "เพศ", DOB_LABEL].map((l) => rows.findIndex((r) => r.label === l)).find((i) => i !== -1);
    rows.splice(after === undefined ? rows.length : after + 1, 0, { label: MILITARY_LABEL, value: "" });
  }
  enforceMilitaryByGender(rows);
  return {
    rows,
    education: hasEdu
      ? educationRows(profile).map((e) => ({
          level: clean(e.level),
          university: clean(e.university),
          faculty: clean(e.faculty),
          major: clean(e.major),
          gpax: clean(e.gpax),
        }))
      : [],
    work: (form?.work_history || []).map((j) => ({
      position: clean(j.position),
      company: clean(j.company),
      start: clean(j.start),
      end: clean(j.end),
    })),
  };
}

export default {
  name: "CandidateEditForm",
  components: { BirthDatePicker, CustomSelect },
  props: {
    value: { type: Object, required: true },
    form: { type: Object, default: null },
  },
  data() {
    const today = new Date();
    return {
      DOB_LABEL,
      SELECT_FIELDS,
      MILITARY_LABEL,
      minDob: "1940-01-01",
      maxDob: toIso(new Date(today.getFullYear() - 15, today.getMonth(), today.getDate())),
    };
  },
  computed: {
    genderValue() {
      return this.value.rows.find((r) => r.label === GENDER_LABEL)?.value || "";
    },
    isFemale() {
      return this.genderValue === "หญิง";
    },
  },
  watch: {
    genderValue() {
      enforceMilitaryByGender(this.value.rows);
    },
  },
  methods: {
    /** The field's list; a value read from the resume that is not in it stays selectable. */
    selectOptions(label, current) {
      let values = SELECT_FIELDS[label] || [];
      if (label === MILITARY_LABEL) {
        if (this.isFemale) values = [FEMALE_MILITARY];
        else if (this.genderValue === "ชาย") values = values.filter((v) => v !== FEMALE_MILITARY);
      }
      const opts = values.map((v) => ({ value: v, label: v }));
      if (current && !values.includes(current)) opts.unshift({ value: current, label: current });
      return opts;
    },
    /** Picking a birth date fills in the age. */
    syncAge(iso) {
      const age = ageFromIso(iso);
      const ageRow = this.value.rows.find((r) => r.label === "อายุ");
      if (ageRow && age !== null) ageRow.value = `${age} ปี`;
    },
    addEducation() {
      this.value.education.push({ level: "", university: "", faculty: "", major: "", gpax: "" });
    },
    addJob() {
      this.value.work.push({ position: "", company: "", start: "", end: "" });
    },
  },
};
</script>

<style scoped>
.photo-frame {
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  width: 112px;
  aspect-ratio: 3 / 4;
  border-radius: 12px;
  border: 1px solid #eef0f3;
  background: rgba(0, 0, 0, 0.03);
}
.photo-frame img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.info-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px 28px;
}
@media (min-width: 960px) {
  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.field {
  display: grid;
  grid-template-columns: 118px minmax(0, 1fr);
  gap: 14px;
  align-items: center;
}
.field-stack {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.field-label {
  font-size: 13.5px;
  color: #5d6270;
}
.field-input {
  width: 100%;
  min-width: 0;
  height: 36px;
  padding: 0 10px;
  /* Long values end in "…" until the field is focused, then scroll normally */
  text-overflow: ellipsis;
  white-space: nowrap;
  overflow: hidden;
  font-family: inherit;
  border-radius: 8px;
  border: 1px solid #dfe2e8;
  background: #ffffff;
  font-size: 14px;
  font-weight: 500;
  color: #14161c;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}
/* Match the dropdown to the text fields around it */
.field ::v-deep .cs-trigger {
  height: 36px;
  border-color: #dfe2e8;
  font-size: 14px;
}
.field ::v-deep .cs-option {
  font-size: 13.5px;
}
.field-input::placeholder {
  color: #a3a8b3;
  font-weight: 400;
}
.field-input:hover {
  border-color: #c5cad4;
}
.field-input:focus {
  outline: none;
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.add-btn {
  height: 32px;
  padding: 0 10px;
  font-size: 13px;
}
.empty {
  margin: 0;
  font-size: 13.5px;
  color: #5d6270;
}
.entry {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(238, 240, 243, 0.9);
}
.entry:last-child {
  border-bottom: none;
}
.entry-grid {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px 14px;
  min-width: 0;
}
@media (min-width: 720px) {
  .entry-grid--edu {
    grid-template-columns: 1fr 1.6fr 1.3fr 1.3fr 0.6fr;
  }
  .entry-grid--work {
    grid-template-columns: 1.4fr 1.4fr 0.8fr 0.8fr;
  }
}
.remove-btn {
  flex-shrink: 0;
  height: 36px;
  padding: 0 10px;
  border-radius: 8px;
  border: none;
  background: transparent;
  font-size: 13px;
  color: #a32020;
  cursor: pointer;
}
.remove-btn:hover {
  background: #fdecec;
}
</style>
