import axios from "axios";
import { Router } from "express";
import FormData from "form-data";
import multer from "multer";
import { config } from "../config.js";

const router = Router();
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 12 * 1024 * 1024, files: 30 },
});

function forwardAxiosError(err, res) {
  if (err?.response) {
    return res.status(err.response.status).json(err.response.data);
  }
  return res.status(502).json({
    detail: "ไม่สามารถเชื่อมต่อ Python Worker ได้ กรุณาตรวจสอบว่าพอร์ต 8000 เปิดอยู่",
  });
}

async function proxyMultipart(req, res, targetPath, multiFiles = false) {
  try {
    const form = new FormData();
    const body = req.body || {};
    for (const [k, v] of Object.entries(body)) {
      if (v !== undefined && v !== null) {
        form.append(k, String(v));
      }
    }
    if (multiFiles) {
      for (const f of req.files || []) {
        form.append("files", f.buffer, {
          filename: f.originalname,
          contentType: f.mimetype || "application/octet-stream",
        });
      }
    } else if (req.file) {
      form.append("file", req.file.buffer, {
        filename: req.file.originalname,
        contentType: req.file.mimetype || "application/octet-stream",
      });
    }

    const upstream = await axios.post(`${config.pythonWorkerUrl}${targetPath}`, form, {
      headers: form.getHeaders(),
      timeout: multiFiles ? 180_000 : 120_000,
      maxBodyLength: Infinity,
      maxContentLength: Infinity,
    });
    return res.status(upstream.status).json(upstream.data);
  } catch (err) {
    return forwardAxiosError(err, res);
  }
}

async function proxyJson(req, res, method, targetPath, timeout = 30_000) {
  try {
    const upstream = await axios({
      method,
      url: `${config.pythonWorkerUrl}${targetPath}`,
      data: method === "GET" ? undefined : req.body,
      params: req.query,
      timeout,
    });
    return res.status(upstream.status).json(upstream.data);
  } catch (err) {
    return forwardAxiosError(err, res);
  }
}

router.post("/scan", upload.single("file"), (req, res) =>
  proxyMultipart(req, res, "/api/scan", false)
);
router.post("/scan/batch", upload.array("files", 30), (req, res) =>
  proxyMultipart(req, res, "/api/scan/batch", true)
);
router.post("/scan/reevaluate", (req, res) =>
  proxyJson(req, res, "POST", "/api/scan/reevaluate", 30_000)
);
router.post("/ai/recommend-jobs", (req, res) =>
  proxyJson(req, res, "POST", "/api/ai/recommend-jobs", 30_000)
);
router.get("/skills", (req, res) => proxyJson(req, res, "GET", "/api/skills", 10_000));
router.post("/rescore", (req, res) => proxyJson(req, res, "POST", "/api/rescore", 20_000));
router.post("/jd/extract", (req, res) =>
  proxyJson(req, res, "POST", "/api/jd/extract", 25_000)
);
router.post("/jd/extract-text", (req, res) =>
  proxyJson(req, res, "POST", "/api/jd/extract-text", 25_000)
);
router.post("/parse", upload.single("file"), (req, res) =>
  proxyMultipart(req, res, "/api/parse", false)
);
router.post("/match", (req, res) => proxyJson(req, res, "POST", "/api/match", 15_000));
router.post("/critique", (req, res) =>
  proxyJson(req, res, "POST", "/api/critique", 15_000)
);

export default router;
