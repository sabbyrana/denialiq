"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type LinkedDocument = {
  extraction_id: number;
  original_filename: string;
  page_metadata?: {
    page_count?: number;
  };
};

type Props = {
  claimNumber: string;
  denialCode: string;
  documents: LinkedDocument[];
  onSubmitted: () => void;
};

const AUTHORIZATION_CHECKS = [
  ["authorization_dates_match", "Authorization dates match the claim"],
  ["provider_matches", "Provider matches the authorization"],
  ["units_match", "Authorized units match the claim"],
  ["procedure_codes_match", "Procedure codes match the authorization"],
] as const;

const DOCUMENT_TYPES_BY_DENIAL: Record<string, string[]> = {
  "CO-197": ["authorization_record"],
  "CO-50": ["clinical_documentation", "payer_policy"],
  "CO-16": ["remittance_advice", "claim_submission"],
  "CO-18": ["prior_claim_record", "claim_submission", "remittance_advice"],
};

export default function EvidenceValidationForm({
  claimNumber,
  denialCode,
  documents,
  onSubmitted,
}: Props) {
  const [extractionId, setExtractionId] = useState<number>(0);
  const [sourcePage, setSourcePage] = useState(1);
  const [requirement, setRequirement] = useState("document_type_confirmation");
  const [documentType, setDocumentType] = useState("authorization_record");
  const [decision, setDecision] = useState("confirmed");
  const [reviewer, setReviewer] = useState("F6 UI Integration Test");
  const [note, setNote] = useState("");
  const [checks, setChecks] = useState<Record<string, boolean>>({
    authorization_dates_match: false,
    provider_matches: false,
    units_match: false,
    procedure_codes_match: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (documents.length && !documents.some((d) => d.extraction_id === extractionId)) {
      setExtractionId(documents[0].extraction_id);
      setSourcePage(1);
    }
  }, [documents, extractionId]);

  const selectedDocument = documents.find(
    (document) => document.extraction_id === extractionId
  );

  const pageCount = selectedDocument?.page_metadata?.page_count ?? 1;
  const allowedDocumentTypes =
    DOCUMENT_TYPES_BY_DENIAL[denialCode.toUpperCase()] ||
    ["remittance_advice", "claim_submission", "clinical_documentation", "authorization_record"];

  async function submitValidation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!selectedDocument) {
      setError("Select a linked source document.");
      return;
    }

    if (decision === "confirmed" &&
        requirement === "authorization_claim_match" &&
        !AUTHORIZATION_CHECKS.every(([key]) => checks[key] === true)) {
      setError("All four authorization checks must be selected before confirmation.");
      return;
    }

    if (note.trim().length < 3) {
      setError("Enter a verification note of at least 3 characters.");
      return;
    }

    const payload = {
      extraction_id: extractionId,
      requirement_id: requirement,
      source_page: sourcePage,
      reviewer: reviewer.trim(),
      decision,
      checks:
        requirement === "document_type_confirmation"
          ? { document_type: documentType }
          : checks,
      verification_note: note.trim(),
    };

    setSubmitting(true);

    try {
      const response = await fetch(
        `${API}/claims/${encodeURIComponent(claimNumber)}/evidence-validations`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );

      const body = await response.json().catch(() => null);

      if (!response.ok) {
        const detail =
          body && typeof body.detail === "string"
            ? body.detail
            : `Submission failed (${response.status})`;
        throw new Error(detail);
      }

      setSuccess(`Validation #${body.validation_id} recorded successfully.`);
      setNote("");
      onSubmitted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to submit validation.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mt-7 border-t border-slate-200 pt-5">
      <h4 className="font-bold text-slate-900">Submit reviewer validation</h4>
      <p className="mt-1 text-sm text-slate-500">
        Each submission creates a new audit record. Previous decisions are not overwritten.
      </p>

      {documents.length === 0 ? (
        <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
          Link a source document to this claim before submitting a validation.
        </p>
      ) : (
        <form onSubmit={submitValidation} className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm font-medium text-slate-700">
              Source document
              <select
                value={extractionId}
                onChange={(e) => {
                  setExtractionId(Number(e.target.value));
                  setSourcePage(1);
                }}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white p-2.5"
              >
                {documents.map((document) => (
                  <option key={document.extraction_id} value={document.extraction_id}>
                    {document.original_filename} (Extraction #{document.extraction_id})
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-sm font-medium text-slate-700">
              Source page (1–{pageCount})
              <input
                type="number"
                min={1}
                max={pageCount}
                value={sourcePage}
                onChange={(e) => setSourcePage(Number(e.target.value))}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 p-2.5"
              />
            </label>
          </div>

          <label className="block text-sm font-medium text-slate-700">
            Validation type
            <select
              value={requirement}
              onChange={(e) => setRequirement(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white p-2.5"
            >
              <option value="document_type_confirmation">
                Confirm document type
              </option>
              {denialCode.toUpperCase() === "CO-197" && (
                <option value="authorization_claim_match">
                  Validate authorization against claim
                </option>
              )}
            </select>
          </label>

          {requirement === "document_type_confirmation" ? (
            <label className="block text-sm font-medium text-slate-700">
              Reviewer-confirmed document type
              <select
                value={documentType}
                onChange={(e) => setDocumentType(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white p-2.5"
              >
                {allowedDocumentTypes.map((type) => (
                  <option key={type} value={type}>
                    {type.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <fieldset className="rounded-lg border border-slate-200 p-4">
              <legend className="px-1 text-sm font-semibold text-slate-800">
                Authorization-to-claim checks
              </legend>
              <p className="mb-3 text-xs text-slate-500">
                Confirm each item against the source document and claim.
              </p>
              <div className="space-y-3">
                {AUTHORIZATION_CHECKS.map(([key, label]) => (
                  <label key={key} className="flex items-start gap-3 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={checks[key] === true}
                      onChange={(e) =>
                        setChecks((current) => ({
                          ...current,
                          [key]: e.target.checked,
                        }))
                      }
                      className="mt-0.5 h-4 w-4"
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm font-medium text-slate-700">
              Decision
              <select
                value={decision}
                onChange={(e) => setDecision(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white p-2.5"
              >
                <option value="confirmed">Confirmed</option>
                <option value="rejected">Rejected</option>
                <option value="needs_more_information">Needs more information</option>
              </select>
            </label>

            <label className="block text-sm font-medium text-slate-700">
              Reviewer name (self-reported)
              <input
                value={reviewer}
                onChange={(e) => setReviewer(e.target.value)}
                minLength={2}
                maxLength={150}
                required
                placeholder="Enter reviewer name"
                className="mt-1 w-full rounded-lg border border-slate-300 p-2.5"
              />
            </label>
          </div>

          <label className="block text-sm font-medium text-slate-700">
            Verification note
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              minLength={3}
              maxLength={5000}
              required
              rows={3}
              placeholder="Describe what you reviewed and the basis for your decision."
              className="mt-1 w-full rounded-lg border border-slate-300 p-3"
            />
          </label>

          {error && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              {error}
            </p>
          )}

          {success && (
            <p role="status" className="rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800">
              {success}
            </p>
          )}

          <p className="text-xs leading-5 text-slate-500">
            Reviewer identity is self-reported and is not authenticated by this application.
            A confirmation records a reviewer decision; it does not independently establish
            document authenticity.
          </p>

          <button
            type="submit"
            disabled={submitting || !reviewer.trim() || !selectedDocument}
            style={{ backgroundColor: "#0f766e", color: "#ffffff", padding: "11px 22px", borderRadius: "8px", border: "none", fontWeight: 700, fontSize: "14px", cursor: submitting ? "wait" : "pointer", opacity: submitting ? 0.65 : 1 }}
          >
            {submitting ? "Saving validation..." : "Submit validation"}
          </button>
        </form>
      )}
    </div>
  );
}
