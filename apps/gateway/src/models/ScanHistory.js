import mongoose from "mongoose";

const scanHistorySchema = new mongoose.Schema(
  {
    candidate_name: { type: String, default: "ผู้สมัคร", index: true },
    email: { type: String, default: "", index: true },
    job_title: { type: String, default: "", index: true },
    filename: { type: String, default: "" },
    score: { type: Number, default: 0, min: 0, max: 100 },
    atsPassed: { type: Boolean, default: false },
    status: {
      type: String,
      enum: ["new", "shortlisted", "interview", "rejected"],
      default: "new",
      index: true,
    },
    notes: { type: String, default: "" },
    reviewed: { type: Boolean, default: false },
    has_file: { type: Boolean, default: false },
    report: { type: mongoose.Schema.Types.Mixed, required: true },
  },
  {
    timestamps: { createdAt: "created_at", updatedAt: "updated_at" },
  }
);

// Duplicate check: newest record per email first
scanHistorySchema.index({ email: 1, created_at: -1 });

scanHistorySchema.methods.toSummary = function toSummary() {
  return {
    id: String(this._id),
    candidate_name: this.candidate_name,
    email: this.email,
    job_title: this.job_title,
    filename: this.filename,
    score: this.score,
    atsPassed: this.atsPassed,
    status: this.status,
    notes: this.notes,
    reviewed: Boolean(this.reviewed),
    has_file: Boolean(this.has_file),
    created_at: this.created_at ? this.created_at.toISOString() : new Date().toISOString(),
  };
};

scanHistorySchema.methods.toDetail = function toDetail() {
  return {
    ...this.toSummary(),
    report: this.report,
  };
};

export const ScanHistory =
  mongoose.models.ScanHistory || mongoose.model("ScanHistory", scanHistorySchema, "scans");
