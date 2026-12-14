import assert from "node:assert/strict";
import http from "node:http";
import test from "node:test";
import mongoose from "mongoose";
import { createApp } from "../src/app.js";
import { JobCriteria } from "../src/models/JobCriteria.js";
import { ScanHistory } from "../src/models/ScanHistory.js";

const TEST_MONGO_URI =
  process.env.TEST_MONGODB_URI || "mongodb://127.0.0.1:27017/iscan_test";

let server;
let baseUrl = "";

test.before(async () => {
  await mongoose.connect(TEST_MONGO_URI);
  await ScanHistory.deleteMany({});
  await JobCriteria.deleteMany({});

  const app = createApp();
  server = http.createServer(app);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const addr = server.address();
  baseUrl = `http://127.0.0.1:${addr.port}`;
});

test.after(async () => {
  await ScanHistory.deleteMany({});
  await JobCriteria.deleteMany({});
  await mongoose.disconnect();
  if (server) {
    await new Promise((resolve) => server.close(resolve));
  }
});

test("MongoDB ScanHistory CRUD lifecycle works end-to-end", async () => {
  // 1. Create
  const createRes = await fetch(`${baseUrl}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filename: "12_phd_multilingual_provincial.pdf",
      job_title: "Software Engineer",
      status: "shortlisted",
      report: {
        score: 92,
        atsPassed: true,
        metrics: [],
        info: [
          { label: "ชื่อ-นามสกุล", value: "ดร. วรเมธ กิตติวัฒน์ (เมธ)" },
          { label: "อีเมล", value: "worameth.phd@example.com" },
        ],
        matched: ["Python", "FastAPI"],
        missing: [],
        tips: [],
      },
    }),
  });
  assert.equal(createRes.status, 201);
  const created = await createRes.json();
  assert.equal(created.candidate_name, "ดร. วรเมธ กิตติวัฒน์ (เมธ)");
  assert.equal(created.score, 92);
  assert.equal(created.status, "shortlisted");

  // 2. List + Search
  const listRes = await fetch(`${baseUrl}/api/scans?q=วรเมธ`);
  assert.equal(listRes.status, 200);
  const list = await listRes.json();
  assert.equal(list.length, 1);
  assert.equal(list[0].id, created.id);

  // 3. Patch status & notes
  const patchRes = await fetch(`${baseUrl}/api/scans/${created.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: "interview", notes: "นัดสัมภาษณ์วันศุกร์" }),
  });
  assert.equal(patchRes.status, 200);
  const patched = await patchRes.json();
  assert.equal(patched.status, "interview");
  assert.equal(patched.notes, "นัดสัมภาษณ์วันศุกร์");

  // 4. Get detail
  const detailRes = await fetch(`${baseUrl}/api/scans/${created.id}`);
  assert.equal(detailRes.status, 200);
  const detail = await detailRes.json();
  assert.equal(detail.report.score, 92);

  // 5. Delete
  const delRes = await fetch(`${baseUrl}/api/scans/${created.id}`, {
    method: "DELETE",
  });
  assert.equal(delRes.status, 204);
});

test("MongoDB JobCriteria CRUD lifecycle works end-to-end", async () => {
  const createRes = await fetch(`${baseUrl}/api/criteria`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jobTitle: "AI Architect",
      category: "ไอทีและพัฒนาซอฟต์แวร์",
      hardSkills: ["Python", "PyTorch", "FastAPI"],
      mustHaveSkills: ["Python", "FastAPI"],
      softSkills: ["Leadership"],
      minExperienceYears: 3,
    }),
  });
  assert.equal(createRes.status, 201);
  const created = await createRes.json();
  assert.equal(created.jobTitle, "AI Architect");
  assert.equal(created.isCustom, true);

  const updRes = await fetch(`${baseUrl}/api/criteria/${created.id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jobTitle: "Principal AI Architect",
      category: "ไอทีและพัฒนาซอฟต์แวร์",
      hardSkills: ["Python", "PyTorch", "FastAPI", "Kubernetes"],
      mustHaveSkills: ["Python", "FastAPI"],
      softSkills: ["Leadership"],
      minExperienceYears: 5,
    }),
  });
  assert.equal(updRes.status, 200);
  const updated = await updRes.json();
  assert.equal(updated.jobTitle, "Principal AI Architect");

  const delRes = await fetch(`${baseUrl}/api/criteria/${created.id}`, {
    method: "DELETE",
  });
  assert.equal(delRes.status, 200);
  const delJson = await delRes.json();
  assert.equal(delJson.deleted, true);
});
