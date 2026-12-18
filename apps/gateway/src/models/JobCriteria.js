import mongoose from "mongoose";

const jobCriteriaSchema = new mongoose.Schema(
  {
    profileId: { type: String, required: true, unique: true, index: true },
    jobTitle: { type: String, required: true, index: true },
    category: { type: String, default: "อื่นๆ", index: true },
    hardSkills: { type: [String], default: [] },
    mustHaveSkills: { type: [String], default: [] },
    softSkills: { type: [String], default: [] },
    minExperienceYears: { type: Number, default: 0, min: 0 },
  },
  {
    timestamps: { createdAt: "created_at", updatedAt: "updated_at" },
  }
);

jobCriteriaSchema.methods.toApi = function toApi() {
  return {
    id: this.profileId,
    jobTitle: this.jobTitle,
    category: this.category || "อื่นๆ",
    hardSkills: this.hardSkills || [],
    mustHaveSkills: this.mustHaveSkills || [],
    softSkills: this.softSkills || [],
    minExperienceYears: Number(this.minExperienceYears || 0),
  };
};

export const JobCriteria =
  mongoose.models.JobCriteria ||
  mongoose.model("JobCriteria", jobCriteriaSchema, "job_criteria");
