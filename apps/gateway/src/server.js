import mongoose from "mongoose";
import { createApp } from "./app.js";
import { config } from "./config.js";

async function start() {
  await mongoose.connect(config.mongoUri);
  console.log(`[gateway] MongoDB connected: ${config.mongoUri}`);

  const app = createApp();
  app.listen(config.port, config.host, () => {
    console.log(
      `[gateway] Express running at http://${config.host}:${config.port} -> Python Worker ${config.pythonWorkerUrl}`
    );
  });
}

start().catch((err) => {
  console.error("[gateway] Failed to start:", err);
  process.exit(1);
});
