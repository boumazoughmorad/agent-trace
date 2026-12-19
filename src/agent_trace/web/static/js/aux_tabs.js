import { h } from "preact";
import { useMemo, useState } from "preact/hooks";
import htm from "htm";
import { Badge, Card, DataTable, EmptyState } from "./components.js";

const html = htm.bind(h);

const WARNING_EXPLANATIONS = {
  UNKNOWN_TYPE: "An event type not yet mapped in the Antigravity adapter; preserved verbatim in extra.",
  BAD_JSON_LINE: "A line in the transcript JSONL failed to parse and was skipped safely.",
  STEP_INDEX_GAP: "One or more step_index values are absent from the JSONL sequence.",
  OUT_OF_ORDER_STEP: "Records were flushed out of step_index order; sorted canonically inside each segment.",
  STEP_INDEX_RESTART: "step_index restarted at a newer timestamp; modeled as a separate segment (cause unverified).",
  DUPLICATE_STEP_INDEX: "Multiple records shared the same step_index within one segment; all kept with unique IDs.",
  UNPAIRED_TOOL_CALL: "A tool call had no matching subsequent tool_result step inside its segment.",
  TRUNCATED_CONTENT: "Source text or tool args were truncated (e.g. '<truncated N bytes>').",
  FALLBACK_SHORT_TRANSCRIPT: "transcript_full.jsonl was missing; parsed truncated transcript.jsonl instead.",
  STRINGIFIED_ARGS_NORMALIZED: "JSON-stringified values inside tool_calls[].args were decoded.",
};

export function FilesTab({ files, onJumpStep }) {
  const [sortKey, setSortKey] = useState("edit_count");
  const [sortDir, setSortDir] = useState("desc");

  const onSort = (key) => {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortKey(key);
      setSortDir(key === "path" ? "asc" : "desc");
    }
  };

  const rows = useMemo(() => {
    const list = [...(files && files.files ? files.files : [])];
    const mul = sortDir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      if (sortKey === "path") return a.path.localeCompare(b.path) * mul;
      return ((a[sortKey] || 0) - (b[sortKey] || 0)) * mul;
    });
    return list.map((f) => ({ ...f, _key: f.path }));
  }, [files, sortKey, sortDir]);

  const columns = [
    { key: "path", label: "Path", sortable: true, render: (f) => html`<span class="mono">${f.path}</span>` },
    { key: "read_count", label: "Read", align: "right", sortable: true, render: (f) => html`<span class="num mono">${f.read_count}</span>` },
    { key: "write_count", label: "Write", align: "right", sortable: true, render: (f) => html`<span class="num mono">${f.write_count}</span>` },
    { key: "edit_count", label: "Edit", align: "right", sortable: true, render: (f) => html`<span class="num mono">${f.edit_count}</span>` },
    {
      key: "first_step",
      label: "First step",
      align: "right",
      sortable: true,
      render: (f) => html`<button type="button" class="btn btn-sm" onClick=${() => onJumpStep(f.first_step)}>#${f.first_step}</button>`,
    },
    {
      key: "last_step",
      label: "Last step",
      align: "right",
      sortable: true,
      render: (f) => html`<button type="button" class="btn btn-sm" onClick=${() => onJumpStep(f.last_step)}>#${f.last_step}</button>`,
    },
  ];

  return html`
    <${Card}
      title="File Touches"
      badge=${html`<${Badge}>${files.unique_files} unique<//>`}
      actions=${html`
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <${Badge}>read ${files.total_read}<//>
          <${Badge}>write ${files.total_written}<//>
          <${Badge}>edit ${files.total_edited}<//>
        </div>
      `}
      flush=${true}
    >
      <${DataTable}
        columns=${columns}
        rows=${rows}
        sortKey=${sortKey}
        sortDir=${sortDir}
        onSort=${onSort}
        empty=${html`<${EmptyState} title="No file touches recorded" />`}
      />
    <//>
  `;
}

export function WarningsTab({ warnings, warningsByCode, onJumpStep }) {
  const grouped = Object.entries(warningsByCode || {}).map(([code, count]) => ({
    _key: code,
    code,
    count,
    explanation: WARNING_EXPLANATIONS[code] || "Parser warning.",
  }));

  const groupCols = [
    { key: "code", label: "Code", render: (r) => html`<${Badge} tone="warn"><span class="mono">${r.code}</span><//>` },
    { key: "count", label: "Count", align: "right", render: (r) => html`<span class="num mono">${r.count}</span>` },
    { key: "explanation", label: "Explanation", render: (r) => html`<span class="muted">${r.explanation}</span>` },
  ];

  const allCols = [
    { key: "code", label: "Code", render: (w) => html`<span class="mono">${w.code}</span>` },
    {
      key: "step_seq",
      label: "Step",
      align: "right",
      render: (w) =>
        w.step_seq != null
          ? html`<button type="button" class="btn btn-sm" onClick=${() => onJumpStep(w.step_seq)}>#${w.step_seq}</button>`
          : html`<span class="muted">—</span>`,
    },
    { key: "raw_line", label: "Line", align: "right", render: (w) => html`<span class="mono num muted">${w.raw_line ?? "—"}</span>` },
    { key: "message", label: "Message", render: (w) => html`<span class="mono small">${w.message}</span>` },
  ];

  return html`
    <div style="display:flex;flex-direction:column;gap:16px;">
      <${Card} title="Warnings by Code" badge=${html`<${Badge} tone=${grouped.length ? "warn" : "ok"}>${grouped.length}<//>`} flush=${true}>
        <${DataTable}
          columns=${groupCols}
          rows=${grouped}
          empty=${html`<${EmptyState} title="No parse warnings">This transcript parsed cleanly.<//>`}
        />
      <//>

      ${warnings && warnings.length > 0 && html`
        <${Card} title="All Warnings" badge=${html`<${Badge}>${warnings.length}<//>`} flush=${true}>
          <${DataTable}
            columns=${allCols}
            rows=${warnings.map((w, i) => ({ ...w, _key: `${w.code}-${i}` }))}
          />
        <//>
      `}
    </div>
  `;
}
