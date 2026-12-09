import type {
  CritiqueResult,
  ParsedResume,
  ScanHistoryDetail,
  ScanHistorySummary,
  ScanReport,
  SkillGapResult,
} from "@/types/scan";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export function formatFileMeta(file: File): string {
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

export async function scanResume(
  file: File,
  jobTitle: string,
  jobDescription: string,
  requiredHardSkills: string[] = [],
  requiredSoftSkills: string[] = []
): Promise<ScanReport> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("job_title", jobTitle);
  formData.append("job_description", jobDescription);
  if (requiredHardSkills.length > 0) {
    formData.append("required_hard_skills", JSON.stringify(requiredHardSkills));
  }
  if (requiredSoftSkills.length > 0) {
    formData.append("required_soft_skills", JSON.stringify(requiredSoftSkills));
  }

  const res = await fetch(`${API_BASE_URL}/api/scan`, {
    method: "POST",
    body: formData,
    signal: AbortSignal.timeout(30_000),
  });

  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถสแกนเรซูเม่ได้"));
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
  jobTitle = ""
): Promise<ScanHistorySummary[]> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (jobTitle.trim()) params.set("job_title", jobTitle.trim());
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

export async function deleteScanHistory(scanId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/scans/${encodeURIComponent(scanId)}`, {
    method: "DELETE",
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(await extractApiError(res, "ไม่สามารถลบประวัติการสแกนได้"));
  }
}
