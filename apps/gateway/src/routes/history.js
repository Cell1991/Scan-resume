import { Router } from "express";
import mongoose from "mongoose";
import { ScanHistory } from "../models/ScanHistory.js";
import { parseLimit } from "../utils/parseLimit.js";
import { escapeRegex } from "../utils/regex.js";

const router = Router();

const VALID_STATUSES = new Set(["new", "shortlisted", "interview", "rejected"]);

function extractIdentityFromReport(report = {}, fallbackFilename = "") {
  const info = Array.isArray(report?.info) ? report.info : [];
  const findVal = (labels) => {
    for (const lbl of labels) {
      const row = info.find((r) => r?.label === lbl);
      if (row?.value) return String(row.value);
    }
    return "";
  };
  const rawName = findVal(["ชื่อ-นามสกุล", "ชื่อผู้สมัคร"]);
  const candidateName =
    rawName && rawName !== "ไม่พบในส่วนหัว" ? rawName : fallbackFilename || "ผู้สมัคร";
  const rawEmail = findVal(["อีเมล"]);
  const email = rawEmail && rawEmail !== "ไม่พบ" ? rawEmail : "";
  return { candidateName, email };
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
