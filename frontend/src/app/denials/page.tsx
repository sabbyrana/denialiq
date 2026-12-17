"use client";

import { useEffect, useState } from "react";
import ModuleNav from "../_components/ModuleNav";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type Claim = {
  claim_number: string;
  payer_name?: string;
  denial_code?: string | null;
  denial_reason?: string | null;
  billed_amount?: number;
  status?: string;
};

export default function DenialsPage() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [selected, setSelected] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const [investigation, setInvestigation] = useState<any>(null);
  const [resolution, setResolution] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function request(path: string, options: RequestInit = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(typeof data?.detail === "string" ? data.detail : `API error ${response.status}`);
    }
    return data;
  }

  async function loadClaims() {
    try {
      const data = await request("/claims/");
      setClaims(Array.isArray(data) ? data : []);
      if (!selected && data?.length) setSelected(data[0].claim_number);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load claims.");
    }
  }

  useEffect(() => { void loadClaims(); }, []);

  async function run(action: string) {
    if (!selected) return;
    setBusy(action);
    setError("");
    setNotice("");
    try {
      if (action === "classification") {
        setAnalysis(await request(`/claims/${encodeURIComponent(selected)}/analysis`));
        setNotice("Denial classification completed.");
      }
      if (action === "investigation") {
        const result = await request(`/claims/${encodeURIComponent(selected)}/investigation`, { method: "POST" });
        setInvestigation(result);
        setResolution(null);
        setNotice(`Investigation ${result.investigation_id} saved.`);
      }
      if (action === "resolution") {
        const result = await request(`/claims/${encodeURIComponent(selected)}/resolution`, { method: "POST" });
        setResolution(result);
        setNotice(`Resolution plan ${result.resolution_id} generated.`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Workflow action failed.");
    } finally {
      setBusy("");
    }
  }

  const active = claims.find(c => c.claim_number === selected);

  return (
    <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-6">
          <p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ WORKSPACE</p>
          <h1 className="mt-2 text-3xl font-bold">Denial Management</h1>
          <p className="mt-2 text-sm text-slate-500">Classify denials, investigate root causes and generate corrective-action plans.</p>
        </header>
        <ModuleNav />
        {error && <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}
        {notice && <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{notice}</div>}

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <label className="block text-sm font-semibold">Select a claim</label>
          <select value={selected} onChange={e => {
            setSelected(e.target.value);
            setAnalysis(null); setInvestigation(null); setResolution(null);
          }} className="mt-2 w-full rounded-lg border border-slate-200 p-3 md:max-w-xl">
            <option value="">Choose a claim</option>
            {claims.map(c => <option key={c.claim_number} value={c.claim_number}>{c.claim_number} — {c.payer_name || "Unknown payer"}</option>)}
          </select>

          {active && (
            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["Payer", active.payer_name],
                ["Denial code", active.denial_code],
                ["Amount", active.billed_amount == null ? "—" : `$${Number(active.billed_amount).toLocaleString()}`],
                ["Status", active.status],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-slate-50 p-4">
                  <p className="text-xs text-slate-500">{label}</p>
                  <p className="mt-2 break-words font-semibold">{value || "—"}</p>
                </div>
              ))}
            </div>
          )}

          <div className="mt-6 flex flex-wrap gap-3">
            <button disabled={!selected || !!busy} onClick={() => void run("classification")} className="rounded-lg border px-4 py-3 text-sm font-semibold disabled:opacity-50">{busy === "classification" ? "Classifying..." : "1. Classify denial"}</button>
            <button disabled={!selected || !!busy} onClick={() => void run("investigation")} className="rounded-lg bg-teal-600 px-4 py-3 text-sm font-semibold text-white disabled:opacity-50">{busy === "investigation" ? "Investigating..." : "2. Run investigation"}</button>
            <button disabled={!selected || !investigation || !!busy} onClick={() => void run("resolution")} className="rounded-lg bg-slate-800 px-4 py-3 text-sm font-semibold text-white disabled:opacity-40">{busy === "resolution" ? "Generating..." : "3. Generate resolution"}</button>
          </div>
        </section>

        {analysis && <section className="mt-5 rounded-xl border border-blue-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">Classification result</h2>
          <pre className="mt-4 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm">{JSON.stringify(analysis.classification ?? analysis, null, 2)}</pre>
        </section>}

        {investigation && <section className="mt-5 rounded-xl border border-teal-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">Investigation #{investigation.investigation_id}</h2>
          <p className="mt-1 text-sm text-slate-500">Model: {investigation.model || "Not specified"} · Human review required</p>
          <pre className="mt-4 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm">{JSON.stringify(investigation.result, null, 2)}</pre>
        </section>}

        {resolution && <section className="mt-5 rounded-xl border border-emerald-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">Resolution plan #{resolution.resolution_id}</h2>
          <pre className="mt-4 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm">{JSON.stringify(resolution.result, null, 2)}</pre>
          <p className="mt-3 text-xs text-amber-700">Review and validate AI-generated recommendations before acting on them.</p>
        </section>}
      </div>
    </main>
  );
}
