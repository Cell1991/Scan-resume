import { Router } from "express";
import mongoose from "mongoose";
import multer from "multer";
import { ResumeFile } from "../models/ResumeFile.js";
import { MAX_SCORECARD_ITEMS, ScanHistory } from "../models/ScanHistory.js";
import { parseLimit } from "../utils/parseLimit.js";
import { escapeRegex } from "../utils/regex.js";

const router = Router();

const VALID_STATUSES = new Set(["new", "shortlisted", "interview", "rejected"]);

const MAX_DUPLICATE_LOOKUPS = 500;

// Same limit as the Python scanner
export const MAX_RESUME_FILE_BYTES = 10 * 1024 * 1024;
const resumeUpload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: MAX_RESUME_FILE_BYTES, files: 1 },
});

const startsWith = (buf, bytes) => bytes.every((b, i) => buf[i] === b);
/** Served type, decided by extension AND file content; null means not accepted. */
export function detectResumeType(filename, buf) {
  const ext = String(filename || "").toLowerCase().split(".").pop();
  if (!buf || buf.length < 12) return null;
  if (ext === "pdf" && startsWith(buf, [0x25, 0x50, 0x44, 0x46])) return "application/pdf";
  if (ext === "png" && startsWith(buf, [0x89, 0x50, 0x4e, 0x47])) return "image/png";
  if ((ext === "jpg" || ext === "jpeg") && startsWith(buf, [0xff, 0xd8, 0xff])) return "image/jpeg";
  if (ext === "webp" && startsWith(buf, [0x52, 0x49, 0x46, 0x46]) && buf.toString("ascii", 8, 12) === "WEBP") {
    return "image/webp";
  }
  if (ext === "docx" && startsWith(buf, [0x50, 0x4b, 0x03, 0x04])) {
    return "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  }
  return null;
}
const NOT_FOUND_VALUES = new Set(["", "-", "ไม่พบ", "ไม่พบในส่วนหัว", "ไม่ระบุชื่อ", "ผู้สมัคร"]);

function findInfoValue(report, labels) {
  const info = Array.isArray(report?.info) ? report.info : [];
  for (const lbl of labels) {
    const row = info.find((r) => r?.label === lbl);
    if (row?.value) return String(row.value);
  }
  return "";
}

function extractIdentityFromReport(report = {}, fallbackFilename = "") {
  const findVal = (labels) => findInfoValue(report, labels);
  const rawName = findVal(["ชื่อ-นามสกุล", "ชื่อผู้สมัคร"]);
  const candidateName =
    rawName && rawName !== "ไม่พบในส่วนหัว" ? rawName : fallbackFilename || "ผู้สมัคร";
  const rawEmail = findVal(["อีเมล"]);
  const email = rawEmail && rawEmail !== "ไม่พบ" ? rawEmail : "";
  return { candidateName, email };
}

/** Returns the cleaned scorecard, or an error message for a 400. */
function parseScorecard(raw) {
  if (!Array.isArray(raw)) return { error: "interviewScorecard ต้องเป็นรายการ (array)" };
  if (raw.length > MAX_SCORECARD_ITEMS) {
    return { error: `บันทึกคะแนนสัมภาษณ์ได้ไม่เกิน ${MAX_SCORECARD_ITEMS} ข้อ` };
  }
  const items = [];
  for (const item of raw) {
    const rating = Number(item?.rating);
    if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
      return { error: "คะแนนสัมภาษณ์ (rating) ต้องเป็นจำนวนเต็ม 1 ถึง 5" };
    }
    items.push({
      question: String(item.question ?? "").trim().slice(0, 500),
      tag: String(item.tag ?? "").trim().slice(0, 100),
      rating,
      comment: String(item.comment ?? "").trim().slice(0, 2000),
    });
  }
  return { items };
}

router.post("/scans", async (req, res, next) => {
  try {
    const {
      filename = "",
      job_title = "",
      status = "new",
      notes = "",
      report,
    } = req.body || {};

    if (!report || typeof report !== "object") {
      return res.status(400).json({ detail: "กรุณาระบุข้อมูลรายงานการสแกน (report)" });
    }
    const safeStatus = VALID_STATUSES.has(status) ? status : "new";
    const { candidateName, email } = extractIdentityFromReport(report, filename);

    const created = await ScanHistory.create({
      candidate_name: candidateName,
      email,
      job_title: String(job_title || "").trim(),
      filename: String(filename || "").trim(),
      score: Math.max(0, Math.min(100, Math.round(Number(report.score || 0)))),
      atsPassed: Boolean(report.atsPassed),
      status: safeStatus,
      notes: String(notes || ""),
      report,
    });

    return res.status(201).json(created.toSummary());
  } catch (err) {
    return next(err);
  }
});

function cleanLookupList(raw) {
  if (raw === undefined) return [];
  if (!Array.isArray(raw)) return null;
  const values = raw.map((v) => String(v ?? "").trim()).filter((v) => !NOT_FOUND_VALUES.has(v));
  return [...new Set(values)];
}

/**
 * Body: { emails: [], names: [] }. Returns the newest saved record for each email or name found.
 * POST, not GET: names and emails must not end up in URLs or access logs.
 */
router.post("/scans/check-duplicates", async (req, res, next) => {
  try {
    const emails = cleanLookupList(req.body?.emails);
    const names = cleanLookupList(req.body?.names);
    if (!emails || !names || emails.length + names.length > MAX_DUPLICATE_LOOKUPS) {
      return res.status(400).json({
        detail: `กรุณาส่ง emails และ names เป็นรายการ รวมกันไม่เกิน ${MAX_DUPLICATE_LOOKUPS} รายการ`,
      });
    }

    const or = [];
    // Emails are stored as scanned: look up both the given and the lowercase spelling
    const emailKeys = [...new Set(emails.map((e) => e.toLowerCase()))];
    if (emails.length) or.push({ email: { $in: [...new Set([...emails, ...emailKeys])] } });
    if (names.length) or.push({ candidate_name: { $in: names } });
    const docs = or.length
      ? await ScanHistory.find(
          { $or: or },
          "candidate_name email job_title status notes created_at"
        )
          .sort({ created_at: -1 })
          .lean()
      : [];

    // Docs are newest first, so the first hit for each value is that person's latest record
    const matches = [];
    const seen = new Set();
    const addMatch = (matchedBy, value, doc) => {
      const key = `${matchedBy}:${value}`;
      if (seen.has(key)) return;
      seen.add(key);
      matches.push({
        matched_by: matchedBy,
        value,
        id: String(doc._id),
        candidate_name: doc.candidate_name,
        job_title: doc.job_title,
        status: doc.status,
        notes: doc.notes,
        created_at: doc.created_at,
      });
    };
    const emailSet = new Set(emailKeys);
    const nameSet = new Set(names);
    for (const doc of docs) {
      const email = String(doc.email || "").trim().toLowerCase();
      if (emailSet.has(email)) addMatch("email", email, doc);
      if (nameSet.has(doc.candidate_name)) addMatch("name", doc.candidate_name, doc);
    }
    return res.json({ matches });
  } catch (err) {
    return next(err);
  }
});

router.get("/scans", async (req, res, next) => {
  try {
    const q = String(req.query.q || "").trim();
    const jobTitle = String(req.query.job_title || "").trim();
    const statusFilter = String(req.query.status || "").trim();
    const limit = parseLimit(req.query.limit, 100, 500);
    // sort=score: highest score first (ties: newest first); default newest first
    const order = req.query.sort === "score" ? { score: -1, created_at: -1 } : { created_at: -1 };

    const filter = {};
    if (statusFilter && VALID_STATUSES.has(statusFilter)) {
      filter.status = statusFilter;
    }
    if (jobTitle) {
      filter.job_title = jobTitle;
    }
    if (q) {
      const rx = new RegExp(escapeRegex(q), "i");
      filter.$or = [
        { candidate_name: rx },
        { email: rx },
        { filename: rx },
        { job_title: rx },
        { notes: rx },
      ];
    }

    const docs = await ScanHistory.find(filter)
      .sort(order)
      .limit(limit);

    return res.json(docs.map((d) => d.toSummary()));
  } catch (err) {
    return next(err);
  }
});

/** Job titles in history with how many records each has. Must stay above /scans/:id. */
router.get("/scans/job-titles", async (req, res, next) => {
  try {
    const rows = await ScanHistory.aggregate([{ $group: { _id: "$job_title", count: { $sum: 1 } } }]);
    const counts = {};
    for (const row of rows) {
      const title = String(row._id || "").trim();
      if (title) counts[title] = (counts[title] || 0) + row.count;
    }
    const titles = Object.keys(counts).sort((a, b) => a.localeCompare(b, "th"));
    return res.json({ job_titles: titles, counts });
  } catch (err) {
    return next(err);
  }
});

router.get("/scans/:id", async (req, res, next) => {
  try {
    const { id } = req.params;
    if (!mongoose.Types.ObjectId.isValid(id)) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    const doc = await ScanHistory.findById(id);
    if (!doc) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    return res.json(doc.toDetail());
  } catch (err) {
    return next(err);
  }
});

router.patch("/scans/:id", async (req, res, next) => {
  try {
    const { id } = req.params;
    if (!mongoose.Types.ObjectId.isValid(id)) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    const update = {};
    if (req.body?.status !== undefined) {
      if (!VALID_STATUSES.has(req.body.status)) {
        return res.status(400).json({ detail: "สถานะไม่ถูกต้อง" });
      }
      update.status = req.body.status;
    }
    if (req.body?.notes !== undefined) {
      update.notes = String(req.body.notes);
    }
    if (req.body?.interviewScorecard !== undefined) {
      const { items, error } = parseScorecard(req.body.interviewScorecard);
      if (error) return res.status(400).json({ detail: error });
      update.interviewScorecard = items;
    }
    if (req.body?.interviewerName !== undefined) {
      update.interviewerName = String(req.body.interviewerName ?? "").trim().slice(0, 200);
    }
    if (req.body?.reviewed !== undefined) {
      if (typeof req.body.reviewed !== "boolean") {
        return res.status(400).json({ detail: "reviewed ต้องเป็น true หรือ false" });
      }
      update.reviewed = req.body.reviewed;
    }

    const updated = await ScanHistory.findByIdAndUpdate(id, update, { new: true });
    if (!updated) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    return res.json(updated.toSummary());
  } catch (err) {
    return next(err);
  }
});

router.delete("/scans/:id", async (req, res, next) => {
  try {
    const { id } = req.params;
    if (!mongoose.Types.ObjectId.isValid(id)) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    const deleted = await ScanHistory.findByIdAndDelete(id);
    if (!deleted) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    await ResumeFile.deleteOne({ scan: id });
    return res.status(204).send();
  } catch (err) {
    return next(err);
  }
});

/** Attach (or replace) the original resume of a saved scan. */
router.put("/scans/:id/file", resumeUpload.single("file"), async (req, res, next) => {
  try {
    const { id } = req.params;
    if (!mongoose.Types.ObjectId.isValid(id)) {
      return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });
    }
    if (!req.file) return res.status(400).json({ detail: "กรุณาแนบไฟล์เรซูเม่ (file)" });
    const mime = detectResumeType(req.file.originalname, req.file.buffer);
    if (!mime) {
      return res.status(400).json({ detail: "รองรับเฉพาะไฟล์ PDF, DOCX, PNG, JPG และ WEBP" });
    }
    const scan = await ScanHistory.findById(id);
    if (!scan) return res.status(404).json({ detail: "ไม่พบประวัติการสแกนนี้" });

    await ResumeFile.findOneAndUpdate(
      { scan: scan._id },
      {
        scan: scan._id,
        filename: String(req.file.originalname || "").slice(0, 255),
        mime,
        size: req.file.size,
        data: req.file.buffer,
      },
      { upsert: true, new: true, setDefaultsOnInsert: true }
    );
    scan.has_file = true;
    await scan.save();
    return res.json(scan.toSummary());
  } catch (err) {
    return next(err);
  }
});

router.get("/scans/:id/file", async (req, res, next) => {
  try {
    const { id } = req.params;
    if (!mongoose.Types.ObjectId.isValid(id)) {
      return res.status(404).json({ detail: "ไม่พบไฟล์เรซูเม่" });
    }
    const file = await ResumeFile.findOne({ scan: id });
    if (!file) return res.status(404).json({ detail: "ไม่พบไฟล์เรซูเม่" });
    res.set({
      "Content-Type": file.mime,
      "Content-Length": String(file.data.length),
      "Content-Disposition": `inline; filename*=UTF-8''${encodeURIComponent(file.filename || "resume")}`,
      "Cache-Control": "private, no-store",
    });
    return res.send(file.data);
  } catch (err) {
    return next(err);
  }
});

export default router;
