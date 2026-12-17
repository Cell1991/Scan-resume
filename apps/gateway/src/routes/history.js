import { Router } from "express";
import mongoose from "mongoose";
import { MAX_SCORECARD_ITEMS, ScanHistory } from "../models/ScanHistory.js";
import { parseLimit } from "../utils/parseLimit.js";
import { escapeRegex } from "../utils/regex.js";

const router = Router();

const VALID_STATUSES = new Set(["new", "shortlisted", "interview", "rejected"]);

const MAX_DUPLICATE_LOOKUPS = 500;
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
      .sort({ created_at: -1 })
      .limit(limit);

    return res.json(docs.map((d) => d.toSummary()));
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
    return res.status(204).send();
  } catch (err) {
    return next(err);
  }
});

export default router;
