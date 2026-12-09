import type {
  CritiqueResult,
  ParsedResume,
  SkillGapResult,
} from "@/types/scan";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function parseResumeFile(file: File): Promise<ParsedResume> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/api/parse`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(`Failed to parse resume: ${res.statusText}`);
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
    throw new Error(`Failed to match resume: ${res.statusText}`);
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
    throw new Error(`Failed to critique resume: ${res.statusText}`);
  }
  return res.json();
}
