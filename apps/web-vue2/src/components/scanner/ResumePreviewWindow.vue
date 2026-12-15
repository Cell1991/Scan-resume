<template>
  <div v-if="open" class="rpw-layer">
    <div
      ref="win"
      class="rpw-window"
      :class="{ 'rpw-window--maximized': maximized }"
      :style="windowStyle"
      role="dialog"
      :aria-label="filename"
    >
      <!-- Draggable Minimal Header -->
      <div class="rpw-header" @mousedown="startDrag" @dblclick="toggleMaximize">
        <div class="rpw-title-group">
          <span class="rpw-badge">{{ fileExtLabel || "FILE" }}</span>
          <span class="rpw-filename" :title="filename">{{ filename }}</span>
        </div>

        <div class="rpw-actions" @mousedown.stop>
          <a
            v-if="fileUrl"
            :href="fileUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="rpw-action-btn"
            title="เปิดในแท็บใหม่"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
              <polyline points="15 3 21 3 21 9" />
              <line x1="10" y1="14" x2="21" y2="3" />
            </svg>
            <span class="rpw-action-text">แท็บใหม่</span>
          </a>

          <button
            type="button"
            class="rpw-icon-btn"
            :title="maximized ? 'ย่อขนาดหน้าต่าง' : 'ขยายเต็มจอ'"
            :aria-label="maximized ? 'ย่อขนาดหน้าต่าง' : 'ขยายเต็มจอ'"
            @click="toggleMaximize"
          >
            <svg v-if="!maximized" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="15 3 21 3 21 9" />
              <polyline points="9 21 3 21 3 15" />
              <line x1="21" y1="3" x2="14" y2="10" />
              <line x1="3" y1="21" x2="10" y2="14" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="4 14 10 14 10 20" />
              <polyline points="20 10 14 10 14 4" />
              <line x1="14" y1="10" x2="21" y2="3" />
              <line x1="3" y1="21" x2="10" y2="14" />
            </svg>
          </button>

          <button
            type="button"
            class="rpw-icon-btn rpw-icon-btn--close"
            title="ปิด (Esc)"
            aria-label="ปิดหน้าต่าง"
            @click="$emit('close')"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
      </div>

      <!-- Content Area -->
      <div class="rpw-body" :style="{ pointerEvents: interacting ? 'none' : 'auto' }">
        <div v-if="fileUrl && isImageFile" class="rpw-img-wrap">
          <img :src="fileUrl" :alt="filename" class="rpw-img" />
        </div>
        <iframe v-else-if="fileUrl" :src="previewSrc" class="rpw-iframe" />
      </div>

      <!-- Bottom-Right Resize Handle -->
      <div
        v-if="!maximized"
        class="rpw-resize-handle"
        title="ลากเพื่อปรับขนาด"
        @mousedown.stop.prevent="startResize"
      >
        <svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
          <line x1="6" y1="14" x2="14" y2="6" />
          <line x1="10" y1="14" x2="14" y2="10" />
        </svg>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: "ResumePreviewWindow",
  props: {
    open: { type: Boolean, default: false },
    fileUrl: { type: String, default: "" },
    filename: { type: String, default: "" },
  },
  data() {
    return {
      x: 120,
      y: 60,
      width: 860,
      height: 680,
      maximized: false,
      interacting: false,
      mode: null, // 'drag' | 'resize'
      startMouseX: 0,
      startMouseY: 0,
      startX: 0,
      startY: 0,
      startW: 0,
      startH: 0,
    };
  },
  computed: {
    fileExtLabel() {
      const m = (this.filename || "").match(/\.([a-z0-9]+)$/i);
      return m ? m[1].toUpperCase() : "";
    },
    isImageFile() {
      return /\.(png|jpe?g|webp|gif)$/i.test(this.filename || "");
    },
    previewSrc() {
      if (!this.fileUrl) return "";
      if (/\.pdf$/i.test(this.filename || "") && !this.fileUrl.includes("#")) {
        return `${this.fileUrl}#navpanes=0&view=FitH`;
      }
      return this.fileUrl;
    },
    windowStyle() {
      if (this.maximized) {
        return {
          left: "16px",
          top: "16px",
          width: "calc(100vw - 32px)",
          height: "calc(100vh - 32px)",
        };
      }
      return {
        left: `${this.x}px`,
        top: `${this.y}px`,
        width: `${this.width}px`,
        height: `${this.height}px`,
      };
    },
  },
  watch: {
    open(val) {
      if (val) {
        this.resetBounds();
        document.addEventListener("keydown", this.onKeyDown);
      } else {
        document.removeEventListener("keydown", this.onKeyDown);
      }
    },
  },
  beforeDestroy() {
    this.stopInteract();
    document.removeEventListener("keydown", this.onKeyDown);
  },
  methods: {
    resetBounds() {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      this.maximized = false;
      this.width = Math.min(880, Math.max(460, vw - 80));
      this.height = Math.min(760, Math.max(380, vh - 96));
      this.x = Math.max(16, Math.round((vw - this.width) / 2));
      this.y = Math.max(16, Math.round((vh - this.height) / 2));
    },
    toggleMaximize() {
      this.maximized = !this.maximized;
    },
    startDrag(e) {
      if (this.maximized || e.button !== 0) return;
      this.mode = "drag";
      this.interacting = true;
      this.startMouseX = e.clientX;
      this.startMouseY = e.clientY;
      this.startX = this.x;
      this.startY = this.y;
      window.addEventListener("mousemove", this.onMouseMove);
      window.addEventListener("mouseup", this.stopInteract);
    },
    startResize(e) {
      if (this.maximized || e.button !== 0) return;
      this.mode = "resize";
      this.interacting = true;
      this.startMouseX = e.clientX;
      this.startMouseY = e.clientY;
      this.startW = this.width;
      this.startH = this.height;
      window.addEventListener("mousemove", this.onMouseMove);
      window.addEventListener("mouseup", this.stopInteract);
    },
    onMouseMove(e) {
      const dx = e.clientX - this.startMouseX;
      const dy = e.clientY - this.startMouseY;
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      if (this.mode === "drag") {
        this.x = Math.max(-this.width + 120, Math.min(vw - 120, this.startX + dx));
        this.y = Math.max(0, Math.min(vh - 48, this.startY + dy));
      } else if (this.mode === "resize") {
        this.width = Math.max(420, Math.min(vw - this.x - 12, this.startW + dx));
        this.height = Math.max(320, Math.min(vh - this.y - 12, this.startH + dy));
      }
    },
    stopInteract() {
      this.interacting = false;
      this.mode = null;
      window.removeEventListener("mousemove", this.onMouseMove);
      window.removeEventListener("mouseup", this.stopInteract);
    },
    onKeyDown(e) {
      if (e.key === "Escape" && this.open) {
        this.$emit("close");
      }
    },
  },
};
</script>

<style scoped>
.rpw-layer {
  position: fixed;
  inset: 0;
  z-index: 1200;
  pointer-events: none;
}

.rpw-window {
  position: fixed;
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 14px;
  background: #ffffff;
  border: 1px solid rgba(15, 23, 42, 0.1);
  box-shadow: 0 24px 64px -12px rgba(15, 23, 42, 0.28), 0 8px 24px -6px rgba(15, 23, 42, 0.12);
}

.rpw-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: 46px;
  padding: 0 12px 0 16px;
  background: #ffffff;
  border-bottom: 1px solid #eef0f3;
  cursor: grab;
  user-select: none;
  flex-shrink: 0;
}

.rpw-header:active {
  cursor: grabbing;
}

.rpw-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.rpw-badge {
  flex-shrink: 0;
  border-radius: 6px;
  background: #eef1fb;
  color: #2347c8;
  padding: 2px 7px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.rpw-filename {
  font-size: 13.5px;
  font-weight: 600;
  color: #14161c;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpw-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.rpw-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #4a4f5c !important;
  font-size: 12.5px;
  font-weight: 500;
  text-decoration: none;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease;
}

.rpw-action-btn:hover {
  background: #f1f3f7;
  color: #14161c !important;
}

.rpw-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #5d6270;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease;
}

.rpw-icon-btn:hover {
  background: #f1f3f7;
  color: #14161c;
}

.rpw-icon-btn--close:hover {
  background: #fdecec;
  color: #b42318;
}

.rpw-body {
  flex: 1;
  min-height: 0;
  background: #f4f5f7;
  overflow: hidden;
}

.rpw-iframe {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
}

.rpw-img-wrap {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  overflow: auto;
}

.rpw-img {
  max-width: 100%;
  max-height: 100%;
  border-radius: 8px;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.1);
}

.rpw-resize-handle {
  position: absolute;
  right: 2px;
  bottom: 2px;
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #8b909d;
  cursor: nwse-resize;
  border-radius: 4px;
}

.rpw-resize-handle:hover {
  color: #2347c8;
  background: rgba(35, 71, 200, 0.08);
}
</style>
