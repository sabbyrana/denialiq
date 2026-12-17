"use client";

import { useState } from "react";
import ModuleNav from "../_components/ModuleNav";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function DocumentsPage() {
  const [file, setFile] = useState<File | null>(null);
  const [documentId, setDocumentId] = useState("");
  const [organization, setOrganization] = useState("ORG-001");
  const [upload, setUpload] = useState<any>(null);
  const [extraction, setExtraction] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function request(path: string, options: RequestInit = {}) {
    const response = await fetch(`${API}${path}`, options);
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `API error ${response.status}`);
    return data;
  }

  async function uploadFile() {
    if (!file) { setError("Select a PDF first."); return; }
    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are supported."); return;
    }
    if (file.size > 10 * 1024 * 1024) { setError("The PDF must be 10 MB or smaller."); return; }
    setBusy("upload"); setError(""); setNotice("");
    try {
      const body = new FormData(); body.append("file", file);
      const result = await request("/documents/upload", { method: "POST", body });
      setUpload(result); setDocumentId(result.document_id); setExtraction(null);
      setNotice("PDF uploaded successfully.");
    } catch (e) { setError(e instanceof Error ? e.message : "Upload failed."); }
    finally { setBusy(""); }
  }

  async function extract() {
    if (!documentId) return;
    setBusy("extract"); setError(""); setNotice("");
    try {
      const result = await request(`/documents/${encodeURIComponent(documentId)}/extract-claim`, { method: "POST" });
      setExtraction(result); setNotice("Claim fields extracted and saved. Review them before conversion.");
    } catch (e) { setError(e instanceof Error ? e.message : "Extraction failed."); }
    finally { setBusy(""); }
  }

  async function createClaim() {
    if (!documentId || !organization.trim()) return;
    setBusy("convert"); setError(""); setNotice("");
    try {
      const result = await request(`/documents/${encodeURIComponent(documentId)}/create-claim`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ organization_id: organization, confirm_extracted_data: true }),
      });
      setNotice(`Claim ${result.claim_number} created successfully.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Claim conversion failed."); }
    finally { setBusy(""); }
  }

  return (
    <main className="min-h-screen bg-[#f5f7fb] p-5 text-slate-900 md:p-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-6"><p className="text-xs font-bold tracking-widest text-teal-700">DENIALIQ WORKSPACE</p><h1 className="mt-2 text-3xl font-bold">Document Processing</h1><p className="mt-2 text-sm text-slate-500">Upload a PDF, extract claim fields and confirm conversion into a claim record.</p></header>
        <ModuleNav />
        {error && <div className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-700">{error}</div>}
        {notice && <div className="mb-4 rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800">{notice}</div>}

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">1. Upload PDF</h2>
          <p className="mt-1 text-sm text-slate-500">PDF only · Maximum size 10 MB.</p>
          <input type="file" accept="application/pdf,.pdf" onChange={e => setFile(e.target.files?.[0] || null)} className="mt-4 block w-full text-sm" />
          <button disabled={!file || !!busy} onClick={() => void uploadFile()} className="mt-4 rounded-lg bg-teal-600 px-5 py-3 text-sm font-semibold text-white disabled:opacity-50">{busy === "upload" ? "Uploading..." : "Upload document"}</button>
          {upload && <div className="mt-4 rounded-lg bg-slate-50 p-4 text-sm"><p><strong>Document ID:</strong> {upload.document_id}</p><p><strong>Filename:</strong> {upload.original_filename}</p><p><strong>Processing status:</strong> {upload.status}</p><p><strong>Extracted text:</strong> {upload.extracted_text ? `${upload.extracted_text.length} characters` : "No text returned"}</p></div>}
        </section>

        <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">2. Extract claim fields</h2>
          <label className="mt-4 block text-sm font-semibold">Document ID</label>
          <input value={documentId} onChange={e => setDocumentId(e.target.value)} placeholder="Document UUID" className="mt-2 w-full rounded-lg border p-3" />
          <button disabled={!documentId || !!busy} onClick={() => void extract()} className="mt-4 rounded-lg border px-5 py-3 text-sm font-semibold disabled:opacity-50">{busy === "extract" ? "Extracting..." : "Extract claim information"}</button>
          {extraction && <div className="mt-5"><h3 className="font-semibold">Extracted data — review before conversion</h3><pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm">{JSON.stringify(extraction.extracted_data, null, 2)}</pre><p className="mt-3 text-sm text-amber-700">Missing fields: {extraction.missing_fields?.join(", ") || "None reported"}</p></div>}
        </section>

        <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">3. Confirm and create claim</h2>
          <p className="mt-1 text-sm text-slate-500">Only proceed after checking the extracted information against the source document.</p>
          <label className="mt-4 block text-sm font-semibold">Organization ID</label>
          <input value={organization} onChange={e => setOrganization(e.target.value)} className="mt-2 w-full rounded-lg border p-3 md:max-w-md" />
          <button disabled={!extraction || !!busy || !organization.trim() || !!extraction.missing_fields?.length} onClick={() => {
            if (window.confirm("Have you verified the extracted claim data against the original document? Create this claim?")) void createClaim();
          }} className="mt-4 rounded-lg bg-slate-800 px-5 py-3 text-sm font-semibold text-white disabled:opacity-40">{busy === "convert" ? "Creating..." : "Confirm extracted data and create claim"}</button>
        </section>
      </div>
    </main>
  );
}
