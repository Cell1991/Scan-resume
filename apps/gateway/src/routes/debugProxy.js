import axios from "axios";
import { Router } from "express";
import FormData from "form-data";
import multer from "multer";

const router = Router();
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 12 * 1024 * 1024, files: 1 },
});

const ALLOWED_PREFIXES = [
  "https://unicorn.manageai.co.th/job-score/",
];

function isAllowedTarget(targetUrl) {
  if (typeof targetUrl !== "string") return false;
  return ALLOWED_PREFIXES.some((prefix) => targetUrl.startsWith(prefix));
}

function parseJsonSafe(raw, fallback = {}) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw !== "string" || !raw.trim()) return fallback;
  return JSON.parse(raw);
}

/**
 * Local CORS-bypass proxy for /debug UI.
 * Never reads .env or stored keys; forwards only the apiKey supplied in the request.
 */
router.post("/debug/proxy", upload.single("file"), async (req, res) => {
  const startedAt = Date.now();
  try {
    const targetUrl = String(req.body?.targetUrl || "").trim();
    const method = String(req.body?.method || "POST").toUpperCase();
    const mode = String(req.body?.mode || "json");
    const apiKey = String(req.header("x-debug-api-key") || req.body?.apiKey || "").trim();

    if (!isAllowedTarget(targetUrl)) {
      return res.status(400).json({
        ok: false,
        status: 400,
        statusText: "Bad Request",
        durationMs: Date.now() - startedAt,
        data: {
          status: false,
          code: 400,
          message: "Target URL is not in the allowed Job Scoring AI environments.",
        },
      });
    }

    if (!apiKey) {
      return res.status(400).json({
        ok: false,
        status: 400,
        statusText: "Missing API Key",
        durationMs: Date.now() - startedAt,
        data: {
          status: false,
          code: 400,
          message: "กรุณากรอก apiKey ในหน้า Debug ก่อนยิงทดสอบ",
        },
      });
    }

    let upstreamConfig;
    if (mode === "multipart") {
      const form = new FormData();
      const fields = parseJsonSafe(req.body?.fields, {});
      for (const [k, v] of Object.entries(fields)) {
        if (v !== undefined && v !== null && String(v) !== "") {
          form.append(k, String(v));
        }
      }
      if (req.file) {
        form.append("file", req.file.buffer, {
          filename: req.file.originalname,
          contentType: req.file.mimetype || "application/octet-stream",
        });
      }
      upstreamConfig = {
        method,
        url: targetUrl,
        data: form,
        headers: {
          ...form.getHeaders(),
          apiKey,
        },
        timeout: 120_000,
        maxBodyLength: Infinity,
        maxContentLength: Infinity,
        validateStatus: () => true,
      };
    } else {
      const payload = parseJsonSafe(req.body?.payload, {});
      upstreamConfig = {
        method,
        url: targetUrl,
        data: payload,
        headers: {
          "Content-Type": "application/json",
          apiKey,
        },
        timeout: 60_000,
        validateStatus: () => true,
      };
    }

    const upstream = await axios(upstreamConfig);
    return res.status(200).json({
      ok: upstream.status >= 200 && upstream.status < 300,
      status: upstream.status,
      statusText: upstream.statusText || "",
      durationMs: Date.now() - startedAt,
      headers: {
        "content-type": upstream.headers?.["content-type"] || "",
      },
      data: upstream.data,
    });
  } catch (err) {
    return res.status(200).json({
      ok: false,
      status: err?.response?.status || 502,
      statusText: err?.code || "Upstream Error",
      durationMs: Date.now() - startedAt,
      data: err?.response?.data || {
        status: false,
        code: 502,
        message: err?.message || "ไม่สามารถเชื่อมต่อปลายทางได้",
      },
    });
  }
});

export default router;
