import mongoose from "mongoose";

/** Original resume file of a saved scan, kept apart so history lists stay light. */
const resumeFileSchema = new mongoose.Schema(
  {
    scan: { type: mongoose.Schema.Types.ObjectId, ref: "ScanHistory", required: true, unique: true },
    filename: { type: String, default: "", maxlength: 255 },
    mime: { type: String, required: true },
    size: { type: Number, required: true },
    data: { type: Buffer, required: true },
  },
  { timestamps: { createdAt: "created_at", updatedAt: "updated_at" } }
);

export const ResumeFile =
  mongoose.models.ResumeFile || mongoose.model("ResumeFile", resumeFileSchema, "resume_files");
