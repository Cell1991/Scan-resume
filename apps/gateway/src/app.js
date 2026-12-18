import cors from "cors";
import express from "express";
import helmet from "helmet";
import mongoose from "mongoose";
import morgan from "morgan";
import multer from "multer";
import { config } from "./config.js";
import criteriaRouter from "./routes/criteria.js";
import debugProxyRouter from "./routes/debugProxy.js";
import historyRouter from "./routes/history.js";
import workerProxyRouter from "./routes/workerProxy.js";

export function createApp() {
  const app = express();

  app.use(helmet({ crossOriginResourcePolicy: false }));
  app.use(
    cors({
      origin(origin, cb) {
        // No Origin header: same-origin, curl, server-to-server
        if (!origin || config.corsOrigins.includes(origin)) {
          return cb(null, true);
        }
        // Unlisted origin: send no CORS headers, so the browser blocks the response
        return cb(null, false);
      },
      credentials: true,
    })
  );
  app.use(morgan("dev"));
  app.use(express.json({ limit: "15mb" }));

  app.get("/health", (_req, res) => {
    res.json({
      status: "ok",
      service: "iscan-gateway",
      mongoReadyState: mongoose.connection.readyState,
      pythonWorkerUrl: config.pythonWorkerUrl,
    });
  });

  app.use("/api", historyRouter);
  app.use("/api", criteriaRouter);
  app.use("/api", workerProxyRouter);
  app.use("/api", debugProxyRouter);

  app.use((err, _req, res, _next) => {
    if (err instanceof multer.MulterError) {
      const messages = {
        LIMIT_FILE_SIZE: "ไฟล์ใหญ่เกินไป (สูงสุด 12MB ต่อไฟล์)",
        LIMIT_FILE_COUNT: "อัปโหลดได้สูงสุด 30 ไฟล์ต่อครั้ง",
        LIMIT_UNEXPECTED_FILE: "รูปแบบการอัปโหลดไฟล์ไม่ถูกต้อง",
      };
      const status = err.code === "LIMIT_FILE_SIZE" ? 413 : 400;
      return res.status(status).json({ detail: messages[err.code] || "อัปโหลดไฟล์ไม่สำเร็จ" });
    }
    if (err?.type === "entity.too.large") {
      return res.status(413).json({ detail: "ข้อมูลที่ส่งมาใหญ่เกินไป" });
    }
    console.error("[gateway error]", err);
    res.status(err?.status || 500).json({
      detail: err?.message || "Internal Gateway Error",
    });
  });

  return app;
}
