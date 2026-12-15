<template>
  <div>
    <div class="d-flex flex-wrap align-center justify-space-between mb-5" style="gap: 12px">
      <h1 class="mb-0 font-weight-bold" style="font-size: 24px; letter-spacing: -0.02em; color: #14161c">
        ตั้งค่าเกณฑ์
      </h1>
      <router-link to="/" class="nx-btn nx-btn-primary text-decoration-none" style="height: 38px; padding: 0 16px">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <line x1="19" y1="12" x2="5" y2="12" />
          <polyline points="12 19 5 12 12 5" />
        </svg>
        กลับไปหน้าสแกน
      </router-link>
    </div>

    <div class="criteria-layout">
      <!-- LEFT: CATEGORIZED JOB CATALOG -->
      <aside class="iscan-card pa-4 d-flex flex-column" style="gap: 12px">
        <div class="d-flex align-center" style="gap: 8px">
          <button
            type="button"
            class="nx-btn nx-btn-soft flex-grow-1"
            style="height: 34px; font-size: 12.5px"
            :disabled="syncing"
            @click="syncFromUat"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <polyline points="23 4 23 10 17 10" />
              <polyline points="1 20 1 14 7 14" />
              <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
            </svg>
            {{ syncing ? "กำลังซิงก์…" : "ซิงก์ตำแหน่งงานบริษัท" }}
          </button>

          <button
            type="button"
            class="nx-btn nx-btn-primary"
            style="height: 34px; font-size: 12.5px; padding: 0 12px"
            @click="createNewRole"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <line x1="12" y1="5" x2="12" y2="19" />
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
            เพิ่มตำแหน่ง
          </button>
        </div>

        <div class="search-box">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="#5d6270" stroke-width="2" aria-hidden="true">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            v-model="search"
            type="text"
            placeholder="ค้นหาตำแหน่งงานหรือทักษะ…"
            class="search-input"
          />
          <button v-if="search" type="button" class="clear-search-btn" aria-label="ล้างคำค้นหา" @click="search = ''">
            ×
          </button>
        </div>

        <CustomSelect
          v-model="selectedCategory"
          :options="categorySelectOptions"
          aria-label="กรองตามสายงาน"
        />

        <div class="catalog-scroll">
          <div v-if="groupedProfiles.length === 0" class="py-8 text-center" style="font-size: 13px; color: #5d6270">
            ไม่พบตำแหน่งงานที่ค้นหา
          </div>

          <div v-for="grp in groupedProfiles" :key="grp.category" class="mb-2">
            <button
              type="button"
              class="cat-header"
              @click="toggleGroup(grp.category)"
            >
              <span class="d-flex align-center" style="gap: 6px; min-width: 0">
                <svg
                  viewBox="0 0 24 24"
                  width="13"
                  height="13"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2.2"
                  class="cat-chevron"
                  :class="{ 'cat-chevron--open': isGroupOpen(grp.category) }"
                >
                  <polyline points="9 18 15 12 9 6" />
                </svg>
                <span class="text-truncate">{{ grp.category }}</span>
              </span>
              <span class="cat-pill tabular-nums">{{ grp.items.length }}</span>
            </button>

            <div v-if="isGroupOpen(grp.category)" class="d-flex flex-column mt-1" style="gap: 5px; padding-left: 4px">
              <button
                v-for="p in grp.items"
                :key="p.id"
                type="button"
                class="role-row"
                :class="{ 'role-row--active': active && active.id === p.id }"
                @click="selectProfile(p)"
              >
                <div class="text-truncate font-weight-bold" style="font-size: 13px">{{ p.jobTitle }}</div>
                <div style="font-size: 11.5px; color: #5d6270; margin-top: 1px">
                  {{ (p.mustHaveSkills || []).length }} ทักษะหลัก · {{ (p.hardSkills || []).length }} ทักษะเฉพาะทาง
                </div>
              </button>
            </div>
          </div>
        </div>
      </aside>

      <!-- RIGHT: EDITOR -->
      <section v-if="active" class="iscan-card pa-6 d-flex flex-column" style="gap: 22px">
        <div class="d-flex flex-wrap align-end justify-space-between pb-4" style="gap: 12px; border-bottom: 1px solid #eef0f3">
          <div class="flex-grow-1" style="min-width: 240px; max-width: 440px">
            <label class="d-block mb-1" style="font-size: 12px; font-weight: 500; color: #5d6270">ชื่อตำแหน่งงาน</label>
            <input v-model="active.jobTitle" type="text" class="nx-input" style="font-weight: 600" />
          </div>

          <div class="d-flex align-center" style="gap: 8px">
            <span
              v-if="savedNotice"
              style="border-radius: 9999px; background: #e6f4ea; color: #1e6b34; padding: 5px 12px; font-size: 12px; font-weight: 600"
            >
              {{ savedNotice }}
            </span>
            <button type="button" class="nx-btn nx-btn-primary" style="padding: 0 16px" :disabled="saving" @click="saveCurrent">
              {{ saving ? "กำลังบันทึก…" : "บันทึกเกณฑ์" }}
            </button>
            <button type="button" class="nx-btn nx-btn-ghost" @click="deleteCurrent">
              ลบ
            </button>
          </div>
        </div>

        <!-- MIN EXPERIENCE -->
        <div>
          <div class="mb-2" style="font-size: 12.5px; font-weight: 600; color: #5d6270">ประสบการณ์ขั้นต่ำ</div>
          <div class="nx-tabs">
            <button
              v-for="yr in [0, 1, 2, 3, 5]"
              :key="yr"
              type="button"
              class="nx-tab"
              :class="{ 'nx-tab--active': (active.minExperienceYears || 0) === yr }"
              @click="active.minExperienceYears = yr"
            >
              {{ yr === 0 ? "ไม่จำกัด" : `${yr} ปี+` }}
            </button>
          </div>
        </div>

        <!-- HARD SKILLS & MUST-HAVE -->
        <div class="pb-5" style="border-bottom: 1px solid #eef0f3">
          <div class="d-flex flex-wrap align-baseline justify-space-between mb-1" style="gap: 8px">
            <div style="font-size: 15px; font-weight: 700; color: #14161c">
              ทักษะเฉพาะทาง
            </div>
            <span
              class="tabular-nums"
              style="border-radius: 9999px; background: #f4f5f7; padding: 2px 10px; font-size: 12px; font-weight: 600; color: #3a3f4b"
            >
              ทักษะหลัก {{ (active.mustHaveSkills || []).length }} / {{ (active.hardSkills || []).length }}
            </span>
          </div>
          <p class="mb-3" style="font-size: 12.5px; color: #5d6270">
            คลิกดาวเพื่อสลับ <span style="font-weight: 600; color: #2347c8">ทักษะหลักที่ต้องมี</span> กับ
            <span style="font-weight: 500; color: #3a3f4b">ทักษะเสริม</span>
          </p>

          <div class="d-flex align-center mb-3" style="gap: 8px; max-width: 440px">
            <input
              v-model="newHardSkill"
              type="text"
              placeholder="เพิ่มทักษะ เช่น Python, SQL…"
              class="nx-input"
              @keyup.enter="addSkill('hard')"
            />
            <button type="button" class="nx-btn nx-btn-primary" style="height: 38px; padding: 0 16px" @click="addSkill('hard')">
              เพิ่ม
            </button>
          </div>

          <div class="d-flex flex-wrap" style="gap: 8px">
            <div
              v-for="sk in active.hardSkills"
              :key="sk"
              class="cr-chip"
              :class="isMustHave(sk) ? 'cr-chip--must' : 'cr-chip--hard'"
            >
              <button
                type="button"
                class="cr-chip-main"
                :title="isMustHave(sk) ? 'เอาออกจากทักษะหลัก' : 'ตั้งเป็นทักษะหลัก'"
                @click="toggleMustHave(sk)"
              >
                <svg
                  viewBox="0 0 24 24"
                  width="13"
                  height="13"
                  :fill="isMustHave(sk) ? '#ffffff' : 'none'"
                  :stroke="isMustHave(sk) ? '#ffffff' : '#2347c8'"
                  stroke-width="2"
                  aria-hidden="true"
                >
                  <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
                </svg>
                <span>{{ sk }}</span>
              </button>
              <button type="button" class="cr-chip-del" :aria-label="`ลบ ${sk}`" @click="removeSkill('hard', sk)">
                ×
              </button>
            </div>
          </div>
        </div>

        <!-- SOFT SKILLS -->
        <div>
          <div class="mb-3" style="font-size: 15px; font-weight: 700; color: #14161c">ทักษะการเข้าสังคม</div>

          <div class="d-flex align-center mb-3" style="gap: 8px; max-width: 440px">
            <input
              v-model="newSoftSkill"
              type="text"
              placeholder="เพิ่มทักษะ เช่น Communication…"
              class="nx-input"
              @keyup.enter="addSkill('soft')"
            />
            <button type="button" class="nx-btn nx-btn-primary" style="height: 38px; padding: 0 16px" @click="addSkill('soft')">
              เพิ่ม
            </button>
          </div>

          <div class="d-flex flex-wrap" style="gap: 8px">
            <div v-for="sk in active.softSkills" :key="sk" class="cr-chip cr-chip--soft">
              <span>{{ sk }}</span>
              <button type="button" class="cr-chip-del" :aria-label="`ลบ ${sk}`" @click="removeSkill('soft', sk)">
                ×
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import CustomSelect from "@/components/ui/CustomSelect.vue";
import {
  createCompanyCriteria,
  deleteCompanyCriteria,
  syncCompanyCriteria,
  updateCompanyCriteria,
} from "@/services/api";

const JOB_CATEGORY_ORDER = [
  "ไอทีและพัฒนาซอฟต์แวร์",
  "งานขายและพัฒนาธุรกิจ",
  "การตลาดและคอนเทนต์",
  "บัญชีและการเงิน",
  "บริหาร ธุรการ และ HR",
  "วิศวกรรม ช่าง และผลิต",
  "บริการลูกค้าและ Call Center",
  "ออกแบบและสร้างสรรค์",
  "การแพทย์และสุขภาพ",
  "อื่นๆ",
];

export default {
  name: "CriteriaView",
  components: { CustomSelect },
  data() {
    return {
      search: "",
      selectedCategory: "",
      expandedGroups: {},
      active: null,
      newHardSkill: "",
      newSoftSkill: "",
      saving: false,
      syncing: false,
      savedNotice: "",
    };
  },
  computed: {
    profiles() {
      return this.$store.state.profiles;
    },
    categoryCounts() {
      const counts = new Map();
      for (const p of this.profiles) {
        const cat = p.category || "อื่นๆ";
        counts.set(cat, (counts.get(cat) || 0) + 1);
      }
      const out = [];
      for (const name of JOB_CATEGORY_ORDER) {
        if (counts.has(name)) {
          out.push({ name, count: counts.get(name) });
          counts.delete(name);
        }
      }
      for (const [name, count] of counts.entries()) {
        out.push({ name, count });
      }
      return out;
    },
    categorySelectOptions() {
      return [
        { value: "", label: `ทุกสายงาน (${this.profiles.length})` },
        ...this.categoryCounts.map((c) => ({
          value: c.name,
          label: `${c.name} (${c.count})`,
        })),
      ];
    },
    groupedProfiles() {
      const q = (this.search || "").trim().toLowerCase();
      let pool = this.selectedCategory
        ? this.profiles.filter((p) => (p.category || "อื่นๆ") === this.selectedCategory)
        : this.profiles;
      if (q) {
        pool = pool.filter(
          (p) =>
            p.jobTitle.toLowerCase().includes(q) ||
            (p.category || "").toLowerCase().includes(q) ||
            (p.hardSkills || []).some((s) => s.toLowerCase().includes(q))
        );
      }
      const buckets = new Map();
      for (const p of pool) {
        const cat = p.category || "อื่นๆ";
        if (!buckets.has(cat)) buckets.set(cat, []);
        buckets.get(cat).push(p);
      }
      const groups = [];
      for (const name of JOB_CATEGORY_ORDER) {
        if (buckets.has(name)) {
          groups.push({ category: name, items: buckets.get(name) });
          buckets.delete(name);
        }
      }
      for (const [category, items] of buckets.entries()) {
        groups.push({ category, items });
      }
      return groups;
    },
  },
  watch: {
    profiles: {
      immediate: true,
      handler(list) {
        if (!this.active && list.length > 0) {
          this.selectProfile(list[0]);
        }
      },
    },
  },
  methods: {
    selectProfile(p) {
      this.active = JSON.parse(JSON.stringify(p));
      this.savedNotice = "";
      const cat = p.category || "อื่นๆ";
      this.$set(this.expandedGroups, cat, true);
    },
    isGroupOpen(cat) {
      if (this.search.trim() || this.selectedCategory) return true;
      return Boolean(this.expandedGroups[cat]);
    },
    toggleGroup(cat) {
      this.$set(this.expandedGroups, cat, !this.expandedGroups[cat]);
    },
    isMustHave(sk) {
      return (this.active?.mustHaveSkills || []).some((m) => m.toLowerCase() === sk.toLowerCase());
    },
    toggleMustHave(sk) {
      const list = this.active.mustHaveSkills || [];
      if (this.isMustHave(sk)) {
        this.active.mustHaveSkills = list.filter((m) => m.toLowerCase() !== sk.toLowerCase());
      } else {
        this.active.mustHaveSkills = [...list, sk];
      }
    },
    addSkill(kind) {
      const val = (kind === "hard" ? this.newHardSkill : this.newSoftSkill).trim();
      if (!val || !this.active) return;
      const arr = kind === "hard" ? this.active.hardSkills : this.active.softSkills;
      if (!arr.some((s) => s.toLowerCase() === val.toLowerCase())) {
        arr.push(val);
      }
      if (kind === "hard") this.newHardSkill = "";
      else this.newSoftSkill = "";
    },
    removeSkill(kind, sk) {
      if (kind === "hard") {
        this.active.hardSkills = this.active.hardSkills.filter((s) => s !== sk);
        this.active.mustHaveSkills = (this.active.mustHaveSkills || []).filter((s) => s !== sk);
      } else {
        this.active.softSkills = this.active.softSkills.filter((s) => s !== sk);
      }
    },
    async createNewRole() {
      const created = await createCompanyCriteria({
        jobTitle: "ตำแหน่งงานใหม่",
        category: "อื่นๆ",
        hardSkills: ["Communication"],
        mustHaveSkills: [],
        softSkills: ["Teamwork"],
        minExperienceYears: 0,
      });
      await this.$store.dispatch("loadProfiles", true);
      this.selectProfile(created);
    },
    async saveCurrent() {
      if (!this.active) return;
      this.saving = true;
      try {
        const updated = await updateCompanyCriteria(this.active.id, this.active);
        await this.$store.dispatch("loadProfiles", true);
        this.selectProfile(updated);
        this.savedNotice = "บันทึกแล้ว";
      } finally {
        this.saving = false;
      }
    },
    async deleteCurrent() {
      if (!this.active) return;
      await deleteCompanyCriteria(this.active.id);
      this.active = null;
      await this.$store.dispatch("loadProfiles", true);
    },
    async syncFromUat() {
      this.syncing = true;
      try {
        await syncCompanyCriteria();
        await this.$store.dispatch("loadProfiles", true);
      } finally {
        this.syncing = false;
      }
    },
  },
};
</script>

<style scoped>
.criteria-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  align-items: start;
}

@media (min-width: 1024px) {
  .criteria-layout {
    grid-template-columns: 340px minmax(0, 1fr);
  }
}

.search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.11);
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
  background: transparent;
  font-size: 13px;
  color: #14161c;
  outline: none;
}

.clear-search-btn {
  border: none;
  background: transparent;
  color: #5d6270;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
}

.catalog-scroll {
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 2px;
}

.cat-header {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border: none;
  border-radius: 10px;
  background: rgba(244, 245, 247, 0.7);
  font-size: 12.5px;
  font-weight: 600;
  color: #3a3f4b;
  cursor: pointer;
}

.cat-header:hover {
  background: #eef1fb;
  color: #16308f;
}

.cat-chevron {
  flex-shrink: 0;
  transition: transform 150ms ease;
}

.cat-chevron--open {
  transform: rotate(90deg);
}

.cat-pill {
  flex-shrink: 0;
  border-radius: 9999px;
  background: rgba(0, 0, 0, 0.05);
  padding: 1px 7px;
  font-size: 11px;
  color: #5d6270;
}

.role-row {
  display: block;
  width: 100%;
  padding: 9px 11px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.045);
  background: #fafbfd;
  text-align: left;
  color: #14161c;
  cursor: pointer;
  transition: background-color 150ms ease, border-color 150ms ease;
}

.role-row:hover {
  background: #f4f5f7;
}

.role-row--active {
  background: #edf2ff !important;
  border-color: rgba(35, 71, 200, 0.4) !important;
  color: #16308f;
}

.cr-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 8px;
  padding: 4px 8px 4px 10px;
  font-size: 13px;
  font-weight: 500;
  border: 1px solid transparent;
}

.cr-chip--must {
  background: #2347c8;
  border-color: #2347c8;
  color: #ffffff;
}

.cr-chip--must .cr-chip-del {
  color: rgba(255, 255, 255, 0.8);
}

.cr-chip--must .cr-chip-del:hover {
  background: rgba(255, 255, 255, 0.2);
  color: #ffffff;
}

.cr-chip--hard {
  background: #eef1fb;
  border-color: rgba(35, 71, 200, 0.25);
  color: #2347c8;
}

.cr-chip--soft {
  background: #f4f5f7;
  color: #3a3f4b;
  padding-left: 10px;
}

.cr-chip-main {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  padding: 0;
}

.cr-chip-del {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: #5d6270;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
}

.cr-chip-del:hover {
  background: rgba(180, 35, 24, 0.12);
  color: #b42318;
}
</style>
