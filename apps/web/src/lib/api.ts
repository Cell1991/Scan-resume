import type {
  BatchScanResponse,
  CandidateStatus,
  CompanyCatalogSyncResponse,
  CompanyCriteriaListResponse,
  CompanyCriteriaProfileApi,
  CompanyCriteriaUpsertPayload,
  CritiqueResult,
  JdTextExtractResponse,
  ParsedResume,
  RecommendJobsResponse,
  ScanHistoryDetail,
  ScanHistorySummary,
  ScanReport,
  SkillGapResult,
} from "@/types/scan";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export function formatFileMeta(file: Pick<File, "name" | "size">): string {
  const name = file.name.toLowerCase();
  const ext = name.endsWith(".pdf") ? "PDF" : name.endsWith(".docx") ? "DOCX" : "รูปภาพ";
  const mb = file.size / (1024 * 1024);
  const sizeLabel =
    mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.max(1, Math.round(file.size / 1024))} KB`;
  return `${ext} · ${sizeLabel}`;
}

async function extractApiError(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (typeof data?.detail?.message === "string") return data.detail.message;
  } catch {
    // ignore non-JSON error bodies
  }
  return `${fallback} (${res.status})`;
}

export interface ScanCriteriaPayload {
  jobTitle: string;
  jobDescription: string;
  requiredHardSkills?: string[];
  requiredSoftSkills?: string[];
  mustHaveSkills?: string[];
  niceToHaveSkills?: string[];
  minExperienceYears?: number;
}

function appendCriteriaFields(formData: FormData, criteria: ScanCriteriaPayload) {
  formData.append("job_title", criteria.jobTitle);
  formData.append("job_description", criteria.jobDescription);
  if (criteria.requiredHardSkills && criteria.requiredHardSkills.length > 0) {
    formData.append("required_hard_skills", JSON.stringify(criteria.requiredHardSkills));
  }
  if (criteria.requiredSoftSkills && criteria.requiredSoftSkills.length > 0) {
    formData.append("required_soft_skills", JSON.stringify(criteria.requiredSoftSkills));
  }
  if (criteria.mustHaveSkills && criteria.mustHaveSkills.length > 0) {
    formData.append("must_have_skills", JSON.stringify(criteria.mustHaveSkills));
  }
  if (criteria.niceToHaveSkills && criteria.niceToHaveSkills.length > 0) {
    formData.append("nice_to_have_skills", JSON.stringify(criteria.niceToHaveSkills));
  }
  if (criteria.minExperienceYears && criteria.minExperienceYears > 0) {
    formData.append("min_experience_years", String(criteria.minExperienceYears));
  }
}

export async function scanResume(
  file: File,
  jobTitle: string,
  jobDescription: string,
  requiredHardSkills: string[] = [],
  requiredSoftSkills: string[] = [],
  mustHaveSkills: string[] = [],
  niceToHaveSkills: string[] = [],
  minExperienceYears = 0
): Promise<ScanReport> {
  const formData = new FormData();
  formData.append("file", file);
  appendCriteriaFields(formData, {
    jobTitle,
    jobDescription,
    requiredHardSkills,
    requiredSoftSkills,
    mustHaveSkills,
    niceToHaveSkills,
    minExperienceYears,
  });

  const res = await fetch(`${API_BASE_URL}/api/scan`, {
    method: "POST",
    body: formData,
    signal: AbortSignal.timeout(90_000),
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถสแกนเรซูเม่ได้"));
  }
  return res.json();
}

export async function reevaluateScanReport(
  report: ScanReport,
  criteria: ScanCriteriaPayload
): Promise<ScanReport> {
  const res = await fetch(`${API_BASE_URL}/api/scan/reevaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      report,
      job_title: criteria.jobTitle,
      job_description: criteria.jobDescription,
      required_hard_skills: criteria.requiredHardSkills ?? [],
      required_soft_skills: criteria.requiredSoftSkills ?? [],
      must_have_skills: criteria.mustHaveSkills ?? [],
      nice_to_have_skills: criteria.niceToHaveSkills ?? [],
      min_experience_years: criteria.minExperienceYears ?? 0,
    }),
    signal: AbortSignal.timeout(15_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถคำนวณคะแนนใหม่ได้"));
  }
  return res.json();
}

export async function batchScanResumes(
  files: File[],
  criteria: ScanCriteriaPayload,
  perFileCriteria?: ScanCriteriaPayload[]
): Promise<BatchScanResponse> {
  const formData = new FormData();
  for (const f of files) {
    formData.append("files", f);
  }
  appendCriteriaFields(formData, criteria);
  if (perFileCriteria && perFileCriteria.length === files.length) {
    formData.append(
      "item_criteria_json",
      JSON.stringify(
        perFileCriteria.map((c) => ({
          job_title: c.jobTitle,
          job_description: c.jobDescription,
          required_hard_skills: c.requiredHardSkills ?? [],
          required_soft_skills: c.requiredSoftSkills ?? [],
          must_have_skills: c.mustHaveSkills ?? [],
          nice_to_have_skills: c.niceToHaveSkills ?? [],
          min_experience_years: c.minExperienceYears ?? 0,
        }))
      )
    );
  }

  const res = await fetch(`${API_BASE_URL}/api/scan/batch`, {
    method: "POST",
    body: formData,
    signal: AbortSignal.timeout(Math.max(120_000, files.length * 30_000)),
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถสแกนเรซูเม่หลายไฟล์ได้"));
  }
  return res.json();
}

export async function getSkillsCatalog(): Promise<{
  hard_skills: string[];
  soft_skills: string[];
}> {
  const res = await fetch(`${API_BASE_URL}/api/skills`, {
    signal: AbortSignal.timeout(8_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถดึงรายการทักษะได้"));
  }
  return res.json();
}

export async function extractJdFromUrl(url: string): Promise<{
  url: string;
  title: string;
  raw_text: string;
  extracted_hard_skills: string[];
  extracted_soft_skills: string[];
}> {
  const res = await fetch(`${API_BASE_URL}/api/jd/extract`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
    signal: AbortSignal.timeout(15_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถดึงข้อมูลจาก URL ได้"));
  }
  return res.json();
}

export async function extractJdFromText(
  text: string
): Promise<JdTextExtractResponse> {
  const res = await fetch(`${API_BASE_URL}/api/jd/extract-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถสกัดเกณฑ์จากข้อความได้"));
  }
  return res.json();
}

const recommendCache = new Map<string, RecommendJobsResponse>();

export function clearRecommendJobsCache(): void {
  recommendCache.clear();
}

export async function recommendJobsFromText(
  resumeText: string,
  limit = 4,
  excludeTitle = "",
  bypassMemoryCache = false,
  atsScore?: number
): Promise<RecommendJobsResponse> {
  const key = `${limit}:${excludeTitle.trim().toLowerCase()}:${atsScore ?? "na"}:${resumeText.slice(0, 400)}`;
  if (!bypassMemoryCache) {
    const cached = recommendCache.get(key);
    if (cached) return cached;
  }

  const res = await fetch(`${API_BASE_URL}/api/ai/recommend-jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      resume_text: resumeText,
      limit,
      exclude_title: excludeTitle,
      ...(typeof atsScore === "number" ? { ats_score: atsScore } : {}),
    }),
    signal: AbortSignal.timeout(25_000),
  });
  if (!res.ok) {
    return { available: false, total_catalog_jobs: 0, items: [] };
  }
  const data = (await res.json()) as RecommendJobsResponse;
  // Cache in memory only when settled (or if UAT background upgrade isn't pending)
  if (data.available && data.items.length > 0 && !data.uat_pending) {
    recommendCache.set(key, data);
  }
  return data;
}

export async function fetchCompanyCriteria(
  q = "",
  limit = 1000
): Promise<CompanyCriteriaListResponse> {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  params.set("limit", String(limit));
  const res = await fetch(`${API_BASE_URL}/api/criteria?${params.toString()}`, {
    signal: AbortSignal.timeout(30_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถดึงรายชื่อตำแหน่งงานของบริษัทได้"));
  }
  return res.json();
}

export async function syncCompanyCriteria(): Promise<CompanyCatalogSyncResponse> {
  const res = await fetch(`${API_BASE_URL}/api/criteria/sync`, {
    method: "POST",
    signal: AbortSignal.timeout(35_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถซิงก์ตำแหน่งงานจากระบบบริษัทได้"));
  }
  clearRecommendJobsCache();
  return res.json();
}

export async function createCompanyCriteria(
  payload: CompanyCriteriaUpsertPayload
): Promise<CompanyCriteriaProfileApi> {
  const res = await fetch(`${API_BASE_URL}/api/criteria`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถเพิ่มตำแหน่งงานได้"));
  }
  clearRecommendJobsCache();
  return res.json();
}

export async function updateCompanyCriteria(
  profileId: string,
  payload: CompanyCriteriaUpsertPayload
): Promise<CompanyCriteriaProfileApi> {
  const res = await fetch(
    `${API_BASE_URL}/api/criteria/${encodeURIComponent(profileId)}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(10_000),
    }
  );
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถบันทึกเกณฑ์ตำแหน่งงานได้"));
  }
  clearRecommendJobsCache();
  return res.json();
}

export async function deleteCompanyCriteria(profileId: string): Promise<void> {
  const res = await fetch(
    `${API_BASE_URL}/api/criteria/${encodeURIComponent(profileId)}`,
    {
      method: "DELETE",
      signal: AbortSignal.timeout(10_000),
    }
  );
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถลบตำแหน่งงานได้"));
  }
  clearRecommendJobsCache();
}

export async function parseResumeFile(file: File): Promise<ParsedResume> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/api/parse`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "Failed to parse resume"));
  }
  return res.json();
}

export async function matchResumeWithJd(
  resumeText: string,
  jobDescription: string
): Promise<SkillGapResult> {
  const res = await fetch(`${API_BASE_URL}/api/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      resume_text: resumeText,
      job_description: jobDescription,
    }),
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "Failed to match resume"));
  }
  return res.json();
}

export async function critiqueResume(
  resumeText: string,
  jobDescription: string
): Promise<CritiqueResult> {
  const res = await fetch(`${API_BASE_URL}/api/critique`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      resume_text: resumeText,
      job_description: jobDescription,
    }),
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "Failed to critique resume"));
  }
  return res.json();
}

export async function saveScanHistory(payload: {
  candidate_name?: string;
  email?: string;
  job_title?: string;
  filename?: string;
  status?: CandidateStatus;
  notes?: string;
  report: ScanReport;
}): Promise<ScanHistorySummary> {
  const res = await fetch(`${API_BASE_URL}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถบันทึกประวัติการสแกนได้"));
  }
  return res.json();
}

export async function listScanHistory(
  query = "",
  jobTitle = "",
  status: CandidateStatus | "" = ""
): Promise<ScanHistorySummary[]> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (jobTitle.trim()) params.set("job_title", jobTitle.trim());
  if (status) params.set("status", status);
  const qs = params.toString();

  const res = await fetch(`${API_BASE_URL}/api/scans${qs ? `?${qs}` : ""}`, {
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถดึงประวัติการสแกนได้"));
  }
  return res.json();
}

export async function getScanHistoryDetail(scanId: string): Promise<ScanHistoryDetail> {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่พบประวัติการสแกนนี้"));
  }
  return res.json();
}

export async function updateScanHistoryStatus(
  scanId: string,
  payload: { status?: CandidateStatus; notes?: string }
): Promise<ScanHistorySummary> {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถอัปเดตสถานะผู้สมัครได้"));
  }
  return res.json();
}

export async function deleteScanHistory(scanId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    method: "DELETE",
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถลบประวัติการสแกนได้"));
  }
}

export function downloadCsvFile(
  headers: string[],
  rows: (string | number | null | undefined)[][],
  filename: string
): void {
  const escapeCell = (val: string | number | null | undefined) => {
    const str = val == null ? "" : String(val);
    return `"${str.replace(/"/g, '""')}"`;
  };
  const csvLines = [
    headers.map(escapeCell).join(","),
    ...rows.map((r) => r.map(escapeCell).join(",")),
  ];
  // UTF-8 BOM so Thai characters open cleanly in Microsoft Excel
  const blob = new Blob(["\uFEFF" + csvLines.join("\r\n")], {
    type: "text/csv;charset=utf-8;",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
