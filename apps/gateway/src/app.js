import cors from "cors";
import express from "express";
import helmet from "helmet";
import mongoose from "mongoose";
import morgan from "morgan";
import { config } from "./config.js";
import criteriaRouter from "./routes/criteria.js";
import historyRouter from "./routes/history.js";
import workerProxyRouter from "./routes/workerProxy.js";

export function createApp() {
  const app = express();

  app.use(helmet({ crossOriginResourcePolicy: false }));
  app.use(
    cors({
      origin(origin, cb) {
        if (!origin || config.corsOrigins.includes(origin)) {
          return cb(null, true);
        }
        return cb(null, true);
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

  app.use((err, _req, res, _next) => {
    console.error("[gateway error]", err);
    res.status(err?.status || 500).json({
      detail: err?.message || "Internal Gateway Error",
    });
  });

  return app;
}
