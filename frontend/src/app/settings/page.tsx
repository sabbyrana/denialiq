"use client";

import { useEffect, useState } from "react";
import ModuleNav from "../_components/ModuleNav";

const KEY = "denialiq-workspace-settings";

export default function SettingsPage() {
  const [workspace, setWorkspace] = useState("DenialIQ Workspace");
  const [organization, setOrganization] = useState("ORG-001");
  const [reviewer, setReviewer] = useState("Workspace Admin");
  const [currency, setCurrency] = useState("USD");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    try {
      const stored = localStorage.getItem(KEY);
      if (stored) {
        const value = JSON.parse(stored);
        setWorkspace(value.workspace || "DenialIQ Workspace");
        setOrganization(value.organization || "ORG-001");
        setReviewer(value.reviewer || "Workspace Admin");
        setCurrency(value.currency || "USD");
      }
    } catch { /* Ignore invalid local settings and use defaults. */ }
  }, []);

  function save() {
    localStorage.setItem(KEY, JSON.stringify({ workspace, organization, reviewer, currency }));
    setSaved(true);
  }

  return <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8"><div className="mx-auto max-w-5xl">
    <header className="mb-6"><p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ WORKSPACE</p><h1 className="mt-2 text-3xl font-bold">Settings</h1><p className="mt-2 text-sm text-slate-500">Manage local workspace preferences for this browser.</p></header>
    <ModuleNav />
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
      <h2 className="text-lg font-bold">Workspace preferences</h2>
      <p className="mt-1 text-sm text-slate-500">These settings are stored in this browser only. They are not synchronized to the backend.</p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-semibold">Workspace name<input value={workspace} onChange={e => setWorkspace(e.target.value)} className="mt-2 w-full rounded-lg border p-3 font-normal" /></label>
        <label className="text-sm font-semibold">Organization ID<input value={organization} onChange={e => setOrganization(e.target.value)} className="mt-2 w-full rounded-lg border p-3 font-normal" /></label>
        <label className="text-sm font-semibold">Default reviewer<input value={reviewer} onChange={e => setReviewer(e.target.value)} className="mt-2 w-full rounded-lg border p-3 font-normal" /></label>
        <label className="text-sm font-semibold">Currency<select value={currency} onChange={e => setCurrency(e.target.value)} className="mt-2 w-full rounded-lg border bg-white p-3 font-normal"><option value="USD">USD — US Dollar</option><option value="PKR">PKR — Pakistani Rupee</option><option value="GBP">GBP — British Pound</option><option value="EUR">EUR — Euro</option></select></label>
      </div>
      <button onClick={save} className="mt-6 rounded-lg bg-teal-600 px-5 py-3 text-sm font-semibold text-white">Save preferences</button>
      {saved && <p className="mt-3 text-sm text-emerald-700">Preferences saved in this browser.</p>}
    </section>
    <section className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-5"><h2 className="font-bold text-amber-900">Environment and data safety</h2><p className="mt-2 text-sm leading-6 text-amber-900">Use synthetic data in this prototype. Do not upload identifiable patient health information unless the application has been appropriately secured, authorized and assessed for applicable privacy and security requirements.</p></section>
  </div></main>;
}
