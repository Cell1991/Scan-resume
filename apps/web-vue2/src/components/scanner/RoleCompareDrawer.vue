<template>
  <div>
    <transition name="drawer-fade">
      <div v-if="open" class="drawer-backdrop" @click="$emit('close')" />
    </transition>
    <transition name="drawer-slide">
      <aside
        v-if="open"
        class="compare-drawer"
        role="dialog"
        aria-modal="true"
        :aria-label="`เทียบผู้สมัครกับตำแหน่ง ${altTitle}`"
      >
        <div class="drawer-top">
          <span style="font-size: 13px; color: #5d6270">เทียบกับตำแหน่งอื่น</span>
          <button type="button" class="drawer-close" aria-label="ปิดการเทียบตำแหน่ง" @click="$emit('close')">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        <div class="d-flex flex-column" style="gap: 16px">
          <!-- Side-by-side summary: current position vs the chosen one -->
          <div class="iscan-card pa-4 d-flex flex-column" style="gap: 14px">
            <div class="compare-grid">
              <div class="compare-col">
                <span class="compare-kicker">ตำแหน่งปัจจุบัน</span>
                <span class="compare-title text-truncate" :title="currentTitle">{{ currentTitle }}</span>
                <div class="d-flex align-center" style="gap: 8px">
                  <span class="compare-score tabular-nums" :style="scorePillStyle(currentScore)">{{ currentScore }}</span>
                  <span class="compare-verdict" :style="{ color: currentVerdict.color }">{{ currentVerdict.label }}</span>
                </div>
              </div>
              <div class="compare-vs" aria-hidden="true">เทียบ</div>
              <div class="compare-col compare-col--alt">
                <span class="compare-kicker">ตำแหน่งที่เลือก</span>
                <span class="compare-title text-truncate" :title="altTitle">{{ altTitle }}</span>
                <div v-if="altReport" class="d-flex align-center" style="gap: 8px">
                  <span class="compare-score tabular-nums" :style="scorePillStyle(altScore)">{{ altScore }}</span>
                  <span class="compare-verdict" :style="{ color: altVerdict.color }">{{ altVerdict.label }}</span>
                  <span v-if="scoreDiff !== 0" class="compare-diff" :class="scoreDiff > 0 ? 'compare-diff--up' : 'compare-diff--down'">
                    {{ scoreDiff > 0 ? "+" : "" }}{{ scoreDiff }}
                  </span>
                </div>
                <span v-else-if="loading" style="font-size: 13px; color: #5d6270">กำลังประเมิน…</span>
              </div>
            </div>

            <table v-if="altReport" class="compare-table">
              <thead>
                <tr>
                  <th scope="col"></th>
                  <th scope="col">ตำแหน่งปัจจุบัน</th>
                  <th scope="col">ตำแหน่งที่เลือก</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in compareRows" :key="row.label">
                  <th scope="row">{{ row.label }}</th>
                  <td>{{ row.current }}</td>
                  <td>{{ row.alt }}</td>
                </tr>
              </tbody>
            </table>

            <div class="d-flex flex-wrap align-center justify-space-between" style="gap: 10px">
              <span v-if="allowApply" style="font-size: 12.5px; color: #5d6270">
                เป็นการเทียบดูเท่านั้น ตำแหน่งของผู้สมัครยังเป็น {{ currentTitle }} จนกว่าจะกดใช้ตำแหน่งนี้
              </span>
              <span v-else style="font-size: 12.5px; color: #5d6270">
                เป็นการเทียบดูเท่านั้น ใบสมัครยังอยู่ในตำแหน่ง {{ currentTitle }} เหมือนเดิม
              </span>
              <button
                v-if="allowApply"
                type="button"
                class="nx-btn nx-btn-primary"
                style="height: 38px; font-size: 13.5px"
                :disabled="!altReport || !profile"
                @click="$emit('apply', profile)"
              >
                ใช้ตำแหน่งนี้แทน
              </button>
            </div>
          </div>

          <div v-if="error" class="compare-error" role="alert">
            {{ error }}
            <button type="button" class="nx-btn" style="height: 32px; font-size: 12.5px" @click="evaluate">ลองใหม่</button>
          </div>
          <div v-else-if="loading" class="iscan-card text-center py-8" style="font-size: 13.5px; color: #5d6270">
            กำลังประเมินผู้สมัครในตำแหน่ง {{ altTitle }}…
          </div>

          <!-- Full evaluation against the chosen position, same layout as the scan page -->
          <ScanResults
            v-if="altReport"
            :key="altTitle"
            :report="altReport"
            :filename="filename"
            :job-title="altTitle"
            read-only
            compare-mode
            @select-recommended-job="$emit('compare-other', $event)"
          />
        </div>
      </aside>
    </transition>
  </div>
</template>

<script>
import { reevaluateScanReport } from "@/services/api";
import { getVerdictMeta, scorePillStyle } from "@/utils/scanner";

export default {
  name: "RoleCompareDrawer",
  // Imported lazily: ScanResults also renders the recommended-job cards that open this drawer
  components: { ScanResults: () => import("./ScanResults.vue") },
  props: {
    open: { type: Boolean, default: false },
    report: { type: Object, default: null },
    currentTitle: { type: String, default: "" },
    profile: { type: Object, default: null },
    filename: { type: String, default: "" },
    fileUrl: { type: String, default: null },
    // Scan page: offer "ใช้ตำแหน่งนี้แทน". History page: view only.
    allowApply: { type: Boolean, default: true },
  },
  data() {
    return { altReport: null, loading: false, error: "", requestId: 0 };
  },
  computed: {
    altTitle() {
      return this.profile?.jobTitle || "";
    },
    currentScore() {
      return Math.round(this.report?.score || 0);
    },
    altScore() {
      return Math.round(this.altReport?.score || 0);
    },
    scoreDiff() {
      return this.altReport ? this.altScore - this.currentScore : 0;
    },
    currentVerdict() {
      return getVerdictMeta(this.report);
    },
    altVerdict() {
      return getVerdictMeta(this.altReport);
    },
    compareRows() {
      const a = this.report?.hrDecision || {};
      const b = this.altReport?.hrDecision || {};
      const count = (matched, missing) => {
        const m = (matched || []).length;
        const total = m + (missing || []).length;
        return total ? `${m}/${total}` : "–";
      };
      const list = (v) => ((v || []).length ? v.join(", ") : "–");
      return [
        { label: "ทักษะหลักที่ตรง", current: count(a.must_have_matched, a.must_have_missing), alt: count(b.must_have_matched, b.must_have_missing) },
        { label: "ทักษะหลักที่ขาด", current: list(a.must_have_missing), alt: list(b.must_have_missing) },
        { label: "ทักษะเสริมที่ตรง", current: list(a.nice_to_have_matched), alt: list(b.nice_to_have_matched) },
      ];
    },
  },
  watch: {
    open(val) {
      if (val) this.evaluate();
    },
    profile() {
      if (this.open) this.evaluate();
    },
  },
  mounted() {
    document.addEventListener("keydown", this.onKeyDown);
    if (this.open) this.evaluate();
  },
  beforeDestroy() {
    document.removeEventListener("keydown", this.onKeyDown);
  },
  methods: {
    scorePillStyle,
    onKeyDown(e) {
      if (e.key === "Escape" && this.open) this.$emit("close");
    },
    async evaluate() {
      if (!this.report || !this.profile) return;
      const id = ++this.requestId;
      this.altReport = null;
      this.error = "";
      this.loading = true;
      try {
        const res = await reevaluateScanReport(this.report, this.profile);
        if (id === this.requestId) this.altReport = res;
      } catch (err) {
        if (id === this.requestId) this.error = err.message || "ประเมินตำแหน่งนี้ไม่สำเร็จ";
      } finally {
        if (id === this.requestId) this.loading = false;
      }
    },
  },
};
</script>

<style scoped>
/* Above the history page's detail drawer (1200/1300) so it can open on top of it */
.drawer-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1350;
  background: rgba(20, 22, 28, 0.35);
}
.compare-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 1400;
  width: min(1240px, 96vw);
  overflow-y: auto;
  padding: 16px 20px 28px;
  background: #f4f5f7;
  box-shadow: -12px 0 32px rgba(20, 22, 28, 0.18);
}
.drawer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.drawer-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 10px;
  background: transparent;
  color: #3a3f4b;
  cursor: pointer;
}
.drawer-close:hover {
  background: #e6e8ec;
}
.compare-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 16px;
}
.compare-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: 12px 14px;
  border-radius: 12px;
  background: #f8f9fb;
}
.compare-col--alt {
  background: #eef2ff;
}
.compare-kicker {
  font-size: 12px;
  font-weight: 600;
  color: #5d6270;
}
.compare-title {
  font-size: 17px;
  font-weight: 700;
  color: #14161c;
}
.compare-score {
  border-radius: 8px;
  padding: 3px 10px;
  font-size: 15px;
  font-weight: 700;
}
.compare-verdict {
  font-size: 13px;
  font-weight: 600;
}
.compare-diff {
  border-radius: 999px;
  padding: 1px 8px;
  font-size: 12px;
  font-weight: 700;
}
.compare-diff--up {
  background: #e6f4ea;
  color: #1e6b34;
}
.compare-diff--down {
  background: #fdecec;
  color: #a32020;
}
.compare-vs {
  font-size: 12px;
  font-weight: 600;
  color: #8a8f9c;
}
.compare-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.compare-table th,
.compare-table td {
  padding: 8px 10px;
  border-top: 1px solid #eef0f3;
  text-align: left;
  vertical-align: top;
}
.compare-table thead th {
  border-top: none;
  font-size: 12px;
  font-weight: 600;
  color: #5d6270;
}
.compare-table tbody th {
  width: 150px;
  font-weight: 600;
  color: #3a3f4b;
}
.compare-table td {
  color: #14161c;
}
.compare-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 12px;
  background: #fdecec;
  color: #a32020;
  font-size: 13.5px;
}
.drawer-fade-enter-active,
.drawer-fade-leave-active {
  transition: opacity 180ms ease;
}
.drawer-fade-enter,
.drawer-fade-leave-to {
  opacity: 0;
}
.drawer-slide-enter-active,
.drawer-slide-leave-active {
  transition: transform 220ms ease;
}
.drawer-slide-enter,
.drawer-slide-leave-to {
  transform: translateX(100%);
}
@media (max-width: 640px) {
  .compare-grid {
    grid-template-columns: 1fr;
  }
  .compare-vs {
    display: none;
  }
}
</style>
