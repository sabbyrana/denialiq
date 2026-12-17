from pathlib import Path

path = Path("frontend/src/app/claims/page.tsx")
source = path.read_text(encoding="utf-8")
original = source

def replace_once(old, new, label):
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"STOP: Expected one match for {label}, found {count}. "
            "No file has been written."
        )
    source = source.replace(old, new, 1)

# 1. Add archived_at to Claim.
replace_once(
'''  created_at?: string;
};''',
'''  created_at?: string;
  archived_at?: string | null;
};''',
"Claim archived_at field"
)

# 2. Add paginated response and history types.
replace_once(
'''type Classification = {''',
'''type ClaimsListResponse = {
  items: Claim[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

type ClaimHistory = {
  status_history: {
    id: number;
    old_status?: string | null;
    new_status: string;
    reason?: string | null;
    actor_type?: string;
    created_at?: string;
  }[];
  audit_events: {
    id: number;
    event_type: string;
    changed_fields?: string[];
    reason?: string | null;
    actor_type?: string;
    created_at?: string;
  }[];
};

type Classification = {''',
"pagination and history types"
)

# 3. Add pagination, sorting, archive, and history state.
replace_once(
'''  const [statusFilter, setStatusFilter] = useState("all");
  const [selected, setSelected] = useState<Claim | null>(null);''',
'''  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSize] = useState(25);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(0);
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [history, setHistory] = useState<ClaimHistory | null>(null);
  const [selected, setSelected] = useState<Claim | null>(null);''',
"claims page state"
)

# 4. Replace loadClaims and client-side filtering.
replace_once(
'''  const loadClaims = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await apiRequest<Claim[]>("/claims/");
      setClaims(Array.isArray(data) ? data : []);
      setApiOnline(true);
    } catch (err) {
      setApiOnline(false);
      setError(err instanceof Error ? err.message : "Unable to load claims.");
    } finally {
      setLoading(false);
    }
  }, []);''',
'''  const loadClaims = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
        sort_by: sortBy,
        sort_order: sortOrder,
        include_archived: String(includeArchived),
      });

      if (search.trim()) params.set("q", search.trim());
      if (statusFilter !== "all") params.set("status", statusFilter);

      const data = await apiRequest<ClaimsListResponse>(
        `/claims/?${params.toString()}`
      );

      setClaims(Array.isArray(data.items) ? data.items : []);
      setTotal(data.total ?? 0);
      setPages(data.pages ?? 0);
      setApiOnline(true);
    } catch (err) {
      setApiOnline(false);
      setClaims([]);
      setTotal(0);
      setPages(0);
      setError(err instanceof Error ? err.message : "Unable to load claims.");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, sortBy, sortOrder, includeArchived, search, statusFilter]);''',
"paginated loadClaims"
)

replace_once(
'''  const filteredClaims = useMemo(() => {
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
  }, [claims, search, statusFilter]);''',
'''  const filteredClaims = claims;''',
"remove client-side filtering"
)

# 5. Make summary metrics explicitly page-level.
replace_once(
'''  const totalBilled = claims.reduce(
    (sum, claim) => sum + (Number(claim.billed_amount) || 0),
    0
  );

  const deniedCount = claims.filter(
    (claim) => Boolean(claim.denial_code || claim.denial_reason)
  ).length;''',
'''  const totalBilled = claims.reduce(
    (sum, claim) => sum + (Number(claim.billed_amount) || 0),
    0
  );

  const deniedCount = claims.filter(
    (claim) => Boolean(claim.denial_code || claim.denial_reason)
  ).length;''',
"page metrics"
)

# 6. Fetch history whenever a claim is opened.
replace_once(
'''    try {
      const details = await apiRequest<Claim>(
        `/claims/${encodeURIComponent(claim.claim_number)}`
      );
      setSelected(details);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load claim details.");
    }
  }''',
'''    setHistory(null);

    try {
      const details = await apiRequest<Claim>(
        `/claims/${encodeURIComponent(claim.claim_number)}`
      );
      setSelected(details);

      const claimHistory = await apiRequest<ClaimHistory>(
        `/claims/${encodeURIComponent(claim.claim_number)}/history`
      );
      setHistory(claimHistory);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load claim details or history.");
    }
  }''',
"open claim history"
)

# 7. Replace status update with reason support.
replace_once(
'''  async function updateStatus(nextStatus: string) {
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
  }''',
'''  const TRANSITIONS: Record<string, string[]> = {
    new: ["pending", "under_review", "review_required", "in_progress", "closed"],
    pending: ["under_review", "review_required", "in_progress", "closed"],
    under_review: ["review_required", "in_progress", "draft", "closed"],
    review_required: ["under_review", "in_progress", "closed"],
    in_progress: ["under_review", "review_required", "draft", "submitted", "resolved", "closed"],
    draft: ["in_progress", "submitted", "closed"],
    submitted: ["in_progress", "resolved", "closed"],
    resolved: ["closed", "in_progress"],
    closed: [],
  };

  async function updateStatus(nextStatus: string) {
    if (!selected) return;

    const reason = window.prompt("Reason for this status change (optional):");
    if (reason === null) return;

    setWorking("status");

    try {
      await apiRequest(
        `/claims/${encodeURIComponent(selected.claim_number)}/status`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: nextStatus, reason: reason.trim() || null }),
        }
      );

      setSelected({ ...selected, status: nextStatus });
      setNotice(`Claim status changed to ${prettyStatus(nextStatus)}.`);
      await loadClaims();

      const updatedHistory = await apiRequest<ClaimHistory>(
        `/claims/${encodeURIComponent(selected.claim_number)}/history`
      );
      setHistory(updatedHistory);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update status.");
    } finally {
      setWorking("");
    }
  }

  async function archiveClaim() {
    if (!selected || selected.archived_at) return;

    const reason = window.prompt("Enter the reason for archiving this claim (3–500 characters):");
    if (reason === null) return;

    if (reason.trim().length < 3 || reason.trim().length > 500) {
      setError("Archive reason must contain between 3 and 500 characters.");
      return;
    }

    setWorking("archive");
    setError("");

    try {
      await apiRequest(
        `/claims/${encodeURIComponent(selected.claim_number)}/archive`,
        {
          method: "POST",
          body: JSON.stringify({ reason: reason.trim() }),
        }
      );

      setNotice("Claim archived successfully.");
      setSelected(null);
      setHistory(null);
      await loadClaims();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to archive claim.");
    } finally {
      setWorking("");
    }
  }

  async function restoreClaim() {
    if (!selected || !selected.archived_at) return;

    setWorking("restore");
    setError("");

    try {
      await apiRequest(
        `/claims/${encodeURIComponent(selected.claim_number)}/restore`,
        { method: "POST" }
      );

      const restored = await apiRequest<Claim>(
        `/claims/${encodeURIComponent(selected.claim_number)}`
      );

      setSelected(restored);
      setNotice("Claim restored successfully.");
      await loadClaims();

      const updatedHistory = await apiRequest<ClaimHistory>(
        `/claims/${encodeURIComponent(selected.claim_number)}/history`
      );
      setHistory(updatedHistory);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to restore claim.");
    } finally {
      setWorking("");
    }
  }''',
"status transitions and archive/restore functions"
)

# 8. Reset page to first page when search/filter/sort changes.
replace_once(
'''              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}''',
'''              <input
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}''',
"search page reset"
)

replace_once(
'''                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}''',
'''                value={statusFilter}
                onChange={(event) => {
                  setStatusFilter(event.target.value);
                  setPage(1);
                }}''',
"status page reset"
)

# 9. Add sorting and archived toggle.
replace_once(
'''              </select>
            </div>
          </div>

          <div className="overflow-x-auto">''',
'''              </select>
              <select
                value={sortBy}
                onChange={(event) => {
                  setSortBy(event.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm"
                aria-label="Sort claims by"
              >
                <option value="created_at">Date created</option>
                <option value="claim_number">Claim number</option>
                <option value="payer_name">Payer</option>
                <option value="billed_amount">Billed amount</option>
                <option value="status">Status</option>
              </select>
              <select
                value={sortOrder}
                onChange={(event) => {
                  setSortOrder(event.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm"
                aria-label="Sort order"
              >
                <option value="desc">Descending</option>
                <option value="asc">Ascending</option>
              </select>
              <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm">
                <input
                  type="checkbox"
                  checked={includeArchived}
                  onChange={(event) => {
                    setIncludeArchived(event.target.checked);
                    setPage(1);
                    setSelected(null);
                    setHistory(null);
                  }}
                />
                Include archived
              </label>
            </div>
          </div>

          <div className="overflow-x-auto">''',
"sorting and archived filter controls"
)

# 10. Correct list counts and metric labels.
replace_once(
'''                {filteredClaims.length} matching records · {claims.length} total''',
'''                {total} matching records · page {page} of {Math.max(pages, 1)}''',
"server-side list count"
)

replace_once(
'''            { label: "Total claims", value: claims.length },
            { label: "Denied claims", value: deniedCount },
            { label: "Other claims", value: claims.length - deniedCount },
            { label: "Total billed", value: money(totalBilled) },''',
'''            { label: "Claims on this page", value: claims.length },
            { label: "Denied on this page", value: deniedCount },
            { label: "Other on this page", value: claims.length - deniedCount },
            { label: "Billed on this page", value: money(totalBilled) },''',
"accurate page metric labels"
)

# 11. Add pagination controls after table.
replace_once(
'''          </div>
        </section>

        {selected && (''',
'''          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-4">
            <p className="text-sm text-slate-500">
              {total === 0
                ? "No records"
                : `Showing ${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}`}
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={loading || page <= 1}
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={loading || page >= pages}
                onClick={() => setPage((current) => Math.min(pages, current + 1))}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </section>

        {selected && (''',
"pagination footer"
)

# 12. Show only valid status transitions.
replace_once(
'''                  {STATUSES.map((item) => (
                    <option key={item} value={item}>{prettyStatus(item)}</option>
                  ))}
                  {!STATUSES.includes(selected.status || "") && selected.status && (
                    <option value={selected.status}>{prettyStatus(selected.status)}</option>
                  )}''',
'''                  <option value={selected.status || "new"}>
                    {prettyStatus(selected.status)}
                  </option>
                  {(TRANSITIONS[selected.status || "new"] || []).map((item) => (
                    <option key={item} value={item}>{prettyStatus(item)}</option>
                  ))}''',
"valid status transitions"
)

# 13. Add archive/restore actions in claim workspace.
replace_once(
'''                  <button
                    onClick={startEdit}
                    className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50"
                  >
                    Edit claim
                  </button>
                  <button
                    onClick={() => {''',
'''                  {!selected.archived_at && (
                    <>
                      <button
                        onClick={startEdit}
                        className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50"
                      >
                        Edit claim
                      </button>
                      <button
                        onClick={() => void archiveClaim()}
                        disabled={Boolean(working)}
                        className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                      >
                        {working === "archive" ? "Archiving..." : "Archive claim"}
                      </button>
                    </>
                  )}
                  {Boolean(selected.archived_at) && (
                    <button
                      onClick={() => void restoreClaim()}
                      disabled={Boolean(working)}
                      className="rounded-lg bg-teal-600 px-3 py-2 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
                    >
                      {working === "restore" ? "Restoring..." : "Restore claim"}
                    </button>
                  )}
                  <button
                    onClick={() => {''',
"archive and restore workspace buttons"
)

# 14. Add archived timestamp to claim details.
replace_once(
'''                  ["Created", dateLabel(selected.created_at)],''',
'''                  ["Created", dateLabel(selected.created_at)],
                  ["Archived", dateLabel(selected.archived_at || undefined)],''',
"archived timestamp display"
)

# 15. Add history panel before claim form.
replace_once(
'''            {formOpen && (''',
'''            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:p-7">
              <h3 className="text-lg font-bold">Claim history and audit trail</h3>
              <p className="mt-1 text-sm text-slate-500">
                Recorded status transitions and claim-management events.
              </p>

              {!history ? (
                <p className="mt-4 text-sm text-slate-400">History is not loaded.</p>
              ) : (
                <div className="mt-5 grid gap-6 lg:grid-cols-2">
                  <div>
                    <h4 className="mb-3 font-semibold">Status history</h4>
                    {history.status_history.length === 0 ? (
                      <p className="text-sm text-slate-400">No status history.</p>
                    ) : (
                      <ul className="space-y-3">
                        {history.status_history.map((item) => (
                          <li key={item.id} className="rounded-lg bg-slate-50 p-3">
                            <p className="text-sm font-semibold">
                              {prettyStatus(item.old_status || "created")} → {prettyStatus(item.new_status)}
                            </p>
                            <p className="mt-1 text-xs text-slate-500">
                              {dateLabel(item.created_at)} · {display(item.actor_type)}
                            </p>
                            {item.reason && (
                              <p className="mt-2 text-sm text-slate-700">{item.reason}</p>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div>
                    <h4 className="mb-3 font-semibold">Audit events</h4>
                    {history.audit_events.length === 0 ? (
                      <p className="text-sm text-slate-400">No audit events.</p>
                    ) : (
                      <ul className="space-y-3">
                        {history.audit_events.map((item) => (
                          <li key={item.id} className="rounded-lg bg-slate-50 p-3">
                            <p className="text-sm font-semibold">{prettyStatus(item.event_type)}</p>
                            <p className="mt-1 text-xs text-slate-500">
                              {dateLabel(item.created_at)} · {display(item.actor_type)}
                            </p>
                            {item.changed_fields?.length ? (
                              <p className="mt-2 text-xs text-slate-600">
                                Fields: {item.changed_fields.join(", ")}
                              </p>
                            ) : null}
                            {item.reason && (
                              <p className="mt-2 text-sm text-slate-700">{item.reason}</p>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </div>

            {formOpen && (''',
"history panel"
)

if source == original:
    raise SystemExit("No changes were generated.")

path.write_text(source, encoding="utf-8")
print("Frontend claims page patch applied.")
