<template>
  <div class="tw-page">
  <div class="no-print mb-5 flex flex-wrap items-center justify-between gap-3">
    <h1 class="text-2xl font-bold tracking-tight text-ink">ตั้งค่าเกณฑ์</h1>
    <router-link
      to="/"
      class="inline-flex h-10 items-center gap-1.5 rounded-xl bg-accent px-5 text-sm font-semibold text-white no-underline transition-colors hover:bg-accent-dark"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      กลับไปหน้าสแกน
    </router-link>
  </div>
  <div class="grid items-start gap-6 lg:grid-cols-[380px_minmax(0,1fr)]">
    <!-- LEFT: company positions grouped by category -->
    <aside :class="[card, 'gap-3']">
      <div class="flex items-center justify-between gap-2">
        <h2 class="text-[15px] font-bold tabular-nums">ตำแหน่งงาน ({{ profiles.length }})</h2>
        <button
          type="button"
          :disabled="syncing"
          title="ดึงรายชื่อตำแหน่งงานล่าสุดจากระบบบริษัทแบบอ่านอย่างเดียว"
          class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium text-accent transition-colors hover:bg-accent-soft disabled:cursor-wait disabled:opacity-55"
          @click="handleSync"
        >
          <RefreshCw :class="['size-3.5', syncing ? 'animate-spin' : '']" aria-hidden="true" />
          {{ syncing ? "กำลังซิงก์…" : "ซิงก์ล่าสุด" }}
        </button>
      </div>

      <div class="relative">
        <Search
          class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted"
          aria-hidden="true"
        />
        <input v-model="roleSearch" placeholder="ค้นหาตำแหน่ง ทักษะ หรือสายงาน…" :class="[inputCls, 'w-full pr-8 pl-9']" />
        <button
          v-if="roleSearch"
          type="button"
          aria-label="ล้างคำค้นหา"
          class="absolute top-1/2 right-2 flex size-6 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md text-muted hover:bg-black/5 hover:text-ink"
          @click="roleSearch = ''"
        >
          <X class="size-3.5" aria-hidden="true" />
        </button>
      </div>

      <TwSelect
        v-if="profiles.length > 0"
        size="sm"
        :searchable="false"
        aria-label="กรองตามสายงาน"
        :value="selectedCategory"
        :options="categoryFilterOptions"
        @change="(v) => (selectedCategory = v)"
      />

      <p v-if="syncError" role="alert" class="text-xs text-bad">{{ syncError }}</p>

      <div v-if="loadingCatalog" class="flex flex-col gap-2 py-2">
        <div v-for="n in 3" :key="n" class="h-12 animate-pulse rounded-xl bg-page" />
      </div>
      <div v-else-if="groupedRoles.totalMatched === 0" class="py-8 text-center text-xs text-muted">
        ไม่พบตำแหน่งงานที่ตรงกับคำค้นหา
      </div>
      <div v-else class="flex max-h-[54vh] flex-col gap-2 overflow-y-auto p-0.5">
        <div
          v-for="group in groupedRoles.groups"
          :key="group.category"
          :class="['flex flex-col', selectedCategory ? 'gap-1.5' : 'gap-1']"
        >
          <button
            v-if="!selectedCategory"
            type="button"
            :class="[
              'flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-semibold transition-colors',
              isFilteredView
                ? 'cursor-default text-muted'
                : groupContainsActive(group)
                ? 'cursor-pointer bg-accent/[0.06] text-accent-dark hover:bg-accent/[0.10]'
                : 'cursor-pointer text-ink-2 hover:bg-page',
            ]"
            @click="!isFilteredView && toggleCategory(group.category)"
          >
            <span class="flex min-w-0 items-center gap-1.5">
              <template v-if="!isFilteredView">
                <ChevronDown v-if="isGroupOpen(group)" class="size-3.5 shrink-0 text-muted" aria-hidden="true" />
                <ChevronRight v-else class="size-3.5 shrink-0 text-muted" aria-hidden="true" />
              </template>
              <span class="truncate">{{ group.category }}</span>
            </span>
            <span class="shrink-0 rounded-full bg-page px-2 py-0.5 text-[11px] font-semibold text-muted tabular-nums">
              {{ group.items.length }}
            </span>
          </button>

          <div v-if="selectedCategory || isGroupOpen(group)" :class="['flex flex-col gap-1.5', selectedCategory ? '' : 'pl-1']">
            <div
              v-for="profile in group.items"
              :key="profile.id"
              :class="[
                'group flex items-center justify-between rounded-xl px-3 py-2 transition-all',
                isActive(profile)
                  ? 'bg-[#EDF2FF] text-accent-dark ring-1.5 ring-accent/45 shadow-[0_2px_8px_rgba(35,71,200,0.08)]'
                  : 'bg-page/55 text-ink hover:bg-page',
              ]"
            >
              <button type="button" class="min-w-0 flex-1 cursor-pointer text-left outline-none" @click="selectProfile(profile.id)">
                <div class="truncate text-[13px] font-semibold" :title="profile.jobTitle">{{ profile.jobTitle }}</div>
                <div :class="['text-[11px] tabular-nums', isActive(profile) ? 'text-accent/80' : 'text-muted']">
                  ต้องมี {{ (profile.mustHaveSkills || []).length }} · รวม
                  {{ (profile.hardSkills || []).length + (profile.softSkills || []).length }} ทักษะ
                </div>
              </button>
              <button
                v-if="profiles.length > 1"
                type="button"
                :aria-label="`ลบตำแหน่ง ${profile.jobTitle}`"
                :class="[
                  'ml-2 cursor-pointer rounded-md p-1.5 transition-opacity',
                  isActive(profile)
                    ? 'text-accent/70 hover:bg-accent/15 hover:text-accent'
                    : 'text-muted opacity-0 group-hover:opacity-100 hover:bg-black/5 hover:text-bad',
                ]"
                @click="removeProfile(profile.id)"
              >
                <Trash2 class="size-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <form class="flex gap-2 border-t border-line-soft pt-3" @submit.prevent="addProfile">
        <input v-model="newRoleName" placeholder="เพิ่มตำแหน่งใหม่…" :class="[inputCls, 'min-w-0 flex-1']" />
        <button
          type="submit"
          aria-label="เพิ่มตำแหน่ง"
          class="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-ink px-3.5 text-xs font-semibold text-white hover:bg-ink-2"
        >
          <Plus class="size-4" aria-hidden="true" /> เพิ่ม
        </button>
      </form>
    </aside>

    <!-- RIGHT: active position editor -->
    <section class="flex flex-col gap-4">
      <template v-if="!activeProfile">
        <div v-if="loadingCatalog" :class="[card, 'gap-4 py-8']">
          <div class="h-10 w-2/3 animate-pulse rounded-xl bg-page" />
          <div class="grid gap-4 md:grid-cols-2">
            <div class="h-44 animate-pulse rounded-xl bg-page" />
            <div class="h-44 animate-pulse rounded-xl bg-page" />
          </div>
        </div>
        <div v-else :class="[card, 'items-center gap-3 py-16 text-center']">
          <div class="text-base font-semibold text-ink">ยังไม่มีตำแหน่งงานในระบบ</div>
          <p class="text-sm text-muted">กดซิงก์ตำแหน่งงานจริงจากระบบบริษัท หรือเพิ่มตำแหน่งใหม่ทางซ้าย</p>
          <button
            type="button"
            :disabled="syncing"
            class="mt-1 inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl bg-accent px-5 text-sm font-semibold text-white hover:bg-accent-dark disabled:opacity-55"
            @click="handleSync"
          >
            <RefreshCw :class="['size-4', syncing ? 'animate-spin' : '']" aria-hidden="true" />
            {{ syncing ? "กำลังซิงก์…" : "ซิงก์ตำแหน่งงานบริษัท" }}
          </button>
        </div>
      </template>

      <template v-else>
        <!-- Role header + experience -->
        <div :class="[card, 'gap-3.5 py-4']">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex min-w-0 flex-1 items-center gap-3">
              <label for="active-role-name" class="shrink-0 text-sm font-medium text-muted">ชื่อตำแหน่ง</label>
              <input
                id="active-role-name"
                :value="activeProfile.jobTitle"
                :class="[inputCls, 'max-w-md flex-1 font-semibold']"
                @input="updateActive({ jobTitle: $event.target.value }, true)"
              />
            </div>
            <div v-if="savedNotice" class="flex items-center gap-2">
              <span class="inline-flex items-center gap-1 rounded-full bg-ok-bg px-3 py-1 text-xs font-semibold text-ok">
                <Check class="size-3.5" aria-hidden="true" /> {{ savedNotice }}
              </span>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft pt-3">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-medium text-muted">ประสบการณ์ขั้นต่ำ</span>
              <button
                v-for="opt in EXP_OPTIONS"
                :key="opt.value"
                type="button"
                :class="[
                  'cursor-pointer rounded-lg px-2.5 py-1 text-xs font-medium transition-colors',
                  (activeProfile.minExperienceYears || 0) === opt.value ? 'bg-ink text-white' : 'bg-page text-ink-2 hover:bg-line',
                ]"
                @click="updateActive({ minExperienceYears: opt.value })"
              >
                {{ opt.label }}
              </button>
            </div>
            <span class="rounded-lg bg-page px-2.5 py-1 text-xs font-medium text-muted">
              {{ activeProfile.category || "อื่นๆ" }}
            </span>
          </div>
        </div>

        <div class="grid gap-4 md:grid-cols-2">
          <!-- Hard skills -->
          <div :class="[card, 'gap-3']">
            <div class="flex items-baseline justify-between gap-2">
              <h3 class="text-[15px] font-bold">ทักษะเฉพาะทาง</h3>
              <span class="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2 tabular-nums">
                ทักษะหลัก {{ mustCount }} / {{ activeProfile.hardSkills.length }}
              </span>
            </div>
            <p class="text-xs leading-relaxed text-muted">
              คลิกป้ายทักษะเพื่อสลับ
              <span class="font-semibold text-accent">ทักษะหลักที่ต้องมี</span>
              กับ <span class="font-medium text-ink-2">ทักษะเสริม</span>
            </p>
            <form class="flex gap-2" @submit.prevent="submitSkill('hardSkills')">
              <input v-model="hardInput" placeholder="พิมพ์เพิ่ม เช่น React, Docker, Figma" :class="[inputCls, 'min-w-0 flex-1']" />
              <button
                type="submit"
                class="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
              >
                <Plus class="size-3.5" aria-hidden="true" /> เพิ่ม
              </button>
            </form>
            <div class="flex flex-wrap gap-2">
              <span v-if="activeProfile.hardSkills.length === 0" class="text-xs text-muted">
                ยังไม่มีทักษะเฉพาะทาง — พิมพ์เพิ่มหรือเลือกจากรายการแนะนำด้านล่าง
              </span>
              <span
                v-for="skill in activeProfile.hardSkills"
                :key="skill"
                :class="[
                  'inline-flex items-center gap-1 rounded-lg text-[13px] font-medium transition-colors',
                  isMust(skill) ? 'bg-accent text-white' : 'border border-accent/25 bg-accent-soft text-accent',
                ]"
              >
                <button
                  type="button"
                  :title="isMust(skill) ? 'คลิกเพื่อเปลี่ยนเป็นทักษะเสริม' : 'คลิกเพื่อตั้งเป็นทักษะหลักที่ต้องมี'"
                  class="inline-flex cursor-pointer items-center gap-1.5 py-1.5 pl-2.5 pr-1 outline-none"
                  @click="toggleMustHave(skill)"
                >
                  <Star :class="['size-3', isMust(skill) ? 'fill-white text-white' : 'text-accent/60']" aria-hidden="true" />
                  {{ skill }}
                </button>
                <button
                  type="button"
                  :aria-label="`ลบ ${skill}`"
                  :class="['mr-1 cursor-pointer rounded p-1', isMust(skill) ? 'hover:bg-white/15' : 'hover:bg-accent/15']"
                  @click="removeSkill('hardSkills', skill)"
                >
                  <X class="size-3.5" aria-hidden="true" />
                </button>
              </span>
            </div>
            <div v-if="filteredHard.length > 0" class="border-t border-line-soft pt-2.5">
              <div class="mb-1.5 text-xs font-medium text-muted">{{ hardInput.trim() ? "คำที่ตรงกัน" : "แนะนำยอดนิยม" }}</div>
              <div class="flex flex-wrap gap-1.5">
                <button
                  v-for="skill in filteredHard.slice(0, 8)"
                  :key="skill"
                  type="button"
                  class="cursor-pointer rounded-md border border-line bg-page/60 px-2.5 py-1 text-xs text-ink-2 hover:border-accent hover:text-accent"
                  @click="pickSuggestion('hardSkills', skill)"
                >
                  + {{ skill }}
                </button>
              </div>
            </div>
          </div>

          <!-- Soft skills -->
          <div :class="[card, 'gap-3']">
            <div class="flex items-baseline justify-between">
              <h3 class="text-[15px] font-bold">ทักษะการทำงาน</h3>
              <span class="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2 tabular-nums">
                {{ activeProfile.softSkills.length }} รายการ
              </span>
            </div>
            <p class="text-xs leading-relaxed text-muted">ตรวจจับทั้งคำสำคัญโดยตรงและบริบทการทำงานจริงในผลงานและโปรเจกต์</p>
            <form class="flex gap-2" @submit.prevent="submitSkill('softSkills')">
              <input
                v-model="softInput"
                placeholder="พิมพ์เพิ่ม เช่น การสื่อสาร, การทำงานเป็นทีม"
                :class="[inputCls, 'min-w-0 flex-1']"
              />
              <button
                type="submit"
                class="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
              >
                <Plus class="size-3.5" aria-hidden="true" /> เพิ่ม
              </button>
            </form>
            <div class="flex flex-wrap gap-2">
              <span v-if="activeProfile.softSkills.length === 0" class="text-xs text-muted">
                ยังไม่มีทักษะการทำงาน — พิมพ์เพิ่มหรือเลือกจากรายการแนะนำด้านล่าง
              </span>
              <span
                v-for="skill in activeProfile.softSkills"
                :key="skill"
                class="inline-flex items-center gap-1 rounded-lg bg-ok-bg px-2.5 py-1.5 text-[13px] font-medium text-ok"
              >
                {{ skill }}
                <button
                  type="button"
                  :aria-label="`ลบ ${skill}`"
                  class="cursor-pointer rounded p-0.5 hover:bg-ok/15"
                  @click="removeSkill('softSkills', skill)"
                >
                  <X class="size-3.5" aria-hidden="true" />
                </button>
              </span>
            </div>
            <div v-if="filteredSoft.length > 0" class="border-t border-line-soft pt-2.5">
              <div class="mb-1.5 text-xs font-medium text-muted">{{ softInput.trim() ? "คำที่ตรงกัน" : "แนะนำยอดนิยม" }}</div>
              <div class="flex flex-wrap gap-1.5">
                <button
                  v-for="skill in filteredSoft.slice(0, 8)"
                  :key="skill"
                  type="button"
                  class="cursor-pointer rounded-md border border-line bg-page/60 px-2.5 py-1 text-xs text-ink-2 hover:border-ok hover:text-ok"
                  @click="pickSuggestion('softSkills', skill)"
                >
                  + {{ skill }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </template>
    </section>
  </div>
  </div>
</template>

<script>
import { ArrowLeft, Check, ChevronDown, ChevronRight, Plus, RefreshCw, Search, Star, Trash2, X } from "lucide-vue";
import TwSelect from "@/components/ui/TwSelect.vue";
import {
  createCompanyCriteria,
  deleteCompanyCriteria,
  getSkillsCatalog,
  syncCompanyCriteria,
  updateCompanyCriteria,
} from "@/services/api";
import { JOB_CATEGORY_ORDER } from "@/utils/scanner";

const CARD =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";
const INPUT_CLS =
  "box-border h-10 rounded-xl border border-black/10 bg-white px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15";
const EXP_OPTIONS = [
  { label: "ไม่จำกัด", value: 0 },
  { label: "1+ ปี", value: 1 },
  { label: "2+ ปี", value: 2 },
  { label: "3+ ปี", value: 3 },
  { label: "5+ ปี", value: 5 },
];

const lower = (s) => (s || "").toLowerCase();

export default {
  name: "CriteriaView",
  components: { ArrowLeft, Check, ChevronDown, ChevronRight, Plus, RefreshCw, Search, Star, Trash2, X, TwSelect },
  data() {
    return {
      card: CARD,
      inputCls: INPUT_CLS,
      EXP_OPTIONS,
      roleSearch: "",
      selectedCategory: "",
      expandedCategories: {},
      newRoleName: "",
      catalogHard: [],
      catalogSoft: [],
      hardInput: "",
      softInput: "",
      savedNotice: "",
      syncing: false,
      syncError: "",
      loadingCatalog: this.$store.state.profiles.length === 0,
      saveTimer: null,
      flashTimer: null,
    };
  },
  computed: {
    profiles() {
      return this.$store.state.profiles;
    },
    activeProfile() {
      const id = this.$store.state.defaultProfileId;
      return this.profiles.find((p) => p.id === id) || this.profiles[0] || null;
    },
    mustSet() {
      return new Set((this.activeProfile?.mustHaveSkills || []).map(lower));
    },
    mustCount() {
      return (this.activeProfile?.hardSkills || []).filter((s) => this.mustSet.has(lower(s))).length;
    },
    categoryStats() {
      const counts = new Map();
      for (const p of this.profiles) {
        const cat = p.category || "อื่นๆ";
        counts.set(cat, (counts.get(cat) || 0) + 1);
      }
      const list = [];
      for (const name of JOB_CATEGORY_ORDER) {
        const c = counts.get(name);
        if (c) {
          list.push({ name, count: c });
          counts.delete(name);
        }
      }
      for (const [name, c] of counts.entries()) list.push({ name, count: c });
      return list;
    },
    categoryFilterOptions() {
      return [
        { value: "", label: `ทุกสายงาน (${this.profiles.length})` },
        ...this.categoryStats.map((c) => ({ value: c.name, label: `${c.name} (${c.count})` })),
      ];
    },
    groupedRoles() {
      const q = this.roleSearch.trim().toLowerCase();
      const pool = this.selectedCategory
        ? this.profiles.filter((p) => (p.category || "อื่นๆ") === this.selectedCategory)
        : this.profiles;
      const filtered = q
        ? pool.filter(
            (p) =>
              lower(p.jobTitle).includes(q) ||
              lower(p.category).includes(q) ||
              (p.hardSkills || []).some((s) => lower(s).includes(q))
          )
        : pool;
      const buckets = new Map();
      for (const p of filtered) {
        const cat = p.category || "อื่นๆ";
        if (!buckets.has(cat)) buckets.set(cat, []);
        buckets.get(cat).push(p);
      }
      const groups = [];
      for (const name of JOB_CATEGORY_ORDER) {
        const items = buckets.get(name);
        if (items && items.length > 0) {
          groups.push({ category: name, items });
          buckets.delete(name);
        }
      }
      for (const [category, items] of buckets.entries()) groups.push({ category, items });
      return { groups, totalMatched: filtered.length };
    },
    isFilteredView() {
      return Boolean(this.roleSearch.trim() || this.selectedCategory);
    },
    filteredHard() {
      const have = new Set((this.activeProfile?.hardSkills || []).map(lower));
      const unused = this.catalogHard.filter((s) => !have.has(lower(s)));
      const q = this.hardInput.trim().toLowerCase();
      return q ? unused.filter((s) => lower(s).includes(q)) : unused;
    },
    filteredSoft() {
      const have = new Set((this.activeProfile?.softSkills || []).map(lower));
      const unused = this.catalogSoft.filter((s) => !have.has(lower(s)));
      const q = this.softInput.trim().toLowerCase();
      return q ? unused.filter((s) => lower(s).includes(q)) : unused;
    },
  },
  async created() {
    this.expandActiveCategory();
    getSkillsCatalog()
      .then((cat) => {
        this.catalogHard = cat.hard_skills || [];
        this.catalogSoft = cat.soft_skills || [];
      })
      .catch(() => {
        // Autocomplete suggestions are optional
      });
    try {
      await this.$store.dispatch("loadProfiles", true);
    } catch (err) {
      if (this.profiles.length === 0) this.syncError = err?.message || "ไม่สามารถดึงรายชื่อตำแหน่งงานได้";
    } finally {
      this.loadingCatalog = false;
      this.expandActiveCategory();
    }
  },
  beforeDestroy() {
    window.clearTimeout(this.saveTimer);
    window.clearTimeout(this.flashTimer);
  },
  methods: {
    isActive(p) {
      return this.activeProfile && p.id === this.activeProfile.id;
    },
    isMust(skill) {
      return this.mustSet.has(lower(skill));
    },
    isGroupOpen(group) {
      return this.isFilteredView || Boolean(this.expandedCategories[group.category]);
    },
    groupContainsActive(group) {
      return group.items.some((p) => this.isActive(p));
    },
    toggleCategory(cat) {
      this.expandedCategories = { ...this.expandedCategories, [cat]: !this.expandedCategories[cat] };
    },
    expandActiveCategory() {
      const cat = this.activeProfile?.category;
      if (cat && Object.keys(this.expandedCategories).length === 0) {
        this.expandedCategories = { [cat]: true };
      }
    },
    flashSaved(label = "บันทึกแล้ว") {
      this.savedNotice = label;
      window.clearTimeout(this.flashTimer);
      this.flashTimer = window.setTimeout(() => (this.savedNotice = ""), 2000);
    },
    setProfiles(next) {
      this.$store.commit("SET_PROFILES", next);
    },
    selectProfile(id) {
      this.$store.commit("SET_DEFAULT_PROFILE_ID", id);
    },
    persist(updated, debounce) {
      const run = () => {
        updateCompanyCriteria(updated.id, {
          jobTitle: updated.jobTitle.trim() || "ตำแหน่งใหม่",
          category: updated.category,
          hardSkills: updated.hardSkills,
          mustHaveSkills: updated.mustHaveSkills,
          softSkills: updated.softSkills,
          minExperienceYears: updated.minExperienceYears || 0,
        }).catch(() => {
          // The local list still holds the edit if the server is briefly unreachable
        });
      };
      window.clearTimeout(this.saveTimer);
      this.saveTimer = null;
      if (debounce) this.saveTimer = window.setTimeout(run, 450);
      else run();
    },
    updateActive(patch, debounce = false) {
      const active = this.activeProfile;
      if (!active) return;
      const updated = { ...active, ...patch, isCustom: true };
      this.setProfiles(this.profiles.map((p) => (p.id === active.id ? updated : p)));
      this.flashSaved();
      this.persist(updated, debounce);
    },
    async handleSync() {
      this.syncing = true;
      this.syncError = "";
      try {
        const res = await syncCompanyCriteria();
        await this.$store.dispatch("loadProfiles", true);
        if (!this.profiles.some((p) => p.id === this.$store.state.defaultProfileId) && this.profiles[0]) {
          this.selectProfile(this.profiles[0].id);
        }
        const total = res?.total_catalog_jobs ?? res?.total ?? this.profiles.length;
        this.flashSaved(`ซิงก์แล้ว ${total} ตำแหน่ง`);
      } catch (err) {
        this.syncError = err?.message || "ไม่สามารถซิงก์ตำแหน่งงานจากระบบบริษัทได้";
      } finally {
        this.syncing = false;
      }
    },
    async addProfile() {
      const title = this.newRoleName.trim();
      if (!title) return;
      const tempId = `custom-${Date.now().toString(36)}`;
      const category = this.selectedCategory || "อื่นๆ";
      const draft = {
        id: tempId,
        jobTitle: title,
        category,
        hardSkills: [],
        softSkills: [],
        mustHaveSkills: [],
        minExperienceYears: 0,
        source: "custom",
        isCustom: true,
      };
      this.newRoleName = "";
      this.roleSearch = "";
      this.setProfiles([draft, ...this.profiles]);
      this.selectProfile(tempId);
      this.expandedCategories = { ...this.expandedCategories, [category]: true };
      this.flashSaved();
      try {
        const saved = await createCompanyCriteria({
          id: tempId,
          jobTitle: title,
          category,
          hardSkills: [],
          mustHaveSkills: [],
          softSkills: [],
          minExperienceYears: 0,
        });
        this.setProfiles(this.profiles.map((p) => (p.id === tempId ? { ...draft, ...saved } : p)));
        if (saved.id && saved.id !== tempId && this.$store.state.defaultProfileId === tempId) {
          this.selectProfile(saved.id);
        }
      } catch {
        // Keep the optimistic local profile
      }
    },
    async removeProfile(id) {
      if (this.profiles.length <= 1) return;
      const next = this.profiles.filter((p) => p.id !== id);
      const wasActive = this.activeProfile && this.activeProfile.id === id;
      this.setProfiles(next);
      if (wasActive) this.selectProfile(next[0].id);
      this.flashSaved();
      try {
        await deleteCompanyCriteria(id);
      } catch {
        // Already gone on the server
      }
    },
    addSkill(group, value) {
      const active = this.activeProfile;
      const cleaned = (value || "").trim();
      if (!active || !cleaned) return;
      if (active[group].some((s) => lower(s) === lower(cleaned))) return;
      if (group === "hardSkills") {
        const mustHaveSkills =
          active.mustHaveSkills.length < 4 ? [...active.mustHaveSkills, cleaned] : active.mustHaveSkills;
        this.updateActive({ hardSkills: [...active.hardSkills, cleaned], mustHaveSkills });
      } else {
        this.updateActive({ softSkills: [...active.softSkills, cleaned] });
      }
    },
    submitSkill(group) {
      if (group === "hardSkills") {
        this.addSkill(group, this.hardInput);
        this.hardInput = "";
      } else {
        this.addSkill(group, this.softInput);
        this.softInput = "";
      }
    },
    pickSuggestion(group, skill) {
      this.addSkill(group, skill);
      if (group === "hardSkills") this.hardInput = "";
      else this.softInput = "";
    },
    removeSkill(group, skill) {
      const active = this.activeProfile;
      if (!active) return;
      if (group === "hardSkills") {
        this.updateActive({
          hardSkills: active.hardSkills.filter((s) => s !== skill),
          mustHaveSkills: active.mustHaveSkills.filter((s) => lower(s) !== lower(skill)),
        });
      } else {
        this.updateActive({ softSkills: active.softSkills.filter((s) => s !== skill) });
      }
    },
    toggleMustHave(skill) {
      const active = this.activeProfile;
      if (!active) return;
      const mustHaveSkills = this.isMust(skill)
        ? active.mustHaveSkills.filter((s) => lower(s) !== lower(skill))
        : [...active.mustHaveSkills, skill];
      this.updateActive({ mustHaveSkills });
    },
  },
};
</script>
