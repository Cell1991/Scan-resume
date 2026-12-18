export const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:4000").replace(/\/+$/, "");

async function extractError(res, fallback) {
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") return body.detail;
    if (body?.detail?.message) return body.detail.message;
  } catch {
    // ignore JSON parse failure
  }
  return fallback;
}

export function splitMustAndNice(profile) {
  const mustSet = new Set((profile?.mustHaveSkills || []).map((s) => s.toLowerCase()));
  const hard = profile?.hardSkills || [];
  return {
    mustHave: hard.filter((s) => mustSet.has(s.toLowerCase())),
    niceToHave: hard.filter((s) => !mustSet.has(s.toLowerCase())),
  };
}

export function criteriaToJobDescription(profile) {
  if (!profile) return "";
  const { mustHave, niceToHave } = splitMustAndNice(profile);
  const parts = [`ตำแหน่ง ${profile.jobTitle}`];
  if (mustHave.length) parts.push(`ทักษะหลักที่ต้องมี: ${mustHave.join(", ")}`);
  if (niceToHave.length) parts.push(`ทักษะเสริม: ${niceToHave.join(", ")}`);
  if (profile.softSkills?.length) {
    parts.push(`ทักษะการเข้าสังคม: ${profile.softSkills.join(", ")}`);
  }
  if (profile.minExperienceYears > 0) {
    parts.push(`ประสบการณ์ขั้นต่ำ ${profile.minExperienceYears} ปี`);
  }
  return parts.join("\n");
}

export async function fetchCompanyCriteria(q = "", limit = 1000) {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  params.set("limit", String(limit));
  const res = await fetch(`${API_BASE_URL}/api/criteria?${params.toString()}`);
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถดึงรายชื่อตำแหน่งงานได้"));
  return res.json();
}

export async function syncCompanyCriteria() {
  const res = await fetch(`${API_BASE_URL}/api/criteria/sync`, { method: "POST" });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถซิงก์ตำแหน่งงานได้"));
  return res.json();
}

export async function createCompanyCriteria(payload) {
  const res = await fetch(`${API_BASE_URL}/api/criteria`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถเพิ่มตำแหน่งงานได้"));
  return res.json();
}

export async function updateCompanyCriteria(profileId, payload) {
  const res = await fetch(`${API_BASE_URL}/api/criteria/${encodeURIComponent(profileId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถบันทึกเกณฑ์ได้"));
  return res.json();
}

export async function deleteCompanyCriteria(profileId) {
  const res = await fetch(`${API_BASE_URL}/api/criteria/${encodeURIComponent(profileId)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถลบตำแหน่งงานได้"));
  return res.json();
}

export async function scanResume(file, profile) {
  const form = new FormData();
  form.append("file", file);
  const { mustHave, niceToHave } = splitMustAndNice(profile);
  form.append("job_title", profile?.jobTitle || "");
  form.append("job_description", criteriaToJobDescription(profile));
  form.append("required_hard_skills", (profile?.hardSkills || []).join(","));
  form.append("required_soft_skills", (profile?.softSkills || []).join(","));
  form.append("must_have_skills", mustHave.join(","));
  form.append("nice_to_have_skills", niceToHave.join(","));
  form.append("min_experience_years", String(profile?.minExperienceYears || 0));

  const res = await fetch(`${API_BASE_URL}/api/scan`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถสแกนเรซูเม่ได้"));
  return res.json();
}

export async function reevaluateScanReport(report, profile) {
  const { mustHave, niceToHave } = splitMustAndNice(profile);
  const res = await fetch(`${API_BASE_URL}/api/scan/reevaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      report,
      job_title: profile?.jobTitle || "",
      job_description: criteriaToJobDescription(profile),
      required_hard_skills: profile?.hardSkills || [],
      required_soft_skills: profile?.softSkills || [],
      must_have_skills: mustHave,
      nice_to_have_skills: niceToHave,
      min_experience_years: profile?.minExperienceYears || 0,
    }),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถประเมินตำแหน่งใหม่ได้"));
  return res.json();
}

export async function recommendJobsFromText(resumeText, limit = 4, excludeTitle = "") {
  const res = await fetch(`${API_BASE_URL}/api/ai/recommend-jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      resume_text: resumeText,
      limit,
      exclude_title: excludeTitle,
    }),
  });
  if (!res.ok) return { available: false, total_catalog_jobs: 0, items: [] };
  return res.json();
}

export async function saveScanHistory(payload) {
  const res = await fetch(`${API_BASE_URL}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถบันทึกผู้สมัครได้"));
  return res.json();
}

export async function listScanHistory({ q = "", status = "", jobTitle = "", sort = "", limit = 100 } = {}) {
  const params = new URLSearchParams();
  if (sort) params.set("sort", sort);
  if (q.trim()) params.set("q", q.trim());
  if (status) params.set("status", status);
  if (jobTitle) params.set("job_title", jobTitle);
  params.set("limit", String(limit));
  const res = await fetch(`${API_BASE_URL}/api/scans?${params.toString()}`);
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถโหลดประวัติได้"));
  return res.json();
}

/** Job titles that have at least one saved resume, with record counts per title. */
export async function listHistoryJobTitles() {
  const res = await fetch(`${API_BASE_URL}/api/scans/job-titles`);
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถโหลดรายชื่อตำแหน่งได้"));
  const body = await res.json();
  return { titles: body.job_titles || [], counts: body.counts || {} };
}

/** Latest saved record for each email or name already in history. */
export async function checkDuplicateCandidates({ emails = [], names = [] }) {
  const res = await fetch(`${API_BASE_URL}/api/scans/check-duplicates`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ emails, names }),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถตรวจผู้สมัครซ้ำได้"));
  return (await res.json()).matches || [];
}

export async function getScanHistoryDetail(scanId) {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`);
  if (!res.ok) throw new Error(await extractError(res, "ไม่พบประวัติการสแกนนี้"));
  return res.json();
}

export async function updateScanHistory(scanId, payload) {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถอัปเดตสถานะได้"));
  return res.json();
}

export const MAX_RESUME_FILE_BYTES = 10 * 1024 * 1024;

/** Keep the original resume with a saved record (PDF, DOCX or image, at most 10 MB). */
export async function uploadScanFile(scanId, file) {
  if (file.size > MAX_RESUME_FILE_BYTES) throw new Error("ไฟล์ใหญ่เกิน 10MB จึงแนบไม่ได้");
  const form = new FormData();
  form.append("file", file, file.name);
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}/file`, {
    method: "PUT",
    body: form,
  });
  if (!res.ok) throw new Error(await extractError(res, "แนบไฟล์เรซูเม่ไม่สำเร็จ"));
  return res.json();
}

export async function fetchScanFile(scanId) {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}/file`);
  if (!res.ok) throw new Error(await extractError(res, "โหลดไฟล์เรซูเม่ไม่สำเร็จ"));
  return res.blob();
}

export async function deleteScanHistory(scanId) {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถลบประวัติได้"));
}

export async function getSkillsCatalog() {
  const res = await fetch(`${API_BASE_URL}/api/skills`);
  if (!res.ok) throw new Error(await extractError(res, "ไม่สามารถดึงรายการทักษะได้"));
  return res.json();
}
