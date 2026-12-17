"use client";

import { useState } from "react";
import ModuleNav from "../_components/ModuleNav";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function AppealsPage() {
  const [claimNumber, setClaimNumber] = useState("");
  const [appealId, setAppealId] = useState("");
  const [deadline, setDeadline] = useState("");
  const [appeal, setAppeal] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reviewer, setReviewer] = useState("Workspace Admin");

  const [evidence, setEvidence] = useState({
    evidence_type: "medical_record",
    description: "",
    source_reference: "",
    verified_by: "",
    verification_note: "",
  });

  async function request(path: string, options: RequestInit = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers },
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `API error ${response.status}`);
    return data;
  }

  async function perform(action: () => Promise<any>, message: string) {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await action();
      if (result?.appeal_id) setAppealId(String(result.appeal_id));
      if (appealId || result?.appeal_id) await loadAppeal(String(result?.appeal_id || appealId));
      setNotice(message);
      return result;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Appeal operation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function loadAppeal(id = appealId) {
    if (!id.trim()) return;
    const data = await request(`/appeals/${encodeURIComponent(id)}`);
    setAppeal(data);
    setAppealId(String(data.appeal_id));
  }

  async function createAppeal() {
    if (!claimNumber.trim()) { setError("Enter a claim number."); return; }
    await perform(async () => {
      const result = await request(`/appeals/claims/${encodeURIComponent(claimNumber.trim())}`, {
        method: "POST",
        body: JSON.stringify({ filing_deadline: deadline || null }),
      });
      setAppeal(result);
      return result;
    }, "Appeal draft created.");
  }

  async function addEvidence() {
    await perform(() => request(`/appeals/${appealId}/evidence`, {
      method: "POST", body: JSON.stringify(evidence),
    }), "Evidence reference recorded.");
  }

  async function review(approve: boolean) {
    await perform(() => request(`/appeals/${appealId}/${approve ? "approve" : "reject"}`, {
      method: "POST",
      body: JSON.stringify(approve
        ? { reviewer, confirm_evidence_complete: true, review_note: "Evidence reviewed by authorized workspace reviewer." }
        : { reviewer, reason: "Rejected following human review." }),
    }), approve ? "Approval recorded." : "Rejection recorded.");
  }

  async function recordSubmission() {
    await perform(() => request(`/appeals/${appealId}/record-submission`, {
      method: "POST",
      body: JSON.stringify({
        submitted_by: reviewer,
        submission_method: "manual",
        submission_reference: window.prompt("Enter the payer submission confirmation/reference:") || "",
      }),
    }), "Submission details recorded as user-reported.");
  }

  return (
    <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-6">
          <p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ WORKSPACE</p>
          <h1 className="mt-2 text-3xl font-bold">Appeals Management</h1>
          <p className="mt-2 text-sm text-slate-500">Create appeal drafts, record evidence and manage human review.</p>
        </header>
        <ModuleNav />
        {error && <div className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-700">{error}</div>}
        {notice && <div className="mb-4 rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800">{notice}</div>}

        <div className="grid gap-5 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-bold">Create an appeal draft</h2>
            <p className="mt-1 text-sm text-slate-500">A resolution plan and investigation must already exist for the claim.</p>
            <label className="mt-5 block text-sm font-semibold">Claim number</label>
            <input value={claimNumber} onChange={e => setClaimNumber(e.target.value)} placeholder="CLM-10021" className="mt-2 w-full rounded-lg border p-3" />
            <label className="mt-4 block text-sm font-semibold">Filing deadline (optional)</label>
            <input type="date" value={deadline} onChange={e => setDeadline(e.target.value)} className="mt-2 w-full rounded-lg border p-3" />
            <button disabled={busy} onClick={() => void createAppeal()} className="mt-5 rounded-lg bg-teal-600 px-5 py-3 text-sm font-semibold text-white disabled:opacity-50">{busy ? "Working..." : "Generate appeal draft"}</button>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-bold">Retrieve an existing appeal</h2>
            <p className="mt-1 text-sm text-slate-500">Your backend currently retrieves appeals by ID; it does not provide an appeals list.</p>
            <label className="mt-5 block text-sm font-semibold">Appeal ID</label>
            <div className="mt-2 flex gap-2">
              <input value={appealId} onChange={e => setAppealId(e.target.value)} placeholder="Appeal ID" className="min-w-0 flex-1 rounded-lg border p-3" />
              <button disabled={busy || !appealId} onClick={() => void perform(() => loadAppeal(), "Appeal loaded.")} className="rounded-lg border px-4 py-2 font-semibold disabled:opacity-50">Load</button>
            </div>
          </section>
        </div>

        {appeal && <section className="mt-5 space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div><h2 className="text-xl font-bold">Appeal #{appeal.appeal_id}</h2><p className="mt-1 text-sm text-slate-500">Claim ID: {appeal.claim_id} · Resolution: {appeal.resolution_id}</p></div>
            <span className="rounded-full bg-amber-100 px-3 py-1.5 text-sm font-semibold capitalize">{appeal.status?.replaceAll("_", " ")}</span>
          </div>
          <div><h3 className="font-semibold">Appeal draft</h3><pre className="mt-2 whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm">{appeal.draft || "Draft text unavailable."}</pre></div>
          <div>
            <h3 className="font-semibold">Evidence references ({appeal.evidence?.length || 0})</h3>
            {appeal.evidence?.map((item: any) => <div key={item.id} className="mt-2 rounded-lg bg-slate-50 p-3 text-sm"><strong>{item.type}</strong> — {item.description}<p className="text-slate-500">Reference: {item.source_reference} · Verified by: {item.verified_by}</p></div>)}
          </div>

          {appeal.status === "draft" && <div className="grid gap-5 border-t pt-5 lg:grid-cols-2">
            <div>
              <h3 className="font-semibold">Add evidence reference</h3>
              {Object.entries(evidence).map(([key, value]) => <label key={key} className="mt-3 block text-sm font-medium capitalize">{key.replaceAll("_", " ")}<input value={value} onChange={e => setEvidence(old => ({ ...old, [key]: e.target.value }))} className="mt-1 w-full rounded-lg border p-2.5" /></label>)}
              <button disabled={busy || Object.values(evidence).some(v => !v.trim())} onClick={() => void addEvidence()} className="mt-4 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Record evidence</button>
            </div>
            <div>
              <h3 className="font-semibold">Human review</h3>
              <label className="mt-3 block text-sm">Reviewer<input value={reviewer} onChange={e => setReviewer(e.target.value)} className="mt-1 w-full rounded-lg border p-2.5" /></label>
              <p className="mt-3 text-xs text-slate-500">Approval requires at least one evidence reference and explicit confirmation that evidence is complete.</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button disabled={busy || !appeal.evidence?.length || !reviewer.trim()} onClick={() => void review(true)} className="rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Approve appeal</button>
                <button disabled={busy || !reviewer.trim()} onClick={() => void review(false)} className="rounded-lg border border-red-200 px-4 py-2.5 text-sm font-semibold text-red-700 disabled:opacity-40">Reject appeal</button>
              </div>
            </div>
          </div>}

          {appeal.status === "approved" && <div className="border-t pt-5">
            <p className="text-sm text-slate-600">Record submission only after the appeal has actually been submitted to the payer.</p>
            <button disabled={busy} onClick={() => void recordSubmission()} className="mt-3 rounded-lg bg-slate-800 px-4 py-3 text-sm font-semibold text-white disabled:opacity-50">Record user-reported submission</button>
            <p className="mt-2 text-xs text-amber-700">This records user-reported details; the backend does not independently verify payer receipt.</p>
          </div>}
        </section>}
      </div>
    </main>
  );
}
