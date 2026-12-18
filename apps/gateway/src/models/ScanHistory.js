import mongoose from "mongoose";

export const MAX_SCORECARD_ITEMS = 50;

const scorecardItemSchema = new mongoose.Schema(
  {
    question: { type: String, default: "", maxlength: 500 },
    tag: { type: String, default: "", maxlength: 100 },
    rating: { type: Number, required: true, min: 1, max: 5 },
    comment: { type: String, default: "", maxlength: 2000 },
  },
  { _id: false }
);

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
    interviewScorecard: { type: [scorecardItemSchema], default: [] },
    interviewerName: { type: String, default: "", maxlength: 200 },
    reviewed: { type: Boolean, default: false, index: true },
    has_file: { type: Boolean, default: false },
    report: { type: mongoose.Schema.Types.Mixed, required: true },
  },
  {
    timestamps: { createdAt: "created_at", updatedAt: "updated_at" },
  }
);

// Duplicate check: newest record per email first
scanHistorySchema.index({ email: 1, created_at: -1 });

const MAX_HIGHLIGHTS = 8;

/** Skills that earned the score: must-have matches first, then nice-to-have, else plain matches. */
function scoreHighlights(report) {
  const decision = report?.hrDecision || {};
  const list = (v) => (Array.isArray(v) ? v.map((x) => String(x || "").trim()).filter(Boolean) : []);
  const skills = [...list(decision.must_have_matched), ...list(decision.nice_to_have_matched)];
  const picked = skills.length ? skills : list(report?.matched);
  return [...new Set(picked)].slice(0, MAX_HIGHLIGHTS);
}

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
    interviewScorecard: (this.interviewScorecard || []).map((item) => ({
      question: item.question,
      tag: item.tag,
      rating: item.rating,
      comment: item.comment,
    })),
    interviewerName: this.interviewerName || "",
    reviewed: Boolean(this.reviewed),
    has_file: Boolean(this.has_file),
    highlights: scoreHighlights(this.report),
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
