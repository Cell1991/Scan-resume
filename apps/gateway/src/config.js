import dotenv from "dotenv";

dotenv.config();

export const config = {
  port: Number(process.env.PORT || 4000),
  host: process.env.HOST || "127.0.0.1",
  mongoUri: process.env.MONGODB_URI || "mongodb://127.0.0.1:27017/iscan",
  pythonWorkerUrl: (process.env.PYTHON_WORKER_URL || "http://127.0.0.1:8000").replace(/\/+$/, ""),
  corsOrigins: (
    process.env.CORS_ORIGIN ||
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
  )
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean),
};
