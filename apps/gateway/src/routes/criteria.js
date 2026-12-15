import axios from "axios";
import { Router } from "express";
import { config } from "../config.js";
import { CatalogMeta, JobCriteria } from "../models/JobCriteria.js";
import { parseLimit } from "../utils/parseLimit.js";

const router = Router();

async function pullCatalogFromWorker(syncUat = false) {
  let syncStats = null;
  if (syncUat) {
    const syncRes = await axios.post(
      `${config.pythonWorkerUrl}/api/criteria/sync`,
      {},
      { timeout: 35_000 }
    );
    syncStats = syncRes.data;
  }

  const listRes = await axios.get(`${config.pythonWorkerUrl}/api/criteria`, {
    params: { limit: 1000 },
    timeout: 30_000,
  });
  const payload = listRes.data || {};
  const workerProfiles = Array.isArray(payload.profiles) ? payload.profiles : [];

  if (workerProfiles.length > 0) {
    const customDocs = await JobCriteria.find({ isCustom: true }).select("profileId").lean();
    const customIds = new Set(customDocs.map((d) => d.profileId));

    const ops = workerProfiles
      .filter((p) => p?.id && !customIds.has(p.id))
      .map((p) => ({
        updateOne: {
          filter: { profileId: p.id },
          update: {
            $set: {
              profileId: p.id,
              uatJobId: p.uatJobId || "",
              jobTitle: p.jobTitle,
              category: p.category || "อื่นๆ",
              hardSkills: p.hardSkills || [],
              mustHaveSkills: p.mustHaveSkills || [],
              softSkills: p.softSkills || [],
              minExperienceYears: Number(p.minExperienceYears || 0),
              categories: p.categories || [],
              source: p.source === "uat" ? "uat" : "custom",
              isCustom: Boolean(p.isCustom),
            },
          },
          upsert: true,
        },
      }));

    if (ops.length > 0) {
      await JobCriteria.bulkWrite(ops, { ordered: false });
    }
  }

  const lastSyncedAt =
    syncStats?.last_synced_at || payload.last_synced_at || new Date().toISOString();
  const uatRawTotal = Number(
    syncStats?.uat_raw_total ?? payload.uat_raw_total ?? workerProfiles.length
  );

  await CatalogMeta.findOneAndUpdate(
    { key: "main" },
    { $set: { last_synced_at: lastSyncedAt, uat_raw_total: uatRawTotal } },
    { upsert: true }
  );

  return {
    synced_unique_jobs: syncStats?.synced_unique_jobs ?? workerProfiles.length,
    total_catalog_jobs: await JobCriteria.countDocuments(),
    uat_raw_total: uatRawTotal,
    last_synced_at: lastSyncedAt,
  };
}

router.get("/criteria", async (req, res, next) => {
  try {
    const q = String(req.query.q || "").trim();
    const limit = parseLimit(req.query.limit, 600, 1000);

    let totalCount = await JobCriteria.countDocuments();
    if (totalCount === 0) {
      try {
        await pullCatalogFromWorker(false);
        totalCount = await JobCriteria.countDocuments();
      } catch {
        // Worker may be offline during isolated gateway tests; return empty list cleanly
      }
    }

    const filter = {};
    if (q) {
      const rx = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i");
      filter.$or = [{ jobTitle: rx }, { category: rx }, { hardSkills: rx }];
    }

    const [docs, meta] = await Promise.all([
      JobCriteria.find(filter).sort({ isCustom: -1, jobTitle: 1 }).limit(limit),
      CatalogMeta.findOne({ key: "main" }).lean(),
    ]);

    return res.json({
      count: totalCount,
      uat_raw_total: Number(meta?.uat_raw_total || 0),
      last_synced_at: meta?.last_synced_at || null,
      profiles: docs.map((d) => d.toApi()),
    });
  } catch (err) {
    return next(err);
  }
});

router.post("/criteria/sync", async (_req, res, next) => {
  try {
    const result = await pullCatalogFromWorker(true);
    return res.json(result);
  } catch (err) {
    const detail =
      err?.response?.data?.detail || "ไม่สามารถซิงก์ตำแหน่งงานจากระบบ UAT ได้";
    return res.status(err?.response?.status || 502).json({ detail });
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
      {
        $set: {
          profileId,
          jobTitle: title,
          category: String(body.category || "อื่นๆ").trim() || "อื่นๆ",
          hardSkills: Array.isArray(body.hardSkills) ? body.hardSkills : [],
          mustHaveSkills: Array.isArray(body.mustHaveSkills) ? body.mustHaveSkills : [],
          softSkills: Array.isArray(body.softSkills) ? body.softSkills : [],
          minExperienceYears: Math.max(0, Number(body.minExperienceYears || 0)),
          source: "custom",
          isCustom: true,
        },
      },
      { upsert: true, new: true }
    );

    // Best-effort mirror to Python worker so job recommender knows custom edits
    axios
      .put(`${config.pythonWorkerUrl}/api/criteria/${encodeURIComponent(profileId)}`, body, {
        timeout: 5_000,
      })
      .catch(() => {});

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
      {
        $set: {
          profileId,
          jobTitle: title,
          category: String(body.category || "อื่นๆ").trim() || "อื่นๆ",
          hardSkills: Array.isArray(body.hardSkills) ? body.hardSkills : [],
          mustHaveSkills: Array.isArray(body.mustHaveSkills) ? body.mustHaveSkills : [],
          softSkills: Array.isArray(body.softSkills) ? body.softSkills : [],
          minExperienceYears: Math.max(0, Number(body.minExperienceYears || 0)),
          isCustom: true,
        },
      },
      { upsert: true, new: true }
    );

    axios
      .put(`${config.pythonWorkerUrl}/api/criteria/${encodeURIComponent(profileId)}`, body, {
        timeout: 5_000,
      })
      .catch(() => {});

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

    axios
      .delete(`${config.pythonWorkerUrl}/api/criteria/${encodeURIComponent(profileId)}`, {
        timeout: 5_000,
      })
      .catch(() => {});

    return res.json({ deleted: true });
  } catch (err) {
    return next(err);
  }
});

export default router;
