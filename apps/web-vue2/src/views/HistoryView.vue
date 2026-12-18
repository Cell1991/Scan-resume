<template>
  <div>
    <h1 class="no-print font-weight-bold mb-5" style="font-size: 24px; letter-spacing: -0.02em; color: #14161c">
      ประวัติ
    </h1>

    <div class="history-layout">
      <!-- LEFT: FILTERS ONLY -->
      <aside class="no-print iscan-card pa-4 d-flex flex-column history-filters" style="gap: 12px">
        <div style="font-size: 13px; font-weight: 600; color: #3a3f4b">ตัวกรอง</div>
        <div class="search-box">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="#5d6270" stroke-width="2" aria-hidden="true">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            v-model="query"
            type="text"
            placeholder="ค้นหาชื่อ อีเมล หรือตำแหน่ง…"
            class="search-input"
            @input="debouncedLoad"
          />
          <button
            v-if="query"
            type="button"
            class="clear-search-btn"
            aria-label="ล้างคำค้นหา"
            @click="query = ''; loadList()"
          >
            ×
          </button>
        </div>
        <div class="pos-panel">
          <div class="d-flex align-center justify-space-between" style="gap: 8px">
            <span style="font-size: 14px; font-weight: 700; color: #14161c">ตำแหน่งงาน</span>
            <span class="tabular-nums" style="font-size: 12px; color: #5d6270">{{ jobFilters.length }} ตำแหน่ง</span>
          </div>

          <div class="pos-search">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#5d6270" stroke-width="2" aria-hidden="true">
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
            <input v-model="positionSearch" type="text" placeholder="ค้นหาตำแหน่งหรือสายงาน…" aria-label="ค้นหาตำแหน่งงาน" />
            <button v-if="positionSearch" type="button" class="clear-search-btn" aria-label="ล้างคำค้นหาตำแหน่ง" @click="positionSearch = ''">
              ×
            </button>
          </div>

          <div class="pos-list">
            <button
              type="button"
              class="pos-item"
              :class="{ 'pos-item--active': !jobFilter }"
              :aria-pressed="!jobFilter ? 'true' : 'false'"
              @click="selectJobFilter('')"
            >
              <span class="pos-item-title">ทุกตำแหน่ง</span>
              <span class="pos-item-meta tabular-nums">ผู้สมัคร {{ totalApplicants }} คน</span>
            </button>

            <div v-if="groupedPositions.length === 0" class="pos-empty">ไม่พบตำแหน่งที่ตรงกับคำค้นหา</div>
            <div v-for="group in groupedPositions" :key="group.category" class="d-flex flex-column" style="gap: 4px">
              <button
                type="button"
                class="pos-group"
                :class="{ 'pos-group--active': group.items.some((it) => it.value === jobFilter), 'pos-group--static': positionSearch.trim() }"
                :aria-expanded="isGroupOpen(group) ? 'true' : 'false'"
                @click="toggleGroup(group.category)"
              >
                <span class="d-flex align-center" style="gap: 6px; min-width: 0">
                  <svg
                    v-if="!positionSearch.trim()"
                    viewBox="0 0 24 24"
                    width="13"
                    height="13"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.2"
                    class="pos-chevron"
                    :class="{ 'pos-chevron--open': isGroupOpen(group) }"
                    aria-hidden="true"
                  >
                    <polyline points="9 6 15 12 9 18" />
                  </svg>
                  <span class="text-truncate">{{ group.category }}</span>
                </span>
                <span class="pos-count tabular-nums">{{ group.items.length }}</span>
              </button>

              <div v-if="isGroupOpen(group)" class="d-flex flex-column" style="gap: 5px; padding-left: 4px">
                <button
                  v-for="opt in group.items"
                  :key="opt.value"
                  type="button"
                  class="pos-item"
                  :class="{ 'pos-item--active': opt.value === jobFilter }"
                  :aria-pressed="opt.value === jobFilter ? 'true' : 'false'"
                  :title="opt.label"
                  @click="selectJobFilter(opt.value)"
                >
                  <span class="pos-item-title">{{ opt.label }}</span>
                  <span class="pos-item-meta tabular-nums" :class="{ 'pos-item-meta--none': !opt.count }">
                    {{ opt.count ? `ผู้สมัคร ${opt.count} คน` : "ยังไม่มีผู้สมัคร" }}
                  </span>
                </button>
              </div>
            </div>
          </div>
        </div>

        <div>
          <button
            type="button"
            class="nx-btn"
            style="height: 36px; padding: 0 10px; font-size: 13px; width: 100%"
            :disabled="items.length === 0"
            title="ส่งออกรายชื่อเป็นไฟล์ CSV สำหรับ Excel"
            @click="exportCsv"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#2347c8" stroke-width="2" aria-hidden="true">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7 10 12 15 17 10" />
              <line x1="12" y1="15" x2="12" y2="3" />
            </svg>
            ส่งออก CSV
          </button>
        </div>
      </aside>

      <!-- RIGHT: CANDIDATE LIST -->
      <section class="no-print iscan-card pa-4 d-flex flex-column" style="gap: 12px; min-width: 0">
        <div class="list-heading">
          <span class="list-heading-kicker">{{ jobFilter ? "ตำแหน่งงาน" : "ผู้สมัครทั้งหมด" }}</span>
          <h2 class="list-heading-title text-truncate" :title="jobFilter || 'ทุกตำแหน่ง'">
            {{ jobFilter || "ทุกตำแหน่ง" }}
          </h2>
        </div>
        <div v-if="!loading && items.length > 0" class="d-flex align-center justify-space-between" style="gap: 12px">
          <div class="d-flex flex-wrap align-center" style="gap: 6px 14px; min-width: 0">
            <span style="font-size: 13px; color: #5d6270">ผู้สมัคร {{ items.length }} คน · เรียงจากคะแนนสูงสุด</span>
            <span class="status-legend" aria-label="สีของการ์ดบอกสถานะ">
              <span v-for="(meta, key) in STATUS_META" :key="key" class="status-legend-item">
                <span class="status-dot" :class="`status-dot--${key}`" />{{ meta.label }}
              </span>
            </span>
          </div>
          <div class="view-toggle" role="group" aria-label="รูปแบบการแสดงรายชื่อ">
            <button
              type="button"
              class="view-toggle-btn"
              :class="{ 'view-toggle-btn--on': viewMode === 'list' }"
              :aria-pressed="viewMode === 'list' ? 'true' : 'false'"
              title="แสดงเป็นรายการ"
              @click="setViewMode('list')"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <line x1="8" y1="6" x2="21" y2="6" /><line x1="8" y1="12" x2="21" y2="12" /><line x1="8" y1="18" x2="21" y2="18" />
                <line x1="3" y1="6" x2="3.01" y2="6" /><line x1="3" y1="12" x2="3.01" y2="12" /><line x1="3" y1="18" x2="3.01" y2="18" />
              </svg>
              รายการ
            </button>
            <button
              type="button"
              class="view-toggle-btn"
              :class="{ 'view-toggle-btn--on': viewMode === 'card' }"
              :aria-pressed="viewMode === 'card' ? 'true' : 'false'"
              title="แสดงเป็นการ์ด"
              @click="setViewMode('card')"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" />
                <rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" />
              </svg>
              การ์ด
            </button>
          </div>
        </div>
        <div v-if="loading" class="text-center py-8" style="font-size: 13.5px; color: #5d6270">
          กำลังโหลด…
        </div>

        <div v-else-if="items.length === 0" class="d-flex flex-column align-center text-center py-8 px-2" style="gap: 10px">
          <div class="font-weight-bold" style="font-size: 14px; color: #14161c">
            {{ jobFilter ? "ไม่พบผู้สมัครตามตัวกรองนี้" : "ยังไม่มีรายชื่อที่บันทึกไว้" }}
          </div>
          <p v-if="!jobFilter" class="mb-0" style="font-size: 12.5px; line-height: 1.6; color: #5d6270; max-width: 230px">
            สแกนเรซูเม่แล้วกดคัดเลือกผู้สมัคร เพื่อเก็บประวัติไว้ดูย้อนหลังที่นี่
          </p>
          <router-link
            v-if="!jobFilter"
            to="/"
            class="nx-btn nx-btn-primary text-decoration-none mt-1"
            style="width: 100%; height: 42px; font-size: 14.5px; border-radius: 12px"
          >
            ไปหน้าสแกนเรซูเม่
          </router-link>
        </div>

        <div v-else-if="viewMode === 'list'" class="hist-list" role="list">
          <div class="hist-line hist-line--head" aria-hidden="true">
            <span />
            <span>ผู้สมัคร</span>
            <span class="hist-line-job">{{ jobFilter ? "ทักษะหลักที่ตรง" : "ตำแหน่ง" }}</span>
            <span class="hist-line-status">{{ jobFilter ? "ทักษะเสริมที่ตรง" : "ทักษะหลักที่ตรง" }}</span>
            <span class="hist-line-score">คะแนน</span>
            <span />
          </div>
          <div
            v-for="(item, idx) in items"
            :key="item.id"
            role="listitem"
            tabindex="0"
            class="hist-line"
            :class="[`status-${statusKey(item)}`, { 'hist-row--active': isHighlighted(item.id) }]"
            :title="`สถานะ: ${statusMeta(item.status).label}`"
            @click="handleCardClick($event, item.id)"
            @keydown.enter.prevent="selectSingle(item.id)"
          >
            <button
              v-if="items.length >= 2"
              type="button"
              class="rank-badge"
              :class="{
                'rank-badge--multi': isMultiChecked(item.id),
                'rank-badge--active': !isMultiChecked(item.id) && isHighlighted(item.id),
              }"
              :aria-label="`เลือก ${item.candidate_name}`"
              :aria-pressed="isMultiChecked(item.id) ? 'true' : 'false'"
              title="คลิกเพื่อเลือกหลายรายการ"
              @click.stop.prevent="handleBadgeClick($event, item.id)"
            >
              {{ idx + 1 }}
            </button>
            <span v-else aria-hidden="true" />
            <span class="hist-line-who">
              <span
                class="hist-line-name font-weight-bold text-truncate"
                :style="{ color: isHighlighted(item.id) ? '#16308f' : '#14161c' }"
                :title="item.candidate_name"
              >
                {{ item.candidate_name }}
              </span>
              <span class="d-flex align-center" style="gap: 6px; min-width: 0">
                <span v-if="item.created_at" class="hist-line-date text-truncate">{{ formatDate(item.created_at) }}</span>
                <span v-if="!item.reviewed" class="unreviewed-dot flex-shrink-0">ยังไม่ตรวจ</span>
              </span>
            </span>
            <span v-if="jobFilter" class="hist-line-job hist-skills" :title="skillTitle('ทักษะหลัก', mustSkills(item))">
              <template v-if="mustSkills(item).length">
                <span v-for="skill in mustSkills(item).slice(0, 3)" :key="skill" class="skill-chip">{{ skill }}</span>
                <span v-if="mustSkills(item).length > 3" class="skill-more">+{{ mustSkills(item).length - 3 }}</span>
              </template>
              <span v-else class="skill-none">ไม่มีที่ตรง</span>
            </span>
            <span v-else class="hist-line-job text-truncate" :title="item.job_title || item.filename">
              {{ item.job_title || item.filename }}
            </span>
            <span
              class="hist-line-status hist-skills"
              :title="jobFilter ? skillTitle('ทักษะเสริม', niceSkills(item)) : skillTitle('ทักษะหลัก', mustSkills(item))"
            >
              <template v-if="(jobFilter ? niceSkills(item) : mustSkills(item)).length">
                <span
                  v-for="skill in (jobFilter ? niceSkills(item) : mustSkills(item)).slice(0, 2)"
                  :key="skill"
                  class="skill-chip"
                  :class="{ 'skill-chip--nice': jobFilter }"
                >{{ skill }}</span>
                <span v-if="(jobFilter ? niceSkills(item) : mustSkills(item)).length > 2" class="skill-more">
                  +{{ (jobFilter ? niceSkills(item) : mustSkills(item)).length - 2 }}
                </span>
              </template>
              <span v-else class="skill-none">ไม่มีที่ตรง</span>
            </span>
            <span class="hist-score tabular-nums" :style="scorePillStyle(item.score, isHighlighted(item.id))">
              {{ item.score }}
            </span>
            <button
              type="button"
              class="hist-remove-btn"
              :aria-label="
                isMultiChecked(item.id) && activeMultiIds.length >= 2
                  ? `ลบที่เลือก ${activeMultiIds.length} รายการ`
                  : `ลบ ${item.candidate_name}`
              "
              @click.stop="removeItemOrSelected(item.id)"
            >
              <svg viewBox="0 0 24 24" width="13.5" height="13.5" fill="none" stroke="currentColor" stroke-width="2">
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          </div>
        </div>

        <div v-else class="hist-grid">
          <div
            v-for="(item, idx) in items"
            :key="item.id"
            role="button"
            tabindex="0"
            class="hist-row"
            :class="[`status-${statusKey(item)}`, { 'hist-row--active': isHighlighted(item.id) }]"
            :title="`สถานะ: ${statusMeta(item.status).label}`"
            @click="handleCardClick($event, item.id)"
            @keydown.enter.prevent="selectSingle(item.id)"
          >
            <div class="d-flex justify-space-between align-center mb-1" style="gap: 8px">
              <div class="d-flex align-center flex-grow-1" style="gap: 8px; min-width: 0">
                <button
                  v-if="items.length >= 2"
                  type="button"
                  class="rank-badge"
                  :class="{
                    'rank-badge--multi': isMultiChecked(item.id),
                    'rank-badge--active': !isMultiChecked(item.id) && isHighlighted(item.id),
                  }"
                  :aria-label="`เลือก ${item.candidate_name}`"
                  :aria-pressed="isMultiChecked(item.id) ? 'true' : 'false'"
                  title="คลิกเพื่อเลือกหลายรายการ"
                  @click.stop.prevent="handleBadgeClick($event, item.id)"
                >
                  {{ idx + 1 }}
                </button>
                <span
                  class="font-weight-bold text-truncate"
                  :style="{ fontSize: '14px', color: isHighlighted(item.id) ? '#16308f' : '#14161c' }"
                >
                  {{ item.candidate_name }}
                </span>
              </div>
              <div class="d-flex align-center flex-shrink-0" style="gap: 6px">
                <span
                  v-if="!showSkillStats(item)"
                  class="hist-score tabular-nums"
                  :style="scorePillStyle(item.score, isHighlighted(item.id))"
                >
                  {{ item.score }}
                </span>
                <button
                  type="button"
                  class="hist-remove-btn"
                  :aria-label="
                    isMultiChecked(item.id) && activeMultiIds.length >= 2
                      ? `ลบที่เลือก ${activeMultiIds.length} รายการ`
                      : `ลบ ${item.candidate_name}`
                  "
                  @click.stop="removeItemOrSelected(item.id)"
                >
                  <svg viewBox="0 0 24 24" width="13.5" height="13.5" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              </div>
            </div>
            <div v-if="showSkillStats(item)" class="score-row mb-1">
              <div class="total-score">
                <span class="total-score-value tabular-nums">{{ item.score }}</span>
                <span class="total-score-label">คะแนน</span>
              </div>
            <div
              class="mini-stats"
              :style="{ gridTemplateColumns: `repeat(${item.skill_breakdown.length}, minmax(0, 1fr))` }"
            >
              <div v-for="g in item.skill_breakdown" :key="g.key" class="mini-stat" :title="highlightTitle(item)">
                <span class="mini-stat-head">
                  <span class="mini-stat-value tabular-nums">{{ g.score }}</span>
                  <span class="mini-stat-label">{{ g.label }}</span>
                </span>
                <span class="mini-stat-count">ตรง {{ g.matched }}/{{ g.total }}</span>
                <span class="mini-stat-track"><span class="mini-stat-fill" :style="{ width: `${g.score}%` }" /></span>
              </div>
            </div>
            </div>
            <div v-else-if="jobFilter" class="hist-skills mb-1" :title="highlightTitle(item)">
              <template v-if="item.highlights && item.highlights.length">
                <span v-for="skill in item.highlights.slice(0, 4)" :key="skill" class="skill-chip">{{ skill }}</span>
                <span v-if="item.highlights.length > 4" class="skill-more">+{{ item.highlights.length - 4 }}</span>
              </template>
              <span v-else class="skill-none">ไม่พบทักษะที่ตรง</span>
            </div>
            <div class="d-flex align-center" style="gap: 6px; font-size: 12px">
              <template v-if="!jobFilter">
                <span class="text-truncate" style="font-weight: 500; color: #2347c8">
                  {{ item.job_title || item.filename }}
                </span>
              </template>
              <span v-if="!item.reviewed" class="unreviewed-dot flex-shrink-0">ยังไม่ตรวจ</span>
            </div>
            <div class="hist-skills mt-1" :title="skillTitle('ทักษะหลัก', mustSkills(item))">
              <template v-if="mustSkills(item).length">
                <span v-for="skill in mustSkills(item).slice(0, 4)" :key="skill" class="skill-chip">{{ skill }}</span>
                <span v-if="mustSkills(item).length > 4" class="skill-more">+{{ mustSkills(item).length - 4 }}</span>
              </template>
              <span v-else class="skill-none">ไม่มีทักษะหลักที่ตรง</span>
            </div>
            <div v-if="item.created_at" class="text-truncate mt-1" style="font-size: 11px; color: #5d6270">
              {{ formatDate(item.created_at) }}
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- DETAIL DRAWER -->
    <transition name="drawer-fade">
      <div v-if="detail" class="drawer-backdrop" @click="closeDetail" />
    </transition>
    <transition name="drawer-slide">
      <aside
        v-if="detail"
        class="detail-drawer"
        role="dialog"
        aria-modal="true"
        :aria-label="`รายละเอียด ${detail.candidate_name}`"
      >
        <div class="drawer-top">
          <span style="font-size: 13px; color: #5d6270">รายละเอียดผู้สมัคร</span>
          <button type="button" class="drawer-close" aria-label="ปิดรายละเอียด" @click="closeDetail">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
        <div class="d-flex flex-column" style="gap: 16px">
          <!-- History tools: review state, pipeline status, notes, delete -->
          <div class="no-print iscan-card pa-4 history-tools">
            <div class="d-flex align-center flex-wrap" style="gap: 10px">
              <span class="review-badge" :class="detail.reviewed ? 'review-badge--done' : 'review-badge--todo'">
                {{ detail.reviewed ? "ตรวจแล้ว" : "ยังไม่ตรวจ" }}
              </span>
              <button
                type="button"
                class="nx-btn"
                :class="detail.reviewed ? 'nx-btn-ghost' : 'nx-btn-primary'"
                style="height: 36px; padding: 0 12px; font-size: 13px"
                :disabled="reviewSaving"
                @click="toggleReviewed"
              >
                {{ detail.reviewed ? "ทำเครื่องหมายว่ายังไม่ตรวจ" : "ทำเครื่องหมายว่าตรวจแล้ว" }}
              </button>
              <span style="font-size: 12.5px; color: #5d6270">
                ส่งเมื่อ {{ formatDate(detail.created_at) }}
                <template v-if="!detail.has_file"> · ไม่มีไฟล์ต้นฉบับ</template>
                <template v-else-if="fileLoading"> · กำลังโหลดไฟล์…</template>
              </span>
            </div>
            <div class="d-flex flex-wrap flex-sm-nowrap align-center" style="gap: 10px">
              <CustomSelect
                v-model="detail.status"
                :options="pipelineOptions"
                aria-label="สถานะการคัดเลือก"
                style="width: 165px; flex-shrink: 0"
                @change="saveMeta"
              />
              <input
                v-model="detail.notes"
                type="text"
                placeholder="บันทึกหมายเหตุ HR…"
                class="nx-input"
                style="width: auto; flex: 1 1 180px; min-width: 0; height: 38px; font-size: 13.5px"
                @change="saveMeta"
              />
              <button
                type="button"
                class="nx-btn nx-btn-ghost flex-shrink-0"
                style="height: 38px; color: #b42318"
                @click="removeCurrent"
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                  <path d="M10 11v6M14 11v6" />
                </svg>
                ลบรายการนี้
              </button>
            </div>
            <div class="d-flex flex-wrap align-center" style="gap: 10px">
              <span style="font-size: 12.5px; font-weight: 600; color: #3a3f4b">เทียบกับตำแหน่งอื่น</span>
              <RolePicker
                :key="`compare-${detail.id}`"
                value=""
                :options="positionOptions"
                hide-all-category
                no-fallback
                placeholder="เลือกตำแหน่งที่จะเทียบ…"
                aria-label="เลือกตำแหน่งที่จะเทียบกับผู้สมัคร"
                style="flex: 1 1 260px; max-width: 420px"
                @change="openRoleCompareById"
              />
              <span style="font-size: 12px; color: #5d6270">เทียบดูอย่างเดียว ข้อมูลที่บันทึกไว้ไม่เปลี่ยน</span>
            </div>
          </div>

          <!-- Same evaluation view as the scan page, read-only -->
          <ScanResults
            :key="detail.id"
            :report="detail.report"
            :filename="detail.filename"
            :job-title="detail.job_title"
            :file-url="fileUrl"
            read-only
            @select-recommended-job="openRoleCompare"
          />
        </div>
      </aside>
    </transition>

    <RoleCompareDrawer
      :open="roleCompare.open && !!detail"
      :report="detail && detail.report"
      :current-title="detail ? detail.job_title : ''"
      :profile="roleCompare.profile"
      :filename="detail ? detail.filename : ''"
      :allow-apply="false"
      @close="roleCompare.open = false"
    />

    <ConfirmDialog
      :open="confirmState.open"
      :title="confirmState.title"
      :message="confirmState.message"
      :highlight="confirmState.highlight"
      :confirm-text="confirmState.confirmText"
      @cancel="confirmState.open = false"
      @confirm="executeConfirm"
    />
  </div>
</template>

<script>
import RoleCompareDrawer from "@/components/scanner/RoleCompareDrawer.vue";
import ScanResults from "@/components/scanner/ScanResults.vue";
import RolePicker from "@/components/ui/RolePicker.vue";
import ConfirmDialog from "@/components/ui/ConfirmDialog.vue";
import CustomSelect from "@/components/ui/CustomSelect.vue";
import { mapState } from "vuex";
import { downloadCsvFile } from "@/utils/exportTable";
import {
  deleteScanHistory,
  fetchScanFile,
  getScanHistoryDetail,
  listHistoryJobTitles,
  listScanHistory,
  updateScanHistory,
} from "@/services/api";
import {
  computeRangeIds,
  computeToggleIds,
  isEditableTarget,
  isSelectAllShortcut,
} from "@/utils/multiSelect";
import { JOB_CATEGORY_ORDER, profileOptions, scorePillStyle } from "@/utils/scanner";

const STATUS_META = {
  new: { label: "รอตรวจ", color: "#5d6270" },
  shortlisted: { label: "คัดเลือกแล้ว", color: "#2347c8" },
  interview: { label: "นัดสัมภาษณ์", color: "#1e6b34" },
  rejected: { label: "ไม่ผ่าน", color: "#b42318" },
};

// Card grid or one candidate per row; remembered on this browser (a UI preference only)
const VIEW_KEY = "history-view-mode";

const PIPELINE_OPTIONS = [
  { value: "new", label: "รอตรวจ" },
  { value: "shortlisted", label: "คัดเลือกแล้ว" },
  { value: "interview", label: "นัดสัมภาษณ์" },
  { value: "rejected", label: "ไม่ผ่าน" },
];

export default {
  name: "HistoryView",
  components: { ScanResults, ConfirmDialog, CustomSelect, RoleCompareDrawer, RolePicker },
  data() {
    return {
      STATUS_META,
      query: "",
      jobFilter: "",
      viewMode: localStorage.getItem(VIEW_KEY) === "list" ? "list" : "card",
      reviewSaving: false,
      roleCompare: { open: false, profile: null },
      fileUrl: null,
      fileLoading: false,
      jobTitles: [],
      jobCounts: {},
      positionSearch: "",
      openGroups: [],
      items: [],
      loading: false,
      selectedId: null,
      detail: null,
      multiSelectedIds: [],
      lastAnchorId: null,
      timer: null,
      confirmState: {
        open: false,
        title: "",
        message: "",
        highlight: "",
        confirmText: "ยืนยันลบ",
        onConfirm: null,
      },
      pipelineOptions: PIPELINE_OPTIONS,
    };
  },
  computed: {
    ...mapState(["profiles"]),
    positionOptions() {
      return profileOptions(this.profiles);
    },
    /** Same positions as the scan and criteria pages, plus titles only found in history. */
    jobFilters() {
      const seen = new Set();
      const opts = [];
      for (const opt of profileOptions(this.profiles)) {
        if (seen.has(opt.label)) continue;
        seen.add(opt.label);
        opts.push({ ...opt, value: opt.label });
      }
      for (const title of [...this.jobTitles, this.jobFilter]) {
        if (title && !seen.has(title)) {
          seen.add(title);
          opts.push({ value: title, label: title, category: "อื่นๆ" });
        }
      }
      return opts.map((o) => ({ ...o, count: this.jobCounts[o.value] || 0 }));
    },
    totalApplicants() {
      return Object.values(this.jobCounts).reduce((sum, n) => sum + n, 0);
    },
    /** Positions by category, in the same order as the criteria page; search shows every match. */
    groupedPositions() {
      const q = this.positionSearch.trim().toLowerCase();
      const byCat = new Map();
      for (const opt of this.jobFilters) {
        const cat = opt.category || "อื่นๆ";
        if (q && !opt.label.toLowerCase().includes(q) && !cat.toLowerCase().includes(q)) continue;
        if (!byCat.has(cat)) byCat.set(cat, []);
        byCat.get(cat).push(opt);
      }
      const rank = (c) => {
        const i = JOB_CATEGORY_ORDER.indexOf(c);
        return i === -1 ? JOB_CATEGORY_ORDER.length - 1 : i;
      };
      return [...byCat.entries()]
        .sort((a, b) => rank(a[0]) - rank(b[0]))
        .map(([category, items]) => ({ category, items }));
    },
    activeMultiIds() {
      const ids = new Set(this.items.map((it) => it.id));
      return this.multiSelectedIds.filter((id) => ids.has(id));
    },
  },
  created() {
    this.loadList();
    this.loadJobTitles();
  },
  mounted() {
    document.addEventListener("keydown", this.onGlobalKeyDown, true);
  },
  beforeDestroy() {
    clearTimeout(this.timer);
    this.releaseFile();
    document.removeEventListener("keydown", this.onGlobalKeyDown, true);
  },
  methods: {
    scorePillStyle,
    async loadList() {
      this.loading = true;
      try {
        this.items = await listScanHistory({
          q: this.query || "",
          jobTitle: this.jobFilter,
          sort: "score", // highest score first
        });
      } finally {
        this.loading = false;
      }
    },
    debouncedLoad() {
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.loadList(), 250);
    },
    statusKey(item) {
      return STATUS_META[item.status] ? item.status : "new";
    },
    mustSkills(item) {
      return item.must_matched || [];
    },
    niceSkills(item) {
      return item.nice_matched || [];
    },
    skillTitle(group, skills) {
      return skills.length ? `${group}ที่ตรง: ${skills.join(", ")}` : `ไม่มี${group}ที่ตรง`;
    },
    showSkillStats(item) {
      return Boolean(this.jobFilter && item.skill_breakdown && item.skill_breakdown.length);
    },
    highlightTitle(item) {
      const skills = item.highlights || [];
      return skills.length ? `ทักษะที่ตรงตำแหน่ง: ${skills.join(", ")}` : "ไม่พบทักษะที่ตรงตำแหน่ง";
    },
    setViewMode(mode) {
      this.viewMode = mode;
      try {
        localStorage.setItem(VIEW_KEY, mode);
      } catch {
        // storage unavailable: the choice lasts for this visit only
      }
    },
    selectJobFilter(val) {
      this.jobFilter = val;
      this.loadList();
    },
    async loadJobTitles() {
      try {
        const { titles, counts } = await listHistoryJobTitles();
        this.jobTitles = titles;
        this.jobCounts = counts;
      } catch {
        this.jobTitles = [];
        this.jobCounts = {};
      }
    },
    isGroupOpen(group) {
      if (this.positionSearch.trim()) return true;
      return this.openGroups.includes(group.category) || group.items.some((it) => it.value === this.jobFilter);
    },
    toggleGroup(category) {
      if (this.positionSearch.trim()) return;
      const group = this.groupedPositions.find((g) => g.category === category);
      if (group && group.items.some((it) => it.value === this.jobFilter)) return; // keep the active one visible
      this.openGroups = this.openGroups.includes(category)
        ? this.openGroups.filter((c) => c !== category)
        : [...this.openGroups, category];
    },
    isMultiChecked(id) {
      return this.activeMultiIds.includes(id);
    },
    isHighlighted(id) {
      if (this.isMultiChecked(id)) return true;
      return this.activeMultiIds.length === 0 && this.selectedId === id;
    },
    selectSingle(id) {
      this.multiSelectedIds = [];
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    selectRange(targetId) {
      const anchor = this.lastAnchorId || this.selectedId || this.items[0]?.id;
      const range = computeRangeIds(
        this.items.map((it) => it.id),
        anchor,
        targetId
      );
      if (!range) return false;
      this.multiSelectedIds = range;
      this.openDetail(targetId);
      return true;
    },
    toggleMulti(id) {
      this.multiSelectedIds = computeToggleIds(this.activeMultiIds, id, this.selectedId, true);
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    handleBadgeClick(e, id) {
      if (e.shiftKey && this.selectRange(id)) return;
      this.multiSelectedIds = computeToggleIds(this.activeMultiIds, id, this.selectedId, false);
      this.lastAnchorId = id;
      this.openDetail(id);
    },
    handleCardClick(e, id) {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        this.toggleMulti(id);
        return;
      }
      if (e.shiftKey) {
        e.preventDefault();
        if (this.selectRange(id)) return;
      }
      this.selectSingle(id);
    },
    onGlobalKeyDown(e) {
      // Esc with the compare panel open closes only that panel (it listens for Esc itself)
      if (e.key === "Escape" && this.roleCompare.open) return;
      if (e.key === "Escape" && this.detail && !this.confirmState.open) {
        this.closeDetail();
        return;
      }
      if (this.items.length < 1) return;
      if (e.key === "Escape" && this.activeMultiIds.length > 0) {
        this.multiSelectedIds = [];
        return;
      }
      if (isSelectAllShortcut(e) && this.items.length >= 2 && !isEditableTarget(e.target)) {
        e.preventDefault();
        e.stopPropagation();
        if (window.getSelection) window.getSelection().removeAllRanges();
        this.multiSelectedIds =
          this.activeMultiIds.length === this.items.length ? [] : this.items.map((it) => it.id);
      }
    },
    /** Recommended-job card in the detail panel: compare against that position (view only). */
    openRoleCompare(job) {
      const title = (job?.position || "").trim().toLowerCase();
      const prof =
        this.profiles.find((p) => p.id === job?.job_id) ||
        this.profiles.find((p) => (p.jobTitle || "").trim().toLowerCase() === title);
      if (prof) this.roleCompare = { open: true, profile: prof };
    },
    openRoleCompareById(id) {
      const prof = this.profiles.find((p) => p.id === id);
      if (prof) this.roleCompare = { open: true, profile: prof };
    },
    closeDetail() {
      this.roleCompare = { open: false, profile: null };
      this.detail = null;
      this.selectedId = null;
      this.releaseFile();
    },
    releaseFile() {
      if (this.fileUrl) URL.revokeObjectURL(this.fileUrl);
      this.fileUrl = null;
      this.fileLoading = false;
    },
    async openDetail(id) {
      this.roleCompare = { open: false, profile: null };
      this.selectedId = id;
      this.releaseFile();
      const detail = await getScanHistoryDetail(id);
      if (this.selectedId !== id) return; // another record was opened meanwhile
      this.detail = detail;
      if (!detail.has_file) return;
      this.fileLoading = true;
      try {
        const blob = await fetchScanFile(id);
        if (this.selectedId === id) this.fileUrl = URL.createObjectURL(blob);
      } catch {
        // the evaluation still shows; only the "original file" button is missing
      } finally {
        if (this.selectedId === id) this.fileLoading = false;
      }
    },
    exportCsv() {
      const multiSet = new Set(this.activeMultiIds);
      const source =
        this.activeMultiIds.length >= 2
          ? this.items.filter((it) => multiSet.has(it.id))
          : this.items;
      const headers = [
        "ชื่อผู้สมัคร",
        "อีเมล",
        "ตำแหน่งที่พิจารณา",
        "คะแนน",
        "สถานะ",
        "หมายเหตุ HR",
        "ไฟล์",
        "วันที่บันทึก",
      ];
      const rows = source.map((it) => [
        it.candidate_name,
        it.email || "—",
        it.job_title || "—",
        it.score,
        this.statusMeta(it.status).label,
        it.notes || "",
        it.filename || "",
        this.formatDate(it.created_at),
      ]);
      downloadCsvFile(headers, rows, "iscan-candidates.csv");
    },
    async toggleReviewed() {
      if (!this.detail || this.reviewSaving) return;
      const id = this.detail.id;
      const reviewed = !this.detail.reviewed;
      this.reviewSaving = true;
      try {
        await updateScanHistory(id, { reviewed });
        if (this.detail && this.detail.id === id) this.detail.reviewed = reviewed;
        const row = this.items.find((it) => it.id === id);
        if (row) row.reviewed = reviewed;
      } finally {
        this.reviewSaving = false;
      }
    },
    async saveMeta() {
      if (!this.detail) return;
      const targets =
        this.activeMultiIds.length >= 2 && this.activeMultiIds.includes(this.detail.id)
          ? this.activeMultiIds
          : [this.detail.id];
      await Promise.all(
        targets.map((id) =>
          updateScanHistory(id, {
            status: this.detail.status,
            notes: id === this.detail.id ? this.detail.notes : undefined,
          })
        )
      );
      await this.loadList();
    },
    async deleteIds(ids) {
      if (!ids.length) return;
      await Promise.all(ids.map((id) => deleteScanHistory(id)));
      const delSet = new Set(ids);
      this.multiSelectedIds = this.multiSelectedIds.filter((id) => !delSet.has(id));
      if (this.detail && delSet.has(this.detail.id)) {
        this.closeDetail();
      }
      await Promise.all([this.loadList(), this.loadJobTitles()]);
    },
    executeConfirm() {
      const fn = this.confirmState.onConfirm;
      this.confirmState.open = false;
      this.confirmState.onConfirm = null;
      if (typeof fn === "function") fn();
    },
    confirmDeleteIds(ids) {
      if (!ids.length) return;
      const count = ids.length;
      const firstItem = this.items.find((it) => it.id === ids[0]);
      const name = count === 1 && firstItem ? firstItem.candidate_name : "";
      const msg = name
        ? `คุณต้องการลบประวัติของ ${name} 1 รายการ ถาวรใช่หรือไม่?`
        : `คุณต้องการลบประวัติผู้สมัครที่เลือกทั้งหมด ${count} รายการ ถาวรใช่หรือไม่?`;
      this.confirmState = {
        open: true,
        title: "ยืนยันการลบประวัติ",
        message: msg,
        highlight: name,
        confirmText: `ลบ ${count} รายการ`,
        onConfirm: () => this.deleteIds(ids),
      };
    },
    async removeItemOrSelected(id) {
      if (this.activeMultiIds.length >= 2 && this.activeMultiIds.includes(id)) {
        this.confirmDeleteIds([...this.activeMultiIds]);
      } else {
        this.confirmDeleteIds([id]);
      }
    },
    async removeCurrent() {
      if (!this.detail) return;
      await this.removeItemOrSelected(this.detail.id);
    },
    statusMeta(status) {
      return STATUS_META[status] || STATUS_META.new;
    },
    formatDate(iso) {
      try {
        return new Date(iso).toLocaleString("th-TH", {
          dateStyle: "medium",
          timeStyle: "short",
        });
      } catch {
        return iso;
      }
    },
  },
};
</script>

<style scoped>
.pos-panel {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid #eef0f3;
}
.pos-search {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.1);
  background: #ffffff;
}
.pos-search input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: #14161c;
}
.pos-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 54vh;
  overflow-y: auto;
  padding: 2px;
}
.pos-group {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  text-align: left;
  font-size: 12.5px;
  font-weight: 600;
  color: #3a3f4b;
  cursor: pointer;
  transition: background-color 150ms ease;
}
.pos-group:hover {
  background: #f4f5f7;
}
.pos-group--active {
  background: rgba(35, 71, 200, 0.06);
  color: #16308f;
}
.pos-group--static {
  cursor: default;
  color: #5d6270;
}
.pos-group--static:hover {
  background: transparent;
}
.pos-chevron {
  flex-shrink: 0;
  color: #5d6270;
  transition: transform 150ms ease;
}
.pos-chevron--open {
  transform: rotate(90deg);
}
.pos-count {
  flex-shrink: 0;
  border-radius: 999px;
  padding: 1px 8px;
  background: #f4f5f7;
  font-size: 11px;
  color: #5d6270;
}
.pos-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  width: 100%;
  padding: 8px 12px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: rgba(244, 245, 247, 0.55);
  text-align: left;
  cursor: pointer;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.pos-item:hover {
  background: #f4f5f7;
}
.pos-item--active {
  background: #edf2ff;
  border-color: rgba(35, 71, 200, 0.45);
  box-shadow: 0 2px 8px rgba(35, 71, 200, 0.08);
}
.pos-item-title {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: #14161c;
}
.pos-item--active .pos-item-title {
  color: #16308f;
}
.pos-item-meta {
  font-size: 11px;
  color: #2347c8;
}
.pos-item-meta--none {
  color: #8a8f9c;
}
.pos-empty {
  padding: 20px 8px;
  text-align: center;
  font-size: 12px;
  color: #5d6270;
}
.history-tools {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.review-badge {
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 12.5px;
  font-weight: 600;
}
.review-badge--done {
  background: #e6f4ea;
  color: #1e6b34;
}
.review-badge--todo {
  background: #fff1e5;
  color: #9a4a06;
}
.unreviewed-dot {
  border-radius: 999px;
  padding: 1px 7px;
  background: #fff1e5;
  color: #9a4a06;
  font-size: 11px;
  font-weight: 600;
}
.history-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  align-items: start;
}
@media (min-width: 900px) {
  .history-layout {
    grid-template-columns: 340px minmax(0, 1fr);
  }
  .history-filters {
    position: sticky;
    top: 16px;
  }
}
.list-heading {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding-bottom: 10px;
  border-bottom: 1px solid #eef0f3;
}
.list-heading-kicker {
  font-size: 12px;
  font-weight: 600;
  color: #5d6270;
}
.list-heading-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.01em;
  color: #14161c;
}
.score-row {
  display: flex;
  align-items: stretch;
  gap: 5px;
}
.total-score {
  display: flex;
  background: #eef1fb;
  color: #2347c8;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  min-width: 54px;
  padding: 6px 8px;
  border-radius: 9px;
}
.total-score-value {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.05;
}
.total-score-label {
  font-size: 10px;
  font-weight: 500;
  opacity: 0.85;
}
.mini-stats {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 5px;
}
.mini-stat {
  display: flex;
  container-type: inline-size;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding: 6px 6px 6px 7px;
  border-radius: 9px;
  background: #f6f7fa;
}
.mini-stat-head {
  display: flex;
  align-items: baseline;
  gap: 3px;
  min-width: 0;
}
.mini-stat-value {
  font-size: 16px;
  font-weight: 700;
  line-height: 1.1;
  color: #14161c;
}
.mini-stat-label {
  font-size: 10.5px;
  font-weight: 600;
  color: #3a3f4b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.mini-stat-count {
  font-size: 10.5px;
  color: #5d6270;
}
.mini-stat-track {
  display: block;
  height: 4px;
  margin-top: 3px;
  overflow: hidden;
  border-radius: 9999px;
  background: #e3e6ee;
}
.mini-stat-fill {
  display: block;
  height: 100%;
  border-radius: 9999px;
  background: rgba(20, 22, 28, 0.85);
}
/* Narrow tiles (phones): the name goes under the number instead of being cut */
@container (max-width: 80px) {
  .mini-stat-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 1px;
  }
  .mini-stat-label {
    white-space: normal;
    line-height: 1.25;
  }
}
.hist-skills {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
}
.skill-chip {
  flex-shrink: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 2px 8px;
  border-radius: 999px;
  background: #e9f5ec;
  color: #1e6b34;
  font-size: 11.5px;
  font-weight: 600;
}
.skill-more {
  flex-shrink: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: #5d6270;
}
.skill-none {
  font-size: 11.5px;
  color: #8a8f9c;
}
.view-toggle {
  display: inline-flex;
  flex-shrink: 0;
  padding: 3px;
  gap: 2px;
  border-radius: 10px;
  background: #f1f3f7;
}
.view-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #5d6270;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease;
}
.view-toggle-btn:hover {
  color: #14161c;
}
.view-toggle-btn--on {
  background: #ffffff;
  color: #2347c8;
  box-shadow: 0 1px 2px rgba(20, 22, 28, 0.08);
}
.hist-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 2px;
  container-type: inline-size;
}
.hist-line {
  display: grid;
  /* rank | name + date | skills or job | status | score | remove */
  /* Fixed side columns so every row (and the header) lines up */
  grid-template-columns: 20px minmax(150px, 1.3fr) minmax(0, 1.2fr) 168px 48px 28px;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f8f9fb;
  cursor: pointer;
  user-select: none;
  font-size: 12.5px;
  transition: background-color 150ms ease;
}
.hist-line:hover {
  background: #f1f3f7;
}
.hist-line:focus-visible {
  outline: 2px solid #2347c8;
  outline-offset: 1px;
}
.hist-line-who {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.hist-line-name {
  font-size: 14px;
  min-width: 0;
}
.hist-line-job {
  color: #2347c8;
  font-weight: 500;
  min-width: 0;
}
.hist-line-status {
  white-space: nowrap;
  min-width: 0;
  overflow: hidden;
}
.hist-line > .hist-score,
.hist-line-score {
  justify-self: center;
  text-align: center;
}
.hist-line > .hist-score {
  min-width: 36px;
}
.hist-line--head {
  padding-top: 0;
  padding-bottom: 2px;
  background: transparent;
  cursor: default;
  font-size: 11.5px;
  font-weight: 600;
  color: #8a8f9c;
}
.hist-line--head:hover {
  background: transparent;
}
.hist-line-date {
  color: #5d6270;
  font-size: 11px;
  min-width: 0;
}
.hist-line .skill-chip {
  flex-shrink: 0;
  max-width: 120px;
}
/* Narrow list: drop status first, then skills/job, so the name always has room */
@container (max-width: 620px) {
  .hist-line {
    grid-template-columns: 20px minmax(120px, 1fr) minmax(0, 1fr) 48px 28px;
  }
  .hist-line-status {
    display: none !important;
  }
}
@container (max-width: 420px) {
  .hist-line {
    grid-template-columns: 20px minmax(0, 1fr) 48px 28px;
  }
  .hist-line-job {
    display: none !important;
  }
}
.hist-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 10px;
  padding: 2px;
}
.drawer-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1200;
  background: rgba(20, 22, 28, 0.35);
}
.detail-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 1300;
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
@media print {
  .history-layout {
    display: block;
  }
}

.search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 11px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.1);
  background: #ffffff;
}
.search-box:focus-within {
  border-color: #2347c8;
  box-shadow: 0 0 0 3px rgba(35, 71, 200, 0.12);
}
.search-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  font-size: 13.5px;
  color: #14161c;
  background: transparent;
}
.clear-search-btn {
  border: none;
  background: transparent;
  color: #5d6270;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
}
.hist-row {
  padding: 12px;
  border-radius: 12px;
  background: #f8f9fb;
  border: 1px solid transparent;
  cursor: pointer;
  user-select: none;
  transition: background-color 150ms ease;
}
.hist-row:hover {
  background: #f1f3f7;
}
/* Status shown as the card / row colour (legend above the list) */
.hist-row,
.hist-line:not(.hist-line--head) {
  border-left: 4px solid #c9cdd6;
}
.status-shortlisted {
  background: #f1f4fe;
  border-left-color: #2347c8;
}
.status-interview {
  background: #eef8f1;
  border-left-color: #1e8a3e;
}
.status-rejected {
  background: #fdf1f0;
  border-left-color: #c0392b;
}
.status-shortlisted:hover {
  background: #e7ecfc;
}
.status-interview:hover {
  background: #e3f3e8;
}
.status-rejected:hover {
  background: #fae6e4;
}
.status-legend {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 11.5px;
  color: #5d6270;
}
.status-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}
.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: #c9cdd6;
}
.status-dot--shortlisted {
  background: #2347c8;
}
.status-dot--interview {
  background: #1e8a3e;
}
.status-dot--rejected {
  background: #c0392b;
}
.skill-chip--nice {
  background: #eef1fb;
  color: #2347c8;
}
.hist-row--active {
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
.hist-remove-btn {
  display: flex;
  width: 22px;
  height: 22px;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #5d6270;
  cursor: pointer;
}
.hist-remove-btn:hover {
  background: #fdecec;
  color: #b42318;
}
.hist-score {
  flex-shrink: 0;
  border-radius: 6px;
  background: #eef1fb;
  color: #2347c8;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 700;
}
</style>
