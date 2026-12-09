export default function HomePage() {
  return (
    <main className="mx-auto max-w-6xl px-6 py-12">
      <header className="mb-10">
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">
          AI Resume Scanner &amp; ATS Optimizer
        </h1>
        <p className="mt-2 text-slate-600">
          Upload your resume and paste a job description to get an ATS match
          score, missing skills breakdown, action verb suggestions, and HR
          critique.
        </p>
      </header>

      <section className="grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">1. Resume Upload / Editor</h2>
          <p className="mt-1 text-sm text-slate-500">
            Dropzone &amp; live editor component placeholder.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold">2. Job Description (JD)</h2>
          <p className="mt-1 text-sm text-slate-500">
            JD input &amp; skill extraction placeholder.
          </p>
        </div>
      </section>
    </main>
  );
}
