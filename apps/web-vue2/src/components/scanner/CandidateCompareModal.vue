<template>
  <div v-if="open" class="cmp-backdrop" @click="$emit('close')">
    <div
      class="cmp-modal"
      role="dialog"
      aria-modal="true"
      aria-label="เปรียบเทียบผู้สมัคร"
      @click.stop
    >
      <div class="cmp-header">
        <div>
          <h3 class="cmp-title">เปรียบเทียบผู้สมัคร ({{ entries.length }} คน)</h3>
          <div class="cmp-subtitle">เทียบคะแนน ประสบการณ์ เงินเดือน และทักษะหลักข้างกัน</div>
        </div>
        <button
          type="button"
          class="cmp-close"
          aria-label="ปิดหน้าต่างเปรียบเทียบ"
          @click="$emit('close')"
        >
          ×
        </button>
      </div>

      <div class="cmp-body">
        <table class="cmp-table">
          <thead>
            <tr>
              <th class="cmp-row-label">หัวข้อเปรียบเทียบ</th>
              <th v-for="e in entries" :key="e.id" class="cmp-col-head">
                <div class="cmp-cand-name">{{ displayName(e) }}</div>
                <div class="cmp-cand-role">{{ e.jobTitle }}</div>
                <button
                  type="button"
                  class="cmp-view-link"
                  @click="$emit('select-entry', e.id)"
                >
                  เปิดดูโปรไฟล์เต็ม
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td class="cmp-row-label">คะแนนรวม</td>
              <td v-for="e in entries" :key="`sc-${e.id}`">
                <span class="cmp-score tabular-nums" :style="scoreStyle(e)">
                  {{ e.report ? e.report.score : "—" }}
                </span>
                <span class="cmp-verdict">{{ verdictLabel(e) }}</span>
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">ประสบการณ์</td>
              <td v-for="e in entries" :key="`ex-${e.id}`">
                {{ expLabel(e) }}
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">เงินเดือนที่คาดหวัง</td>
              <td v-for="e in entries" :key="`sal-${e.id}`">
                {{ infoField(e, "เงินเดือนที่คาดหวัง") }}
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">การศึกษาสูงสุด</td>
              <td v-for="e in entries" :key="`edu-${e.id}`">
                {{ topEducation(e) }}
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">ภาษา</td>
              <td v-for="e in entries" :key="`lang-${e.id}`">
                {{ languagesText(e) }}
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">ทักษะหลักที่ตรง</td>
              <td v-for="e in entries" :key="`mm-${e.id}`">
                <div class="cmp-chips">
                  <span
                    v-for="sk in mustMatched(e)"
                    :key="sk"
                    class="cmp-chip cmp-chip--ok"
                  >
                    ✓ {{ sk }}
                  </span>
                  <span v-if="!mustMatched(e).length" class="cmp-muted">—</span>
                </div>
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">ทักษะหลักที่ขาด</td>
              <td v-for="e in entries" :key="`mx-${e.id}`">
                <div class="cmp-chips">
                  <span
                    v-for="sk in mustMissing(e)"
                    :key="sk"
                    class="cmp-chip cmp-chip--bad"
                  >
                    {{ sk }}
                  </span>
                  <span v-if="!mustMissing(e).length" class="cmp-ok-text">ครบถ้วน</span>
                </div>
              </td>
            </tr>
            <tr>
              <td class="cmp-row-label">ทักษะเสริมที่ตรง</td>
              <td v-for="e in entries" :key="`nm-${e.id}`">
                <div class="cmp-chips">
                  <span
                    v-for="sk in niceMatched(e)"
                    :key="sk"
                    class="cmp-chip cmp-chip--ok"
                  >
                    ✓ {{ sk }}
                  </span>
                  <span v-if="!niceMatched(e).length" class="cmp-muted">—</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import { educationRows, mergeCandidateRows } from "@/utils/educationParser";
import { candidateDisplayName } from "@/utils/scanner";

const VERDICT_LABEL = {
  strong_match: "แนะนำสัมภาษณ์",
  consider: "น่าสนใจ",
  not_recommended: "ยังไม่ตรงเกณฑ์",
};

export default {
  name: "CandidateCompareModal",
  props: {
    open: { type: Boolean, default: false },
    entries: { type: Array, default: () => [] },
  },
  watch: {
    open(val) {
      if (val) document.addEventListener("keydown", this.onKey);
      else document.removeEventListener("keydown", this.onKey);
    },
  },
  beforeDestroy() {
    document.removeEventListener("keydown", this.onKey);
  },
  methods: {
    onKey(e) {
      if (e.key === "Escape" && this.open) this.$emit("close");
    },
    displayName(entry) {
      return candidateDisplayName(entry);
    },
    scoreStyle(entry) {
      const s = entry?.report?.score ?? 0;
      if (s >= 75) return { background: "#e6f4ea", color: "#1e6b34" };
      if (s >= 55) return { background: "#eef1fb", color: "#2347c8" };
      return { background: "#fff1e5", color: "#9a4a06" };
    },
    verdictLabel(entry) {
      const v = entry?.report?.hrDecision?.verdict;
      if (v && VERDICT_LABEL[v]) return VERDICT_LABEL[v];
      const s = entry?.report?.score ?? 0;
      if (s >= 75) return VERDICT_LABEL.strong_match;
      if (s >= 55) return VERDICT_LABEL.consider;
      return VERDICT_LABEL.not_recommended;
    },
    expLabel(entry) {
      return entry?.report?.candidateProfile?.experience_label || "ไม่ระบุ";
    },
    infoField(entry, label) {
      const rows = mergeCandidateRows(
        entry?.report?.info || [],
        entry?.report?.applicationForm
      );
      const found = rows.find((r) => r.label === label);
      return found && found.value ? found.value : "ไม่ระบุ";
    },
    topEducation(entry) {
      const rows = educationRows(entry?.report?.candidateProfile);
      if (!rows.length) return "ไม่ระบุ";
      const first = rows[0];
      return [first.level, first.university, first.major].filter((v) => v && v !== "—").join(" · ");
    },
    languagesText(entry) {
      const langs = entry?.report?.candidateProfile?.languages || [];
      return langs.length ? langs.join(" · ") : "ไม่ระบุ";
    },
    mustMatched(entry) {
      return entry?.report?.hrDecision?.must_have_matched || [];
    },
    mustMissing(entry) {
      return entry?.report?.hrDecision?.must_have_missing || [];
    },
    niceMatched(entry) {
      return entry?.report?.hrDecision?.nice_to_have_matched || [];
    },
  },
};
</script>

<style scoped>
.cmp-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1300;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(15, 23, 42, 0.36);
}

.cmp-modal {
  width: 100%;
  max-width: 1120px;
  max-height: 88vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 24px 64px -12px rgba(15, 23, 42, 0.28);
}

.cmp-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid #eef0f3;
}

.cmp-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: #14161c;
}

.cmp-subtitle {
  font-size: 12.5px;
  color: #5d6270;
  margin-top: 2px;
}

.cmp-close {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: none;
  background: #f4f5f7;
  color: #3a3f4b;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}

.cmp-close:hover {
  background: #e7e9ef;
}

.cmp-body {
  overflow: auto;
  padding: 0 20px 20px;
}

.cmp-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.cmp-table th,
.cmp-table td {
  padding: 12px 14px;
  border-bottom: 1px solid #eef0f3;
  vertical-align: top;
  text-align: left;
}

.cmp-row-label {
  width: 165px;
  color: #5d6270;
  font-weight: 600;
  background: #fafbfd;
  position: sticky;
  left: 0;
}

.cmp-col-head {
  min-width: 210px;
  background: #ffffff;
}

.cmp-cand-name {
  font-size: 14.5px;
  font-weight: 700;
  color: #14161c;
}

.cmp-cand-role {
  font-size: 12px;
  font-weight: 500;
  color: #2347c8;
  margin-top: 2px;
}

.cmp-view-link {
  margin-top: 6px;
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12px;
  font-weight: 600;
  color: #5d6270;
  cursor: pointer;
  text-decoration: underline;
}

.cmp-view-link:hover {
  color: #2347c8;
}

.cmp-score {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 700;
  margin-right: 8px;
}

.cmp-verdict {
  font-size: 12.5px;
  font-weight: 600;
  color: #3a3f4b;
}

.cmp-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.cmp-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
}

.cmp-chip--ok {
  background: #e6f4ea;
  color: #1e6b34;
}

.cmp-chip--bad {
  background: #fdecec;
  color: #b42318;
}

.cmp-ok-text {
  color: #1e6b34;
  font-weight: 600;
  font-size: 12.5px;
}

.cmp-muted {
  color: #5d6270;
}
</style>
