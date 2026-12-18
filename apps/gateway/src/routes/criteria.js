import { Router } from "express";
import { JobCriteria } from "../models/JobCriteria.js";
import { parseLimit } from "../utils/parseLimit.js";
import { escapeRegex } from "../utils/regex.js";

const router = Router();

function buildCriteriaUpdate(profileId, body) {
  return {
    profileId,
    jobTitle: String(body.jobTitle || "").trim(),
    category: String(body.category || "อื่นๆ").trim() || "อื่นๆ",
    hardSkills: Array.isArray(body.hardSkills) ? body.hardSkills : [],
    mustHaveSkills: Array.isArray(body.mustHaveSkills) ? body.mustHaveSkills : [],
    softSkills: Array.isArray(body.softSkills) ? body.softSkills : [],
    minExperienceYears: Math.max(0, Number(body.minExperienceYears || 0)),
  };
}

router.get("/criteria", async (req, res, next) => {
  try {
    const q = String(req.query.q || "").trim();
    const limit = parseLimit(req.query.limit, 600, 1000);
    const totalCount = await JobCriteria.countDocuments();

    const filter = {};
    if (q) {
      const rx = new RegExp(escapeRegex(q), "i");
      filter.$or = [{ jobTitle: rx }, { category: rx }, { hardSkills: rx }];
    }

    const docs = await JobCriteria.find(filter).sort({ jobTitle: 1 }).limit(limit);

    return res.json({
      count: totalCount,
      profiles: docs.map((d) => d.toApi()),
    });
  } catch (err) {
    return next(err);
  }
});

router.post("/criteria", async (req, res, next) => {
  try {
    const body = req.body || {};
    const title = String(body.jobTitle || "").trim();
    if (!title) {
      return res.status(400).json({ detail: "กรุณาระบุชื่อตำแหน่งงาน" });
    }
    const profileId = body.id ? String(body.id) : `custom-${Date.now()}`;
    const saved = await JobCriteria.findOneAndUpdate(
      { profileId },
      { $set: buildCriteriaUpdate(profileId, body) },
      { upsert: true, new: true }
    );

    return res.status(201).json(saved.toApi());
  } catch (err) {
    return next(err);
  }
});

router.put("/criteria/:profileId", async (req, res, next) => {
  try {
    const { profileId } = req.params;
    const body = req.body || {};
    const title = String(body.jobTitle || "").trim();
    if (!title) {
      return res.status(400).json({ detail: "กรุณาระบุชื่อตำแหน่งงาน" });
    }

    const saved = await JobCriteria.findOneAndUpdate(
      { profileId },
      { $set: buildCriteriaUpdate(profileId, body) },
      { upsert: true, new: true }
    );

    return res.json(saved.toApi());
  } catch (err) {
    return next(err);
  }
});

router.delete("/criteria/:profileId", async (req, res, next) => {
  try {
    const { profileId } = req.params;
    const deleted = await JobCriteria.findOneAndDelete({ profileId });
    if (!deleted) {
      return res.status(404).json({ detail: "ไม่พบตำแหน่งงานที่ต้องการลบ" });
    }

    return res.json({ deleted: true });
  } catch (err) {
    return next(err);
  }
});

export default router;
