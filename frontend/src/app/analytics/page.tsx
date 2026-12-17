"use client";

import { useEffect, useMemo, useState } from "react";
import ModuleNav from "../_components/ModuleNav";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type Claim = {
  claim_number: string;
  payer_name?: string;
  billed_amount?: number;
  denial_code?: string | null;
  status?: string;
};

export default function AnalyticsPage() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true); setError("");
    try {
      const response = await fetch(`${API}/claims/`, { cache: "no-store" });
      if (!response.ok) throw new Error(`Claims API returned ${response.status}`);
      const data = await response.json();
      setClaims(Array.isArray(data) ? data : []);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load analytics."); }
    finally { setLoading(false); }
  }

  useEffect(() => { void load(); }, []);

  const total = claims.reduce((sum, c) => sum + (Number(c.billed_amount) || 0), 0);
  const denied = claims.filter(c => !!c.denial_code).length;
  const codes = useMemo(() => group(claims, c => c.denial_code || "No denial code"), [claims]);
  const payers = useMemo(() => group(claims, c => c.payer_name || "Unknown payer"), [claims]);
  const statuses = useMemo(() => group(claims, c => c.status || "new"), [claims]);

  function BarList({ title, data }: { title: string; data: [string, number][] }) {
    return <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="text-lg font-bold">{title}</h2><div className="mt-4 space-y-4">{data.length ? data.map(([name, count]) => <div key={name}><div className="mb-1 flex justify-between gap-3 text-sm"><span>{name}</span><strong>{count}</strong></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-teal-500" style={{ width: `${Math.max(3, count / Math.max(...data.map(x => x[1])) * 100)}%` }} /></div></div>) : <p className="text-sm text-slate-500">No records available.</p>}</div></section>;
  }

  return <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8"><div className="mx-auto max-w-7xl">
    <header className="mb-6"><p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ WORKSPACE</p><h1 className="mt-2 text-3xl font-bold">Analytics</h1><p className="mt-2 text-sm text-slate-500">Live operational summaries calculated from your claims records.</p></header>
    <ModuleNav />
    <div className="mb-5 flex justify-end"><button onClick={() => void load()} disabled={loading} className="rounded-lg border bg-white px-4 py-2 text-sm font-semibold disabled:opacity-50">{loading ? "Refreshing..." : "Refresh analytics"}</button></div>
    {error && <div className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-700">{error}</div>}
    <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {[["Total claims", claims.length], ["Claims with denial codes", denied], ["Other claims", claims.length - denied], ["Total billed", total.toLocaleString("en-US", { style: "currency", currency: "USD" })]].map(([label, value]) => <article key={String(label)} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm text-slate-500">{label}</p><p className="mt-3 text-2xl font-bold">{loading ? "—" : value}</p></article>)}
    </section>
    <div className="mt-5 grid gap-5 lg:grid-cols-2"><BarList title="Denial code distribution" data={codes} /><BarList title="Claims by payer" data={payers} /><BarList title="Claims by status" data={statuses} /></div>
    <p className="mt-5 text-xs text-slate-500">These metrics are calculated from the claims endpoint. They are not financial reconciliation or payer remittance totals.</p>
  </div></main>;
}

function group(claims: Claim[], key: (claim: Claim) => string): [string, number][] {
  const counts = new Map<string, number>();
  claims.forEach(c => counts.set(key(c), (counts.get(key(c)) || 0) + 1));
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}
