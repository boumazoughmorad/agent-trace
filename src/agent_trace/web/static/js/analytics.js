import { h } from "preact";
import { useEffect, useRef } from "preact/hooks";
import htm from "htm";
import uPlot from "uplot";

const html = htm.bind(h);

function EstimateBadge({ tip }) {
  return html`<span class="pill pill-est" title=${tip}>ESTIMATE</span>`;
}

function ContextChart({ tokens }) {
  const hostRef = useRef(null);

  useEffect(() => {
    const el = hostRef.current;
    if (!el || !tokens || !tokens.available || !tokens.turns || tokens.turns.length === 0) {
      return undefined;
    }

    const xs = tokens.turns.map((t) => t.seq);
    const ys = tokens.turns.map((t) => t.context_size);
    const dropMap = new Map();
    for (const d of tokens.detected_drops || []) {
      dropMap.set(d.to_step, d.classification);
    }

    const confirmedYs = tokens.turns.map((t) =>
      dropMap.get(t.seq) === "compaction_confirmed" ? t.context_size : null
    );
    const unexplainedYs = tokens.turns.map((t) =>
      dropMap.get(t.seq) === "unexplained_drop" ? t.context_size : null
    );

    const width = Math.max(360, el.clientWidth - 8);
    const opts = {
      width,
      height: 240,
      scales: { x: { time: false } },
      series: [
        { label: "step" },
        {
          label: "context_size",
          stroke: "#0969da",
          width: 2,
          points: { show: xs.length <= 40 },
        },
        {
          label: "compaction_confirmed",
          stroke: "#1a7f37",
          fill: "#1a7f37",
          paths: () => null,
          points: { show: true, size: 9, fill: "#1a7f37" },
        },
        {
          label: "unexplained_drop",
          stroke: "#cf222e",
          fill: "#cf222e",
          paths: () => null,
          points: { show: true, size: 9, fill: "#cf222e" },
        },
      ],
      axes: [
        { label: "step_index", stroke: "#8b949e" },
        { label: "tokens", stroke: "#8b949e", size: 64 },
      ],
    };

    const plot = new uPlot(opts, [xs, ys, confirmedYs, unexplainedYs], el);
    return () => plot.destroy();
  }, [tokens]);

  return html`<div class="chart-box" ref=${hostRef}></div>`;
}

export function AnalyticsTab({ analysis, onJumpStep }) {
  const tl = analysis.timeline;
  const tools = analysis.tools;
  const loops = analysis.loops || [];
  const tok = analysis.tokens;

  const maxToolCalls = Math.max(1, ...tools.by_tool.map((t) => t.calls));

  return html`
    <div>
      <div class="kpi-grid">
        <div class="card">
          <div class="muted">Wall time (1s precision)</div>
          <div class="kpi-value">${tl.wall_time_seconds != null ? `${tl.wall_time_seconds}s` : "unknown"}</div>
        </div>
        <div class="card">
          <div class="muted">
            Active time <${EstimateBadge} tip="Sum of non-negative step-to-step deltas <= idle_threshold_seconds (default 300s)." />
          </div>
          <div class="kpi-value">${tl.active_time_seconds}s</div>
        </div>
        <div class="card">
          <div class="muted">Tool calls</div>
          <div class="kpi-value">${tools.total_calls}</div>
          <div class="muted">${tools.multi_call_turn_count} parallel turn(s), max ${tools.max_calls_per_turn}</div>
        </div>
        <div class="card">
          <div class="muted">Error steps</div>
          <div class="kpi-value">${tools.error_step_count}</div>
        </div>
        <div class="card">
          <div class="muted">
            Loops <${EstimateBadge} tip="Heuristic detectors: repeated identical tool+args, repeated file edits, and error bursts within a step window." />
          </div>
          <div class="kpi-value">${loops.length}</div>
        </div>
      </div>

      <div class="card section-gap">
        <strong>Wall vs Active Time</strong>
        <span class="muted"> (idle threshold: ${tl.idle_threshold_seconds}s, idle gaps: ${tl.idle_gap_count})</span>
        <div class="timeline-strip">
          ${tl.entries
            .filter((e) => e.delta_seconds != null && e.delta_seconds > 0)
            .map((e) => {
              const bg = e.is_idle_gap ? "var(--warn)" : "var(--accent)";
              const title = `step #${e.seq}: +${e.delta_seconds}s${e.is_idle_gap ? " (idle gap)" : ""}`;
              return html`<div style=${{ flexGrow: e.delta_seconds, background: bg }} title=${title}></div>`;
            })}
        </div>
        <div class="muted" style="font-size:12px;">Blue: active step delta · Amber: idle gap (&gt; ${tl.idle_threshold_seconds}s)</div>
      </div>

      <div class="card section-gap">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <strong>Context Size Curve</strong>
          <${EstimateBadge} tip="context_size = input_tokens + cache_read_tokens (assumes disjoint counters; unverified). Confirmed drops have a CHECKPOINT within ±3 steps." />
        </div>
        ${!tok.available
          ? html`<div class="empty-state">not available in this format</div>`
          : html`
              <div>
                <${ContextChart} tokens=${tok} />
                <div class="controls" style="margin-top:8px;margin-bottom:0;">
                  <span class="pill">input: ${tok.total_input_tokens.toLocaleString()}</span>
                  <span class="pill">output: ${tok.total_output_tokens.toLocaleString()}</span>
                  <span class="pill">cache_read: ${tok.total_cache_read_tokens.toLocaleString()}</span>
                  ${tok.estimated_tokens_per_tool_call != null && html`
                    <span class="pill pill-est" title="(total_input_tokens + total_output_tokens) / total_tool_calls (excludes cache_read_tokens).">
                      ${tok.estimated_tokens_per_tool_call.toFixed(1)} tok/call [ESTIMATE]
                    </span>
                  `}
                  ${tok.estimated_cost_usd != null && html`
                    <span class="pill pill-est" title=${tok.pricing_note || "User-provided pricing estimate"}>
                      $${tok.estimated_cost_usd.toFixed(6)} [ESTIMATE]
                    </span>
                  `}
                </div>

                ${tok.detected_drops.length > 0 && html`
                  <div class="section-gap">
                    <strong>Detected Context Drops (${tok.detected_drops.length})</strong>
                    <ul>
                      ${tok.detected_drops.map(
                        (d) => html`
                          <li>
                            <span class=${d.classification === "compaction_confirmed" ? "pill pill-ok" : "pill pill-err"}>
                              ${d.classification}
                            </span>
                            ${" "}
                            <a href="javascript:void(0)" onClick=${() => onJumpStep(d.to_step)}>
                              steps #${d.from_step} → #${d.to_step}
                            </a>
                            ${" "}
                            <span class="mono">${d.delta_context_tokens.toLocaleString()} tokens</span>
                          </li>
                        `
                      )}
                    </ul>
                  </div>
                `}

                <div class="section-gap">
                  <strong>Totals by Model</strong>
                  <table>
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>Turns</th>
                        <th>Input</th>
                        <th>Output</th>
                        <th>Cache Read</th>
                        ${tok.estimated_cost_usd != null && html`<th>Cost [ESTIMATE]</th>`}
                      </tr>
                    </thead>
                    <tbody>
                      ${tok.by_model.map(
                        (m) => html`
                          <tr>
                            <td class="mono">${m.model}</td>
                            <td class="mono">${m.turns}</td>
                            <td class="mono">${m.input_tokens.toLocaleString()}</td>
                            <td class="mono">${m.output_tokens.toLocaleString()}</td>
                            <td class="mono">${m.cache_read_tokens.toLocaleString()}</td>
                            ${tok.estimated_cost_usd != null && html`
                              <td class="mono">${m.estimated_cost_usd != null ? `$${m.estimated_cost_usd.toFixed(6)}` : "-"}</td>
                            `}
                          </tr>
                        `
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            `}
      </div>

      <div class="card section-gap">
        <strong>Tool Usage</strong>
        <div style="margin-top:8px;">
          ${tools.by_tool.length === 0
            ? html`<div class="muted">No tool calls recorded.</div>`
            : tools.by_tool.map((t) => {
                const okPct = (t.successes / maxToolCalls) * 100;
                const failPct = (t.failures / maxToolCalls) * 100;
                const unpPct = (t.unpaired / maxToolCalls) * 100;
                return html`
                  <div class="bar-row">
                    <span class="mono">${t.name}</span>
                    <div class="bar-track">
                      <div class="bar-ok" style=${{ width: `${okPct}%` }} title=${`ok: ${t.successes}`}></div>
                      <div class="bar-fail" style=${{ width: `${failPct}%` }} title=${`fail: ${t.failures}`}></div>
                      <div class="bar-unpaired" style=${{ width: `${unpPct}%` }} title=${`unpaired: ${t.unpaired}`}></div>
                    </div>
                    <span class="mono muted">${t.calls} (${t.failures} fail)</span>
                  </div>
                `;
              })}
        </div>
      </div>

      <div class="card section-gap">
        <div style="display:flex;align-items:center;gap:8px;">
          <strong>Loops & Error Bursts</strong>
          <${EstimateBadge} tip="Heuristic findings: repeated_tool_call (same name+args), repeated_file_edit (same file >=3x), error_burst (>=3 failures in 10 steps)." />
        </div>
        ${loops.length === 0
          ? html`<div class="muted" style="margin-top:8px;">No loop or error-burst findings at current thresholds.</div>`
          : html`
              <table style="margin-top:8px;">
                <thead>
                  <tr>
                    <th>Detector</th>
                    <th>Steps</th>
                    <th>Count</th>
                    <th>Summary</th>
                  </tr>
                </thead>
                <tbody>
                  ${loops.map(
                    (f) => html`
                      <tr>
                        <td><span class="pill pill-est">${f.detector}</span></td>
                        <td class="mono">
                          <button onClick=${() => onJumpStep(f.start_step)}>
                            #${f.start_step}–#${f.end_step}
                          </button>
                        </td>
                        <td class="mono">${f.count}</td>
                        <td class="mono">${f.summary}</td>
                      </tr>
                    `
                  )}
                </tbody>
              </table>
            `}
      </div>
    </div>
  `;
}
