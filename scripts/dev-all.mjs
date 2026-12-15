import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");

// Prefer the API's virtualenv (it has FastAPI, OCR models, etc.); fall back to the system python.
const apiDir = path.join(rootDir, "apps", "api");
const venvPython = path.join(apiDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
// shell: true on Windows joins cmd + args into one string, so quote paths with spaces
const pythonCmd = existsSync(venvPython) ? `"${venvPython}"` : "python";


const services = [
  {
    name: "API",
    color: "\x1b[36m",
    cwd: apiDir,
    cmd: pythonCmd,
    args: ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
  },
  {
    name: "GATEWAY",
    color: "\x1b[33m",
    cwd: path.join(rootDir, "apps", "gateway"),
    cmd: process.platform === "win32" ? "npm.cmd" : "npm",
    args: ["run", "dev"],
  },
  {
    name: "VUE2",
    color: "\x1b[32m",
    cwd: path.join(rootDir, "apps", "web-vue2"),
    cmd: process.platform === "win32" ? "npm.cmd" : "npm",
    args: ["run", "dev"],
  },
];

const RESET = "\x1b[0m";
const children = [];
let shuttingDown = false;

function prefixPipe(stream, label, color) {
  let buf = "";
  stream.on("data", (chunk) => {
    buf += chunk.toString();
    const lines = buf.split(/\r?\n/);
    buf = lines.pop() ?? "";
    for (const line of lines) {
      if (line.trim()) {
        console.log(`${color}[${label}]${RESET} ${line}`);
      }
    }
  });
}

function shutdown(signal = "SIGINT") {
  if (shuttingDown) return;
  shuttingDown = true;
  console.log(`\nStopping all services (${signal})...`);
  for (const child of children) {
    if (!child.pid) continue;
    if (process.platform === "win32") {
      spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    } else {
      child.kill("SIGTERM");
    }
  }
  setTimeout(() => process.exit(0), 400);
}

process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));

console.log("Starting iScan Hybrid Stack:");
console.log("  - Python AI/OCR Worker : http://127.0.0.1:8000");
console.log("  - Express + MongoDB    : http://127.0.0.1:4000");
console.log("  - Vue 2 + Vuetify 2    : http://127.0.0.1:3000\n");

for (const svc of services) {
  const child = spawn(svc.cmd, svc.args, {
    cwd: svc.cwd,
    shell: process.platform === "win32",
    stdio: ["ignore", "pipe", "pipe"],
  });
  children.push(child);
  prefixPipe(child.stdout, svc.name, svc.color);
  prefixPipe(child.stderr, svc.name, svc.color);
  child.on("exit", (code) => {
    if (!shuttingDown) {
      console.log(`${svc.color}[${svc.name}]${RESET} exited with code ${code}`);
    }
  });
}
