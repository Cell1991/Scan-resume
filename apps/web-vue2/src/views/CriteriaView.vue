<template>
  <div>
    <div class="d-flex flex-wrap align-center justify-space-between mb-5" style="gap: 12px">
      <h1 class="font-weight-bold mb-0" style="font-size: 24px; color: #14161c">ตั้งค่าเกณฑ์</h1>
      <v-btn to="/" depressed color="primary" height="40" class="rounded-xl text-none font-weight-semibold">
        <v-icon left small>mdi-arrow-left</v-icon> กลับไปหน้าสแกน
      </v-btn>
    </div>

    <div class="criteria-layout">
      <!-- LEFT: JOB CATALOG -->
      <aside class="iscan-card pa-4">
        <div class="d-flex align-center justify-space-between mb-3" style="gap: 8px">
          <v-btn outlined small class="rounded-lg text-none" :loading="syncing" @click="syncFromUat">
            <v-icon left small color="primary">mdi-sync</v-icon> ซิงก์ตำแหน่งงานบริษัท
          </v-btn>
          <v-btn depressed small color="primary" class="rounded-lg text-none" @click="createNewRole">
            <v-icon left small>mdi-plus</v-icon> เพิ่มตำแหน่ง
          </v-btn>
        </div>

        <v-text-field
          v-model="search"
          outlined
          dense
          clearable
          hide-details
          prepend-inner-icon="mdi-magnify"
          placeholder="ค้นหาตำแหน่งงานหรือทักษะ..."
          class="mb-3"
        />

        <div class="d-flex flex-column" style="gap: 6px; max-height: 62vh; overflow-y: auto">
          <div
            v-for="p in filteredProfiles"
            :key="p.id"
            class="pa-3 rounded-xl"
            :style="active && active.id === p.id
              ? 'background: #eef1fb; border: 1px solid rgba(35,71,200,0.28); cursor: pointer'
              : 'background: #fafbfd; border: 1px solid #eef0f3; cursor: pointer'"
            @click="selectProfile(p)"
          >
            <div class="font-weight-bold text-truncate" style="font-size: 13.5px">{{ p.jobTitle }}</div>
            <div class="text-caption" style="color: #5d6270">
              {{ p.category }} · {{ (p.mustHaveSkills || []).length }} ทักษะหลัก
            </div>
          </div>
        </div>
      </aside>

      <!-- RIGHT: EDITOR -->
      <section v-if="active" class="iscan-card pa-6">
        <div class="d-flex flex-wrap align-center justify-space-between mb-4" style="gap: 12px">
          <v-text-field
            v-model="active.jobTitle"
            label="ชื่อตำแหน่งงาน"
            outlined
            dense
            hide-details
            style="max-width: 420px"
          />
          <div class="d-flex align-center" style="gap: 8px">
            <v-chip v-if="savedNotice" small color="#e6f4ea" text-color="#1e6b34" class="font-weight-semibold">
              {{ savedNotice }}
            </v-chip>
            <v-btn depressed color="primary" class="rounded-xl text-none font-weight-semibold" :loading="saving" @click="saveCurrent">
              บันทึกเกณฑ์
            </v-btn>
            <v-btn outlined color="error" class="rounded-xl text-none" @click="deleteCurrent">
              ลบ
            </v-btn>
          </div>
        </div>

        <div class="mb-5">
          <div class="text-caption font-weight-medium mb-2" style="color: #5d6270">ประสบการณ์ขั้นต่ำ (ปี)</div>
          <v-btn-toggle v-model="active.minExperienceYears" mandatory dense>
            <v-btn v-for="yr in [0, 1, 2, 3, 5]" :key="yr" :value="yr" small class="text-none">
              {{ yr === 0 ? "ไม่จำกัด" : `${yr} ปี+` }}
            </v-btn>
          </v-btn-toggle>
        </div>

        <!-- HARD SKILLS & MUST-HAVE -->
        <div class="mb-5">
          <div class="font-weight-bold mb-2" style="font-size: 14px">
            ทักษะเฉพาะทาง (คลิกดาวเพื่อตั้งเป็น Must-Have)
          </div>
          <div class="d-flex flex-wrap mb-2" style="gap: 6px">
            <v-chip
              v-for="sk in active.hardSkills"
              :key="sk"
              small
              close
              :color="isMustHave(sk) ? '#eef1fb' : '#f4f5f7'"
              :text-color="isMustHave(sk) ? '#2347c8' : '#14161c'"
              @click="toggleMustHave(sk)"
              @click:close="removeSkill('hard', sk)"
            >
              <v-icon left x-small :color="isMustHave(sk) ? 'primary' : 'grey'">
                {{ isMustHave(sk) ? 'mdi-star' : 'mdi-star-outline' }}
              </v-icon>
              {{ sk }}
            </v-chip>
          </div>
          <div class="d-flex" style="gap: 8px; max-width: 380px">
            <v-text-field
              v-model="newHardSkill"
              outlined
              dense
              hide-details
              placeholder="เพิ่มทักษะ เช่น Python, SQL..."
              @keyup.enter="addSkill('hard')"
            />
            <v-btn depressed color="primary" class="rounded-lg text-none" @click="addSkill('hard')">เพิ่ม</v-btn>
          </div>
        </div>

        <!-- SOFT SKILLS -->
        <div>
          <div class="font-weight-bold mb-2" style="font-size: 14px">ทักษะการเข้าสังคม / การทำงานร่วมกัน</div>
          <div class="d-flex flex-wrap mb-2" style="gap: 6px">
            <v-chip
              v-for="sk in active.softSkills"
              :key="sk"
              small
              close
              color="#f4f5f7"
              @click:close="removeSkill('soft', sk)"
            >
              {{ sk }}
            </v-chip>
          </div>
          <div class="d-flex" style="gap: 8px; max-width: 380px">
            <v-text-field
              v-model="newSoftSkill"
              outlined
              dense
              hide-details
              placeholder="เพิ่มทักษะ เช่น Communication..."
              @keyup.enter="addSkill('soft')"
            />
            <v-btn depressed color="primary" class="rounded-lg text-none" @click="addSkill('soft')">เพิ่ม</v-btn>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import {
  createCompanyCriteria,
  deleteCompanyCriteria,
  syncCompanyCriteria,
  updateCompanyCriteria,
} from "@/services/api";

export default {
  name: "CriteriaView",
  data() {
    return {
      search: "",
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
    filteredProfiles() {
      const q = (this.search || "").trim().toLowerCase();
      if (!q) return this.profiles;
      return this.profiles.filter(
        (p) =>
          p.jobTitle.toLowerCase().includes(q) ||
          (p.category || "").toLowerCase().includes(q) ||
          (p.hardSkills || []).some((s) => s.toLowerCase().includes(q))
      );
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
    },
    isMustHave(sk) {
      return (this.active?.mustHaveSkills || []).some(
        (m) => m.toLowerCase() === sk.toLowerCase()
      );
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
@media (min-width: 1100px) {
  .criteria-layout {
    grid-template-columns: 380px minmax(0, 1fr);
  }
}
</style>
