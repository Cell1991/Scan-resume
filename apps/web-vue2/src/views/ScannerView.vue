<template>
  <div>
    <h1 class="no-print mb-5 font-weight-bold" style="font-size: 24px; letter-spacing: -0.02em; color: #14161c">
      สแกนเรซูเม่
    </h1>

    <div class="scanner-layout">
      <!-- LEFT SIDEBAR -->
      <aside
        class="no-print iscan-card scanner-sidebar"
        :class="{ 'scanner-sidebar--populated': entries.length > 0 }"
      >
        <!-- Empty state -->
        <div v-if="entries.length === 0" class="d-flex flex-column" style="gap: 14px">
          <div
            class="dropzone"
            :class="{ 'dropzone--active': dragging }"
            @dragenter.prevent="dragging = true"
            @dragover.prevent="dragging = true"
            @dragleave.prevent="dragging = false"
            @drop.prevent="onDrop"
            @click="$refs.fileInput.click()"
          >
            <svg
              viewBox="0 0 24 24"
              width="28"
              height="28"
              fill="none"
              stroke="#5d6270"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
              style="margin-bottom: 8px"
              aria-hidden="true"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            <div style="font-size: 13.5px; font-weight: 600; color: #14161c">เลือกหรือวางไฟล์เรซูเม่</div>
            <div style="font-size: 12px; color: #5d6270; margin-top: 3px">
              PDF, DOCX, รูปภาพ · สูงสุด 30 ไฟล์
            </div>
          </div>

          <div class="d-flex flex-column" style="gap: 6px">
            <span style="font-size: 12px; font-weight: 500; color: #5d6270">ตำแหน่ง</span>
            <RolePicker
              :value="defaultProfileId"
              :options="profileOptions"
              :disabled="profiles.length === 0"
              aria-label="เลือกตำแหน่งเริ่มต้น"
              placeholder="กำลังโหลดตำแหน่งงาน…"
              @change="onChangeDefaultProfile"
            />
          </div>
        </div>

        <!-- Populated queue -->
        <div v-else class="d-flex flex-column scanner-queue">
          <div class="d-flex align-center" style="gap: 8px">
            <button
              type="button"
              class="nx-btn nx-btn-dashed flex-grow-1"
              style="height: 36px"
              @dragenter.prevent="dragging = true"
              @dragover.prevent="dragging = true"
              @dragleave.prevent="dragging = false"
              @drop.prevent="onDrop"
              @click="$refs.fileInput.click()"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
              เพิ่มไฟล์
            </button>

            <button
              v-if="hasMultipleDone"
              type="button"
              class="nx-btn nx-btn-soft"
              style="height: 36px"
              title="เรียงลำดับตามคะแนนสูงสุด"
              @click="$store.commit('SORT_BY_SCORE')"
            >
              <svg viewBox="0 0 20 20" width="15" height="15" fill="none" aria-hidden="true">
                <rect x="2.5" y="4.5" width="8.5" height="2" rx="1" fill="currentColor" />
                <rect x="2.5" y="9" width="6.2" height="2" rx="1" fill="currentColor" fill-opacity="0.82" />
                <rect x="2.5" y="13.5" width="4" height="2" rx="1" fill="currentColor" fill-opacity="0.6" />
                <path
                  d="M14.75 4.75V15.25M14.75 15.25L12.1 12.6M14.75 15.25L17.4 12.6"
                  stroke="currentColor"
                  stroke-width="1.75"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
              เรียงคะแนน
            </button>

            <button
              type="button"
              class="nx-btn nx-btn-ghost"
              style="height: 36px; padding: 0 10px"
              :disabled="isScanningAny"
              @click="clearAll"
            >
              ล้าง
            </button>
          </div>

          <nav
            v-if="totalPages > 1"
            class="queue-pagination queue-pagination--top"
            aria-label="เปลี่ยนหน้ารายชื่อผู้สมัคร (ด้านบน)"
          >
            <button
              v-if="totalPages > 2"
              type="button"
              class="page-btn"
              :disabled="currentPage <= 1"
              title="หน้าแรกสุด"
              aria-label="หน้าแรกสุด"
              @click="goToPage(1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="11 17 6 12 11 7" />
                <polyline points="18 17 13 12 18 7" />
              </svg>
            </button>

            <button
              type="button"
              class="page-btn"
              :disabled="currentPage <= 1"
              aria-label="หน้าก่อนหน้า"
              @click="goToPage(currentPage - 1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="15 18 9 12 15 6" />
              </svg>
            </button>

            <template v-for="item in visiblePages">
              <template v-if="item.type === 'ellipsis'">
                <input
                  v-if="editingEllipsis === `top-${item.key}`"
                  :key="`top-in-${item.key}`"
                  ref="jumpInput"
                  v-model="jumpPageInput"
                  type="number"
                  min="1"
                  :max="totalPages"
                  class="page-jump-input tabular-nums"
                  aria-label="กรอกเลขหน้า"
                  @keydown.enter.prevent="commitJumpPage"
                  @keydown.escape.prevent="cancelJumpPage"
                  @blur="commitJumpPage"
                />
                <button
                  v-else
                  :key="`top-${item.key}`"
                  type="button"
                  class="page-ellipsis"
                  title="คลิกเพื่อกรอกเลขหน้า"
                  aria-label="กรอกเลขหน้า"
                  @click="startJumpPage(`top-${item.key}`)"
                >
                  …
                </button>
              </template>
              <button
                v-else
                :key="`top-${item.key}`"
                type="button"
                class="page-btn tabular-nums"
                :class="{ 'page-btn--active': item.value === currentPage }"
                :aria-current="item.value === currentPage ? 'page' : undefined"
                @click="goToPage(item.value)"
              >
                {{ item.value }}
              </button>
            </template>

            <button
              type="button"
              class="page-btn"
              :disabled="currentPage >= totalPages"
              aria-label="หน้าถัดไป"
              @click="goToPage(currentPage + 1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="9 18 15 12 9 6" />
              </svg>
            </button>

            <button
              v-if="totalPages > 2"
              type="button"
              class="page-btn"
              :disabled="currentPage >= totalPages"
              title="หน้าสุดท้าย"
              aria-label="หน้าสุดท้าย"
              @click="goToPage(totalPages)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="13 17 18 12 13 7" />
                <polyline points="6 17 11 12 6 7" />
              </svg>
            </button>
          </nav>

          <button
            v-if="duplicateIds.length"
            type="button"
            class="dup-banner"
            title="คลิกเพื่อดูไฟล์ที่ซ้ำทีละไฟล์"
            @click="showNextDuplicate"
          >
            <span role="status">พบผู้สมัครที่อาจซ้ำ {{ duplicateIds.length }} ไฟล์</span>
            <span class="dup-banner-action">ดูทีละไฟล์</span>
          </button>
          <div v-if="duplicateCheckFailed" class="dup-failed" role="status">
            ตรวจผู้สมัครซ้ำไม่สำเร็จ
            <button type="button" @click="$store.dispatch('checkDuplicates')">ลองใหม่</button>
          </div>

          <div
            class="d-flex flex-column scanner-queue-list"
            :class="{ 'scanner-queue-list--paged': totalPages > 1 }"
          >
            <div
              v-for="(entry, idx) in pagedEntries"
              :key="entry.id"
              role="button"
              tabindex="0"
              class="cand-card"
              :class="{ 'cand-card--active': isHighlighted(entry.id) }"
              @click="handleCardClick($event, entry.id)"
              @keydown.enter.prevent="selectSingle(entry.id)"
            >
              <div class="d-flex align-center" style="gap: 8px">
                <button
                  v-if="entries.length >= 2"
                  type="button"
                  class="rank-badge"
                  :class="{
                    'rank-badge--multi': isMultiChecked(entry.id),
                    'rank-badge--active': !isMultiChecked(entry.id) && isHighlighted(entry.id),
                  }"
                  :aria-label="`เลือก ${displayName(entry)}`"
                  :aria-pressed="isMultiChecked(entry.id) ? 'true' : 'false'"
                  title="คลิกเพื่อเลือกหลายรายการ"
                  @click.stop.prevent="handleRankBadgeClick($event, entry.id)"
                >
                  {{ pageOffset + idx + 1 }}
                </button>

                <span
                  class="text-truncate flex-grow-1"
                  style="font-size: 13.5px; font-weight: 600; min-width: 0"
                  :style="{ color: isHighlighted(entry.id) ? '#16308f' : '#14161c' }"
                >
                  {{ displayName(entry) }}
                </span>

                <span
                  v-if="duplicateInfo[entry.id]"
                  class="dup-badge"
                  :class="{ 'dup-badge--certain': duplicateInfo[entry.id].level === 'certain' }"
                >
                  {{ duplicateInfo[entry.id].level === "certain" ? "ซ้ำ" : "อาจซ้ำ" }}
                </span>

                <span
                  v-if="entry.status === 'done' && entry.report"
                  class="score-pill tabular-nums"
                  :style="scorePillStyle(entry.report.score, isHighlighted(entry.id))"
                >
                  {{ entry.report.score }}
                </span>
                <span v-else-if="entry.status === 'scanning'" class="spinner-sm" aria-hidden="true" />
                <span v-else-if="entry.status === 'error'" style="font-size: 12px; font-weight: 600; color: #b42318">
                  ผิดพลาด
                </span>

                <button
                  type="button"
                  class="remove-btn"
                  :disabled="entry.status === 'scanning'"
                  aria-label="ลบไฟล์"
                  @click.stop="removeEntry(entry.id)"
                >
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              </div>

              <div class="d-flex align-center justify-space-between" style="gap: 8px" @click.stop>
                <RolePicker
                  size="sm"
                  tone="tonal"
                  :selected-card="isHighlighted(entry.id)"
                  custom-class="flex-grow-1"
                  :value="entryCriteriaId(entry)"
                  :options="profileOptions"
                  :disabled="entry.status === 'scanning' || profiles.length === 0"
                  :aria-label="`ตำแหน่งสำหรับ ${displayName(entry)}`"
                  :placeholder="entry.jobTitle || 'เลือกตำแหน่ง…'"
                  @change="(pid) => onChangeEntryCriteria(entry.id, pid)"
                />
                <span
                  class="tabular-nums"
                  style="font-size: 12px; flex-shrink: 0"
                  :style="{ color: isHighlighted(entry.id) ? 'rgba(22,48,143,0.8)' : '#5d6270' }"
                >
                  <template v-if="entry.status === 'done' && mustTotal(entry) > 0">
                    {{ mustMatched(entry) }}/{{ mustTotal(entry) }}
                  </template>
                  <template v-else-if="entry.status !== 'done'">
                    {{ formatBytes(entry.size) }}
                  </template>
                </span>
              </div>
            </div>
          </div>

          <div v-if="totalPages > 1" class="queue-footer-meta">
            <span class="tabular-nums" style="font-size: 12px; color: #5d6270">
              แสดง {{ pageOffset + 1 }}–{{ pageOffset + pagedEntries.length }} จาก {{ entries.length }} รายการ
            </span>
          </div>

          <nav
            v-if="totalPages > 1"
            class="queue-pagination"
            aria-label="เปลี่ยนหน้ารายชื่อผู้สมัคร"
          >
            <button
              v-if="totalPages > 2"
              type="button"
              class="page-btn"
              :disabled="currentPage <= 1"
              title="หน้าแรกสุด"
              aria-label="หน้าแรกสุด"
              @click="goToPage(1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="11 17 6 12 11 7" />
                <polyline points="18 17 13 12 18 7" />
              </svg>
            </button>

            <button
              type="button"
              class="page-btn"
              :disabled="currentPage <= 1"
              aria-label="หน้าก่อนหน้า"
              @click="goToPage(currentPage - 1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="15 18 9 12 15 6" />
              </svg>
            </button>

            <template v-for="item in visiblePages">
              <template v-if="item.type === 'ellipsis'">
                <input
                  v-if="editingEllipsis === `bot-${item.key}`"
                  :key="`bot-in-${item.key}`"
                  ref="jumpInput"
                  v-model="jumpPageInput"
                  type="number"
                  min="1"
                  :max="totalPages"
                  class="page-jump-input tabular-nums"
                  aria-label="กรอกเลขหน้า"
                  @keydown.enter.prevent="commitJumpPage"
                  @keydown.escape.prevent="cancelJumpPage"
                  @blur="commitJumpPage"
                />
                <button
                  v-else
                  :key="`bot-${item.key}`"
                  type="button"
                  class="page-ellipsis"
                  title="คลิกเพื่อกรอกเลขหน้า"
                  aria-label="กรอกเลขหน้า"
                  @click="startJumpPage(`bot-${item.key}`)"
                >
                  …
                </button>
              </template>
              <button
                v-else
                :key="`bot-${item.key}`"
                type="button"
                class="page-btn tabular-nums"
                :class="{ 'page-btn--active': item.value === currentPage }"
                :aria-current="item.value === currentPage ? 'page' : undefined"
                @click="goToPage(item.value)"
              >
                {{ item.value }}
              </button>
            </template>

            <button
              type="button"
              class="page-btn"
              :disabled="currentPage >= totalPages"
              aria-label="หน้าถัดไป"
              @click="goToPage(currentPage + 1)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="9 18 15 12 9 6" />
              </svg>
            </button>

            <button
              v-if="totalPages > 2"
              type="button"
              class="page-btn"
              :disabled="currentPage >= totalPages"
              title="หน้าสุดท้าย"
              aria-label="หน้าสุดท้าย"
              @click="goToPage(totalPages)"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <polyline points="13 17 18 12 13 7" />
                <polyline points="6 17 11 12 6 7" />
              </svg>
            </button>
          </nav>

          <div class="d-flex align-center" style="gap: 8px">
            <button
              v-if="compareCandidates.length >= 2"
              type="button"
              class="nx-btn nx-btn-soft flex-grow-1"
              style="height: 36px; font-weight: 600"
              @click="compareOpen = true"
            >
              เปรียบเทียบ {{ compareCandidates.length }} คน
            </button>

            <button
              type="button"
              class="nx-btn"
              :class="compareCandidates.length >= 2 ? '' : 'w-100'"
              style="height: 36px; font-weight: 500; background: #fafbfd"
              :disabled="isScanningAny"
              @click="$store.dispatch('rescanAll')"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                <polyline points="23 4 23 10 17 10" />
                <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" />
              </svg>
              สแกนซ้ำ
            </button>
          </div>
        </div>

        <p v-if="fileError" class="mt-3 mb-0" style="font-size: 12px; font-weight: 500; color: #b42318">
          {{ fileError }}
        </p>

        <input
          ref="fileInput"
          type="file"
          multiple
          :accept="acceptedFileAttr"
          style="display: none"
          @change="onFilePick"
        />
      </aside>

      <!-- RIGHT DETAIL -->
      <section style="min-width: 0">
        <div
          v-if="!selectedEntry"
          class="iscan-card d-flex flex-column align-center justify-center text-center"
          style="min-height: 260px; padding: 48px"
        >
          <div style="font-size: 15px; font-weight: 600; color: #14161c">ยังไม่ได้เลือกไฟล์เรซูเม่</div>
          <div style="font-size: 13.5px; color: #5d6270; margin-top: 4px">
            เลือกไฟล์ทางซ้ายเพื่อเริ่มประเมินผู้สมัคร
          </div>
        </div>

        <div
          v-else-if="selectedEntry.status === 'scanning' || selectedEntry.status === 'pending'"
          class="iscan-card d-flex flex-column align-center justify-center text-center"
          style="min-height: 260px; padding: 48px"
        >
          <v-progress-circular indeterminate size="28" width="2.5" color="primary" class="mb-3" />
          <div style="font-size: 15px; font-weight: 600; color: #14161c">
            กำลังอ่านและประเมิน {{ selectedEntry.name }}…
          </div>
        </div>

        <div
          v-else-if="selectedEntry.status === 'error'"
          class="iscan-card d-flex flex-column align-center justify-center text-center"
          style="min-height: 260px; padding: 48px"
        >
          <div style="font-size: 15px; font-weight: 600; color: #b42318">ไม่สามารถวิเคราะห์ไฟล์นี้ได้</div>
          <div style="font-size: 13.5px; color: #5d6270; margin-top: 4px">{{ selectedEntry.error }}</div>
        </div>

        <ScanResults
          v-else-if="selectedEntry.report"
          :report="selectedEntry.report"
          :filename="selectedEntry.name"
          :job-title="selectedEntry.jobTitle"
          :file-url="previewUrl"
          :initial-save-status="selectedEntry.saveStatus"
          :duplicate="duplicateInfo[selectedEntry.id] || null"
          @saved="(patch) => $store.commit('UPDATE_ENTRY', { id: selectedEntry.id, patch })"
          @select-entry="focusEntry"
          @select-recommended-job="onSelectRecommendedJob"
        />
      </section>
    </div>

    <ConfirmDialog
      :open="confirmState.open"
      :title="confirmState.title"
      :message="confirmState.message"
      :highlight="confirmState.highlight"
      :confirm-text="confirmState.confirmText"
      @cancel="confirmState.open = false"
      @confirm="executeConfirm"
    />

    <RoleCompareDrawer
      :open="roleCompare.open && !!selectedEntry && !!selectedEntry.report"
      :report="selectedEntry && selectedEntry.report"
      :current-title="selectedEntry ? selectedEntry.jobTitle : ''"
      :profile="roleCompare.profile"
      :filename="selectedEntry ? selectedEntry.name : ''"
      :file-url="previewUrl"
      @close="roleCompare.open = false"
      @apply="applyComparedRole"
      @compare-other="onSelectRecommendedJob"
    />

    <CandidateCompareModal
      :open="compareOpen"
      :entries="compareCandidates"
      @close="compareOpen = false"
      @select-entry="compareOpen = false; selectSingle($event)"
    />
  </div>
</template>

<script>
import { mapGetters, mapState } from "vuex";
import CandidateCompareModal from "@/components/scanner/CandidateCompareModal.vue";
import RoleCompareDrawer from "@/components/scanner/RoleCompareDrawer.vue";
import ScanResults from "@/components/scanner/ScanResults.vue";
import ConfirmDialog from "@/components/ui/ConfirmDialog.vue";
import RolePicker from "@/components/ui/RolePicker.vue";
import {
  computeRangeIds,
  computeToggleIds,
  isEditableTarget,
  isSelectAllShortcut,
} from "@/utils/multiSelect";
import {
  ACCEPTED_FILE_ATTR,
  candidateDisplayName,
  formatBytes,
  profileOptions as toProfileOptions,
  scorePillStyle,
} from "@/utils/scanner";

const PAGE_SIZE = 10;

export default {
  name: "ScannerView",
  components: { CandidateCompareModal, RoleCompareDrawer, ScanResults, ConfirmDialog, RolePicker },
  data() {
    return {
      acceptedFileAttr: ACCEPTED_FILE_ATTR,
      roleCompare: { open: false, profile: null },
      dragging: false,
      compareOpen: false,
      currentPage: 1,
      editingEllipsis: null,
      jumpPageInput: "",
      multiSelectedIds: [],
      lastAnchorId: null,
      confirmState: {
        open: false,
        title: "",
        message: "",
        highlight: "",
        confirmText: "ยืนยันลบ",
        onConfirm: null,
      },
    };
  },
  computed: {
    ...mapState(["entries", "profiles", "fileError", "duplicateCheckFailed"]),
    ...mapGetters(["selectedEntry", "defaultProfile", "isScanningAny", "duplicateInfo"]),
    duplicateIds() {
      return this.entries.filter((e) => this.duplicateInfo[e.id]).map((e) => e.id);
    },
    defaultProfileId() {
      return this.$store.state.defaultProfileId || "";
    },
    profileOptions() {
      return toProfileOptions(this.profiles);
    },
    hasMultipleDone() {
      return this.entries.filter((e) => e.status === "done" && e.report).length >= 2;
    },
    previewUrl() {
      if (!this.selectedEntry) return null;
      return this.$store.getters.getFileUrl(this.selectedEntry.id);
    },
    activeMultiIds() {
      const idSet = new Set(this.entries.map((e) => e.id));
      return this.multiSelectedIds.filter((id) => idSet.has(id));
    },
    totalPages() {
      return Math.max(1, Math.ceil(this.entries.length / PAGE_SIZE));
    },
    pageOffset() {
      return (this.currentPage - 1) * PAGE_SIZE;
    },
    pagedEntries() {
      return this.entries.slice(this.pageOffset, this.pageOffset + PAGE_SIZE);
    },
    visiblePages() {
      const total = this.totalPages;
      const cur = this.currentPage;
      if (total <= 5) {
        return Array.from({ length: total }, (_, i) => ({
          type: "page",
          key: `p-${i + 1}`,
          value: i + 1,
        }));
      }
      let start = Math.max(1, cur - 1);
      let end = start + 2;
      if (end >= total - 1) {
        start = Math.max(1, total - 3);
        end = total;
      }
      const items = [];
      for (let p = start; p <= end; p++) {
        items.push({ type: "page", key: `p-${p}`, value: p });
      }
      if (end < total - 1) {
        items.push({ type: "ellipsis", key: "el-r" });
        items.push({ type: "page", key: `p-${total}`, value: total });
      } else if (end === total - 1) {
        items.push({ type: "page", key: `p-${total}`, value: total });
      }
      return items;
    },
    compareCandidates() {
      if (this.activeMultiIds.length < 2) return [];
      const selected = new Set(this.activeMultiIds);
      return this.entries
        .filter((e) => selected.has(e.id) && e.status === "done" && e.report)
        .slice(0, 4);
    },
  },
  watch: {
    // The compare panel belongs to one candidate: close it when another is selected
    "selectedEntry.id"() {
      this.roleCompare = { open: false, profile: null };
    },
    totalPages(tp) {
      if (this.currentPage > tp) this.currentPage = tp;
    },
  },
  mounted() {
    document.addEventListener("keydown", this.onGlobalKeyDown, true);
    // Saved candidates may have changed since the last visit
    if (this.entries.length) this.$store.dispatch("checkDuplicates");
  },
  beforeDestroy() {
    document.removeEventListener("keydown", this.onGlobalKeyDown, true);
  },
  methods: {
    displayName: candidateDisplayName,
    formatBytes,
    scorePillStyle,
    goToPage(page) {
      const clamped = Math.max(1, Math.min(this.totalPages, page));
      this.currentPage = clamped;
    },
    startJumpPage(key) {
      this.editingEllipsis = key;
      this.jumpPageInput = "";
      this.$nextTick(() => {
        const ref = this.$refs.jumpInput;
        const el = Array.isArray(ref) ? ref[0] : ref;
        if (el) el.focus();
      });
    },
    commitJumpPage() {
      if (!this.editingEllipsis) return;
      const num = parseInt(String(this.jumpPageInput).trim(), 10);
      this.editingEllipsis = null;
      this.jumpPageInput = "";
      if (!Number.isNaN(num) && num >= 1) {
        this.goToPage(num);
      }
    },
    cancelJumpPage() {
      this.editingEllipsis = null;
      this.jumpPageInput = "";
    },
    isMultiChecked(id) {
      return this.activeMultiIds.includes(id);
    },
    isHighlighted(id) {
      if (this.isMultiChecked(id)) return true;
      return this.activeMultiIds.length === 0 && this.selectedEntry && this.selectedEntry.id === id;
    },
    mustMatched(entry) {
      return entry.report?.hrDecision?.must_have_matched?.length || 0;
    },
    mustTotal(entry) {
      const d = entry.report?.hrDecision;
      return d ? (d.must_have_matched?.length || 0) + (d.must_have_missing?.length || 0) : 0;
    },
    entryCriteriaId(entry) {
      if (this.profiles.some((p) => p.id === entry.criteriaId)) return entry.criteriaId;
      const byTitle = this.profiles.find(
        (p) => p.jobTitle.trim().toLowerCase() === (entry.jobTitle || "").trim().toLowerCase()
      );
      return byTitle ? byTitle.id : this.defaultProfileId;
    },
    selectSingle(entryId) {
      if (this.activeMultiIds.length > 0) this.multiSelectedIds = [];
      this.lastAnchorId = entryId;
      this.$store.commit("SET_SELECTED_ID", entryId);
    },
    focusEntry(entryId) {
      const idx = this.entries.findIndex((e) => e.id === entryId);
      if (idx < 0) return;
      this.goToPage(Math.floor(idx / PAGE_SIZE) + 1);
      this.selectSingle(entryId);
    },
    showNextDuplicate() {
      const ids = this.duplicateIds;
      // Not on a duplicate yet: indexOf gives -1, so this starts at the first one
      this.focusEntry(ids[(ids.indexOf(this.selectedEntry?.id) + 1) % ids.length]);
    },
    toggleMultiSelect(entryId) {
      this.multiSelectedIds = computeToggleIds(
        this.activeMultiIds,
        entryId,
        this.selectedEntry?.id
      );
      this.lastAnchorId = entryId;
      this.$store.commit("SET_SELECTED_ID", entryId);
    },
    selectContiguousRange(targetId) {
      const anchor = this.lastAnchorId || this.selectedEntry?.id;
      const range = computeRangeIds(
        this.entries.map((e) => e.id),
        anchor,
        targetId
      );
      if (!range) return false;
      this.multiSelectedIds = range;
      this.$store.commit("SET_SELECTED_ID", targetId);
      return true;
    },
    handleRankBadgeClick(e, entryId) {
      if (e.shiftKey && this.selectContiguousRange(entryId)) return;
      this.toggleMultiSelect(entryId);
    },
    handleCardClick(e, entryId) {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        this.toggleMultiSelect(entryId);
        return;
      }
      if (e.shiftKey) {
        e.preventDefault();
        if (this.selectContiguousRange(entryId)) return;
      }
      this.selectSingle(entryId);
    },
    onGlobalKeyDown(e) {
      if (isEditableTarget(e.target)) return;
      if (e.key === "Escape" && this.activeMultiIds.length > 0) {
        this.multiSelectedIds = [];
        return;
      }
      if (isSelectAllShortcut(e) && this.entries.length >= 2) {
        e.preventDefault();
        if (this.activeMultiIds.length === this.entries.length) {
          this.multiSelectedIds = [];
        } else {
          this.multiSelectedIds = this.entries.map((item) => item.id);
          this.lastAnchorId = this.entries[0].id;
        }
      }
    },
    executeConfirm() {
      const fn = this.confirmState.onConfirm;
      this.confirmState.open = false;
      this.confirmState.onConfirm = null;
      if (typeof fn === "function") fn();
    },
    clearAll() {
      const count = this.entries.length;
      if (!count) return;
      this.confirmState = {
        open: true,
        title: "ยืนยันการล้างรายการทั้งหมด",
        message: `คุณต้องการลบรายการเรซูเม่ทั้งหมด ${count} รายการ ใช่หรือไม่?`,
        highlight: "",
        confirmText: `ลบทั้งหมด ${count} รายการ`,
        onConfirm: () => {
          this.multiSelectedIds = [];
          this.$store.commit("CLEAR_ALL");
        },
      };
    },
    removeEntry(id) {
      const targets =
        this.isMultiChecked(id) && this.activeMultiIds.length >= 2
          ? [...this.activeMultiIds]
          : [id];
      const count = targets.length;
      const firstEntry = this.entries.find((e) => e.id === targets[0]);
      const name = count === 1 && firstEntry ? this.displayName(firstEntry) : "";
      const msg = name
        ? `คุณต้องการลบ ${name} 1 รายการ ออกจากรายการใช่หรือไม่?`
        : `คุณต้องการลบรายการที่เลือกทั้งหมด ${count} รายการ ใช่หรือไม่?`;
      this.confirmState = {
        open: true,
        title: "ยืนยันการลบรายการ",
        message: msg,
        highlight: name,
        confirmText: `ลบ ${count} รายการ`,
        onConfirm: () => {
          const delSet = new Set(targets);
          this.multiSelectedIds = this.multiSelectedIds.filter((x) => !delSet.has(x));
          for (const tid of targets) {
            this.$store.commit("REMOVE_ENTRY", tid);
          }
        },
      };
    },
    onFilePick(e) {
      const files = e.target.files ? Array.from(e.target.files) : [];
      e.target.value = "";
      if (files.length) this.$store.dispatch("addAndScanFiles", files);
    },
    onDrop(e) {
      this.dragging = false;
      const files = e.dataTransfer?.files ? Array.from(e.dataTransfer.files) : [];
      if (files.length) this.$store.dispatch("addAndScanFiles", files);
    },
    onChangeDefaultProfile(id) {
      this.$store.commit("SET_DEFAULT_PROFILE_ID", id);
    },
    async onChangeEntryCriteria(entryId, pid) {
      const prof = this.profiles.find((p) => p.id === pid);
      if (!prof) return;
      if (this.isMultiChecked(entryId) && this.activeMultiIds.length >= 2) {
        await this.$store.dispatch("setMultipleEntriesCriteria", {
          entryIds: this.activeMultiIds,
          profile: prof,
        });
      } else {
        await this.$store.dispatch("setEntryCriteria", { entryId, profile: prof });
      }
    },
    /** Opens the side panel that compares the candidate against another position (view only). */
    onSelectRecommendedJob(job) {
      if (!this.selectedEntry) return;
      const prof =
        this.profiles.find((p) => p.id === job.job_id) ||
        this.profiles.find((p) => p.jobTitle.trim().toLowerCase() === (job.position || "").trim().toLowerCase());
      if (prof) {
        this.roleCompare = { open: true, profile: prof };
      }
    },
    /** "ใช้ตำแหน่งนี้แทน" in the compare panel: switch the entry's position for real. */
    applyComparedRole(profile) {
      if (this.selectedEntry && profile) {
        this.$store.dispatch("setEntryCriteria", { entryId: this.selectedEntry.id, profile });
      }
      this.roleCompare = { open: false, profile: null };
    },
  },
};
</script>

<style scoped>
.scanner-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  align-items: start;
}

@media (min-width: 960px) {
  .scanner-layout {
    grid-template-columns: 320px minmax(0, 1fr);
    align-items: start;
  }
}

@media (min-width: 1280px) {
  .scanner-layout {
    grid-template-columns: 360px minmax(0, 1fr);
  }
}

@media print {
  .scanner-layout {
    display: block !important;
  }
}

.scanner-sidebar {
  padding: 16px;
}

.scanner-queue {
  gap: 10px;
}

.scanner-queue-list {
  gap: 7px;
  padding: 2px;
}

@media (min-width: 960px) {
  .scanner-queue-list--paged {
    min-height: 888px;
  }
}

.queue-footer-meta {
  display: flex;
  justify-content: center;
  padding-top: 0;
}

.queue-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  max-width: 100%;
  padding: 4px 0 0;
  border-top: 1px solid #eef0f3;
}

.queue-pagination--top {
  border-top: none;
  border-bottom: 1px solid #eef0f3;
  padding: 0 0 4px;
}

.page-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 26px;
  padding: 0 4px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #5d6270;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 140ms ease, color 140ms ease;
}

.page-ellipsis {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 26px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #8b909d;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  user-select: none;
  flex-shrink: 0;
  transition: background-color 140ms ease, color 140ms ease;
}

.page-ellipsis:hover {
  background: #f4f5f7;
  color: #2347c8;
}

.page-jump-input {
  width: 40px;
  height: 26px;
  padding: 0 4px;
  border-radius: 7px;
  border: 1.5px solid #2347c8;
  background: #ffffff;
  color: #14161c;
  font-size: 12.5px;
  font-weight: 600;
  text-align: center;
  outline: none;
  flex-shrink: 0;
  -moz-appearance: textfield;
}

.page-jump-input::-webkit-outer-spin-button,
.page-jump-input::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}

.page-btn:hover:not(:disabled):not(.page-btn--active) {
  background: #f4f5f7;
  color: #14161c;
}

.page-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.page-btn--active {
  background: #2347c8;
  color: #ffffff;
}

.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 28px 16px;
  border-radius: 14px;
  border: 1.5px dashed rgba(0, 0, 0, 0.16);
  background: rgba(244, 245, 247, 0.45);
  cursor: pointer;
  transition: border-color 150ms ease, background-color 150ms ease;
}

.dropzone:hover,
.dropzone--active {
  border-color: #2347c8;
  background: rgba(238, 241, 251, 0.65);
}

.cand-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #f8f9fb;
  border: 1px solid transparent;
  cursor: pointer;
  user-select: none;
  transition: background-color 150ms ease;
}

.cand-card:hover {
  background: #f1f3f7;
}

.cand-card--active {
  background: #eef2ff !important;
  border-color: transparent !important;
  box-shadow: none !important;
}

.rank-badge {
  display: flex;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: rgba(0, 0, 0, 0.05);
  color: #5d6270;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease;
}

.rank-badge:hover {
  background: rgba(35, 71, 200, 0.15);
  color: #16308f;
}

.rank-badge--active {
  background: rgba(35, 71, 200, 0.15);
  color: #16308f;
}

.rank-badge--multi {
  background: #2347c8 !important;
  color: #ffffff !important;
}

.dup-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-shrink: 0;
  padding: 8px 12px;
  border: 1px solid #f3cfa9;
  border-radius: 10px;
  background: #fff7ed;
  color: #9a4a06;
  font-size: 12.5px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.dup-banner-action {
  flex-shrink: 0;
  text-decoration: underline;
}

.dup-failed {
  font-size: 12px;
  color: #b42318;
}

.dup-failed button {
  font-weight: 600;
  text-decoration: underline;
}

.dup-badge {
  flex-shrink: 0;
  padding: 1px 7px;
  border-radius: 8px;
  background: #edf0f5;
  color: #475569;
  font-size: 11.5px;
  font-weight: 600;
}

.dup-badge--certain {
  background: #fff1e5;
  color: #9a4a06;
}

.score-pill {
  flex-shrink: 0;
  border-radius: 8px;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 700;
}

.remove-btn {
  display: flex;
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #5d6270;
  cursor: pointer;
}

.remove-btn:hover:not(:disabled) {
  background: #fdecec;
  color: #b42318;
}

.spinner-sm {
  width: 14px;
  height: 14px;
  flex-shrink: 0;
  border-radius: 9999px;
  border: 2px solid #2347c8;
  border-top-color: transparent;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
