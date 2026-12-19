import { h } from "preact";
import { useState } from "preact/hooks";
import htm from "htm";
import {
  IconCheck,
  IconChevronRight,
  IconCopy,
  IconInfo,
  IconMenu,
  IconSearch,
  IconSessions,
  IconShield,
} from "./icons.js";

const html = htm.bind(h);

export function Badge({ tone = "neutral", children, title }) {
  const cls = tone === "neutral" ? "badge" : `badge badge-${tone}`;
  return html`<span class=${cls} title=${title}>${children}</span>`;
}

export function Tooltip({ text, children }) {
  return html`
    <span class="tooltip-host" tabindex="0">
      ${children || html`<${IconInfo} size=${13} class="muted" />`}
      <span class="tooltip-bubble" role="tooltip">${text}</span>
    </span>
  `;
}

export function CopyButton({ text, label = "Copy" }) {
  const [copied, setCopied] = useState(false);
  const onCopy = (e) => {
    e.stopPropagation();
    if (navigator.clipboard) {
      navigator.clipboard.writeText(String(text)).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1200);
      });
    }
  };
  return html`
    <button
      type="button"
      class="btn btn-sm btn-ghost"
      onClick=${onCopy}
      aria-label=${label}
      title=${copied ? "Copied" : label}
    >
      ${copied ? html`<${IconCheck} size=${13} />` : html`<${IconCopy} size=${13} />`}
    </button>
  `;
}

export function Card({ title, badge, tooltip, actions, flush = false, className = "", children }) {
  return html`
    <section class=${`card ${className}`}>
      ${(title || actions) && html`
        <div class="card-header">
          <h2 class="card-title">
            <span>${title}</span>
            ${badge}
            ${tooltip && html`<${Tooltip} text=${tooltip} />`}
          </h2>
          ${actions && html`<div>${actions}</div>`}
        </div>
      `}
      <div class=${flush ? "card-body flush" : "card-body"}>${children}</div>
    </section>
  `;
}

export function KpiCard({ label, value, sub, estimate = false, tooltip }) {
  return html`
    <div class="kpi-card">
      <div class="kpi-label">
        <span>${label}</span>
        ${estimate && html`<${Badge} tone="est">ESTIMATE<//>`}
        ${tooltip && html`<${Tooltip} text=${tooltip} />`}
      </div>
      <div class="kpi-value">${value}</div>
      ${sub != null && html`<div class="kpi-sub">${sub}</div>`}
    </div>
  `;
}

export function PageHeader({ breadcrumb = [], title, badges, subtitle, actions }) {
  return html`
    <div class="page-header">
      <div style="min-width:0;">
        ${breadcrumb.length > 0 && html`
          <nav class="breadcrumb" aria-label="Breadcrumb">
            ${breadcrumb.map(
              (item, idx) => html`
                ${idx > 0 && html`<${IconChevronRight} size=${12} />`}
                ${item.href ? html`<a href=${item.href}>${item.label}</a>` : html`<span>${item.label}</span>`}
              `
            )}
          </nav>
        `}
        <h1 class="page-title">
          <span>${title}</span>
          ${badges}
        </h1>
        ${subtitle && html`<div class="page-subtitle">${subtitle}</div>`}
      </div>
      ${actions && html`<div class="page-actions">${actions}</div>`}
    </div>
  `;
}

export function Toolbar({ children }) {
  return html`<div class="toolbar">${children}</div>`;
}

export function SearchInput({ inputRef, value, onInput, placeholder = "Search… (press /)" }) {
  return html`
    <div class="search-wrap">
      <span class="search-icon"><${IconSearch} size=${14} /></span>
      <input
        ref=${inputRef}
        class="input"
        type="search"
        value=${value}
        placeholder=${placeholder}
        aria-label=${placeholder}
        onInput=${(e) => onInput(e.currentTarget.value)}
      />
    </div>
  `;
}

export function FilterChips({ options, value, onChange }) {
  return html`
    <div class="chips" role="group">
      ${options.map(
        (opt) => html`
          <button
            type="button"
            class=${`chip ${value === opt.value ? "active" : ""}`}
            aria-pressed=${value === opt.value}
            onClick=${() => onChange(opt.value)}
          >
            ${opt.label}
          </button>
        `
      )}
    </div>
  `;
}

export function Tabs({ items, active, onChange }) {
  return html`
    <div class="tabs" role="tablist">
      ${items.map(
        (item) => html`
          <button
            type="button"
            role="tab"
            class=${`tab ${active === item.id ? "active" : ""}`}
            aria-selected=${active === item.id}
            onClick=${() => onChange(item.id)}
          >
            <span>${item.label}</span>
            ${item.count != null && html`<${Badge}>${item.count}<//>`}
          </button>
        `
      )}
    </div>
  `;
}

export function EmptyState({ icon, title, children }) {
  return html`
    <div class="empty-state">
      ${icon && html`<div style="display:flex;justify-content:center;">${icon}</div>`}
      <div class="empty-title">${title}</div>
      <div>${children}</div>
    </div>
  `;
}

export function DataTable({ columns, rows, sortKey, sortDir, onSort, onRowClick, empty }) {
  if (!rows || rows.length === 0) {
    return empty || html`<${EmptyState} title="No records" />`;
  }
  return html`
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            ${columns.map((col) => {
              const sortable = Boolean(col.sortable && onSort);
              const isActive = sortKey === col.key;
              const arrow = isActive ? (sortDir === "asc" ? " ↑" : " ↓") : "";
              return html`
                <th
                  class=${`${col.align === "right" ? "num" : ""} ${sortable ? "sortable" : ""}`}
                  onClick=${sortable ? () => onSort(col.key) : undefined}
                >
                  ${col.label}${arrow}
                </th>
              `;
            })}
          </tr>
        </thead>
        <tbody>
          ${rows.map(
            (row, idx) => html`
              <tr
                key=${row._key ?? idx}
                class=${onRowClick ? "row-clickable" : ""}
                tabindex=${onRowClick ? 0 : undefined}
                onClick=${onRowClick ? () => onRowClick(row) : undefined}
                onKeyDown=${onRowClick
                  ? (e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onRowClick(row);
                      }
                    }
                  : undefined}
              >
                ${columns.map(
                  (col) => html`
                    <td class=${col.align === "right" ? "num" : ""}>
                      ${col.render ? col.render(row) : row[col.key]}
                    </td>
                  `
                )}
              </tr>
            `
          )}
        </tbody>
      </table>
    </div>
  `;
}

export function AppShell({ activeNav, version, collapsed, onToggleSidebar, children }) {
  return html`
    <div class=${`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      <aside class="sidebar" aria-label="Primary navigation">
        <a href="#/" class="sidebar-brand">
          <span class="brand-mark"><img src="/static/logo-64.png" alt="" width="24" height="24" /></span>
          <span>agent-trace</span>
        </a>
        <nav class="sidebar-nav">
          <a href="#/" class=${`nav-item ${activeNav === "sessions" ? "active" : ""}`}>
            <${IconSessions} size=${15} />
            <span>Sessions</span>
          </a>
          <a href="#/about" class=${`nav-item ${activeNav === "about" ? "active" : ""}`}>
            <${IconInfo} size=${15} />
            <span>About</span>
          </a>
        </nav>
        <div class="sidebar-footer">
          <div class="mono muted">${version ? `v${version}` : "0.1.0"}</div>
        </div>
      </aside>
      <div class="main-col">
        <header class="topbar">
          <div class="topbar-left">
            <button
              type="button"
              class="btn btn-icon btn-ghost"
              onClick=${onToggleSidebar}
              aria-label="Toggle sidebar"
              title="Toggle sidebar"
            >
              <${IconMenu} size=${16} />
            </button>
          </div>
          <div class="topbar-right">
            <${Badge} tone="ok">
              <${IconShield} size=${12} />
              <span>100% local · read-only · redacted</span>
            <//>
            <span class="mono muted">${version ? `v${version}` : ""}</span>
          </div>
        </header>
        <main class="page-content">${children}</main>
        <footer class="app-footer">
          <span>agent-trace ${version ? `v${version}` : ""}</span>
          <span>MIT License</span>
        </footer>
      </div>
    </div>
  `;
}
