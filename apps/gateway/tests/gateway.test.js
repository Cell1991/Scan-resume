import assert from "node:assert/strict";
import http from "node:http";
import test from "node:test";
import mongoose from "mongoose";
import { createApp } from "../src/app.js";
import { JobCriteria } from "../src/models/JobCriteria.js";
import { ResumeFile } from "../src/models/ResumeFile.js";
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
  await ResumeFile.deleteMany({});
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

async function checkDuplicates(body) {
  const res = await fetch(`${baseUrl}/api/scans/check-duplicates`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return { status: res.status, body: await res.json() };
}

async function saveScan(name, email, jobTitle, status, score = 50) {
  const res = await fetch(`${baseUrl}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filename: `${jobTitle}.pdf`,
      job_title: jobTitle,
      status,
      report: {
        score,
        info: [
          { label: "ชื่อผู้สมัคร", value: name },
          { label: "อีเมล", value: email },
        ],
      },
    }),
  });
  return res.json();
}

test("check-duplicates returns the latest saved record per email and name", async () => {
  await ScanHistory.deleteMany({});
  await saveScan("สมชาย ใจดี", "Somchai@Example.com", "Accountant", "rejected");
  await new Promise((r) => setTimeout(r, 15));
  const latest = await saveScan("สมชาย ใจดี", "somchai@example.com", "Auditor", "interview");
  await saveScan("มานี มีนา", "manee@example.com", "HR", "new");

  const { status, body } = await checkDuplicates({
    emails: [" SOMCHAI@example.com ", "nobody@example.com", "ไม่พบ"],
    names: ["มานี มีนา", "ไม่พบในส่วนหัว"],
  });
  assert.equal(status, 200);
  assert.equal(body.matches.length, 2, "both spellings of one email count once");

  const byEmail = body.matches.find((m) => m.matched_by === "email");
  assert.equal(byEmail.value, "somchai@example.com");
  assert.equal(byEmail.id, latest.id);
  assert.deepEqual(
    Object.keys(byEmail).sort(),
    ["candidate_name", "created_at", "id", "job_title", "matched_by", "notes", "status", "value"]
  );
  assert.equal(byEmail.job_title, "Auditor");
  assert.equal(byEmail.status, "interview");

  const byName = body.matches.find((m) => m.matched_by === "name");
  assert.equal(byName.candidate_name, "มานี มีนา");

  assert.deepEqual((await checkDuplicates({})).body.matches, []);
  assert.deepEqual((await checkDuplicates({ emails: ["ไม่พบ"], names: [] })).body.matches, []);
  assert.equal((await checkDuplicates({ emails: "a@b.co" })).status, 400);
  assert.equal(
    (await checkDuplicates({ emails: Array.from({ length: 501 }, (_, i) => `u${i}@x.co`) })).status,
    400
  );

  const indexes = await ScanHistory.collection.indexes();
  assert.ok(indexes.some((ix) => JSON.stringify(ix.key) === JSON.stringify({ email: 1, created_at: -1 })));
});

test("history lists distinct job titles and filters by job title", async () => {
  await ScanHistory.deleteMany({});
  await saveScan("ก ข", "a@example.com", "Accountant", "new");
  await saveScan("ค ง", "b@example.com", "Accountant", "new");
  await saveScan("จ ฉ", "c@example.com", "Auditor", "new");
  await saveScan("ช ซ", "d@example.com", "", "new");

  const titlesRes = await fetch(`${baseUrl}/api/scans/job-titles`);
  assert.equal(titlesRes.status, 200);
  const titlesBody = await titlesRes.json();
  assert.deepEqual(titlesBody.job_titles, ["Accountant", "Auditor"]);
  assert.deepEqual(titlesBody.counts, { Accountant: 2, Auditor: 1 });

  const listRes = await fetch(`${baseUrl}/api/scans?job_title=${encodeURIComponent("Accountant")}`);
  const list = await listRes.json();
  assert.equal(list.length, 2);
  assert.ok(list.every((item) => item.job_title === "Accountant"));
  await ScanHistory.deleteMany({});
});

test("history list sorts by score when asked, newest first by default", async () => {
  await ScanHistory.deleteMany({});
  await saveScan("ต่ำ", "low@example.com", "Accountant", "new", 40);
  await saveScan("สูง", "high@example.com", "Accountant", "new", 90);
  await saveScan("กลาง", "mid@example.com", "Accountant", "new", 65);

  const byScore = await (await fetch(`${baseUrl}/api/scans?sort=score`)).json();
  assert.deepEqual(byScore.map((it) => it.score), [90, 65, 40]);

  const byDate = await (await fetch(`${baseUrl}/api/scans`)).json();
  assert.deepEqual(byDate.map((it) => it.score), [65, 90, 40]);
  await ScanHistory.deleteMany({});
});

test("history summary counts matched skills per criteria group", async () => {
  await ScanHistory.deleteMany({});
  const res = await fetch(`${baseUrl}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filename: "dev.pdf",
      job_title: "Developer",
      status: "new",
      report: {
        score: 70,
        info: [{ label: "ชื่อผู้สมัคร", value: "ทักษะ ทดสอบ" }],
        hrDecision: {
          must_have_matched: ["SQL", "Git"],
          must_have_missing: ["Docker"],
          nice_to_have_matched: [],
          nice_to_have_missing: ["AWS", "Go"],
        },
        softSkills: { matched: [], missing: [] },
      },
    }),
  });
  const saved = await res.json();
  assert.deepEqual(saved.skill_breakdown, [
    { key: "must", label: "ทักษะหลัก", matched: 2, total: 3, score: 67 },
    { key: "nice", label: "ทักษะเสริม", matched: 0, total: 2, score: 0 },
  ]);
  assert.deepEqual(saved.must_matched, ["SQL", "Git"]);
  assert.deepEqual(saved.nice_matched, []);
  await ScanHistory.deleteMany({});
});

async function uploadFile(id, name, bytes) {
  const form = new FormData();
  form.append("file", new Blob([bytes]), name);
  const res = await fetch(`${baseUrl}/api/scans/${id}/file`, { method: "PUT", body: form });
  return { status: res.status, body: await res.json() };
}

test("resume file is stored, served back, type-checked and deleted with its record", async () => {
  await ScanHistory.deleteMany({});
  await ResumeFile.deleteMany({});
  const saved = await saveScan("ไฟล์ ทดสอบ", "file@example.com", "Accountant", "new");
  assert.equal(saved.has_file, false);
  assert.equal(saved.reviewed, false);

  const pdf = Buffer.from("%PDF-1.4\n% test resume\n%%EOF\n");
  const up = await uploadFile(saved.id, "เรซูเม่.pdf", pdf);
  assert.equal(up.status, 200);
  assert.equal(up.body.has_file, true);

  const fileRes = await fetch(`${baseUrl}/api/scans/${saved.id}/file`);
  assert.equal(fileRes.status, 200);
  assert.equal(fileRes.headers.get("content-type"), "application/pdf");
  assert.equal(fileRes.headers.get("x-content-type-options"), "nosniff");
  assert.ok(Buffer.from(await fileRes.arrayBuffer()).equals(pdf));

  // Extension and content must agree; HTML renamed to .pdf is refused
  const fake = await uploadFile(saved.id, "evil.pdf", Buffer.from("<html><script>alert(1)</script></html>"));
  assert.equal(fake.status, 400);
  assert.equal((await uploadFile(saved.id, "evil.html", Buffer.from("<html></html>   "))).status, 400);
  const stillPdf = await fetch(`${baseUrl}/api/scans/${saved.id}/file`);
  assert.ok(Buffer.from(await stillPdf.arrayBuffer()).equals(pdf), "a refused upload keeps the old file");

  assert.equal((await uploadFile("64b7f0000000000000000000", "a.pdf", pdf)).status, 404);
  assert.equal((await fetch(`${baseUrl}/api/scans/64b7f0000000000000000000/file`)).status, 404);

  const del = await fetch(`${baseUrl}/api/scans/${saved.id}`, { method: "DELETE" });
  assert.equal(del.status, 204);
  assert.equal(await ResumeFile.countDocuments({}), 0);
});

test("reviewed flag is set by PATCH and validated", async () => {
  await ScanHistory.deleteMany({});
  const saved = await saveScan("ตรวจ แล้ว", "rev@example.com", "Auditor", "new");
  const patch = (body) =>
    fetch(`${baseUrl}/api/scans/${saved.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  const ok = await patch({ reviewed: true });
  assert.equal(ok.status, 200);
  assert.equal((await ok.json()).reviewed, true);
  assert.equal((await patch({ reviewed: "yes" })).status, 400);
  const detail = await (await fetch(`${baseUrl}/api/scans/${saved.id}`)).json();
  assert.equal(detail.reviewed, true);
  await ScanHistory.deleteMany({});
});

test("interview scorecard is validated, saved and returned", async () => {
  const created = await ScanHistory.create({
    candidate_name: "ผู้สมัครทดสอบ",
    report: { score: 70, info: [] },
  });
  const patch = (body) =>
    fetch(`${baseUrl}/api/scans/${created.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

  const okRes = await patch({
    interviewerName: "  หัวหน้าทีม  ",
    interviewScorecard: [
      { question: "อธิบาย REST API", tag: "technical", rating: 4, comment: "ตอบชัด" },
      { question: "ทำงานเป็นทีม", tag: "soft", rating: 5 },
    ],
  });
  assert.equal(okRes.status, 200);
  const summary = await okRes.json();
  assert.equal(summary.interviewerName, "หัวหน้าทีม");
  assert.equal(summary.interviewScorecard.length, 2);
  assert.deepEqual(summary.interviewScorecard[1], {
    question: "ทำงานเป็นทีม",
    tag: "soft",
    rating: 5,
    comment: "",
  });

  for (const bad of [
    { interviewScorecard: [{ question: "x", rating: 0 }] },
    { interviewScorecard: [{ question: "x", rating: 6 }] },
    { interviewScorecard: [{ question: "x", rating: 3.5 }] },
    { interviewScorecard: [{ question: "x" }] },
    { interviewScorecard: "ดีมาก" },
    { interviewScorecard: Array.from({ length: 51 }, () => ({ rating: 3 })) },
  ]) {
    assert.equal((await patch(bad)).status, 400, JSON.stringify(bad).slice(0, 80));
  }

  const detail = await (await fetch(`${baseUrl}/api/scans/${created.id}`)).json();
  assert.equal(detail.interviewScorecard.length, 2, "rejected updates must not change data");
  assert.equal(detail.interviewScorecard[0].rating, 4);

  // Older records without the fields still read cleanly
  const legacy = await ScanHistory.collection.insertOne({
    candidate_name: "เก่า",
    status: "new",
    report: { score: 1 },
    created_at: new Date(),
  });
  const legacyDetail = await (await fetch(`${baseUrl}/api/scans/${legacy.insertedId}`)).json();
  assert.deepEqual(legacyDetail.interviewScorecard, []);
  assert.equal(legacyDetail.interviewerName, "");
});

test("job criteria keep salary budget and TOEIC minimum", async () => {
  const body = {
    jobTitle: "Accountant",
    hardSkills: ["Excel"],
    maxSalaryBudget: 35000,
    minToeicScore: 600,
  };
  const created = await (
    await fetch(`${baseUrl}/api/criteria`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ).json();
  assert.equal(created.maxSalaryBudget, 35000);
  assert.equal(created.minToeicScore, 600);

  const put = (extra) =>
    fetch(`${baseUrl}/api/criteria/${created.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...body, ...extra }),
    }).then((r) => r.json());
  assert.equal((await put({ maxSalaryBudget: 42000 })).maxSalaryBudget, 42000);
  const clamped = await put({ minToeicScore: 5000, maxSalaryBudget: -1 });
  assert.equal(clamped.minToeicScore, 990);
  assert.equal(clamped.maxSalaryBudget, 0);
  const unset = await put({ maxSalaryBudget: undefined, minToeicScore: "abc" });
  assert.deepEqual([unset.maxSalaryBudget, unset.minToeicScore], [0, 0]);

  const listed = await (await fetch(`${baseUrl}/api/criteria?q=Accountant`)).json();
  const found = listed.profiles.find((p) => p.id === created.id);
  assert.deepEqual([found.maxSalaryBudget, found.minToeicScore], [0, 0]);

  await fetch(`${baseUrl}/api/criteria/${created.id}`, { method: "DELETE" });
});

test("JD text extraction is proxied to the Python worker", async () => {
  // Text this short is rejected by the worker itself, so nothing goes on to the UAT AI service
  const res = await fetch(`${baseUrl}/api/jd/extract-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: "สั้น" }),
  });
  // 502 means the worker on :8000 is not running, which is fine for gateway-only runs
  assert.ok([400, 502].includes(res.status), `status ${res.status}`);
  assert.equal(typeof (await res.json()).detail, "string");
});
