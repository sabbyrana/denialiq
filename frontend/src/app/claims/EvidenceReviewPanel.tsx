"use client";

import { useCallback, useEffect, useState } from "react";
import EvidenceValidationForm from "./EvidenceValidationForm";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type LinkedDocument = {
  link_id: number;
  extraction_id: number;
  document_id: string;
  original_filename: string;
  status?: string;
  missing_fields?: string[];
  page_metadata?: {
    page_count?: number;
    document_classification?: {
      document_type?: string | null;
      status?: string;
      confidence?: string;
      candidate_types?: Array<{
        document_type: string;
        score: number;
      }>;
      limitations?: string[];
    };
  };
  linked_at?: string;
};

type Validation = {
  validation_id: number;
  extraction_id: number;
  requirement_id: string;
  source_page: number;
  reviewer: string;
  decision: string;
  checks: Record<string, unknown>;
  verification_note: string;
  created_at: string;
};

type DocumentsResponse = {
  document_count: number;
  documents: LinkedDocument[];
};

type ValidationsResponse = {
  validation_count: number;
  validations: Validation[];
};

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`);
  const body = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      body && typeof body.detail === "string"
        ? body.detail
        : `Request failed (${response.status})`;
    throw new Error(detail);
  }

  return body as T;
}

function readable(value?: string | null) {
  if (!value) return "Not confirmed";
  return value.replaceAll("_", " ");
}

function decisionStyle(decision: string) {
  if (decision === "confirmed") {
    return "border-green-200 bg-green-50 text-green-800";
  }
  if (decision === "rejected") {
    return "border-red-200 bg-red-50 text-red-800";
  }
  return "border-amber-200 bg-amber-50 text-amber-800";
}

export default function EvidenceReviewPanel({
  claimNumber,
  denialCode,
}: {
  claimNumber: string;
  denialCode: string;
}) {
  const [documents, setDocuments] = useState<LinkedDocument[]>([]);
  const [validations, setValidations] = useState<Validation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const refresh = useCallback(() => {
    setRefreshKey((current) => current + 1);
  }, []);

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setError("");

      try {
        const encodedClaim = encodeURIComponent(claimNumber);

        const [documentResult, validationResult] = await Promise.all([
          getJson<DocumentsResponse>(
            `/claims/${encodedClaim}/documents`
          ),
          getJson<ValidationsResponse>(
            `/claims/${encodedClaim}/evidence-validations`
          ),
        ]);

        if (!active) return;

        setDocuments(documentResult.documents || []);
        setValidations(validationResult.validations || []);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load evidence review data."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();

    return () => {
      active = false;
    };
  }, [claimNumber, refreshKey]);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-teal-700">
            Reviewer workspace
          </p>
          <h3 className="mt-1 text-lg font-bold text-slate-900">
            Source documents and validation history
          </h3>
          <p className="mt-1 text-sm text-slate-500">
            Review linked source documents and previously recorded reviewer decisions.
          </p>
        </div>

        <button
          type="button"
          onClick={refresh}
          disabled={loading}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50"
        >
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      {error && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <p className="mt-5 text-sm text-slate-500">
          Loading source documents and validation history...
        </p>
      ) : (
        <>
          <div className="mt-5">
            <div className="flex items-center justify-between gap-3">
              <h4 className="font-bold text-slate-900">Linked source documents</h4>
              <span className="text-sm text-slate-500">
                {documents.length} document(s)
              </span>
            </div>

            {documents.length === 0 ? (
              <div className="mt-3 rounded-lg border border-dashed border-slate-300 p-5 text-sm text-slate-500">
                No documents are currently linked to this claim.
              </div>
            ) : (
              <div className="mt-3 space-y-3">
                {documents.map((document) => {
                  const classification =
                    document.page_metadata?.document_classification;

                  return (
                    <article
                      key={document.extraction_id}
                      className="rounded-lg border border-slate-200 p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <h5 className="font-semibold text-slate-900">
                            {document.original_filename}
                          </h5>
                          <p className="mt-1 text-xs text-slate-500">
                            Extraction #{document.extraction_id} · Document ID:{" "}
                            {document.document_id}
                          </p>
                        </div>
                        <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700">
                          {readable(document.status)}
                        </span>
                      </div>

                      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        <div>
                          <p className="text-xs text-slate-500">Document type</p>
                          <p className="mt-1 text-sm font-semibold">
                            {readable(classification?.document_type)}
                          </p>
                        </div>
                        <div>
                          <p className="text-xs text-slate-500">Classification status</p>
                          <p className="mt-1 text-sm font-semibold">
                            {readable(classification?.status)}
                          </p>
                        </div>
                        <div>
                          <p className="text-xs text-slate-500">Source pages</p>
                          <p className="mt-1 text-sm font-semibold">
                            {document.page_metadata?.page_count ?? "Unknown"}
                          </p>
                        </div>
                      </div>

                      {classification?.candidate_types?.length ? (
                        <div className="mt-4">
                          <p className="text-xs font-semibold text-slate-500">
                            Classification candidates
                          </p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {classification.candidate_types.map((candidate) => (
                              <span
                                key={candidate.document_type}
                                className="rounded-md bg-slate-100 px-2.5 py-1 text-xs text-slate-700"
                              >
                                {readable(candidate.document_type)} · score{" "}
                                {candidate.score}
                              </span>
                            ))}
                          </div>
                        </div>
                      ) : null}

                      {document.missing_fields?.length ? (
                        <div className="mt-4">
                          <p className="text-xs font-semibold text-slate-500">
                            Missing extracted fields
                          </p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {document.missing_fields.map((field) => (
                              <span
                                key={field}
                                className="rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs text-amber-800"
                              >
                                {readable(field)}
                              </span>
                            ))}
                          </div>
                        </div>
                      ) : null}

                      {classification?.limitations?.length ? (
                        <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-500">
                          {classification.limitations.map((limitation, index) => (
                            <li key={index}>{limitation}</li>
                          ))}
                        </ul>
                      ) : null}
                    </article>
                  );
                })}
              </div>
            )}
          </div>

          <EvidenceValidationForm
            claimNumber={claimNumber}
            denialCode={denialCode}
            documents={documents}
            onSubmitted={refresh}
          />
          <div className="mt-7 border-t border-slate-200 pt-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h4 className="font-bold text-slate-900">Validation audit history</h4>
              <span className="text-sm text-slate-500">
                {validations.length} record(s)
              </span>
            </div>

            {validations.length === 0 ? (
              <div className="mt-3 rounded-lg border border-dashed border-slate-300 p-5 text-sm text-slate-500">
                No reviewer validation records have been recorded for this claim.
              </div>
            ) : (
              <div className="mt-3 space-y-3">
                {validations.map((validation) => (
                  <article
                    key={validation.validation_id}
                    className="rounded-lg border border-slate-200 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="font-semibold text-slate-900">
                          {readable(validation.requirement_id)}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          Validation #{validation.validation_id} · Extraction #
                          {validation.extraction_id} · Page {validation.source_page}
                        </p>
                      </div>
                      <span
                        className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${decisionStyle(validation.decision)}`}
                      >
                        {readable(validation.decision)}
                      </span>
                    </div>

                    <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
                      <p>
                        <span className="text-slate-500">Reviewer: </span>
                        <span className="font-medium">{validation.reviewer}</span>
                      </p>
                      <p>
                        <span className="text-slate-500">Recorded: </span>
                        <span className="font-medium">
                          {new Date(validation.created_at).toLocaleString()}
                        </span>
                      </p>
                    </div>

                    {Object.keys(validation.checks || {}).length > 0 && (
                      <div className="mt-3 rounded-md bg-slate-50 p-3">
                        <p className="text-xs font-semibold text-slate-500">
                          Recorded checks
                        </p>
                        <div className="mt-2 space-y-1">
                          {Object.entries(validation.checks).map(([key, value]) => (
                            <p key={key} className="text-sm text-slate-700">
                              <span className="font-medium">{readable(key)}:</span>{" "}
                              {String(value)}
                            </p>
                          ))}
                        </div>
                      </div>
                    )}

                    <p className="mt-3 whitespace-pre-wrap text-sm text-slate-700">
                      {validation.verification_note}
                    </p>
                  </article>
                ))}
              </div>
            )}
          </div>

          <p className="mt-5 rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-500">
            These records display reviewer-entered decisions. A document
            classification or text match alone does not establish that the
            underlying evidence is authentic, complete, or sufficient for an appeal.
          </p>
        </>
      )}
    </section>
  );
}
