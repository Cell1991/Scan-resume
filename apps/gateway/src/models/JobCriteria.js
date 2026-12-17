import mongoose from "mongoose";

const jobCriteriaSchema = new mongoose.Schema(
  {
    profileId: { type: String, required: true, unique: true, index: true },
    uatJobId: { type: String, default: "" },
    jobTitle: { type: String, required: true, index: true },
    category: { type: String, default: "อื่นๆ", index: true },
    hardSkills: { type: [String], default: [] },
    mustHaveSkills: { type: [String], default: [] },
    softSkills: { type: [String], default: [] },
    minExperienceYears: { type: Number, default: 0, min: 0 },
    // 0 = not set
    maxSalaryBudget: { type: Number, default: 0, min: 0 },
    minToeicScore: { type: Number, default: 0, min: 0, max: 990 },
    categories: { type: [String], default: [] },
    source: { type: String, enum: ["uat", "custom"], default: "custom" },
    isCustom: { type: Boolean, default: false, index: true },
  },
  {
    timestamps: { createdAt: "created_at", updatedAt: "updated_at" },
  }
);

jobCriteriaSchema.methods.toApi = function toApi() {
  return {
    id: this.profileId,
    uatJobId: this.uatJobId || "",
    jobTitle: this.jobTitle,
    category: this.category || "อื่นๆ",
    hardSkills: this.hardSkills || [],
    mustHaveSkills: this.mustHaveSkills || [],
    softSkills: this.softSkills || [],
    minExperienceYears: Number(this.minExperienceYears || 0),
    maxSalaryBudget: Number(this.maxSalaryBudget || 0),
    minToeicScore: Number(this.minToeicScore || 0),
    categories: this.categories || [],
    source: this.source || "custom",
    isCustom: Boolean(this.isCustom),
  };
};

export const JobCriteria =
  mongoose.models.JobCriteria ||
  mongoose.model("JobCriteria", jobCriteriaSchema, "job_criteria");

const catalogMetaSchema = new mongoose.Schema(
  {
    key: { type: String, required: true, unique: true },
    last_synced_at: { type: String, default: null },
    uat_raw_total: { type: Number, default: 0 },
  },
  { timestamps: true }
);

export const CatalogMeta =
  mongoose.models.CatalogMeta ||
  mongoose.model("CatalogMeta", catalogMetaSchema, "catalog_meta");
