import { h } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import htm from "htm";
import { fetchJson } from "./api.js";

const html = htm.bind(h);
const ROW_H = 54;
const OVERSCAN = 8;
const PAGE_SIZE = 250;

function StepDetail({ sessionId, seq }) {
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
    return html`<div class="card empty-state">Select a step to inspect details.</div>`;
  }
  if (error) {
    return html`<div class="card"><div class="error-banner">${error}</div></div>`;
  }
  if (!detail) {
    return html`<div class="card empty-state">Loading step #${seq}…</div>`;
  }

  const hasExtra = detail.extra && Object.keys(detail.extra).length > 0;
  const truncSet = new Set(detail.truncated_fields || []);

  return html`
    <div class="card detail-panel">
      <div class="controls" style="margin-bottom:8px;">
        <strong>Step #${detail.seq}</strong>
        <span class="pill pill-accent">${detail.kind}</span>
        <span class="pill mono">${detail.raw_type}</span>
        <span class="pill">${detail.status}</span>
        ${detail.model && html`<span class="pill">${detail.model}</span>`}
        ${detail.created_at && html`<span class="mono muted">${detail.created_at}</span>`}
      </div>

      ${detail.truncated_fields && detail.truncated_fields.length > 0 && html`
        <div class="error-banner" style="background:var(--warn-soft);border-color:var(--warn);color:var(--warn);">
          Truncated in source: ${detail.truncated_fields.join(", ")}
        </div>
      `}

      ${detail.warnings && detail.warnings.length > 0 && html`
        <div class="section-gap">
          <strong>Step warnings</strong>
          <ul>
            ${detail.warnings.map(
              (w) => html`<li class="mono">${w.code}: ${w.message}</li>`
            )}
          </ul>
        </div>
      `}

      ${detail.usage && html`
        <div class="controls">
          <span class="pill">in: ${detail.usage.input_tokens ?? "-"}</span>
          <span class="pill">out: ${detail.usage.output_tokens ?? "-"}</span>
          <span class="pill">cache_read: ${detail.usage.cache_read_tokens ?? "-"}</span>
        </div>
      `}

      ${detail.error && html`
        <div class="section-gap">
          <strong>Error (code: ${detail.error.code ?? "-"})</strong>
          <pre class="code">${detail.error.message}</pre>
        </div>
      `}

      ${detail.text != null && html`
        <div class="section-gap">
          <strong>Content ${truncSet.has("content") ? html`<span class="pill pill-est">truncated</span>` : ""}</strong>
          <pre class="code">${detail.text}</pre>
        </div>
      `}

      ${detail.thinking && html`
        <details class="section-gap">
          <summary style="cursor:pointer;font-weight:600;">
            Thinking ${detail.thinking.truncated ? html`<span class="pill pill-est">truncated</span>` : ""}
          </summary>
          <pre class="code">${detail.thinking.text}</pre>
        </details>
      `}

      ${detail.tool_calls && detail.tool_calls.length > 0 && html`
        <div class="section-gap">
          <strong>Tool Calls (${detail.tool_calls.length})</strong>
          ${detail.tool_calls.map(
            (tc) => html`
              <div style="margin-top:8px;">
                <span class="pill pill-accent mono">${tc.name}</span>
                ${tc.paired_step_seq != null && html`<span class="muted"> → step #${tc.paired_step_seq}</span>`}
                <pre class="code">${JSON.stringify(tc.args, null, 2)}</pre>
              </div>
            `
          )}
        </div>
      `}

      ${detail.tool_result && html`
        <div class="section-gap">
          <strong>
            Tool Result (${detail.tool_result.category})
            ${detail.tool_result.exit_code != null ? html` <span class="pill">exit ${detail.tool_result.exit_code}</span>` : ""}
            ${detail.tool_result.full_output_from ? html` <span class="pill pill-ok">full: ${detail.tool_result.full_output_from}</span>` : ""}
          </strong>
          <pre class="code">${detail.tool_result.output}</pre>
        </div>
      `}

      ${detail.paired_results && detail.paired_results.length > 0 && html`
        <div class="section-gap">
          <strong>Paired Results</strong>
          ${detail.paired_results.map(
            (pr) => html`
              <details style="margin-top:6px;">
                <summary style="cursor:pointer;">
                  <span class="mono">${pr.name}</span> → step #${pr.seq}
                  ${pr.tool_result && pr.tool_result.exit_code != null
                    ? html` <span class="pill">exit ${pr.tool_result.exit_code}</span>`
                    : ""}
                  ${pr.tool_result && pr.tool_result.full_output_from
                    ? html` <span class="pill pill-ok">aux: ${pr.tool_result.full_output_from}</span>`
                    : ""}
                </summary>
                <pre class="code">${pr.tool_result ? pr.tool_result.output : ""}</pre>
              </details>
            `
          )}
        </div>
      `}

      ${hasExtra && html`
        <details class="section-gap">
          <summary style="cursor:pointer;font-weight:600;">Raw extra fields</summary>
          <pre class="code">${JSON.stringify(detail.extra, null, 2)}</pre>
        </details>
      `}
    </div>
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

  const toolNames = useMemo(
    () => (analysis && analysis.tools ? analysis.tools.by_tool.map((t) => t.name) : []),
    [analysis]
  );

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
    if (scrollerRef.current) {
      setViewportH(scrollerRef.current.clientHeight || 520);
    }
  }, [steps.length]);

  useEffect(() => {
    if (selectedSeq == null || !scrollerRef.current || steps.length === 0) return;
    const idx = steps.findIndex((s) => s.seq === selectedSeq);
    if (idx >= 0) {
      scrollerRef.current.scrollTop = Math.max(0, idx * ROW_H - 120);
    }
  }, [selectedSeq, steps]);

  const startIdx = Math.max(0, Math.floor(scrollTop / ROW_H) - OVERSCAN);
  const endIdx = Math.min(steps.length, Math.ceil((scrollTop + viewportH) / ROW_H) + OVERSCAN);
  const visible = steps.slice(startIdx, endIdx);

  return html`
    <div>
      <div class="controls">
        <select value=${kind} onChange=${(e) => setKind(e.currentTarget.value)}>
          <option value="">All kinds</option>
          <option value="user">user</option>
          <option value="assistant">assistant</option>
          <option value="tool_result">tool_result</option>
          <option value="system">system</option>
          <option value="checkpoint">checkpoint</option>
          <option value="error">error</option>
          <option value="unknown">unknown</option>
        </select>

        <select value=${tool} onChange=${(e) => setTool(e.currentTarget.value)}>
          <option value="">All tools</option>
          ${toolNames.map((t) => html`<option value=${t}>${t}</option>`)}
        </select>

        <label style="display:flex;align-items:center;gap:5px;">
          <input
            type="checkbox"
            checked=${errorsOnly}
            onChange=${(e) => setErrorsOnly(e.currentTarget.checked)}
          />
          Errors only
        </label>

        <form
          style="display:flex;gap:6px;"
          onSubmit=${(e) => {
            e.preventDefault();
            setQuery(queryInput.trim());
          }}
        >
          <input
            ref=${searchInputRef}
            type="search"
            placeholder="Server-side search… (press /)"
            value=${queryInput}
            onInput=${(e) => setQueryInput(e.currentTarget.value)}
          />
          <button type="submit">Search</button>
          ${query && html`<button type="button" onClick=${() => { setQueryInput(""); setQuery(""); }}>Clear</button>`}
        </form>
        <span class="muted">${loading ? "Loading…" : `${total} step(s)`}</span>
      </div>

      ${error && html`<div class="error-banner">${error}</div>`}

      <div class="timeline-layout">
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
                  class=${`vrow ${isSel ? "selected" : ""} ${s.is_error ? "err-row" : ""} ${isRestartBoundary ? "restart-row" : ""}`}
                  style=${{ top: `${idx * ROW_H}px` }}
                  onClick=${() => { setSelectedSeq(s.seq); setSelectedSeg(s.segment ?? 0); }}
                >
                  <div class="vrow-top">
                    ${isRestartBoundary && html`<span class="pill pill-est">retry/rewind · seg ${s.segment}</span>`}
                    <span class="mono muted">#${s.seq}</span>
                    <span class="pill pill-accent">${s.kind}</span>
                    ${s.tool_names && s.tool_names.length > 0 && html`
                      <span class="mono">${s.tool_names.join(", ")}</span>
                    `}
                    ${s.delta_seconds != null && html`<span class="muted">+${s.delta_seconds}s</span>`}
                    ${s.is_error && html`<span class="pill pill-err">error</span>`}
                    ${s.truncated_fields && s.truncated_fields.length > 0 && html`
                      <span class="pill pill-est">trunc</span>
                    `}
                  </div>
                  <div class="vrow-preview">${preview}</div>
                </div>
              `;
            })}
          </div>
        </div>

        <${StepDetail} sessionId=${sessionId} seq=${selectedSeq} />
      </div>
    </div>
  `;
}
