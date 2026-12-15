<template>
  <div v-if="open" class="cd-backdrop" @click="$emit('cancel')">
    <div
      class="cd-dialog"
      role="alertdialog"
      aria-modal="true"
      :aria-label="title"
      @click.stop
    >
      <div class="cd-header">
        <div class="cd-icon">
          <svg viewBox="0 0 24 24" width="26" height="26" fill="none" aria-hidden="true">
            <g transform="rotate(-45 12.2 10.6)">
              <!-- Lower white erasing tip with chamfered edge -->
              <path
                d="M5.6 5H11V16.2H7.4C5.9 16.2 5.4 15.8 4.8 15.2L3.8 14.2C3.2 13.6 3 13.0 3 11.6V7.6C3 6.16 4.16 5 5.6 5Z"
                fill="#ffffff"
              />
              <!-- Upper red body -->
              <path
                d="M11 5H18.4C19.84 5 21 6.16 21 7.6V13.6C21 15.04 19.84 16.2 18.4 16.2H11V5Z"
                fill="#dc2626"
              />
              <!-- Subtle top highlight on red half -->
              <path
                d="M11.4 6.1H18.2C19.1 6.1 19.8 6.8 19.8 7.7V8.6H11.4V6.1Z"
                fill="#ef4444"
                opacity="0.55"
              />
              <!-- Divider & Outer slate stroke -->
              <line x1="11" y1="5" x2="11" y2="16.2" stroke="#3a3f4b" stroke-width="1.65" />
              <path
                d="M5.6 5H18.4C19.84 5 21 6.16 21 7.6V13.6C21 15.04 19.84 16.2 18.4 16.2H7.4C5.9 16.2 5.4 15.8 4.8 15.2L3.8 14.2C3.2 13.6 3 13.0 3 11.6V7.6C3 6.16 4.16 5 5.6 5Z"
                stroke="#3a3f4b"
                stroke-width="1.65"
                stroke-linejoin="round"
              />
            </g>
            <!-- Base erase lines -->
            <line x1="2.5" y1="21.2" x2="7.2" y2="21.2" stroke="#3a3f4b" stroke-width="1.75" stroke-linecap="round" />
            <line x1="13.8" y1="21.2" x2="21.2" y2="21.2" stroke="#3a3f4b" stroke-width="1.75" stroke-linecap="round" />
          </svg>
        </div>
        <h3 class="cd-title">{{ title }}</h3>
      </div>

      <p class="cd-message">
        <template v-if="highlight && messageParts">
          {{ messageParts.before }}<span class="cd-highlight">{{ highlight }}</span>{{ messageParts.after }}
        </template>
        <template v-else>{{ message }}</template>
      </p>

      <div class="cd-actions">
        <button type="button" class="cd-cancel-btn" @click="$emit('cancel')">
          ยกเลิก
        </button>
        <button type="button" class="cd-confirm-btn" @click="$emit('confirm')">
          {{ confirmText }}
        </button>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: "ConfirmDialog",
  props: {
    open: { type: Boolean, default: false },
    title: { type: String, default: "ยืนยันการลบ" },
    message: { type: String, default: "" },
    highlight: { type: String, default: "" },
    confirmText: { type: String, default: "ลบรายการ" },
  },
  computed: {
    messageParts() {
      if (!this.highlight || !this.message) return null;
      const idx = this.message.indexOf(this.highlight);
      if (idx === -1) return null;
      return {
        before: this.message.slice(0, idx),
        after: this.message.slice(idx + this.highlight.length),
      };
    },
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
      if (e.key === "Escape" && this.open) {
        e.preventDefault();
        this.$emit("cancel");
      }
    },
  },
};
</script>

<style scoped>
.cd-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1400;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.32);
}

.cd-dialog {
  width: 100%;
  max-width: 390px;
  border-radius: 16px;
  background: #ffffff;
  padding: 20px;
  border: 1px solid rgba(0, 0, 0, 0.08);
  box-shadow: 0 24px 60px -12px rgba(15, 23, 42, 0.24), 0 4px 16px -4px rgba(15, 23, 42, 0.08);
}

.cd-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.cd-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: #f4f5f7;
  flex-shrink: 0;
}

.cd-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: #14161c;
}

.cd-message {
  margin: 0 0 18px;
  font-size: 13.5px;
  line-height: 1.65;
  color: #3a3f4b;
}

.cd-highlight {
  display: inline-block;
  padding: 0 7px;
  margin: 0 2px;
  border-radius: 6px;
  background: #eef2ff;
  color: #1e3a8a;
  font-weight: 600;
}

.cd-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.cd-cancel-btn {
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
  transition: background-color 140ms ease, color 140ms ease;
}

.cd-cancel-btn:hover {
  background: #e4e7ee;
  color: #14161c;
}

.cd-confirm-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  padding: 0 16px;
  border-radius: 8px;
  border: none;
  background: #b42318;
  color: #ffffff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 140ms ease;
}

.cd-confirm-btn:hover {
  background: #911b12;
}
</style>
