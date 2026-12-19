import { h } from "preact";
import htm from "htm";

const html = htm.bind(h);

const WARNING_EXPLANATIONS = {
  UNKNOWN_TYPE: "An event type not yet mapped in the Antigravity adapter; preserved verbatim in extra.",
  BAD_JSON_LINE: "A line in the transcript JSONL failed to parse and was skipped safely.",
  STEP_INDEX_GAP: "One or more step_index values are absent from the JSONL sequence.",
  OUT_OF_ORDER_STEP: "Records were flushed out of step_index order; sorted canonically before pairing.",
  STEP_INDEX_RESTART: "step_index restarted at a newer timestamp; modeled as a separate segment (cause unverified).",
  DUPLICATE_STEP_INDEX: "Multiple records shared the same step_index within one segment; all kept with unique IDs.",
  UNPAIRED_TOOL_CALL: "A tool call had no matching subsequent tool_result step.",
  TRUNCATED_CONTENT: "Source text or tool args were truncated (e.g. '<truncated N bytes>').",
  FALLBACK_SHORT_TRANSCRIPT: "transcript_full.jsonl was missing; parsed truncated transcript.jsonl instead.",
  STRINGIFIED_ARGS_NORMALIZED: "JSON-stringified values inside tool_calls[].args were decoded.",
};

export function FilesTab({ files, onJumpStep }) {
  const list = files && files.files ? files.files : [];
  return html`
    <div class="card">
      <div class="controls">
        <span class="pill">unique: ${files.unique_files}</span>
        <span class="pill">read: ${files.total_read}</span>
        <span class="pill">written: ${files.total_written}</span>
        <span class="pill">edited: ${files.total_edited}</span>
      </div>
      ${list.length === 0
        ? html`<div class="empty-state">No file touches recorded.</div>`
        : html`
            <table>
              <thead>
                <tr>
                  <th>Path</th>
                  <th>Read</th>
                  <th>Write</th>
                  <th>Edit</th>
                  <th>First step</th>
                  <th>Last step</th>
                </tr>
              </thead>
              <tbody>
                ${list.map(
                  (f) => html`
                    <tr>
                      <td class="mono">${f.path}</td>
                      <td class="mono">${f.read_count}</td>
                      <td class="mono">${f.write_count}</td>
                      <td class="mono">${f.edit_count}</td>
                      <td><button onClick=${() => onJumpStep(f.first_step)}>#${f.first_step}</button></td>
                      <td><button onClick=${() => onJumpStep(f.last_step)}>#${f.last_step}</button></td>
                    </tr>
                  `
                )}
              </tbody>
            </table>
          `}
    </div>
  `;
}

export function WarningsTab({ warnings, warningsByCode, onJumpStep }) {
  const entries = Object.entries(warningsByCode || {});
  return html`
    <div>
      <div class="card">
        <strong>Warnings by Code</strong>
        ${entries.length === 0
          ? html`<div class="empty-state">No parse warnings.</div>`
          : html`
              <table style="margin-top:8px;">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Count</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  ${entries.map(
                    ([code, count]) => html`
                      <tr>
                        <td class="mono"><span class="pill pill-est">${code}</span></td>
                        <td class="mono">${count}</td>
                        <td class="muted">${WARNING_EXPLANATIONS[code] || "Parser warning."}</td>
                      </tr>
                    `
                  )}
                </tbody>
              </table>
            `}
      </div>

      ${warnings && warnings.length > 0 && html`
        <div class="card section-gap">
          <strong>All Warnings (${warnings.length})</strong>
          <table style="margin-top:8px;">
            <thead>
              <tr>
                <th>Code</th>
                <th>Step</th>
                <th>Line</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              ${warnings.map(
                (w) => html`
                  <tr>
                    <td class="mono">${w.code}</td>
                    <td>
                      ${w.step_seq != null
                        ? html`<button onClick=${() => onJumpStep(w.step_seq)}>#${w.step_seq}</button>`
                        : html`<span class="muted">-</span>`}
                    </td>
                    <td class="mono muted">${w.raw_line ?? "-"}</td>
                    <td class="mono">${w.message}</td>
                  </tr>
                `
              )}
            </tbody>
          </table>
        </div>
      `}
    </div>
  `;
}
