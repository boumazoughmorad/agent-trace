import { h } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import htm from "htm";
import uPlot from "uplot";
import { Badge, Card, DataTable, EmptyState } from "./components.js";

const html = htm.bind(h);

function readCssToken(name, fallback) {
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return val || fallback;
}

function ContextChart({ tokens }) {
  const hostRef = useRef(null);
  const [themeRev, setThemeRev] = useState(0);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => setThemeRev((r) => r + 1);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    const el = hostRef.current;
    if (!el || !tokens || !tokens.available || !tokens.turns || tokens.turns.length === 0) {
      return undefined;
    }

    const accent = readCssToken("--accent", "#1a43e1");
    const ok = readCssToken("--ok", "#156d3b");
    const warn = readCssToken("--warn", "#8a5300");
    const muted = readCssToken("--text-muted", "#5c6673");
    const grid = readCssToken("--border", "#e1e5eb");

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

    const width = Math.max(360, el.clientWidth - 4);
    const opts = {
      width,
      height: 195,
      scales: { x: { time: false } },
      series: [
        { label: "step" },
        {
          label: "context_size",
          stroke: accent,
          width: 2,
          points: { show: xs.length <= 45, fill: accent },
        },
        {
          label: "compaction_confirmed",
          stroke: ok,
          fill: ok,
          paths: () => null,
          points: { show: true, size: 9, fill: ok },
        },
        {
          label: "unexplained_drop",
          stroke: warn,
          fill: warn,
          paths: () => null,
          points: { show: true, size: 9, fill: warn },
        },
      ],
      axes: [
        {
          label: "Step index",
          stroke: muted,
          font: "12px system-ui, sans-serif",
          labelFont: "600 12px system-ui, sans-serif",
          grid: { stroke: grid, width: 1, dash: [3, 3] },
          ticks: { stroke: grid, width: 1 },
        },
        {
          label: "Context tokens",
          stroke: muted,
          size: 72,
          font: "12px system-ui, sans-serif",
          labelFont: "600 12px system-ui, sans-serif",
          grid: { stroke: grid, width: 1, dash: [3, 3] },
          ticks: { stroke: grid, width: 1 },
        },
      ],
    };

    const plot = new uPlot(opts, [xs, ys, confirmedYs, unexplainedYs], el);
    return () => plot.destroy();
  }, [tokens, themeRev]);

  return html`<div class="chart-box" ref=${hostRef}></div>`;
}

export function AnalyticsTab({ analysis, onJumpStep }) {
  const tl = analysis.timeline;
  const tools = analysis.tools;
  const loops = analysis.loops || [];
  const tok = analysis.tokens;

  const maxToolCalls = Math.max(1, ...tools.by_tool.map((t) => t.calls));

  const loopCols = [
    {
      key: "detector",
      label: "Detector",
      render: (f) => html`<${Badge} tone="warn">${f.detector}<//>`,
    },
    {
      key: "steps",
      label: "Steps",
      render: (f) => html`
        <button type="button" class="btn btn-sm" onClick=${() => onJumpStep(f.start_step)}>
          #${f.start_step}–#${f.end_step}
        </button>
      `,
    },
    {
      key: "count",
      label: "Count",
      align: "right",
      render: (f) => html`<span class="num mono">${f.count}</span>`,
    },
    {
      key: "summary",
      label: "Summary",
      render: (f) => html`<span class="mono small">${f.summary}</span>`,
    },
  ];

  const modelCols = [
    { key: "model", label: "Model", render: (m) => html`<span class="mono">${m.model}</span>` },
    { key: "turns", label: "Turns", align: "right", render: (m) => html`<span class="num">${m.turns}</span>` },
    { key: "input_tokens", label: "Input", align: "right", render: (m) => html`<span class="num mono">${m.input_tokens.toLocaleString()}</span>` },
    { key: "output_tokens", label: "Output", align: "right", render: (m) => html`<span class="num mono">${m.output_tokens.toLocaleString()}</span>` },
    { key: "cache_read_tokens", label: "Cache Read", align: "right", render: (m) => html`<span class="num mono">${m.cache_read_tokens.toLocaleString()}</span>` },
  ];
  if (tok.estimated_cost_usd != null) {
    modelCols.push({
      key: "cost",
      label: "Cost [ESTIMATE]",
      align: "right",
      render: (m) =>
        html`<span class="num mono">${m.estimated_cost_usd != null ? `$${m.estimated_cost_usd.toFixed(6)}` : "—"}</span>`,
    });
  }

  return html`
    <div class="analytics-grid">
      <${Card}
        className="span-2"
        title="Context Size Curve"
        badge=${html`<${Badge} tone="est">ESTIMATE<//>`}
        tooltip="context_size = input_tokens + cache_read_tokens (disjointness unverified). Confirmed drops have a CHECKPOINT within ±3 steps."
      >
        ${!tok.available
          ? html`<${EmptyState} title="not available in this format">Token and model counters are absent in older Antigravity transcripts.<//>`
          : html`
              <div>
                <${ContextChart} tokens=${tok} />
                <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;">
                  <${Badge}>input: ${tok.total_input_tokens.toLocaleString()}<//>
                  <${Badge}>output: ${tok.total_output_tokens.toLocaleString()}<//>
                  <${Badge}>cache_read: ${tok.total_cache_read_tokens.toLocaleString()}<//>
                  ${tok.estimated_tokens_per_tool_call != null && html`
                    <${Badge} tone="est" title="(total_input_tokens + total_output_tokens) / total_tool_calls (excludes cache_read_tokens).">
                      ${tok.estimated_tokens_per_tool_call.toFixed(1)} tok/call [ESTIMATE]
                    <//>
                  `}
                  ${tok.estimated_cost_usd != null && html`
                    <${Badge} tone="est" title=${tok.pricing_note || "User-provided pricing file"}>
                      $${tok.estimated_cost_usd.toFixed(6)} [ESTIMATE]
                    <//>
                  `}
                </div>
                ${tok.detected_drops.length > 0 && html`
                  <div style="margin-top:12px;">
                    ${tok.detected_drops.map(
                      (d) => html`
                        <div class="small" style="display:flex;align-items:center;gap:8px;margin-top:4px;">
                          <${Badge} tone=${d.classification === "compaction_confirmed" ? "ok" : "warn"}>
                            ${d.classification}
                          <//>
                          <button type="button" class="btn btn-sm" onClick=${() => onJumpStep(d.to_step)}>
                            #${d.from_step} → #${d.to_step}
                          </button>
                          <span class="mono num">${d.delta_context_tokens.toLocaleString()} tokens</span>
                        </div>
                      `
                    )}
                  </div>
                `}
              </div>
            `}
      <//>

      <${Card}
        title="Tool Usage"
        tooltip="Failures count paired results with exit_code != 0 or status == 'failed'."
      >
        ${tools.by_tool.length === 0
          ? html`<div class="muted small">No tool calls recorded.</div>`
          : tools.by_tool.map((t) => {
              const okPct = (t.successes / maxToolCalls) * 100;
              const failPct = (t.failures / maxToolCalls) * 100;
              const unpPct = (t.unpaired / maxToolCalls) * 100;
              return html`
                <div class="bar-row">
                  <span class="mono truncate" title=${t.name}>${t.name}</span>
                  <div class="bar-track">
                    <div class="bar-ok" style=${{ width: `${okPct}%` }} title=${`ok: ${t.successes}`}></div>
                    <div class="bar-fail" style=${{ width: `${failPct}%` }} title=${`fail: ${t.failures}`}></div>
                    <div class="bar-unpaired" style=${{ width: `${unpPct}%` }} title=${`unpaired: ${t.unpaired}`}></div>
                  </div>
                  <span class="mono num muted" style="text-align:right;">${t.calls} (${t.failures} fail)</span>
                </div>
              `;
            })}
      <//>

      <${Card}
        title="Wall vs Active Time"
        badge=${html`<${Badge} tone="est">ESTIMATE<//>`}
        tooltip="Active time sums non-negative step deltas <= idle_threshold_seconds (default 300s). Amber segments mark idle gaps."
      >
        <div class="small muted">
          Wall: <strong class="num">${tl.wall_time_seconds != null ? `${tl.wall_time_seconds}s` : "—"}</strong>
          · Active: <strong class="num">${tl.active_time_seconds}s</strong>
          · Threshold: <span class="num">${tl.idle_threshold_seconds}s</span>
          · Idle gaps: <span class="num">${tl.idle_gap_count}</span>
        </div>
        <div class="timeline-strip" aria-label="Wall vs active time strip">
          ${tl.entries
            .filter((e) => e.delta_seconds != null && e.delta_seconds > 0)
            .map((e) => {
              const bg = e.is_idle_gap ? "var(--warn)" : "var(--accent)";
              const title = `step #${e.seq}: +${e.delta_seconds}s${e.is_idle_gap ? " (idle gap)" : ""}`;
              return html`<div style=${{ flexGrow: e.delta_seconds, background: bg }} title=${title}></div>`;
            })}
        </div>
        <div class="small muted">Blue: active delta · Amber: idle gap (${">"} ${tl.idle_threshold_seconds}s)</div>
      <//>

      <${Card}
        title="Loops & Error Bursts"
        badge=${html`<${Badge} tone="est">ESTIMATE<//>`}
        tooltip="Heuristic detectors run per segment (never crossing restarts): repeated_tool_call, repeated_file_edit, error_burst."
        flush=${true}
      >
        <${DataTable}
          columns=${loopCols}
          rows=${loops.map((f, i) => ({ ...f, _key: `${f.detector}-${i}` }))}
          empty=${html`<div class="empty-state small">No loop or error-burst findings.</div>`}
        />
      <//>

      <${Card}
        title="Token Totals by Model"
        tooltip="Raw counts grouped by assistant step model name."
        flush=${true}
      >
        ${!tok.available
          ? html`<div class="empty-state small">not available in this format</div>`
          : html`<${DataTable} columns=${modelCols} rows=${tok.by_model.map((m) => ({ ...m, _key: m.model }))} />`}
      <//>
    </div>
  `;
}
