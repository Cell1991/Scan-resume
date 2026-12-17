<template>
  <div
    v-if="open"
    class="im-backdrop"
    @click="$emit('close')"
    @wheel.self.prevent
    @touchmove.self.prevent
  >
    <div
      class="im-dialog"
      role="dialog"
      aria-modal="true"
      aria-label="สร้างข้อความติดต่อผู้สมัคร"
      @click.stop
    >
      <div class="im-header">
        <div style="min-width: 0">
          <h3 class="im-title">สร้างข้อความติดต่อผู้สมัคร</h3>
          <div class="im-sub text-truncate">{{ safeName }} · {{ jobTitle || "ตำแหน่งที่สมัคร" }}</div>
        </div>
        <button type="button" class="im-close" aria-label="ปิดหน้าต่าง" @click="$emit('close')">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>

      <div class="im-body">
        <div class="im-tabs">
          <button
            v-for="t in templates"
            :key="t.key"
            type="button"
            class="im-tab"
            :class="{ 'im-tab--active': mode === t.key }"
            @click="switchMode(t.key)"
          >
            {{ t.label }}
          </button>
        </div>

        <div v-if="mode === 'interview'" class="im-config">
          <div class="im-row">
            <div class="im-field">
              <label class="im-label">รูปแบบ</label>
              <div class="im-pills">
                <button
                  type="button"
                  class="im-pill"
                  :class="{ 'im-pill--active': interviewType === 'online' }"
                  @click="interviewType = 'online'; rebuildMessage()"
                >
                  ออนไลน์
                </button>
                <button
                  type="button"
                  class="im-pill"
                  :class="{ 'im-pill--active': interviewType === 'onsite' }"
                  @click="interviewType = 'onsite'; rebuildMessage()"
                >
                  ที่บริษัท
                </button>
              </div>
            </div>

            <div class="im-field">
              <label class="im-label" for="im-date">วันที่นัด</label>
              <input
                id="im-date"
                v-model="dateValue"
                type="date"
                class="nx-input im-input-sm"
                @change="rebuildMessage"
              />
            </div>

            <div class="im-field">
              <label class="im-label">เวลา (24 ชม.)</label>
              <CustomSelect
                v-model="timeValue"
                :options="timeOptions"
                aria-label="เลือกเวลานัดสัมภาษณ์"
                @change="rebuildMessage"
              />
            </div>
          </div>

          <div class="im-field">
            <label class="im-label" for="im-loc">
              {{ interviewType === "online" ? "ลิงก์ประชุม (Google Meet / Zoom)" : "สถานที่ / ห้องประชุม" }}
            </label>
            <input
              id="im-loc"
              v-model="location"
              type="text"
              class="nx-input im-input-sm"
              :placeholder="interviewType === 'online' ? 'เช่น https://meet.google.com/xxx-xxxx-xxx' : 'เช่น อาคาร A ชั้น 5 ห้องประชุม 2'"
              @input="rebuildMessage"
            />
          </div>
        </div>

        <div class="im-field">
          <div class="d-flex align-center justify-space-between mb-1">
            <label class="im-label mb-0" for="im-msg">ข้อความที่จะส่ง (แก้ไขได้)</label>
            <button type="button" class="im-reset-btn" @click="rebuildMessage">รีเซ็ตข้อความ</button>
          </div>
          <textarea
            id="im-msg"
            v-model="messageText"
            rows="7"
            class="im-textarea"
          />
        </div>
      </div>

      <div class="im-footer">
        <a
          v-if="mailtoHref"
          :href="mailtoHref"
          class="nx-btn text-decoration-none"
        >
          เปิดใน Email
        </a>
        <div class="d-flex align-center" style="gap: 8px; margin-left: auto">
          <button type="button" class="im-cancel-btn" @click="$emit('close')">ปิด</button>
          <button type="button" class="nx-btn nx-btn-primary" style="padding: 0 16px" @click="copyMessage">
            {{ copied ? "คัดลอกแล้ว ✓" : "คัดลอกข้อความ" }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import CustomSelect from "@/components/ui/CustomSelect.vue";

const INVALID_NAME_RE = /^(?:ไม่พบ.*|ไม่ระบุ|-|—)$/;

const TIME_OPTIONS = [];
for (let h = 8; h <= 19; h++) {
  for (const m of ["00", "30"]) {
    if (h === 8 && m === "00") continue;
    if (h === 19 && m === "30") continue;
    const hh = String(h).padStart(2, "0");
    const val = `${hh}:${m}`;
    TIME_OPTIONS.push({ value: val, label: `${val} น.` });
  }
}

export default {
  name: "InviteMessageModal",
  components: { CustomSelect },
  props: {
    open: { type: Boolean, default: false },
    candidateName: { type: String, default: "ผู้สมัคร" },
    candidateEmail: { type: String, default: "" },
    jobTitle: { type: String, default: "" },
  },
  data() {
    return {
      mode: "interview",
      interviewType: "online",
      dateValue: "",
      timeValue: "10:00",
      timeOptions: TIME_OPTIONS,
      location: "",
      messageText: "",
      copied: false,
      templates: [
        { key: "interview", label: "นัดสัมภาษณ์" },
        { key: "followup", label: "ขอข้อมูลเพิ่มเติม" },
        { key: "reject", label: "แจ้งผลไม่ผ่าน" },
      ],
    };
  },
  computed: {
    safeName() {
      const raw = (this.candidateName || "").trim();
      if (!raw || INVALID_NAME_RE.test(raw)) return "ผู้สมัคร";
      return raw;
    },
    mailtoHref() {
      const email = (this.candidateEmail || "").trim();
      if (!email || INVALID_NAME_RE.test(email) || !email.includes("@")) return "";
      const subjectMap = {
        interview: `เรียนเชิญสัมภาษณ์งาน ตำแหน่ง ${this.jobTitle || "ที่สมัคร"}`,
        followup: `สอบถามข้อมูลเพิ่มเติม ตำแหน่ง ${this.jobTitle || "ที่สมัคร"}`,
        reject: `แจ้งผลการพิจารณาใบสมัครงาน ตำแหน่ง ${this.jobTitle || "ที่สมัคร"}`,
      };
      return `mailto:${encodeURIComponent(email)}?subject=${encodeURIComponent(
        subjectMap[this.mode] || ""
      )}&body=${encodeURIComponent(this.messageText)}`;
    },
  },
  watch: {
    open(val) {
      if (val) {
        this.copied = false;
        this.rebuildMessage();
        this.lockBodyScroll(true);
        document.addEventListener("keydown", this.onKey);
      } else {
        this.lockBodyScroll(false);
        document.removeEventListener("keydown", this.onKey);
      }
    },
  },
  beforeDestroy() {
    this.lockBodyScroll(false);
    document.removeEventListener("keydown", this.onKey);
  },
  methods: {
    lockBodyScroll(lock) {
      if (typeof document === "undefined") return;
      document.documentElement.classList.toggle("modal-open-lock", lock);
      document.body.classList.toggle("modal-open-lock", lock);
    },
    onKey(e) {
      if (e.key === "Escape" && this.open) this.$emit("close");
    },
    switchMode(key) {
      this.mode = key;
      this.copied = false;
      this.rebuildMessage();
    },
    formatThaiDate(dateStr) {
      if (!dateStr) return "";
      try {
        const [y, m, d] = dateStr.split("-").map(Number);
        const dt = new Date(y, m - 1, d);
        return new Intl.DateTimeFormat("th-TH", {
          weekday: "long",
          day: "numeric",
          month: "short",
          year: "numeric",
        }).format(dt);
      } catch {
        return dateStr;
      }
    },
    rebuildMessage() {
      const greeting =
        this.safeName !== "ผู้สมัคร" ? `เรียน คุณ${this.safeName}` : "เรียน ท่านผู้สมัคร";
      const role = this.jobTitle || "ตำแหน่งที่สมัคร";

      if (this.mode === "interview") {
        const thaiDate = this.formatThaiDate(this.dateValue);
        const timePart = this.timeValue ? `เวลา ${this.timeValue} น.` : "";
        const dtText = [thaiDate, timePart].filter(Boolean).join(" ");
        const dtLine = thaiDate
          ? `วัน-เวลานัดหมาย: ${dtText}`
          : "รบกวนแจ้งวันและเวลาที่ท่านสะดวกในช่วงสัปดาห์นี้";
        const modeLabel = this.interviewType === "online" ? "สัมภาษณ์ออนไลน์" : "สัมภาษณ์ที่บริษัท";
        const locTrim = this.location.trim();
        const locLine = locTrim
          ? `${this.interviewType === "online" ? "ลิงก์ประชุม" : "สถานที่"}: ${locTrim}`
          : `รูปแบบ: ${modeLabel}`;

        this.messageText = [
          greeting,
          "",
          `ทางทีม HR ขอขอบคุณที่ให้ความสนใจสมัครงานในตำแหน่ง ${role} และขอเรียนเชิญท่านเข้าร่วม${modeLabel}`,
          dtLine,
          locLine,
          "",
          "รบกวนตอบกลับเพื่อยืนยันการนัดหมาย ขอบคุณครับ/ค่ะ",
        ].join("\n");
      } else if (this.mode === "followup") {
        this.messageText = [
          greeting,
          "",
          `ทางทีม HR ได้รับใบสมัครของท่านในตำแหน่ง ${role} แล้ว และขออนุญาตสอบถามข้อมูลเพิ่มเติมเพื่อประกอบการพิจารณา:`,
          "- เงินเดือนที่คาดหวังและวันที่สามารถเริ่มงานได้",
          "- ตัวอย่างผลงานหรือพอร์ตโฟลิโอเพิ่มเติม (ถ้ามี)",
          "",
          "ขอบคุณครับ/ค่ะ",
        ].join("\n");
      } else {
        this.messageText = [
          greeting,
          "",
          `ทางทีม HR ขอขอบคุณที่สละเวลาส่งใบสมัครและให้ความสนใจร่วมงานกับบริษัทในตำแหน่ง ${role}`,
          "ขณะนี้ทางทีมได้พิจารณาคุณสมบัติเบื้องต้นแล้ว พบว่าประสบการณ์หรือทักษะหลักยังไม่ตรงกับความต้องการของตำแหน่งในรอบนี้",
          "ทั้งนี้ บริษัทจะขอเก็บประวัติของท่านไว้พิจารณาสำหรับโอกาสที่เหมาะสมในอนาคตครับ/ค่ะ",
          "",
          "ขอแสดงความนับถือ",
        ].join("\n");
      }
    },
    async copyMessage() {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(this.messageText);
        } else {
          const el = document.createElement("textarea");
          el.value = this.messageText;
          document.body.appendChild(el);
          el.select();
          document.execCommand("copy");
          document.body.removeChild(el);
        }
        this.copied = true;
        window.setTimeout(() => {
          this.copied = false;
        }, 2000);
      } catch {
        this.copied = false;
      }
    },
  },
};
</script>

<style scoped>
.im-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1350;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.34);
}

.im-dialog {
  width: 100%;
  max-width: 580px;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 24px 64px -12px rgba(15, 23, 42, 0.28);
  overflow: hidden;
}

.im-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid #eef0f3;
}

.im-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: #14161c;
}

.im-sub {
  font-size: 12.5px;
  color: #5d6270;
  margin-top: 2px;
}

.im-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: none;
  background: #f4f5f7;
  color: #3a3f4b;
  cursor: pointer;
  flex-shrink: 0;
}

.im-close:hover {
  background: #e7e9ef;
  color: #14161c;
}

.im-body {
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.im-tabs {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border-radius: 10px;
  background: #f4f5f7;
  align-self: flex-start;
}

.im-tab {
  border: none;
  background: transparent;
  padding: 6px 12px;
  border-radius: 7px;
  font-size: 12.5px;
  font-weight: 500;
  color: #5d6270;
  cursor: pointer;
}

.im-tab--active {
  background: #ffffff;
  color: #14161c;
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
}

.im-config {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  border-radius: 12px;
  background: #f8f9fb;
}

.im-row {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

@media (min-width: 520px) {
  .im-row {
    grid-template-columns: auto minmax(0, 1fr) 136px;
  }
}

.im-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.im-label {
  font-size: 12px;
  font-weight: 600;
  color: #5d6270;
}

.im-pills {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 8px;
  background: #e9ecf2;
  height: 36px;
}

.im-pill {
  border: none;
  background: transparent;
  padding: 0 10px;
  border-radius: 6px;
  font-size: 12.5px;
  font-weight: 500;
  color: #5d6270;
  cursor: pointer;
}

.im-pill--active {
  background: #ffffff;
  color: #14161c;
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
}

.im-input-sm {
  height: 36px;
  font-size: 13px;
}

.im-reset-btn {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12px;
  font-weight: 600;
  color: #2347c8;
  cursor: pointer;
}

.im-reset-btn:hover {
  text-decoration: underline;
}

.im-textarea {
  width: 100%;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: #ffffff;
  color: #14161c;
  font-size: 13.5px;
  line-height: 1.65;
  resize: vertical;
  outline: none;
}

.im-textarea:focus {
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}

.im-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 20px 16px;
  border-top: 1px solid #eef0f3;
}

.im-cancel-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  padding: 0 16px;
  border-radius: 8px;
  border: none;
  background: #f1f3f7;
  color: #3a3f4b;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.im-cancel-btn:hover {
  background: #e4e7ee;
}
</style>
