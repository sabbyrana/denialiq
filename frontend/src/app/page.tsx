"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import "./dashboard.css";

type Claim = Record<string, unknown>;

type ApiResponse = {
  items?: Claim[];
  claims?: Claim[];
  total?: number;
  pages?: number;
};

const API = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

function value(item: Claim, ...keys: string[]): string {
  for (const key of keys) {
    const v = item[key];
    if (v !== null && v !== undefined && String(v).trim() !== "") return String(v);
  }
  return "—";
}

function money(input: unknown): string {
  const n = Number(String(input ?? 0).replace(/[$,]/g, ""));
  if (!Number.isFinite(n)) return "$0";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const paths: Record<string, string> = {
    grid: "M3 3h7v7H3z M14 3h7v7h-7z M14 14h7v7h-7z M3 14h7v7H3z",
    claims: "M7 3h10l4 4v14H3V3z M7 3v5h10V3 M7 13h10 M7 17h7",
    shield: "M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M9 12l2 2 4-4",
    appeal: "M4 4h16v16H4z M8 9h8 M8 13h8 M8 17h5",
    bot: "M12 8V4 M8 4h8 M4 10h16v10H4z M8 14h.01 M16 14h.01 M9 17h6",
    chart: "M3 3v18h18 M7 14l4-4 4 3 6-8",
    folder: "M3 6h7l2 2h9v11H3z",
    settings: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-1.7 2.9-.2-.1a1.7 1.7 0 0 0-1.8-.1 1.7 1.7 0 0 0-.9 1.5v.2h-3.4v-.2a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.8.1l-.2.1-1.7-2.9.1-.1A1.7 1.7 0 0 0 7.5 15a1.7 1.7 0 0 0-1.5-1H5.8v-3.4H6a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.1-1.8l-.1-.2L9 4.7l.2.1a1.7 1.7 0 0 0 1.8.1 1.7 1.7 0 0 0 .9-1.5v-.2h3.4v.2a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.1l.2-.1 1.7 2.9-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.2V14h-.2a1.7 1.7 0 0 0-1.7 1z",
    search: "M11 19a8 8 0 1 1 0-16 8 8 0 0 1 0 16z M21 21l-4.4-4.4",
    bell: "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9 M10 21h4",
    refresh: "M20 7v5h-5 M4 17v-5h5 M5.6 9A7 7 0 0 1 18 6l2 6 M4 12l2 6a7 7 0 0 0 12.4-3",
    arrow: "M7 17 17 7 M7 7h10v10",
    clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2",
    dollar: "M12 2v20 M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6",
    menu: "M4 6h16 M4 12h16 M4 18h16",
    check: "m5 12 4 4L19 6",
    alert: "M12 9v4 M12 17h.01 M10.3 3.9 2.5 18a2 2 0 0 0 1.7 3h15.6a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  };

  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name] || paths.grid} />
    </svg>
  );
}

function Status({ status }: { status: string }) {
  const s = status.toLowerCase();
  const cls =
    /denied|rejected|failed/.test(s) ? "danger" :
    /resolved|approved|closed|submitted/.test(s) ? "success" :
    /review|pending|draft|new|progress/.test(s) ? "warning" : "neutral";

  return (
    <span className={`di-status ${cls}`}>
      <span />
      {status.replace(/_/g, " ")}
    </span>
  );
}

const navigation = [
  { label: "Overview", href: "/", icon: "grid" },
  { label: "Claims", href: "/claims", icon: "claims" },
  { label: "Denials", href: "/denials", icon: "shield" },
  { label: "Appeals", href: "/appeals", icon: "appeal" },
  { label: "AI Agents", href: "/agents", icon: "bot" },
  { label: "Analytics", href: "/analytics", icon: "chart" },
  { label: "Documents", href: "/documents", icon: "folder" },
  { label: "Settings", href: "/settings", icon: "settings" },
];

export default function Dashboard() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [total, setTotal] = useState(0);
  const [query, setQuery] = useState("");
  const [health, setHealth] = useState<"checking" | "online" | "offline">("checking");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const healthRequest = fetch(`${API}/health`, { cache: "no-store" })
        .then((r) => r.ok)
        .catch(() => false);

      const firstResponse = await fetch(`${API}/claims/?page=1&page_size=100`, {
        cache: "no-store",
      });

      if (!firstResponse.ok) {
        throw new Error(`Claims API returned HTTP ${firstResponse.status}`);
      }

      const firstData = await firstResponse.json() as ApiResponse | Claim[];
      const firstItems = Array.isArray(firstData)
        ? firstData
        : firstData.items || firstData.claims || [];

      const pages = Array.isArray(firstData) ? 1 : Math.max(1, Number(firstData.pages || 1));
      const allItems = [...firstItems];

      for (let page = 2; page <= Math.min(pages, 50); page++) {
        const response = await fetch(`${API}/claims/?page=${page}&page_size=100`, {
          cache: "no-store",
        });
        if (!response.ok) break;
        const data = await response.json() as ApiResponse;
        allItems.push(...(data.items || data.claims || []));
      }

      setClaims(allItems);
      setTotal(Array.isArray(firstData) ? allItems.length : Number(firstData.total ?? allItems.length));
      setHealth(await healthRequest ? "online" : "offline");
      setLastUpdated(new Date());
    } catch (e) {
      setHealth("offline");
      setError(e instanceof Error ? e.message : "Unable to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const filteredClaims = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return claims;
    return claims.filter((c) =>
      [
        value(c, "claim_number", "claimNumber"),
        value(c, "payer_name", "payer"),
        value(c, "denial_code", "denialCode"),
        value(c, "denial_reason", "denialReason"),
        value(c, "status"),
      ].some((v) => v.toLowerCase().includes(q))
    );
  }, [claims, query]);

  const denied = claims.filter((c) => /denied|rejected/.test(value(c, "status").toLowerCase())).length;
  const review = claims.filter((c) => /pending|review|draft|new|progress/.test(value(c, "status").toLowerCase())).length;
  const billed = claims.reduce((sum, c) => {
    const n = Number(String(c.billed_amount ?? 0).replace(/[$,]/g, ""));
    return sum + (Number.isFinite(n) ? n : 0);
  }, 0);

  const denialCodes = useMemo(() => {
    const counts: Record<string, number> = {};
    claims.forEach((c) => {
      const code = value(c, "denial_code", "denialCode");
      if (code !== "—") counts[code] = (counts[code] || 0) + 1;
    });
    return Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 5);
  }, [claims]);

  const maxCodeCount = Math.max(1, ...denialCodes.map((x) => x[1]));
  const recentClaims = [...filteredClaims].slice(0, 7);

  return (
    <div className="di-shell">
      <aside className="di-sidebar">
        <Link href="/" className="di-brand">
          <span className="di-brand-icon"><Icon name="shield" size={22} /></span>
          <span><strong>DenialIQ</strong><small>HEALTHCARE INTELLIGENCE</small></span>
        </Link>

        <div className="di-nav-label">WORKSPACE</div>
        <nav className="di-nav">
          {navigation.slice(0, 6).map((item) => (
            <Link key={item.href} href={item.href}
              className={`di-nav-item ${item.href === "/" ? "active" : ""}`}>
              <Icon name={item.icon} />
              <span>{item.label}</span>
              {item.href === "/" && <span className="di-nav-active" />}
            </Link>
          ))}
        </nav>

        <div className="di-nav-label di-nav-secondary">MANAGEMENT</div>
        <nav className="di-nav">
          {navigation.slice(6).map((item) => (
            <Link key={item.href} href={item.href} className="di-nav-item">
              <Icon name={item.icon} />
              <span>{item.label}</span>
            </Link>
          ))}
        </nav>

        <div className="di-sidebar-bottom">
          <div className="di-ai-mini">
            <span className="di-ai-mini-icon"><Icon name="bot" size={17} /></span>
            <strong>AI-powered workflow</strong>
            <p>Intelligent assistance with human oversight at every critical step.</p>
            <Link href="/agents">Explore AI agents <Icon name="arrow" size={13} /></Link>
          </div>
          <div className="di-profile">
            <div className="di-avatar">D</div>
            <div><strong>Administrator</strong><span>Workspace account</span></div>
            <span className="di-profile-more">•••</span>
          </div>
        </div>
      </aside>

      <main className="di-main">
        <header className="di-topbar">
          <div className="di-breadcrumb"><span>Workspace</span><b>/</b><strong>Overview</strong></div>
          <div className="di-top-actions">
            <div className={`di-connection ${health}`}>
              <span />{health === "online" ? "System connected" : health === "offline" ? "Connection issue" : "Checking system"}
            </div>
            <button className="di-icon-button" aria-label="Notifications" title="Notifications">
              <Icon name="bell" />
              <i />
            </button>
            <div className="di-top-avatar">D</div>
          </div>
        </header>

        <div className="di-content">
          <section className="di-heading">
            <div>
              <div className="di-eyebrow">CLAIMS INTELLIGENCE</div>
              <h1>Good morning.</h1>
              <p>Here&apos;s what&apos;s happening across your claims operations.</p>
            </div>
            <button className="di-refresh" onClick={() => void loadDashboard()} disabled={loading}>
              <Icon name="refresh" size={16} />
              {loading ? "Refreshing..." : "Refresh data"}
            </button>
          </section>

          {error && (
            <div className="di-error">
              <Icon name="alert" size={17} />
              <div><strong>Unable to load live claim data</strong><span>{error}. Check that your backend is running at {API}.</span></div>
              <button onClick={() => void loadDashboard()}>Retry</button>
            </div>
          )}

          <section className="di-kpis">
            <article className="di-kpi">
              <div className="di-kpi-top"><span>Total claims</span><span className="di-kpi-icon blue"><Icon name="claims" /></span></div>
              <strong>{loading ? "—" : total.toLocaleString("en-US")}</strong>
              <small>Claims in your records</small>
            </article>
            <article className="di-kpi">
              <div className="di-kpi-top"><span>Denied claims</span><span className="di-kpi-icon rose"><Icon name="shield" /></span></div>
              <strong>{loading ? "—" : denied.toLocaleString("en-US")}</strong>
              <small>Require attention</small>
            </article>
            <article className="di-kpi">
              <div className="di-kpi-top"><span>In workflow</span><span className="di-kpi-icon amber"><Icon name="clock" /></span></div>
              <strong>{loading ? "—" : review.toLocaleString("en-US")}</strong>
              <small>Pending or under review</small>
            </article>
            <article className="di-kpi">
              <div className="di-kpi-top"><span>Total billed</span><span className="di-kpi-icon teal"><Icon name="dollar" /></span></div>
              <strong>{loading ? "—" : money(billed)}</strong>
              <small>Loaded claim records</small>
            </article>
          </section>

          <section className="di-dashboard-grid">
            <div className="di-primary">
              <article className="di-panel">
                <div className="di-panel-heading">
                  <div><span className="di-section-label">PORTFOLIO INSIGHTS</span><h2>Claims overview</h2><p>Denial code distribution across loaded claims</p></div>
                  <Link href="/analytics" className="di-text-link">View analytics <Icon name="arrow" size={13} /></Link>
                </div>
                {denialCodes.length ? (
                  <div className="di-code-chart">
                    {denialCodes.map(([code, count]) => (
                      <div className="di-code-row" key={code}>
                        <strong>{code}</strong>
                        <div className="di-track"><span style={{ width: `${(count / maxCodeCount) * 100}%` }} /></div>
                        <b>{count}</b>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="di-chart-empty">{loading ? "Loading claim analytics..." : "No denial codes available in the loaded claim records yet."}</div>
                )}
                <div className="di-panel-foot"><span>Based on available claim records</span><span>{denialCodes.length} denial codes</span></div>
              </article>

              <article className="di-panel di-table-panel">
                <div className="di-panel-heading">
                  <div><span className="di-section-label">CLAIM MANAGEMENT</span><h2>Recent claims</h2><p>Search and review your latest claim records</p></div>
                  <Link href="/claims" className="di-text-link">All claims <Icon name="arrow" size={13} /></Link>
                </div>
                <div className="di-table-tools">
                  <label className="di-search">
                    <Icon name="search" size={16} />
                    <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search claim, payer, code or status..." />
                    {query && <button onClick={() => setQuery("")} aria-label="Clear search">×</button>}
                  </label>
                  <Link href="/claims" className="di-add-claim">Manage claims <Icon name="arrow" size={13} /></Link>
                </div>
                <div className="di-table-wrap">
                  <table className="di-table">
                    <thead><tr><th>CLAIM</th><th>PAYER</th><th>DENIAL CODE</th><th>AMOUNT</th><th>STATUS</th></tr></thead>
                    <tbody>
                      {recentClaims.map((claim, i) => {
                        const claimNo = value(claim, "claim_number", "claimNumber");
                        return (
                          <tr key={`${claimNo}-${i}`}>
                            <td><strong>{claimNo}</strong><small>{value(claim, "patient_reference", "patientReference")}</small></td>
                            <td>{value(claim, "payer_name", "payer")}</td>
                            <td>{value(claim, "denial_code", "denialCode") === "—" ? <span className="di-muted">—</span> : <span className="di-code">{value(claim, "denial_code", "denialCode")}</span>}</td>
                            <td className="di-amount">{money(claim.billed_amount)}</td>
                            <td><Status status={value(claim, "status")} /></td>
                          </tr>
                        );
                      })}
                      {!loading && recentClaims.length === 0 && (
                        <tr><td colSpan={5} className="di-empty">{query ? "No claims match your search." : "No claims found. Your claims will appear here when available."}</td></tr>
                      )}
                      {loading && <tr><td colSpan={5} className="di-empty">Loading claims...</td></tr>}
                    </tbody>
                  </table>
                </div>
                <div className="di-table-footer"><span>Showing {recentClaims.length} of {total.toLocaleString("en-US")} claims</span><Link href="/claims">Open claims workspace <Icon name="arrow" size={12} /></Link></div>
              </article>
            </div>

            <aside className="di-right">
              <article className="di-ai-panel">
                <div className="di-ai-heading">
                  <span className="di-ai-symbol"><Icon name="bot" size={20} /></span>
                  <span><small>INTELLIGENT ASSISTANCE</small><strong>AI Operations</strong></span>
                  <span className="di-ai-status">READY</span>
                </div>
                <p>AI-assisted claim analysis and denial workflows, with human review for important decisions.</p>
                <div className="di-ai-divider" />
                <div className="di-ai-feature"><span><Icon name="check" size={13} /></span>Denial investigation assistance</div>
                <div className="di-ai-feature"><span><Icon name="check" size={13} /></span>Appeal preparation support</div>
                <div className="di-ai-feature"><span><Icon name="check" size={13} /></span>Evidence and document review</div>
                <Link href="/agents" className="di-ai-link">Explore AI workspace <Icon name="arrow" size={13} /></Link>
                <div className="di-ai-note">AI-generated recommendations require appropriate human review before submission or other consequential action.</div>
              </article>

              <article className="di-panel di-system-panel">
                <div className="di-system-heading"><h2>System status</h2><span className={`di-system-pill ${health}`}>{health === "online" ? "Operational" : health === "offline" ? "Attention" : "Checking"}</span></div>
                <div className="di-system-row"><span>Backend API</span><strong className={health}>{health === "online" ? "Connected" : health === "offline" ? "Unavailable" : "Checking"}</strong></div>
                <div className="di-system-row"><span>Claims service</span><strong className={error ? "offline" : health}>{error ? "Unavailable" : health === "online" ? "Available" : "Checking"}</strong></div>
                <div className="di-system-row"><span>Last updated</span><strong>{lastUpdated ? lastUpdated.toLocaleTimeString() : "—"}</strong></div>
              </article>

              <article className="di-note-panel">
                <span className="di-note-icon"><Icon name="shield" size={17} /></span>
                <div><strong>Human oversight matters</strong><p>Keep clinical, billing and appeal decisions subject to authorized review.</p></div>
              </article>
            </aside>
          </section>

          <footer className="di-footer"><span>© {new Date().getFullYear()} DenialIQ</span><span>Healthcare claims intelligence <i /> {health === "online" ? "Connected to live API" : "API connection not confirmed"}</span></footer>
        </div>
      </main>
    </div>
  );
}
