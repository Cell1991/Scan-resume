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

        <div class="rpw-actions" @mousedown.stop @dblclick.stop>
          <div v-if="useStage" class="rpw-zoom" role="group" aria-label="ซูม">
            <button
              type="button"
              class="rpw-icon-btn"
              title="ซูมออก (-)"
              aria-label="ซูมออก"
              :disabled="zoom <= MIN_ZOOM"
              @click="zoomBy(1 / STEP)"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
            </button>
            <input
              class="rpw-zoom-input"
              :value="zoomLabel"
              title="พิมพ์ % ที่ต้องการ แล้วกด Enter"
              aria-label="ระดับการซูม"
              inputmode="numeric"
              @focus="$event.target.select()"
              @keydown.enter.prevent="applyTypedZoom($event)"
              @keydown.esc.stop="$event.target.blur()"
              @blur="$event.target.value = zoomLabel"
            />
            <button
              type="button"
              class="rpw-icon-btn"
              title="ซูมเข้า (+)"
              aria-label="ซูมเข้า"
              :disabled="zoom >= MAX_ZOOM"
              @click="zoomBy(STEP)"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
            </button>
            <button v-if="zoom !== 1" type="button" class="rpw-fit-btn" title="กลับเป็นขนาดพอดี (0)" @click="setZoom(1)">
              พอดี
            </button>
            <span class="rpw-divider" aria-hidden="true" />
          </div>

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
        <!-- Images and PDFs are drawn here so both zoom freely the same way -->
        <div
          v-if="useStage"
          ref="stage"
          class="rpw-stage"
          :class="{ 'rpw-stage--panning': !!panStart }"
          @wheel="onWheel"
          @mousedown="startPan"
          @dblclick="onDblClick"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointercancel="onPointerUp"
        >
          <div class="rpw-pages">
            <img
              v-if="isImageFile"
              :src="fileUrl"
              :alt="filename"
              class="rpw-page rpw-page--img"
              :style="pageStyle(natural, imgBase)"
              draggable="false"
              @load="onImgLoad"
            />
            <template v-else>
              <canvas
                v-for="(p, i) in pdfPages"
                :key="i"
                :ref="'page' + i"
                class="rpw-page"
                :style="pageStyle(p, pdfBase)"
              />
            </template>
          </div>
          <div v-if="pdfLoading" class="rpw-status">กำลังเปิดไฟล์…</div>
        </div>
        <iframe v-else-if="fileUrl" :src="iframeSrc" class="rpw-iframe" />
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
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 5;
const STEP = 1.25;
const STAGE_PAD = 32; // .rpw-pages padding on both sides
const MAX_CANVAS_PIXELS = 16e6; // browsers refuse larger canvases

// pdf.js is large, so load it only the first time a PDF is previewed
let pdfjsPromise = null;
function loadPdfjs() {
  if (!pdfjsPromise) {
    pdfjsPromise = Promise.all([import("pdfjs-dist"), import("pdfjs-dist/build/pdf.worker.min.mjs?url")])
      .then(([lib, worker]) => {
        lib.GlobalWorkerOptions.workerSrc = worker.default;
        return lib;
      })
      .catch((err) => {
        pdfjsPromise = null;
        throw err;
      });
  }
  return pdfjsPromise;
}

export default {
  name: "ResumePreviewWindow",
  props: {
    open: { type: Boolean, default: false },
    fileUrl: { type: String, default: "" },
    filename: { type: String, default: "" },
  },
  data() {
    return {
      MIN_ZOOM,
      MAX_ZOOM,
      STEP,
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
      zoom: 1, // 1 = fit the window
      natural: { w: 0, h: 0 },
      box: { w: 0, h: 0 },
      pdfPages: [],
      pdfLoading: false,
      pdfFailed: false,
      panStart: null,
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
    isPdfFile() {
      return /\.pdf$/i.test(this.filename || "");
    },
    useStage() {
      return Boolean(this.fileUrl) && (this.isImageFile || (this.isPdfFile && !this.pdfFailed));
    },
    iframeSrc() {
      if (this.isPdfFile && this.fileUrl && !this.fileUrl.includes("#")) {
        return `${this.fileUrl}#navpanes=0&view=FitH`;
      }
      return this.fileUrl;
    },
    zoomLabel() {
      return `${Math.round(this.zoom * 100)}%`;
    },
    // Size at zoom 1: an image fits entirely, a PDF fits the page width
    imgBase() {
      const { w, h } = this.natural;
      const bw = this.box.w - STAGE_PAD;
      const bh = this.box.h - STAGE_PAD;
      if (!w || !h || bw <= 0 || bh <= 0) return 0;
      return Math.min(bw / w, bh / h, 1);
    },
    pdfBase() {
      const widest = Math.max(0, ...this.pdfPages.map((p) => p.w));
      const bw = this.box.w - STAGE_PAD;
      return widest && bw > 0 ? bw / widest : 0;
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
        this.loadContent();
      } else {
        document.removeEventListener("keydown", this.onKeyDown);
        this.unloadPdf();
      }
    },
    fileUrl() {
      if (this.open) this.loadContent();
    },
    zoom() {
      this.scheduleRender();
    },
    pdfBase() {
      this.scheduleRender();
    },
  },
  created() {
    // Non-reactive handles: pdf.js objects must not be made reactive by Vue
    this.pdfDoc = null;
    this.pdfPageObjs = [];
    this.renderTasks = [];
    this.loadToken = 0;
    this.renderTimer = null;
    this.boxObserver = null;
    this.pointers = new Map();
    this.pinch = null;
    this.pendingScroll = null;
  },
  mounted() {
    if (this.open) {
      document.addEventListener("keydown", this.onKeyDown);
      this.loadContent();
    }
  },
  beforeDestroy() {
    this.stopInteract();
    this.stopPan();
    this.unloadPdf();
    if (this.boxObserver) this.boxObserver.disconnect();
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
      // Phones: a floating window would not fit, so open it full screen
      if (vw < 640) this.maximized = true;
    },
    toggleMaximize() {
      this.maximized = !this.maximized;
    },

    /* ---------- loading ---------- */
    loadContent() {
      this.zoom = 1;
      this.natural = { w: 0, h: 0 };
      this.unloadPdf();
      this.pdfFailed = false;
      this.$nextTick(this.observeBox);
      if (this.isPdfFile && this.fileUrl) this.loadPdf();
    },
    async loadPdf() {
      const token = ++this.loadToken;
      this.pdfLoading = true;
      try {
        const pdfjs = await loadPdfjs();
        const doc = await pdfjs.getDocument(this.fileUrl).promise;
        if (token !== this.loadToken) {
          doc.destroy();
          return;
        }
        this.pdfDoc = doc;
        const pages = [];
        for (let i = 1; i <= doc.numPages; i += 1) {
          const page = await doc.getPage(i);
          if (token !== this.loadToken) return;
          const vp = page.getViewport({ scale: 1 });
          this.pdfPageObjs.push(page);
          pages.push({ w: vp.width, h: vp.height });
        }
        this.pdfPages = pages;
        await this.$nextTick();
        this.observeBox();
        this.renderPages();
      } catch (err) {
        // Could not draw it ourselves (e.g. blocked URL): fall back to the browser viewer
        if (token === this.loadToken) this.pdfFailed = true;
      } finally {
        if (token === this.loadToken) this.pdfLoading = false;
      }
    },
    unloadPdf() {
      this.loadToken += 1;
      clearTimeout(this.renderTimer);
      this.renderTasks.forEach((t) => t && t.cancel());
      this.renderTasks = [];
      this.pdfPageObjs = [];
      if (this.pdfDoc) this.pdfDoc.destroy();
      this.pdfDoc = null;
      this.pdfPages = [];
      this.pdfLoading = false;
    },
    onImgLoad(e) {
      this.natural = { w: e.target.naturalWidth, h: e.target.naturalHeight };
      this.observeBox();
    },
    observeBox() {
      const el = this.$refs.stage;
      if (!el) return;
      this.box = { w: el.clientWidth, h: el.clientHeight };
      if (typeof ResizeObserver === "undefined") return;
      if (!this.boxObserver) {
        this.boxObserver = new ResizeObserver(() => {
          const stage = this.$refs.stage;
          if (stage) this.box = { w: stage.clientWidth, h: stage.clientHeight };
        });
      }
      this.boxObserver.disconnect();
      this.boxObserver.observe(el);
    },

    /* ---------- drawing ---------- */
    pageStyle(size, base) {
      if (!size || !size.w || !base) return {};
      const s = base * this.zoom;
      return { width: `${Math.round(size.w * s)}px`, height: `${Math.round(size.h * s)}px` };
    },
    scheduleRender() {
      if (!this.pdfPageObjs.length) return;
      // Pages resize instantly with CSS; redraw sharply once zooming pauses
      clearTimeout(this.renderTimer);
      this.renderTimer = setTimeout(this.renderPages, 180);
    },
    renderPages() {
      if (!this.pdfBase) return;
      const dpr = window.devicePixelRatio || 1;
      this.pdfPageObjs.forEach((page, i) => {
        const canvas = (this.$refs[`page${i}`] || [])[0];
        const size = this.pdfPages[i];
        if (!canvas || !size) return;
        let scale = this.pdfBase * this.zoom * dpr;
        const pixels = size.w * size.h * scale * scale;
        if (pixels > MAX_CANVAS_PIXELS) scale *= Math.sqrt(MAX_CANVAS_PIXELS / pixels);
        const viewport = page.getViewport({ scale });

        if (this.renderTasks[i]) this.renderTasks[i].cancel();
        // Draw off-screen first so the visible page never flashes blank
        const off = document.createElement("canvas");
        off.width = Math.floor(viewport.width);
        off.height = Math.floor(viewport.height);
        const task = page.render({ canvasContext: off.getContext("2d"), viewport });
        this.renderTasks[i] = task;
        task.promise
          .then(() => {
            canvas.width = off.width;
            canvas.height = off.height;
            canvas.getContext("2d").drawImage(off, 0, 0);
          })
          .catch(() => {}); // cancelled by a newer zoom
      });
    },

    /* ---------- zoom ---------- */
    setZoom(next, anchor) {
      const stage = this.$refs.stage;
      const old = this.zoom;
      const z = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(next * 1000) / 1000));
      if (z === old) return;
      // Keep the point under the cursor (or the centre) still while zooming
      const ax = anchor ? anchor.x : stage ? stage.clientWidth / 2 : 0;
      const ay = anchor ? anchor.y : stage ? stage.clientHeight / 2 : 0;
      this.zoom = z;
      if (!stage) return;
      // Several wheel events can arrive before the DOM updates, so build on the
      // scroll position we already asked for rather than the stale one on screen
      const base = this.pendingScroll || { left: stage.scrollLeft, top: stage.scrollTop };
      const r = z / old;
      const target = { left: (base.left + ax) * r - ax, top: (base.top + ay) * r - ay };
      this.pendingScroll = target;
      this.$nextTick(() => {
        stage.scrollLeft = target.left;
        stage.scrollTop = target.top;
        if (this.pendingScroll === target) this.pendingScroll = null;
      });
    },
    zoomBy(factor, anchor) {
      this.setZoom(this.zoom * factor, anchor);
    },
    anchorFromEvent(e) {
      const rect = this.$refs.stage.getBoundingClientRect();
      return { x: e.clientX - rect.left, y: e.clientY - rect.top };
    },
    onWheel(e) {
      // Ctrl/⌘ + wheel zooms smoothly (a trackpad pinch sends this too); plain wheel scrolls
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const delta = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
      this.zoomBy(Math.exp(-Math.max(-100, Math.min(100, delta)) * 0.004), this.anchorFromEvent(e));
    },
    onDblClick(e) {
      const anchor = this.anchorFromEvent(e);
      if (this.zoom === 1) this.setZoom(2, anchor);
      else this.setZoom(1, anchor);
    },
    applyTypedZoom(e) {
      const raw = String(e.target.value).replace(/[^\d.]/g, "");
      const pct = parseFloat(raw);
      if (pct > 0) this.setZoom(pct / 100);
      e.target.value = this.zoomLabel;
      e.target.blur();
    },

    /* ---------- touch pinch ---------- */
    onPointerDown(e) {
      if (e.pointerType !== "touch") return;
      this.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this.pointers.size === 2) {
        const [a, b] = [...this.pointers.values()];
        this.pinch = { dist: Math.hypot(a.x - b.x, a.y - b.y) || 1, zoom: this.zoom };
      }
    },
    onPointerMove(e) {
      if (!this.pointers.has(e.pointerId)) return;
      this.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (!this.pinch || this.pointers.size !== 2) return;
      const [a, b] = [...this.pointers.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      const rect = this.$refs.stage.getBoundingClientRect();
      const mid = { x: (a.x + b.x) / 2 - rect.left, y: (a.y + b.y) / 2 - rect.top };
      this.setZoom(this.pinch.zoom * (dist / this.pinch.dist), mid);
    },
    onPointerUp(e) {
      this.pointers.delete(e.pointerId);
      if (this.pointers.size < 2) this.pinch = null;
    },

    /* ---------- mouse pan ---------- */
    startPan(e) {
      const el = this.$refs.stage;
      if (!el || e.button !== 0) return;
      if (el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight) return;
      e.preventDefault();
      this.panStart = { x: e.clientX, y: e.clientY, left: el.scrollLeft, top: el.scrollTop };
      window.addEventListener("mousemove", this.onPan);
      window.addEventListener("mouseup", this.stopPan);
    },
    onPan(e) {
      const el = this.$refs.stage;
      if (!el || !this.panStart) return;
      el.scrollLeft = this.panStart.left - (e.clientX - this.panStart.x);
      el.scrollTop = this.panStart.top - (e.clientY - this.panStart.y);
    },
    stopPan() {
      this.panStart = null;
      window.removeEventListener("mousemove", this.onPan);
      window.removeEventListener("mouseup", this.stopPan);
    },

    /* ---------- window drag / resize ---------- */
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
      if (!this.open) return;
      if (e.key === "Escape") {
        this.$emit("close");
        return;
      }
      // + / - / 0 zoom, but never while the user is typing in a field
      const t = e.target;
      const typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
      if (typing || !this.useStage || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "+" || e.key === "=") this.zoomBy(STEP);
      else if (e.key === "-" || e.key === "_") this.zoomBy(1 / STEP);
      else if (e.key === "0") this.setZoom(1);
      else return;
      e.preventDefault();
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
  cursor: default;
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

.rpw-icon-btn:disabled {
  opacity: 0.35;
  cursor: default;
  background: transparent;
}

.rpw-icon-btn--close:hover {
  background: #fdecec;
  color: #b42318;
}

.rpw-zoom {
  display: flex;
  align-items: center;
  gap: 2px;
}

.rpw-zoom-input {
  width: 52px;
  height: 28px;
  padding: 0 4px;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  color: #2347c8;
  font-size: 12.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  text-align: center;
  outline: none;
}

.rpw-zoom-input:hover {
  background: #eef1fb;
}

.rpw-zoom-input:focus {
  background: #ffffff;
  border-color: #2347c8;
}

.rpw-fit-btn {
  height: 26px;
  padding: 0 8px;
  border: none;
  border-radius: 7px;
  background: #eef1fb;
  color: #2347c8;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.rpw-fit-btn:hover {
  background: #dfe5fa;
}

.rpw-divider {
  width: 1px;
  height: 18px;
  margin: 0 6px;
  background: #e3e6ec;
}

.rpw-body {
  position: relative;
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

.rpw-stage {
  width: 100%;
  height: 100%;
  display: flex;
  overflow: auto;
  /* let the browser scroll with one finger, pinch is handled above */
  touch-action: pan-x pan-y;
  overscroll-behavior: contain;
}

.rpw-stage--panning {
  cursor: grabbing;
}

.rpw-pages {
  /* margin:auto centres the pages but still lets zoomed pages scroll to their edges */
  margin: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.rpw-page {
  display: block;
  flex-shrink: 0;
  background: #ffffff;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.1);
  user-select: none;
}

.rpw-page--img {
  border-radius: 8px;
}

.rpw-status {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #5d6270;
  font-size: 13px;
  pointer-events: none;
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
