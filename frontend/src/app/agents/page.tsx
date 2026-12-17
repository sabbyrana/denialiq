"use client";

import { useEffect, useState } from "react";
import ModuleNav from "../_components/ModuleNav";

type Claim = {
  claim_number: string;
  payer_name?: string;
  denial_code?: string | null;
  status?: string;
};

type WorkflowResult = {
  claim_number?: string;
  workflow_status?: string;
  agents?: Record<string, {
    status?: string;
    result?: unknown;
    message?: string;
    [key: string]: unknown;
  }>;
  next_action?: string;
};

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const agentLabels = [
  ["classifier", "Denial Classification Agent"],
  ["investigation", "Investigation Agent"],
  ["policy_research", "Payer Policy Research Agent"],
  ["resolution", "Resolution Planning Agent"],
  ["compliance_qa", "Compliance QA Agent"],
  ["appeal_writer", "Appeal Writer Agent"],
  ["human_approval", "Human Approval"],
  ["tracking", "Appeal Tracking Agent"],
] as const;

export default function AgentsPage() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [claimNumber, setClaimNumber] = useState("");
  const [loadingClaims, setLoadingClaims] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<WorkflowResult | null>(null);

  useEffect(() => {
    let active = true;
    fetch(`${API}/claims/`, { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error(`Claims API returned ${response.status}`);
        return response.json();
      })
      .then((data: Claim[]) => {
        if (!active) return;
        const rows = Array.isArray(data) ? data : [];
        setClaims(rows);
        if (rows.length) setClaimNumber(rows[0].claim_number);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Unable to load claims.");
      })
      .finally(() => {
        if (active) setLoadingClaims(false);
      });
    return () => { active = false; };
  }, []);

  async function runWorkflow() {
    if (!claimNumber.trim()) {
      setError("Select or enter a claim number.");
      return;
    }
    setRunning(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(
        `${API}/claims/${encodeURIComponent(claimNumber.trim())}/workflow`,
        { method: "POST", headers: { "Content-Type": "application/json" } }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : `Workflow failed (${response.status}).`);
      }
      setResult(data as WorkflowResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The AI workflow could not be completed.");
    } finally {
      setRunning(false);
    }
  }

  function statusTone(status?: string) {
    if (status === "completed" || status === "matched" || status === "passed_with_warnings") return "bg-emerald-50 text-emerald-700";
    if (status === "blocked" || status === "not_configured" || status === "no_match" || status === "awaiting_review" || status === "required") return "bg-amber-50 text-amber-800";
    return "bg-slate-100 text-slate-700";
  }

  return (
    <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-6">
          <p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ INTELLIGENCE</p>
          <h1 className="mt-2 text-3xl font-bold">AI workflow orchestration</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
            Run a coordinated claim review across classification, investigation, local payer-policy lookup,
            resolution planning and compliance checks. Consequential actions remain under human control.
          </p>
        </header>
        <ModuleNav />

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
          <h2 className="text-lg font-bold">Run claim workflow</h2>
          <p className="mt-1 text-sm text-slate-500">Choose a claim to execute the backend workflow.</p>
          <div className="mt-5 flex flex-col gap-3 sm:flex-row">
            <select
              value={claimNumber}
              onChange={(event) => setClaimNumber(event.target.value)}
              className="min-h-11 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              disabled={loadingClaims || claims.length === 0}
            >
              <option value="">{loadingClaims ? "Loading claims..." : claims.length ? "Select a claim" : "No claims available"}</option>
              {claims.map((claim) => (
                <option key={claim.claim_number} value={claim.claim_number}>
                  {claim.claim_number} — {claim.payer_name || "Unknown payer"} {claim.denial_code ? `(${claim.denial_code})` : ""}
                </option>
              ))}
            </select>
            <input
              value={claimNumber}
              onChange={(event) => setClaimNumber(event.target.value)}
              placeholder="Or enter claim number"
              className="min-h-11 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              onClick={() => void runWorkflow()}
              disabled={running || !claimNumber.trim()}
              className="min-h-11 rounded-lg bg-teal-700 px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {running ? "Running agents..." : "Run AI workflow"}
            </button>
          </div>
          {error && <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        </section>

        <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {agentLabels.map(([key, label], index) => {
            const agent = result?.agents?.[key];
            const status = agent?.status || (result ? "not_run" : "idle");
            return (
              <article key={key} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-bold text-slate-400">STAGE {String(index + 1).padStart(2, "0")}</p>
                <h3 className="mt-2 font-semibold">{label}</h3>
                <span className={`mt-3 inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${statusTone(status)}`}>
                  {status.replaceAll("_", " ")}
                </span>
              </article>
            );
          })}
        </section>

        {result && (
          <section className="mt-6 space-y-4">
            <div className="rounded-xl border border-teal-200 bg-teal-50 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-teal-800">Workflow result</p>
                  <h2 className="mt-1 text-xl font-bold">{result.claim_number}</h2>
                </div>
                <span className="rounded-full bg-white px-3 py-1.5 text-sm font-bold text-teal-800">
                  {(result.workflow_status || "unknown").replaceAll("_", " ")}
                </span>
              </div>
              <p className="mt-3 text-sm leading-6 text-slate-700">{result.next_action}</p>
            </div>
            {agentLabels.map(([key, label]) => {
              const agent = result.agents?.[key];
              if (!agent) return null;
              return (
                <details key={key} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm" open={key === "compliance_qa"}>
                  <summary className="cursor-pointer font-semibold">{label}</summary>
                  <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-slate-950 p-4 text-xs leading-5 text-slate-100">
                    {JSON.stringify(agent, null, 2)}
                  </pre>
                </details>
              );
            })}
          </section>
        )}

        <aside className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
          <strong>Safety boundary:</strong> The policy agent searches only records manually supplied to the local
          policy knowledge base. A policy match is not independent verification. This development version does
          not certify HIPAA compliance, make clinical decisions, approve appeals or submit claims.
          Use synthetic data until authentication, tenant isolation, audit controls and security validation are implemented.
        </aside>
      </div>
    </main>
  );
}
