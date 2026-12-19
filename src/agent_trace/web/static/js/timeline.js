import { h } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import htm from "htm";
import { fetchJson } from "./api.js";
import {
  Badge,
  Card,
  CopyButton,
  EmptyState,
  FilterChips,
  SearchInput,
  Toolbar,
} from "./components.js";
import { IconClose, KindIcon } from "./icons.js";

const html = htm.bind(h);
const ROW_H = 52;
const OVERSCAN = 8;
const PAGE_SIZE = 250;

const KIND_OPTIONS = [
  { value: "", label: "All" },
  { value: "user", label: "User" },
  { value: "assistant", label: "Assistant" },
  { value: "tool_result", label: "Tool" },
  { value: "checkpoint", label: "Checkpoint" },
  { value: "error", label: "Error" },
  { value: "system", label: "System" },
];

function kindTone(kind) {
  if (kind === "error") return "danger";
  if (kind === "checkpoint") return "warn";
  if (kind === "assistant") return "accent";
  if (kind === "user") return "info";
  return "neutral";
}

function StepDetail({ sessionId, seq, onClose }) {
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (seq == null) {
      setDetail(null);
      return;
    }
    setDetail(null);
    setError(null);
    fetchJson(`/api/v1/sessions/${sessionId}/steps/${seq}`)
      .then((d) => setDetail(d))
      .catch((err) => setError(err.message));
  }, [sessionId, seq]);

  if (seq == null) {
    return html`
      <aside class="detail-pane closed">
        <${EmptyState} title="Select a step">
          <span class="small">Click any row on the left to inspect text, thinking, args, and results.</span>
        <//>
      </aside>
    `;
  }
  if (error) {
    return html`
      <aside class="detail-pane">
        <div class="alert alert-danger">${error}</div>
      </aside>
    `;
  }
  if (!detail) {
    return html`
      <aside class="detail-pane">
        <div class="empty-state small">Loading step #${seq}…</div>
      </aside>
    `;
  }

  const hasExtra = detail.extra && Object.keys(detail.extra).length > 0;
  const truncSet = new Set(detail.truncated_fields || []);

  return html`
    <aside class="detail-pane" aria-label="Step detail">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <strong class="mono">Step #${detail.seq}</strong>
          <${Badge} tone=${kindTone(detail.kind)}>${detail.kind}<//>
          <${Badge}><span class="mono">${detail.raw_type}</span><//>
          ${detail.segment > 0 && html`<${Badge} tone="warn">seg ${detail.segment}<//>`}
          ${detail.model && html`<${Badge} tone="info">${detail.model}<//>`}
        </div>
        <button
          type="button"
          class="btn btn-icon btn-ghost detail-close-btn"
          onClick=${onClose}
          aria-label="Close detail"
        >
          <${IconClose} size=${15} />
        </button>
      </div>

      <div class="small muted mono" style="display:flex;gap:10px;flex-wrap:wrap;padding-bottom:10px;border-bottom:1px solid var(--border);">
        <span>status: ${detail.status}</span>
        ${detail.created_at && html`<span>${detail.created_at}</span>`}
        ${detail.usage && html`
          <span>in:${detail.usage.input_tokens ?? "-"} out:${detail.usage.output_tokens ?? "-"} cache:${detail.usage.cache_read_tokens ?? "-"}</span>
        `}
      </div>

      ${detail.truncated_fields && detail.truncated_fields.length > 0 && html`
        <div class="alert alert-warn" style="margin-top:10px;">
          Truncated in source: <span class="mono">${detail.truncated_fields.join(", ")}</span>
        </div>
      `}

      ${detail.warnings && detail.warnings.length > 0 && html`
        <div class="detail-section">
          <div class="detail-section-head"><span>Warnings</span></div>
          <ul class="small mono" style="margin:0;padding-left:18px;">
            ${detail.warnings.map((w) => html`<li>${w.code}: ${w.message}</li>`)}
          </ul>
        </div>
      `}

      ${detail.error && html`
        <div class="detail-section">
          <div class="detail-section-head"><span>Error (code ${detail.error.code ?? "-"})</span></div>
          <pre class="code">${detail.error.message}</pre>
        </div>
      `}

      ${detail.text != null && html`
        <div class="detail-section">
          <div class="detail-section-head">
            <span>Text ${truncSet.has("content") ? html`<${Badge} tone="warn">truncated<//>` : ""}</span>
            <${CopyButton} text=${detail.text} label="Copy text" />
          </div>
          <pre class="code">${detail.text}</pre>
        </div>
      `}

      ${detail.thinking && html`
        <details class="detail-section">
          <summary class="detail-section-head" style="cursor:pointer;">
            <span>Thinking ${detail.thinking.truncated ? html`<${Badge} tone="warn">truncated<//>` : ""}</span>
          </summary>
          <pre class="code">${detail.thinking.text}</pre>
        </details>
      `}

      ${detail.tool_calls && detail.tool_calls.length > 0 && html`
        <div class="detail-section">
          <div class="detail-section-head"><span>Tool calls (${detail.tool_calls.length})</span></div>
          ${detail.tool_calls.map((tc) => {
            const argsJson = JSON.stringify(tc.args, null, 2);
            return html`
              <div style="margin-bottom:10px;">
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
                  <div style="display:flex;align-items:center;gap:6px;">
                    <${Badge} tone="accent"><span class="mono">${tc.name}</span><//>
                    ${tc.paired_step_seq != null && html`<span class="small muted mono">→ #${tc.paired_step_seq}</span>`}
                  </div>
                  <${CopyButton} text=${argsJson} label="Copy args JSON" />
                </div>
                <pre class="code">${argsJson}</pre>
              </div>
            `;
          })}
        </div>
      `}

      ${detail.tool_result && html`
        <div class="detail-section">
          <div class="detail-section-head">
            <span style="display:flex;align-items:center;gap:6px;">
              <span>Result (${detail.tool_result.category})</span>
              ${detail.tool_result.exit_code != null && html`
                <${Badge} tone=${detail.tool_result.exit_code === 0 ? "ok" : "danger"}>
                  exit ${detail.tool_result.exit_code}
                <//>
              `}
              ${detail.tool_result.full_output_from && html`
                <${Badge} tone="ok">aux: ${detail.tool_result.full_output_from}<//>
              `}
            </span>
            <${CopyButton} text=${detail.tool_result.output} label="Copy output" />
          </div>
          <pre class="code">${detail.tool_result.output}</pre>
        </div>
      `}

      ${detail.paired_results && detail.paired_results.length > 0 && html`
        <div class="detail-section">
          <div class="detail-section-head"><span>Paired results</span></div>
          ${detail.paired_results.map(
            (pr) => html`
              <details style="margin-bottom:6px;">
                <summary class="small" style="cursor:pointer;display:flex;align-items:center;gap:6px;">
                  <span class="mono">${pr.name}</span>
                  <span class="muted mono">→ #${pr.seq}</span>
                  ${pr.tool_result && pr.tool_result.exit_code != null && html`
                    <${Badge} tone=${pr.tool_result.exit_code === 0 ? "ok" : "danger"}>
                      exit ${pr.tool_result.exit_code}
                    <//>
                  `}
                </summary>
                <pre class="code" style="margin-top:4px;">${pr.tool_result ? pr.tool_result.output : ""}</pre>
              </details>
            `
          )}
        </div>
      `}

      ${hasExtra && html`
        <details class="detail-section">
          <summary class="detail-section-head" style="cursor:pointer;"><span>Raw extra</span></summary>
          <pre class="code">${JSON.stringify(detail.extra, null, 2)}</pre>
        </details>
      `}
    </aside>
  `;
}

export function TimelineTab({ sessionId, initialStepSeq, analysis }) {
  const [kind, setKind] = useState("");
  const [tool, setTool] = useState("");
  const [errorsOnly, setErrorsOnly] = useState(false);
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [steps, setSteps] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedSeq, setSelectedSeq] = useState(initialStepSeq);
  const [selectedSeg, setSelectedSeg] = useState(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportH, setViewportH] = useState(520);
  const scrollerRef = useRef(null);
  const searchInputRef = useRef(null);

  const toolNames = useMemo(
    () => (analysis && analysis.tools ? analysis.tools.by_tool.map((t) => t.name) : []),
    [analysis]
  );

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setSelectedSeq(initialStepSeq);
  }, [initialStepSeq]);

  useEffect(() => {
    let cancelled = false;
    async function loadAllPages() {
      setLoading(true);
      setError(null);
      try {
        const collected = [];
        let offset = 0;
        let expected = 0;
        do {
          const qs = new URLSearchParams({ offset: String(offset), limit: String(PAGE_SIZE) });
          if (kind) qs.set("kind", kind);
          if (tool) qs.set("tool", tool);
          if (errorsOnly) qs.set("errors_only", "true");
          if (query) qs.set("q", query);
          const page = await fetchJson(`/api/v1/sessions/${sessionId}/steps?${qs.toString()}`);
          expected = page.total;
          collected.push(...page.steps);
          offset += page.steps.length;
          if (page.steps.length === 0) break;
        } while (offset < expected && !cancelled);
        if (!cancelled) {
          setSteps(collected);
          setTotal(expected);
        }
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadAllPages();
    return () => {
      cancelled = true;
    };
  }, [sessionId, kind, tool, errorsOnly, query]);

  useEffect(() => {
    if (scrollerRef.current) setViewportH(scrollerRef.current.clientHeight || 520);
  }, [steps.length]);

  useEffect(() => {
    if (selectedSeq == null || !scrollerRef.current || steps.length === 0) return;
    const idx = steps.findIndex((s) => s.seq === selectedSeq);
    if (idx >= 0) scrollerRef.current.scrollTop = Math.max(0, idx * ROW_H - 120);
  }, [selectedSeq, steps]);

  const startIdx = Math.max(0, Math.floor(scrollTop / ROW_H) - OVERSCAN);
  const endIdx = Math.min(steps.length, Math.ceil((scrollTop + viewportH) / ROW_H) + OVERSCAN);
  const visible = steps.slice(startIdx, endIdx);

  return html`
    <${Card} flush=${true} className="timeline-card">
      <${Toolbar}>
        <form
          style="display:flex;gap:6px;align-items:center;"
          onSubmit=${(e) => {
            e.preventDefault();
            setQuery(queryInput.trim());
          }}
        >
          <${SearchInput}
            inputRef=${searchInputRef}
            value=${queryInput}
            onInput=${setQueryInput}
            placeholder="Search text, args, output… (/)"
          />
          <button type="submit" class="btn">Search</button>
          ${query && html`
            <button type="button" class="btn btn-ghost" onClick=${() => { setQueryInput(""); setQuery(""); }}>
              Clear
            </button>
          `}
        </form>

        <${FilterChips} options=${KIND_OPTIONS} value=${kind} onChange=${setKind} />

        <select
          class="select"
          aria-label="Filter by tool"
          value=${tool}
          onChange=${(e) => setTool(e.currentTarget.value)}
        >
          <option value="">All tools</option>
          ${toolNames.map((t) => html`<option value=${t}>${t}</option>`)}
        </select>

        <label class="small" style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;">
          <input
            type="checkbox"
            checked=${errorsOnly}
            onChange=${(e) => setErrorsOnly(e.currentTarget.checked)}
          />
          Errors only
        </label>

        <div class="toolbar-spacer"></div>
        <span class="small muted num">${loading ? "Loading…" : `${total} step(s)`}</span>
      <//>

      ${error && html`<div class="alert alert-danger" style="margin:12px;">${error}</div>`}

      <div class="timeline-split">
        <div
          class="vscroll"
          ref=${scrollerRef}
          onScroll=${(e) => setScrollTop(e.currentTarget.scrollTop)}
        >
          <div style=${{ height: `${steps.length * ROW_H}px`, position: "relative" }}>
            ${visible.map((s, offset) => {
              const idx = startIdx + offset;
              const prevSeg = idx > 0 ? steps[idx - 1].segment : s.segment;
              const isRestartBoundary = (s.segment ?? 0) !== (prevSeg ?? 0);
              const isSel =
                s.seq === selectedSeq && (selectedSeg == null || (s.segment ?? 0) === selectedSeg);
              const preview = s.text || s.thinking_preview || s.result_preview || "";
              return html`
                <div
                  key=${`${s.segment ?? 0}:${s.seq}:${idx}`}
                  role="button"
                  tabindex="0"
                  class=${`vrow ${isSel ? "selected" : ""} ${s.is_error ? "err-row" : ""} ${isRestartBoundary ? "restart-row" : ""}`}
                  style=${{ top: `${idx * ROW_H}px` }}
                  onClick=${() => { setSelectedSeq(s.seq); setSelectedSeg(s.segment ?? 0); }}
                  onKeyDown=${(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelectedSeq(s.seq);
                      setSelectedSeg(s.segment ?? 0);
                    }
                  }}
                >
                  <div class="vrow-top">
                    ${isRestartBoundary && html`<${Badge} tone="warn">retry/rewind · seg ${s.segment}<//>`}
                    <span class="mono num muted">#${s.seq}</span>
                    <${KindIcon} kind=${s.kind} size=${13} />
                    <${Badge} tone=${kindTone(s.kind)}>${s.kind}<//>
                    ${s.tool_names && s.tool_names.length > 0 && html`
                      <span class="mono truncate" style="max-width:190px;">${s.tool_names.join(", ")}</span>
                    `}
                    <span style="flex:1;"></span>
                    ${s.is_error && html`<${Badge} tone="danger">error<//>`}
                    ${s.truncated_fields && s.truncated_fields.length > 0 && html`<${Badge} tone="warn">trunc<//>`}
                    ${s.delta_seconds != null && html`<span class="mono num muted">+${s.delta_seconds}s</span>`}
                  </div>
                  <div class="vrow-preview">${preview}</div>
                </div>
              `;
            })}
          </div>
        </div>

        <${StepDetail}
          sessionId=${sessionId}
          seq=${selectedSeq}
          onClose=${() => setSelectedSeq(null)}
        />
      </div>
    <//>
  `;
}
