import { h, render } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import htm from "htm";
import { fetchJson, fmtBytes, fmtDate } from "./api.js";
import {
  AppShell,
  Badge,
  Card,
  CopyButton,
  DataTable,
  EmptyState,
  KpiCard,
  PageHeader,
  SearchInput,
  Tabs,
  Toolbar,
} from "./components.js";
import { IconChevronRight, IconSessions } from "./icons.js";
import { TimelineTab } from "./timeline.js";
import { AnalyticsTab } from "./analytics.js";
import { FilesTab, WarningsTab } from "./aux_tabs.js";

const html = htm.bind(h);

function parseHash() {
  const raw = (window.location.hash || "#/").replace(/^#/, "");
  const [pathPart, queryPart] = raw.split("?");
  const parts = pathPart.split("/").filter(Boolean);
  const params = new URLSearchParams(queryPart || "");
  if (parts[0] === "about") {
    return { page: "about", sessionId: null, tab: "timeline", stepSeq: null };
  }
  if (parts[0] === "sessions" && parts[1]) {
    return {
      page: "session",
      sessionId: parts[1],
      tab: parts[2] || "timeline",
      stepSeq: params.has("step") ? Number(params.get("step")) : null,
    };
  }
  return { page: "list", sessionId: null, tab: "timeline", stepSeq: null };
}

function shortId(id) {
  if (!id) return "-";
  return id.length > 22 ? `${id.slice(0, 12)}…${id.slice(-6)}` : id;
}

const DEMO_TITLES = {
  "demo-session": "Widget input validation",
  "invoice-export-refactor": "Invoice CSV export refactor",
  "auth-migration": "Auth token helper migration",
  "billing-sync-worker": "Billing worker backoff sync",
  "flaky-tests-hunt": "Flaky scheduler test hunt",
};

const VARIANT_LABELS = {
  "antigravity": "Antigravity",
  "antigravity-ide": "Antigravity IDE",
  "antigravity-cli": "Antigravity CLI",
};

function humanVariant(variant, label) {
  if (variant === "explicit") {
    return DEMO_TITLES[label] ? "Demo" : "Custom path";
  }
  return VARIANT_LABELS[variant] || variant;
}

function humanFormat(s) {
  const hint = s.stats && s.stats.format_version_hint;
  if (hint) return hint;
  return s.has_full_transcript ? "Full transcript" : "Short transcript";
}

function AboutView({ version }) {
  return html`
    <div class="section-stack">
      <${PageHeader}
        title="About agent-trace"
        badges=${html`<${Badge} tone="ok">v${version || "0.1.0"}<//>`}
        subtitle="Local-first, read-only viewer and analyzer for AI coding-agent session transcripts."
        actions=${html`<img src="/static/logo-64.png" alt="agent-trace logo" width="40" height="40" style="border-radius:6px;" />`}
      />
      <div class="analytics-grid">
        <${Card} title="Privacy & Security">
          <p style="margin-top:0;">
            Every transcript is parsed and displayed locally on <span class="mono">127.0.0.1</span>.
            No data leaves your machine, no external CDNs or fonts are loaded, and no write endpoints exist.
          </p>
          <ul class="muted small" style="margin:0;padding-left:18px;">
            <li>Strict Host header validation (DNS-rebinding protection)</li>
            <li>Opaque session IDs (no arbitrary filesystem paths in URLs)</li>
            <li>Home directory paths redacted to <span class="mono">&lt;HOME&gt;</span> by default</li>
            <li>Transcript text rendered as plain DOM text nodes only</li>
          </ul>
        <//>
        <${Card} title="Exact vs [ESTIMATE]">
          <p style="margin-top:0;">
            Facts directly present in transcript JSONL (step counts, wall time, tool call counts,
            exit codes, raw tokens) are shown verbatim.
          </p>
          <p class="muted small" style="margin-bottom:0;">
            Derived heuristics (<span class="mono">active_time</span>, slowest steps, loop detectors,
            <span class="mono">context_size = input_tokens + cache_read_tokens</span>, compaction drops,
            cost from user pricing) are always tagged <${Badge} tone="est">ESTIMATE<//> with tooltips.
          </p>
        <//>
      </div>
    </div>
  `;
}

function SessionsList() {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [variant, setVariant] = useState("all");
  const [sortKey, setSortKey] = useState("mtime");
  const [sortDir, setSortDir] = useState("desc");
  const searchRef = useRef(null);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    fetchJson("/api/v1/sessions")
      .then((data) => {
        if (!alive) return;
        const list = data.sessions || [];
        setSessions(list);
        setError(null);
        // Refresh once after background warming fills exact stats for small sessions
        if (list.some((s) => !s.stats && s.size <= 262144)) {
          setTimeout(() => {
            if (!alive) return;
            fetchJson("/api/v1/sessions")
              .then((d2) => {
                if (alive && d2 && d2.sessions) setSessions(d2.sessions);
              })
              .catch(() => {});
          }, 550);
        }
      })
      .catch((err) => {
        if (alive) setError(err.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const variants = useMemo(() => {
    const s = new Set(sessions.map((x) => x.variant));
    return ["all", ...Array.from(s).sort()];
  }, [sessions]);

  const onSort = (key) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir(key === "label" || key === "variant" ? "asc" : "desc");
    }
  };

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = sessions.filter((s) => {
      if (variant !== "all" && s.variant !== variant) return false;
      if (q && !`${s.id} ${s.label} ${s.variant}`.toLowerCase().includes(q)) return false;
      return true;
    });
    const mul = sortDir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      if (sortKey === "size") return ((a.size || 0) - (b.size || 0)) * mul;
      if (sortKey === "label") return a.label.localeCompare(b.label) * mul;
      if (sortKey === "variant") return a.variant.localeCompare(b.variant) * mul;
      if (sortKey === "steps") {
        return (((a.stats && a.stats.total_steps) || 0) - ((b.stats && b.stats.total_steps) || 0)) * mul;
      }
      if (sortKey === "warnings") {
        return (((a.stats && a.stats.warning_count) || 0) - ((b.stats && b.stats.warning_count) || 0)) * mul;
      }
      return ((a.mtime || 0) - (b.mtime || 0)) * mul;
    });
    return list;
  }, [sessions, search, variant, sortKey, sortDir]);

  const totalBytes = useMemo(
    () => sessions.reduce((acc, s) => acc + (s.size || 0), 0),
    [sessions]
  );
  const newestMtime = useMemo(
    () => sessions.reduce((mx, s) => Math.max(mx, s.mtime || 0), 0),
    [sessions]
  );

  const columns = [
    {
      key: "label",
      label: "Session",
      sortable: true,
      render: (s) => {
        const displayTitle = DEMO_TITLES[s.label] || shortId(s.label);
        return html`
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <div style="min-width:0;">
              <div style="font-weight:600;color:var(--text);" class="truncate">${displayTitle}</div>
              <div class="mono muted" style="font-size:11px;display:flex;align-items:center;gap:4px;">
                <span title=${s.label}>${s.label}</span>
                <${CopyButton} text=${s.label} label="Copy session id" />
              </div>
            </div>
          </div>
        `;
      },
    },
    {
      key: "variant",
      label: "Source",
      sortable: true,
      render: (s) => html`
        <${Badge} tone="info" title=${`Raw variant: ${s.variant}`}>
          ${humanVariant(s.variant, s.label)}
        <//>
      `,
    },
    {
      key: "format",
      label: "Format",
      render: (s) => {
        const label = humanFormat(s);
        const tone = s.stats && s.stats.format_version_hint ? "accent" : "neutral";
        return html`<${Badge} tone=${tone} title=${s.has_full_transcript ? "Uses transcript_full.jsonl" : "Fallback to truncated transcript.jsonl"}>${label}<//>`;
      },
    },
    {
      key: "mtime",
      label: "Updated (UTC)",
      sortable: true,
      render: (s) => html`<span class="mono num muted">${fmtDate(s.mtime)}</span>`,
    },
    {
      key: "size",
      label: "Size",
      align: "right",
      sortable: true,
      render: (s) => html`<span class="mono num">${fmtBytes(s.size)}</span>`,
    },
    {
      key: "steps",
      label: "Steps",
      align: "right",
      sortable: true,
      render: (s) => {
        if (s.stats) return html`<span class="num">${s.stats.total_steps}</span>`;
        if (s.estimated_steps != null) {
          return html`<span class="num muted" title="Estimated line count (not yet parsed)">~${s.estimated_steps}</span>`;
        }
        return html`<span class="muted" title="Too large for automatic preview count">n/a</span>`;
      },
    },
    {
      key: "warnings",
      label: "Warnings",
      align: "right",
      sortable: true,
      render: (s) => {
        if (!s.stats) {
          return html`<span class="muted" title="Open session to compute exact warning count">—</span>`;
        }
        const w = s.stats.warning_count;
        return w > 0
          ? html`<${Badge} tone="warn">${w}<//>`
          : html`<${Badge} tone="ok">0<//>`;
      },
    },
    {
      key: "status",
      label: "Status",
      render: (s) => html`
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
          <span class="small">
            <span class=${`status-dot ${s.has_full_transcript ? "ok" : "warn"}`}></span>
            ${s.has_full_transcript ? "Ready" : "Short log"}
          </span>
          <span class="row-open-hint">Open <${IconChevronRight} size=${12} /></span>
        </div>
      `,
    },
  ];

  return html`
    <div>
      <${PageHeader}
        title="Sessions"
        badges=${html`<${Badge}>${filtered.length}<//>`}
        subtitle="Metadata-only discovery — transcripts are parsed on demand."
      />

      <div class="kpi-grid">
        <${KpiCard}
          label="Sessions"
          value=${sessions.length}
          sub=${`${filtered.length} matching filter`}
        />
        <${KpiCard}
          label="Total size"
          value=${fmtBytes(totalBytes)}
          sub="Across discovered transcripts"
        />
        <${KpiCard}
          label="Last activity"
          value=${newestMtime ? fmtDate(newestMtime).slice(0, 10) : "—"}
          sub=${newestMtime ? `${fmtDate(newestMtime).slice(11)} UTC` : "No sessions found"}
        />
      </div>

      ${error && html`<div class="alert alert-danger">${error}</div>`}

      <${Card} flush=${true}>
        <${Toolbar}>
          <${SearchInput}
            inputRef=${searchRef}
            value=${search}
            onInput=${setSearch}
            placeholder="Filter by session id… (/)"
          />
          <select
            class="select"
            aria-label="Filter by variant"
            value=${variant}
            onChange=${(e) => setVariant(e.currentTarget.value)}
          >
            ${variants.map((v) => html`<option value=${v}>${v === "all" ? "All variants" : v}</option>`)}
          </select>
          <div class="toolbar-spacer"></div>
          <span class="small muted num">${filtered.length} of ${sessions.length} shown</span>
        <//>

        ${loading
          ? html`<div class="empty-state">Loading sessions…</div>`
          : sessions.length === 0
            ? html`
                <${EmptyState}
                  icon=${html`<${IconSessions} size=${28} class="muted" />`}
                  title="No Antigravity sessions found"
                >
                  <p class="small">
                    Searched default roots: <span class="mono">~/.gemini/antigravity</span>,
                    <span class="mono"> ~/.gemini/antigravity-ide</span>,
                    <span class="mono"> ~/.gemini/antigravity-cli</span>.
                  </p>
                  <p class="small">
                    Run <span class="mono">agent-trace serve --demo</span> to explore the bundled
                    synthetic session, or pass <span class="mono">--root PATH</span> /
                    <span class="mono"> --session-path PATH</span>.
                  </p>
                <//>
              `
            : html`
                <${DataTable}
                  columns=${columns}
                  rows=${filtered.map((s) => ({ ...s, _key: s.id }))}
                  sortKey=${sortKey}
                  sortDir=${sortDir}
                  onSort=${onSort}
                  onRowClick=${(s) => {
                    window.location.hash = `#/sessions/${s.id}/timeline`;
                  }}
                  empty=${html`<${EmptyState} title="No sessions match your filter." />`}
                />
              `}
      <//>
    </div>
  `;
}

function SessionView({ sessionId, tab, initialStepSeq }) {
  const [meta, setMeta] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setMeta(null);
    setAnalysis(null);
    setError(null);
    Promise.all([
      fetchJson(`/api/v1/sessions/${sessionId}`),
      fetchJson(`/api/v1/sessions/${sessionId}/analysis`),
    ])
      .then(([m, a]) => {
        setMeta(m);
        setAnalysis(a);
      })
      .catch((err) => setError(err.message));
  }, [sessionId]);

  const jumpToStep = (seq) => {
    window.location.hash = `#/sessions/${sessionId}/timeline?step=${seq}`;
  };

  const setTab = (nextTab) => {
    window.location.hash = `#/sessions/${sessionId}/${nextTab}`;
  };

  const warningTotal = meta
    ? Object.values(meta.warnings_by_code || {}).reduce((acc, v) => acc + v, 0)
    : 0;
  const tl = analysis ? analysis.timeline : null;
  const tools = analysis ? analysis.tools : null;
  const tok = analysis ? analysis.tokens : null;
  const failTotal = tools
    ? tools.error_step_count + tools.by_tool.reduce((acc, t) => acc + t.failures, 0)
    : 0;

  return html`
    <div>
      <${PageHeader}
        breadcrumb=${[
          { label: "Sessions", href: "#/" },
          { label: meta ? (DEMO_TITLES[meta.label] || shortId(meta.label)) : shortId(sessionId) },
        ]}
        title=${meta ? (DEMO_TITLES[meta.label] || meta.label) : sessionId}
        badges=${meta && html`
          <${Badge} tone="info" title=${`Raw variant: ${meta.variant}`}>${humanVariant(meta.variant, meta.label)}<//>
          ${meta.format_version_hint && html`<${Badge} tone="accent">${meta.format_version_hint}<//>`}
          ${warningTotal > 0 && html`<${Badge} tone="warn">${warningTotal} warnings<//>`}
        `}
        subtitle=${meta && html`
          <span class="mono">${meta.label}</span>
          <span>·</span>
          <span class="mono">${meta.started_at || "—"}</span>
          <span>→</span>
          <span class="mono">${meta.ended_at || "—"}</span>
          <span>·</span>
          <span>${meta.artifacts.length} artifact(s)</span>
          <span>·</span>
          <span>${meta.background_tasks.length} background task(s)</span>
        `}
        actions=${meta && html`<${CopyButton} text=${meta.label} label="Copy session id" />`}
      />

      ${error && html`<div class="alert alert-danger">${error}</div>`}

      ${!meta || !analysis
        ? html`<${Card}><div class="empty-state">Loading session data…</div><//>`
        : html`
            <div>
              <div class="kpi-grid">
                <${KpiCard}
                  label="Steps"
                  value=${meta.total_steps}
                  sub=${`${analysis.files.unique_files} unique files touched`}
                />
                <${KpiCard}
                  label="Wall time"
                  value=${tl.wall_time_seconds != null ? `${tl.wall_time_seconds}s` : "—"}
                  sub="1s precision"
                  tooltip="max(created_at) - min(created_at) across timestamped steps. Includes idle gaps."
                />
                <${KpiCard}
                  label="Active time"
                  value=${`${tl.active_time_seconds}s`}
                  sub=${`${tl.idle_gap_count} idle gap(s)`}
                  estimate=${true}
                  tooltip="Sum of non-negative step-to-step deltas <= idle_threshold_seconds (default 300s)."
                />
                <${KpiCard}
                  label="Tool calls"
                  value=${tools.total_calls}
                  sub=${`${tools.multi_call_turn_count} parallel turn(s)`}
                />
                <${KpiCard}
                  label="Failures"
                  value=${failTotal}
                  sub=${`${tools.error_step_count} error step(s)`}
                />
                <${KpiCard}
                  label="Tokens (raw)"
                  value=${tok.available ? `${(tok.total_input_tokens + tok.total_output_tokens).toLocaleString()}` : "N/A"}
                  sub=${tok.available ? `${tok.total_cache_read_tokens.toLocaleString()} cache_read` : "not available in this format"}
                  tooltip=${tok.available ? "Raw input_tokens + output_tokens from dec-style PLANNER_RESPONSE records." : "Token counters are absent in jul/aug transcript formats."}
                />
              </div>

              <${Tabs}
                active=${tab}
                onChange=${setTab}
                items=${[
                  { id: "timeline", label: "Timeline", count: meta.total_steps },
                  { id: "analytics", label: "Analytics", count: analysis.loops.length || null },
                  { id: "files", label: "Files", count: analysis.files.unique_files },
                  { id: "warnings", label: "Warnings", count: warningTotal },
                ]}
              />

              ${tab === "timeline"
                ? html`<${TimelineTab} sessionId=${sessionId} totalSteps=${meta.total_steps} initialStepSeq=${initialStepSeq} analysis=${analysis} />`
                : tab === "analytics"
                  ? html`<${AnalyticsTab} analysis=${analysis} onJumpStep=${jumpToStep} />`
                  : tab === "files"
                    ? html`<${FilesTab} files=${analysis.files} onJumpStep=${jumpToStep} />`
                    : html`<${WarningsTab} warnings=${meta.warnings} warningsByCode=${meta.warnings_by_code} onJumpStep=${jumpToStep} />`}
            </div>
          `}
    </div>
  `;
}

function App() {
  const [route, setRoute] = useState(parseHash);
  const [version, setVersion] = useState("");
  const [collapsed, setCollapsed] = useState(() => window.innerWidth <= 820);

  useEffect(() => {
    const onHash = () => setRoute(parseHash());
    window.addEventListener("hashchange", onHash);
    fetchJson("/api/v1/health")
      .then((d) => setVersion(d.version || ""))
      .catch(() => {});
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const activeNav = route.page === "about" ? "about" : "sessions";

  return html`
    <${AppShell}
      activeNav=${activeNav}
      version=${version}
      collapsed=${collapsed}
      onToggleSidebar=${() => setCollapsed((c) => !c)}
    >
      ${route.page === "list"
        ? html`<${SessionsList} />`
        : route.page === "about"
          ? html`<${AboutView} version=${version} />`
          : html`<${SessionView} sessionId=${route.sessionId} tab=${route.tab} initialStepSeq=${route.stepSeq} />`}
    <//>
  `;
}

render(html`<${App} />`, document.getElementById("app"));
