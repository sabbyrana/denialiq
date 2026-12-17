"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import EvidenceReviewPanel from "./EvidenceReviewPanel";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const STATUSES = [
  "new",
  "pending",
  "under_review",
  "review_required",
  "in_progress",
  "draft",
  "submitted",
  "resolved",
  "closed",
];

type Claim = {
  id?: number;
  claim_number: string;
  patient_reference?: string;
  payer_name?: string;
  billed_amount?: number;
  denial_code?: string | null;
  denial_reason?: string | null;
  status?: string;
  organization_id?: string;
  created_at?: string;
};

type Classification = {
  denial_code?: string;
  category?: string;
  title?: string;
  description?: string;
  priority?: string;
  next_action?: string;
};

type Analysis = {
  claim_number?: string;
  payer_name?: string;
  billed_amount?: number;
  denial_reason?: string;
  classification?: Classification;
};

type InvestigationResult = {
  denial_category?: string;
  root_cause?: string;
  confirmed_facts?: string[];
  possible_causes?: string[];
  missing_evidence?: string[];
  recommended_actions?: string[];
  appeal_recommended?: boolean;
  human_review_required?: boolean;
  confidence?: string;
  limitations?: string[];
};

type InvestigationResponse = {
  message?: string;
  investigation_id?: number;
  claim_number?: string;
  model?: string;
  result?: InvestigationResult;
  created_at?: string;
};

type ResolutionResponse = {
  message?: string;
  resolution_id?: number;
  investigation_id?: number;
  result?: {
    denial_category?: string;
    root_cause?: string;
    corrective_actions?: string[];
    missing_evidence?: string[];
    appeal?: {
      recommended?: boolean;
      ready_for_drafting?: boolean;
      blocker?: string;
    };
    status?: string;
    human_review_required?: boolean;
    limitations?: string[];
    [key: string]: unknown;
  };
  created_at?: string;
};

type ClaimForm = {
  claim_number: string;
  organization_id: string;
  patient_reference: string;
  payer_name: string;
  billed_amount: string;
  denial_code: string;
  denial_reason: string;
  status: string;
};

const emptyForm: ClaimForm = {
  claim_number: "",
  organization_id: "ORG-001",
  patient_reference: "",
  payer_name: "",
  billed_amount: "",
  denial_code: "",
  denial_reason: "",
  status: "new",
};

async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      body && typeof body.detail === "string"
        ? body.detail
        : `Request failed with status ${response.status}`;
    throw new Error(detail);
  }

  return body as T;
}

function money(value?: number) {
  return typeof value === "number"
    ? new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
      }).format(value)
    : "—";
}

function display(value: unknown) {
  return value === null || value === undefined || value === ""
    ? "—"
    : String(value);
}

function prettyStatus(value?: string) {
  return (value || "new").replaceAll("_", " ");
}

function statusStyle(value?: string) {
  const status = (value || "new").toLowerCase();

  if (["resolved", "closed", "submitted"].includes(status)) {
    return "bg-emerald-100 text-emerald-700";
  }
  if (["under_review", "review_required", "pending", "in_progress"].includes(status)) {
    return "bg-amber-100 text-amber-800";
  }
  if (["rejected", "denied", "error"].includes(status)) {
    return "bg-red-100 text-red-700";
  }
  return "bg-slate-100 text-slate-700";
}

function dateLabel(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function StringList({ items }: { items?: string[] }) {
  if (!items?.length) {
    return <p className="text-sm text-slate-400">No items returned.</p>;
  }

  return (
    <ul className="space-y-2">
      {items.map((item, index) => (
        <li key={`${index}-${item}`} className="flex gap-2 text-sm leading-6 text-slate-700">
          <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

export default function ClaimsPage() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [selected, setSelected] = useState<Claim | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [investigation, setInvestigation] = useState<InvestigationResponse | null>(null);
  const [resolution, setResolution] = useState<ResolutionResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [apiOnline, setApiOnline] = useState(false);
  const [working, setWorking] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<ClaimForm>(emptyForm);
  const [formError, setFormError] = useState("");

  const loadClaims = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await apiRequest<{ items: Claim[]; total: number; page: number; page_size: number; pages: number }>("/claims/");
      setClaims(Array.isArray(data.items) ? data.items : []);
      setApiOnline(true);
    } catch (err) {
      setApiOnline(false);
      setError(err instanceof Error ? err.message : "Unable to load claims.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadClaims();
  }, [loadClaims]);

  const filteredClaims = useMemo(() => {
    const term = search.trim().toLowerCase();

    return claims.filter((claim) => {
      const searchable = [
        claim.claim_number,
        claim.payer_name,
        claim.denial_code,
        claim.denial_reason,
        claim.patient_reference,
        claim.organization_id,
      ];

      const matchesSearch =
        !term || searchable.some((value) => String(value || "").toLowerCase().includes(term));

      const matchesStatus =
        statusFilter === "all" ||
        (claim.status || "new").toLowerCase() === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [claims, search, statusFilter]);

  const totalBilled = claims.reduce(
    (sum, claim) => sum + (Number(claim.billed_amount) || 0),
    0
  );

  const deniedCount = claims.filter(
    (claim) => Boolean(claim.denial_code || claim.denial_reason)
  ).length;

  function resetWorkflowResults() {
    setAnalysis(null);
    setInvestigation(null);
    setResolution(null);
  }

  async function openClaim(claim: Claim) {
    setError("");
    setNotice("");
    resetWorkflowResults();
    setSelected(claim);

    try {
      const details = await apiRequest<Claim>(
        `/claims/${encodeURIComponent(claim.claim_number)}`
      );
      setSelected(details);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load claim details.");
    }
  }

  function startCreate() {
    setForm(emptyForm);
    setFormError("");
    setEditing(false);
    setFormOpen(true);
  }

  function startEdit() {
    if (!selected) return;

    setForm({
      claim_number: selected.claim_number,
      organization_id: selected.organization_id || "ORG-001",
      patient_reference: selected.patient_reference || "",
      payer_name: selected.payer_name || "",
      billed_amount:
        selected.billed_amount === undefined ? "" : String(selected.billed_amount),
      denial_code: selected.denial_code || "",
      denial_reason: selected.denial_reason || "",
      status: selected.status || "new",
    });

    setFormError("");
    setEditing(true);
    setFormOpen(true);
  }

  async function submitClaimForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    const amount = Number(form.billed_amount);

    if (!form.claim_number.trim() && !editing) {
      setFormError("Claim number is required.");
      return;
    }
    if (!form.organization_id.trim() || !form.patient_reference.trim() || !form.payer_name.trim()) {
      setFormError("Organization, patient reference and payer are required.");
      return;
    }
    if (!form.billed_amount.trim() || !Number.isFinite(amount) || amount < 0) {
      setFormError("Enter a valid billed amount greater than or equal to zero.");
      return;
    }

    const payload = {
      organization_id: form.organization_id.trim(),
      patient_reference: form.patient_reference.trim(),
      payer_name: form.payer_name.trim(),
      billed_amount: amount,
      denial_code: form.denial_code.trim() || null,
      denial_reason: form.denial_reason.trim() || null,
      ...(!editing ? {
        claim_number: form.claim_number.trim(),
        status: form.status,
      } : {}),
    };

    setWorking("save-claim");

    try {
      if (editing && selected) {
        await apiRequest<Claim>(
          `/claims/${encodeURIComponent(selected.claim_number)}`,
          {
            method: "PATCH",
            body: JSON.stringify({
              patient_reference: payload.patient_reference,
              payer_name: payload.payer_name,
              billed_amount: payload.billed_amount,
              denial_code: payload.denial_code,
              denial_reason: payload.denial_reason,
            }),
          }
        );

        const updated = await apiRequest<Claim>(
          `/claims/${encodeURIComponent(selected.claim_number)}`
        );
        setSelected(updated);
        setNotice("Claim information updated.");
      } else {
        const created = await apiRequest<Claim>("/claims/", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        setSelected(created);
        resetWorkflowResults();
        setNotice("Claim created successfully.");
      }

      setFormOpen(false);
      await loadClaims();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Unable to save claim.");
    } finally {
      setWorking("");
    }
  }

  async function updateStatus(nextStatus: string) {
    if (!selected) return;

    setWorking("status");

    try {
      await apiRequest(
        `/claims/${encodeURIComponent(selected.claim_number)}/status`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: nextStatus }),
        }
      );

      setSelected({ ...selected, status: nextStatus });
      setNotice(`Claim status changed to ${prettyStatus(nextStatus)}.`);
      await loadClaims();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update status.");
    } finally {
      setWorking("");
    }
  }

  async function runAnalysis() {
    if (!selected) return;

    setWorking("analysis");
    setError("");
    setNotice("");

    try {
      const result = await apiRequest<Analysis>(
        `/claims/${encodeURIComponent(selected.claim_number)}/analysis`
      );
      setAnalysis(result);
      setNotice("Denial classification completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Denial analysis failed.");
    } finally {
      setWorking("");
    }
  }

  async function runInvestigation() {
    if (!selected) return;

    setWorking("investigation");
    setError("");
    setNotice("");
    setInvestigation(null);
    setResolution(null);

    try {
      const result = await apiRequest<InvestigationResponse>(
        `/claims/${encodeURIComponent(selected.claim_number)}/investigation`,
        { method: "POST" }
      );
      setInvestigation(result);
      setNotice(`AI investigation ${result.investigation_id ?? ""} completed and saved.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI investigation failed.");
    } finally {
      setWorking("");
    }
  }

  async function generateResolution() {
    if (!selected) return;

    setWorking("resolution");
    setError("");
    setNotice("");

    try {
      const result = await apiRequest<ResolutionResponse>(
        `/claims/${encodeURIComponent(selected.claim_number)}/resolution`,
        { method: "POST" }
      );
      setResolution(result);
      setNotice(`Resolution plan ${result.resolution_id ?? ""} generated.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Resolution generation failed.");
    } finally {
      setWorking("");
    }
  }

  return (
    <main className="min-h-screen bg-[#f5f7fb] text-slate-900">
      <div className="mx-auto max-w-[1500px] p-5 md:p-8">
        <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <a href="/" className="text-sm text-slate-500 hover:text-teal-700">
              ← Back to dashboard
            </a>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <h1 className="text-3xl font-bold tracking-tight">Claims Management</h1>
              <span className={`rounded-full px-3 py-1.5 text-xs font-semibold ${
                apiOnline ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"
              }`}>
                {apiOnline ? "API Connected" : "API Offline"}
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-500">
              Manage claim records, investigate denials and prepare resolution plans.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => void loadClaims()}
              disabled={loading}
              className="rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold shadow-sm hover:bg-slate-50 disabled:opacity-50"
            >
              {loading ? "Refreshing..." : "↻ Refresh"}
            </button>
            <button
              onClick={startCreate}
              className="rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-teal-700"
            >
              + New claim
            </button>
          </div>
        </header>

        {error && (
          <div className="mb-5 flex items-start justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <span>{error}</span>
            <button onClick={() => setError("")} className="font-bold">×</button>
          </div>
        )}

        {notice && (
          <div className="mb-5 flex items-start justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
            <span>{notice}</span>
            <button onClick={() => setNotice("")} className="font-bold">×</button>
          </div>
        )}

        <section className="mb-7 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[
            { label: "Total claims", value: claims.length },
            { label: "Denied claims", value: deniedCount },
            { label: "Other claims", value: claims.length - deniedCount },
            { label: "Total billed", value: money(totalBilled) },
          ].map((item) => (
            <div key={item.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-slate-500">{item.label}</p>
              <p className="mt-3 text-2xl font-bold tracking-tight">{item.value}</p>
            </div>
          ))}
        </section>

        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-col justify-between gap-4 border-b border-slate-100 p-5 lg:flex-row lg:items-center">
            <div>
              <h2 className="text-lg font-bold">All claims</h2>
              <p className="mt-1 text-sm text-slate-500">
                {filteredClaims.length} matching records · {claims.length} total
              </p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search claim, payer, patient or code..."
                className="w-full rounded-lg border border-slate-200 px-4 py-2.5 text-sm outline-none focus:border-teal-500 sm:w-80"
              />
              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-teal-500"
              >
                <option value="all">All statuses</option>
                {STATUSES.map((item) => (
                  <option key={item} value={item}>{prettyStatus(item)}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-4">Claim number</th>
                  <th className="px-5 py-4">Payer</th>
                  <th className="px-5 py-4">Denial code</th>
                  <th className="px-5 py-4">Billed amount</th>
                  <th className="px-5 py-4">Status</th>
                  <th className="px-5 py-4">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr><td colSpan={6} className="px-5 py-12 text-center text-slate-500">Loading claims...</td></tr>
                ) : filteredClaims.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-5 py-12 text-center">
                      <p className="font-semibold text-slate-700">No claims found</p>
                      <p className="mt-1 text-sm text-slate-500">Try changing your search or create a new claim.</p>
                    </td>
                  </tr>
                ) : (
                  filteredClaims.map((claim) => (
                    <tr key={claim.id ?? claim.claim_number} className="hover:bg-slate-50">
                      <td className="px-5 py-4 font-semibold text-teal-700">{claim.claim_number}</td>
                      <td className="px-5 py-4">{display(claim.payer_name)}</td>
                      <td className="px-5 py-4">
                        {claim.denial_code ? (
                          <span className="rounded-md bg-orange-50 px-2.5 py-1 text-xs font-semibold text-orange-700">
                            {claim.denial_code}
                          </span>
                        ) : "—"}
                      </td>
                      <td className="px-5 py-4 font-medium">{money(claim.billed_amount)}</td>
                      <td className="px-5 py-4">
                        <span className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${statusStyle(claim.status)}`}>
                          {prettyStatus(claim.status)}
                        </span>
                      </td>
                      <td className="px-5 py-4">
                        <button
                          onClick={() => void openClaim(claim)}
                          className="font-semibold text-teal-700 hover:text-teal-900"
                        >
                          Open claim →
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {selected && (
          <section className="mt-7 space-y-6">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-teal-700">Claim workspace</p>
                  <h2 className="mt-2 text-2xl font-bold">{selected.claim_number}</h2>
                  <p className="mt-1 text-sm text-slate-500">{display(selected.payer_name)}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={startEdit}
                    className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50"
                  >
                    Edit claim
                  </button>
                  <button
                    onClick={() => {
                      setSelected(null);
                      setFormOpen(false);
                      resetWorkflowResults();
                      setError("");
                      setNotice("");
                    }}
                    className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50"
                  >
                    Close
                  </button>
                </div>
              </div>

              <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {[
                  ["Patient reference", selected.patient_reference],
                  ["Organization", selected.organization_id],
                  ["Billed amount", money(selected.billed_amount)],
                  ["Denial code", selected.denial_code],
                  ["Denial reason", selected.denial_reason],
                  ["Created", dateLabel(selected.created_at)],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg bg-slate-50 p-4">
                    <p className="text-xs text-slate-500">{label}</p>
                    <p className="mt-2 break-words text-sm font-semibold">{display(value)}</p>
                  </div>
                ))}
              </div>

              <div className="mt-6 flex flex-col gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center">
                <label className="text-sm font-semibold text-slate-600" htmlFor="claim-status">
                  Claim status
                </label>
                <select
                  id="claim-status"
                  value={selected.status || "new"}
                  disabled={working === "status"}
                  onChange={(event) => void updateStatus(event.target.value)}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm capitalize outline-none focus:border-teal-500 sm:w-56"
                >
                  {STATUSES.map((item) => (
                    <option key={item} value={item}>{prettyStatus(item)}</option>
                  ))}
                  {!STATUSES.includes(selected.status || "") && selected.status && (
                    <option value={selected.status}>{prettyStatus(selected.status)}</option>
                  )}
                </select>
                {working === "status" && <span className="text-xs text-slate-400">Updating status...</span>}
              </div>
            </div>

            {formOpen && (
              <div className="rounded-xl border border-teal-200 bg-white p-5 shadow-sm md:p-7">
                <div className="mb-5">
                  <h3 className="text-lg font-bold">{editing ? "Edit claim information" : "Create a new claim"}</h3>
                  <p className="mt-1 text-sm text-slate-500">
                    {editing ? "Update the claim fields below." : "Enter the claim details to add it to DenialIQ."}
                  </p>
                </div>

                <form onSubmit={submitClaimForm} className="space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                    {!editing && (
                      <label className="block text-sm font-medium text-slate-700">
                        Claim number *
                        <input
                          required
                          value={form.claim_number}
                          onChange={(event) => setForm({ ...form, claim_number: event.target.value })}
                          placeholder="CLM-10022"
                          className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                        />
                      </label>
                    )}
                    <label className="block text-sm font-medium text-slate-700">
                      Organization ID *
                      <input
                        required
                        value={form.organization_id}
                        onChange={(event) => setForm({ ...form, organization_id: event.target.value })}
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Patient reference *
                      <input
                        required
                        value={form.patient_reference}
                        onChange={(event) => setForm({ ...form, patient_reference: event.target.value })}
                        placeholder="PAT-SYN-002"
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Payer name *
                      <input
                        required
                        value={form.payer_name}
                        onChange={(event) => setForm({ ...form, payer_name: event.target.value })}
                        placeholder="Example Health Plan"
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Billed amount (USD) *
                      <input
                        required
                        type="number"
                        min="0"
                        step="0.01"
                        value={form.billed_amount}
                        onChange={(event) => setForm({ ...form, billed_amount: event.target.value })}
                        placeholder="1250.00"
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Denial code
                      <input
                        value={form.denial_code}
                        onChange={(event) => setForm({ ...form, denial_code: event.target.value })}
                        placeholder="CO-197"
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                    {!editing && (
                      <label className="block text-sm font-medium text-slate-700">
                        Initial status
                        <select
                          value={form.status}
                          onChange={(event) => setForm({ ...form, status: event.target.value })}
                          className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 outline-none focus:border-teal-500"
                        >
                          {STATUSES.map((item) => (
                            <option key={item} value={item}>{prettyStatus(item)}</option>
                          ))}
                        </select>
                      </label>
                    )}
                    <label className="block text-sm font-medium text-slate-700 sm:col-span-2 xl:col-span-3">
                      Denial reason
                      <textarea
                        rows={3}
                        value={form.denial_reason}
                        onChange={(event) => setForm({ ...form, denial_reason: event.target.value })}
                        placeholder="Describe the payer's stated denial reason..."
                        className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2.5 outline-none focus:border-teal-500"
                      />
                    </label>
                  </div>

                  {formError && (
                    <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{formError}</p>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <button
                      type="submit"
                      disabled={working === "save-claim"}
                      className="rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
                    >
                      {working === "save-claim" ? "Saving..." : editing ? "Save changes" : "Create claim"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setFormOpen(false)}
                      className="rounded-lg border border-slate-200 px-5 py-2.5 text-sm font-semibold hover:bg-slate-50"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              </div>
            )}

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
              <div>
                <EvidenceReviewPanel
  claimNumber={selected.claim_number}
  denialCode={selected.denial_code || ""}
/>

                <p className="text-xs font-bold uppercase tracking-wider text-teal-700">Denial workflow</p>
                <h3 className="mt-1 text-lg font-bold">AI analysis and investigation</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Classify the denial, investigate possible causes and prepare a corrective-action plan.
                </p>
              </div>

              <div className="mt-5 flex flex-wrap gap-2">
                <button
                  onClick={() => void runAnalysis()}
                  disabled={Boolean(working)}
                  className="rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50"
                >
                  {working === "analysis" ? "Classifying..." : "1. Run classification"}
                </button>
                <button
                  onClick={() => void runInvestigation()}
                  disabled={Boolean(working)}
                  className="rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
                >
                  {working === "investigation" ? "Investigating..." : "2. Run AI investigation"}
                </button>
                <button
                  onClick={() => void generateResolution()}
                  disabled={Boolean(working) || !investigation}
                  title={!investigation ? "Run an AI investigation first" : "Generate a resolution plan"}
                  className="rounded-lg bg-slate-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-900 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {working === "resolution" ? "Generating..." : "3. Generate resolution"}
                </button>
              </div>

              {analysis?.classification && (
                <div className="mt-6 rounded-xl border border-blue-200 bg-blue-50/60 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h4 className="font-bold text-slate-900">Denial classification</h4>
                    <span className="rounded-full bg-blue-100 px-3 py-1 text-xs font-bold uppercase text-blue-700">
                      {display(analysis.classification.priority)} priority
                    </span>
                  </div>
                  <h5 className="mt-4 font-semibold">{display(analysis.classification.title)}</h5>
                  <p className="mt-2 text-sm leading-6 text-slate-700">{display(analysis.classification.description)}</p>
                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg bg-white p-3">
                      <p className="text-xs text-slate-500">Category</p>
                      <p className="mt-1 font-semibold capitalize">{display(analysis.classification.category)}</p>
                    </div>
                    <div className="rounded-lg bg-white p-3">
                      <p className="text-xs text-slate-500">Denial code</p>
                      <p className="mt-1 font-semibold">{display(analysis.classification.denial_code)}</p>
                    </div>
                  </div>
                  <div className="mt-3 rounded-lg bg-white p-4">
                    <p className="text-xs font-semibold text-slate-500">Suggested next action</p>
                    <p className="mt-2 text-sm leading-6">{display(analysis.classification.next_action)}</p>
                  </div>
                </div>
              )}

              {investigation?.result && (
                <div className="mt-6 space-y-5 rounded-xl border border-teal-200 bg-teal-50/30 p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wider text-teal-700">AI investigation result</p>
                      <h4 className="mt-1 text-lg font-bold">Investigation #{investigation.investigation_id}</h4>
                      <p className="mt-1 text-xs text-slate-500">
                        {display(investigation.model)} · {dateLabel(investigation.created_at)}
                      </p>
                    </div>
                    <span className="rounded-full bg-amber-100 px-3 py-1.5 text-xs font-bold text-amber-800">
                      Human review required
                    </span>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {[
                      ["Denial category", investigation.result.denial_category],
                      ["Root cause", investigation.result.root_cause],
                      ["Confidence", investigation.result.confidence],
                      ["Appeal recommended", investigation.result.appeal_recommended ? "Yes" : "No"],
                    ].map(([label, value]) => (
                      <div key={label} className="rounded-lg border border-slate-100 bg-white p-3">
                        <p className="text-xs text-slate-500">{label}</p>
                        <p className="mt-1 text-sm font-semibold capitalize">{display(value)}</p>
                      </div>
                    ))}
                  </div>

                  <div className="grid gap-5 lg:grid-cols-2">
                    <div className="rounded-lg bg-white p-4">
                      <h5 className="mb-3 font-semibold">Confirmed facts</h5>
                      <StringList items={investigation.result.confirmed_facts} />
                    </div>
                    <div className="rounded-lg bg-white p-4">
                      <h5 className="mb-3 font-semibold">Possible causes — not confirmed</h5>
                      <StringList items={investigation.result.possible_causes} />
                    </div>
                    <div className="rounded-lg bg-white p-4">
                      <h5 className="mb-3 font-semibold">Missing evidence</h5>
                      <StringList items={investigation.result.missing_evidence} />
                    </div>
                    <div className="rounded-lg bg-white p-4">
                      <h5 className="mb-3 font-semibold">Recommended actions</h5>
                      <StringList items={investigation.result.recommended_actions} />
                    </div>
                  </div>

                  {investigation.result.limitations?.length ? (
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                      <h5 className="mb-2 font-semibold text-amber-900">Limitations and safeguards</h5>
                      <StringList items={investigation.result.limitations} />
                    </div>
                  ) : null}

                  <p className="text-xs leading-5 text-slate-500">
                    AI-generated findings are decision support, not verified payer records or clinical evidence.
                    Root cause and appeal eligibility require human validation.
                  </p>
                </div>
              )}

              {resolution?.result && (
                <div className="mt-6 space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-5">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Resolution center</p>
                    <h4 className="mt-1 text-lg font-bold">Resolution plan #{resolution.resolution_id}</h4>
                    <p className="mt-1 text-xs text-slate-500">
                      Generated from investigation #{resolution.investigation_id}
                    </p>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg bg-white p-4">
                      <p className="text-xs text-slate-500">Plan status</p>
                      <p className="mt-1 font-semibold capitalize">{prettyStatus(resolution.result.status)}</p>
                    </div>
                    <div className="rounded-lg bg-white p-4">
                      <p className="text-xs text-slate-500">Root cause</p>
                      <p className="mt-1 font-semibold">{display(resolution.result.root_cause)}</p>
                    </div>
                  </div>

                  <div className="rounded-lg bg-white p-4">
                    <h5 className="mb-3 font-semibold">Corrective actions</h5>
                    <StringList items={resolution.result.corrective_actions} />
                  </div>
                  <div className="rounded-lg bg-white p-4">
                    <h5 className="mb-3 font-semibold">Evidence still required</h5>
                    <StringList items={resolution.result.missing_evidence} />
                  </div>

                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                    <h5 className="font-semibold text-amber-900">Appeal readiness</h5>
                    <p className="mt-2 text-sm text-amber-900">
                      Recommended: {resolution.result.appeal?.recommended ? "Yes" : "No"} ·
                      Ready for drafting: {resolution.result.appeal?.ready_for_drafting ? "Yes" : "No"}
                    </p>
                    {resolution.result.appeal?.blocker && (
                      <p className="mt-2 text-sm text-amber-800">{resolution.result.appeal.blocker}</p>
                    )}
                  </div>
                </div>
              )}
            </div>
          </section>
        )}

        <footer className="mt-8 flex flex-wrap justify-between gap-2 text-xs text-slate-400">
          <span>DenialIQ · Claims Management</span>
          <span>Use synthetic data only in this development environment.</span>
        </footer>
      </div>
    </main>
  );
}
