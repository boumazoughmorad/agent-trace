import { h, render } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import htm from "htm";
import { fetchJson, fmtBytes, fmtDate } from "./api.js";
import { TimelineTab } from "./timeline.js";
import { AnalyticsTab } from "./analytics.js";
import { FilesTab, WarningsTab } from "./aux_tabs.js";

const html = htm.bind(h);

function parseHash() {
  const raw = (window.location.hash || "#/").replace(/^#/, "");
  const [pathPart, queryPart] = raw.split("?");
  const parts = pathPart.split("/").filter(Boolean);
  const params = new URLSearchParams(queryPart || "");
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

function SessionsList() {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [variant, setVariant] = useState("all");
  const [sortBy, setSortBy] = useState("mtime");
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
    setLoading(true);
    fetchJson("/api/v1/sessions")
      .then((data) => {
        setSessions(data.sessions || []);
        setError(null);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const variants = useMemo(() => {
    const s = new Set(sessions.map((x) => x.variant));
    return ["all", ...Array.from(s).sort()];
  }, [sessions]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = sessions.filter((s) => {
      if (variant !== "all" && s.variant !== variant) return false;
      if (q && !`${s.id} ${s.label} ${s.variant}`.toLowerCase().includes(q)) return false;
      return true;
    });
    list.sort((a, b) => {
      if (sortBy === "size") return (b.size || 0) - (a.size || 0);
      if (sortBy === "label") return a.label.localeCompare(b.label);
      return (b.mtime || 0) - (a.mtime || 0);
    });
    return list;
  }, [sessions, search, variant, sortBy]);

  return html`
    <div class="card">
      <div class="controls">
        <input
          ref=${searchRef}
          type="search"
          placeholder="Search session id… (press /)"
          value=${search}
          onInput=${(e) => setSearch(e.currentTarget.value)}
        />
        <select value=${variant} onChange=${(e) => setVariant(e.currentTarget.value)}>
          ${variants.map((v) => html`<option value=${v}>${v === "all" ? "All variants" : v}</option>`)}
        </select>
        <select value=${sortBy} onChange=${(e) => setSortBy(e.currentTarget.value)}>
          <option value="mtime">Sort: newest</option>
          <option value="size">Sort: largest</option>
          <option value="label">Sort: id</option>
        </select>
        <span class="muted">${filtered.length} session(s)</span>
      </div>

      ${error && html`<div class="error-banner">${error}</div>`}
      ${loading
        ? html`<div class="empty-state">Loading sessions…</div>`
        : sessions.length === 0
          ? html`
              <div class="empty-state">
                <p><strong>No Antigravity sessions found.</strong></p>
                <p class="muted">
                  Searched default roots (<span class="mono">~/.gemini/antigravity</span>,
                  <span class="mono"> ~/.gemini/antigravity-ide</span>,
                  <span class="mono"> ~/.gemini/antigravity-cli</span>).
                </p>
                <p class="muted">
                  Try <span class="mono">agent-trace serve --demo</span>, or pass
                  <span class="mono"> --root PATH</span> / <span class="mono">--session-path PATH</span>.
                </p>
              </div>
            `
          : filtered.length === 0
            ? html`<div class="empty-state">No sessions match the current filter.</div>`
          : html`
              <table>
                <thead>
                  <tr>
                    <th>Session</th>
                    <th>Variant</th>
                    <th>Updated (UTC)</th>
                    <th>Size</th>
                    <th>Format Hint</th>
                    <th>Warnings</th>
                  </tr>
                </thead>
                <tbody>
                  ${filtered.map((s) => {
                    const st = s.stats;
                    return html`
                      <tr
                        class="clickable"
                        onClick=${() => {
                          window.location.hash = `#/sessions/${s.id}/timeline`;
                        }}
                      >
                        <td class="mono">${s.label}</td>
                        <td><span class="pill">${s.variant}</span></td>
                        <td class="mono muted">${fmtDate(s.mtime)}</td>
                        <td class="mono">${fmtBytes(s.size)}</td>
                        <td>
                          ${st && st.format_version_hint
                            ? html`<span class="pill pill-accent">${st.format_version_hint}</span>`
                            : html`<span class="muted">${s.has_full_transcript ? "full" : "short"}</span>`}
                        </td>
                        <td>
                          ${st
                            ? st.warning_count > 0
                              ? html`<span class="pill pill-est">${st.warning_count}</span>`
                              : html`<span class="pill pill-ok">0</span>`
                            : html`<span class="muted">-</span>`}
                        </td>
                      </tr>
                    `;
                  })}
                </tbody>
              </table>
            `}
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

  return html`
    <div>
      <div class="controls">
        <a href="#/">← Sessions</a>
        <span class="mono"><strong>${meta ? meta.label : sessionId}</strong></span>
        ${meta && html`<span class="pill">${meta.variant}</span>`}
        ${meta && meta.format_version_hint && html`<span class="pill pill-accent">${meta.format_version_hint}</span>`}
        ${meta && html`<span class="pill">${meta.total_steps} steps</span>`}
        ${warningTotal > 0 && html`<span class="pill pill-est">${warningTotal} warnings</span>`}
      </div>

      ${error && html`<div class="error-banner">${error}</div>`}

      <div class="tabs">
        ${["timeline", "analytics", "files", "warnings"].map(
          (t) => html`
            <button
              class=${`tab ${tab === t ? "active" : ""}`}
              onClick=${() => setTab(t)}
            >
              ${t[0].toUpperCase() + t.slice(1)}
            </button>
          `
        )}
      </div>

      ${!meta || !analysis
        ? html`<div class="card empty-state">Loading session data…</div>`
        : tab === "timeline"
          ? html`<${TimelineTab} sessionId=${sessionId} totalSteps=${meta.total_steps} initialStepSeq=${initialStepSeq} analysis=${analysis} />`
          : tab === "analytics"
            ? html`<${AnalyticsTab} analysis=${analysis} onJumpStep=${jumpToStep} />`
            : tab === "files"
              ? html`<${FilesTab} files=${analysis.files} onJumpStep=${jumpToStep} />`
              : html`<${WarningsTab} warnings=${meta.warnings} warningsByCode=${meta.warnings_by_code} onJumpStep=${jumpToStep} />`}
    </div>
  `;
}

function App() {
  const [route, setRoute] = useState(parseHash);
  const [version, setVersion] = useState("");
  useEffect(() => {
    const onHash = () => setRoute(parseHash());
    window.addEventListener("hashchange", onHash);
    fetchJson("/api/v1/health")
      .then((d) => setVersion(d.version || ""))
      .catch(() => {});
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return html`
    <div>
      <header class="topbar">
        <a href="#/" class="brand">
          <span>agent-trace</span>
        </a>
        <span class="pill pill-ok">100% local · read-only · redacted</span>
      </header>
      <main class="container">
        ${route.page === "list"
          ? html`<${SessionsList} />`
          : html`<${SessionView} sessionId=${route.sessionId} tab=${route.tab} initialStepSeq=${route.stepSeq} />`}
      </main>
      <footer class="container muted" style="text-align:center;font-size:12px;padding-top:0;">
        agent-trace ${version ? `v${version}` : ""} · local-only session viewer · no telemetry
      </footer>
    </div>
  `;
}

render(html`<${App} />`, document.getElementById("app"));
