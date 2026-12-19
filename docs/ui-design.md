# UI Design System

Calm, dense, business-admin aesthetic inspired by ERP products (Odoo, SAP Fiori, ERPNext). Zero build step, zero external fonts/CDNs/icons.

## Tokens (`src/agent_trace/web/static/styles.css`)

- **Spacing scale**: `4 / 8 / 12 / 16 / 24 / 32px` (`--sp-1` … `--sp-8`)
- **Radius**: `4px` (`--r-sm`), `6px` (`--r-md`)
- **Elevation**: 1px borders (`--border`, `--border-strong`) everywhere; one subtle shadow (`--shadow-popover`) reserved for tooltips and the narrow-screen drawer.
- **Typography**: `system-ui` sans stack (`12 / 13 / 14 / 16 / 20 / 24px`), `ui-monospace` stack for IDs/paths/JSON, `tabular-nums` (`.num`) for numeric columns.
- **Accent**: Royal blue derived from `docs/img/logo.png` (`#1a43e1` light, `#7d9df8` dark).
- **Neutrals**: 9-step scale (`--n-0` through `--n-8`) for light and dark via `prefers-color-scheme`.
- **Semantic status**: `ok` (green), `warn`/`est` (amber), `danger` (red), `info` (slate-blue).

## Verified Contrast Ratios (WCAG AA >= 4.5:1)

Computed from the exact hex pairs in `styles.css`:

| Pair | Light Mode | Ratio | Dark Mode | Ratio |
| :--- | :--- | :---: | :--- | :---: |
| Body text / Surface | `#1a2028` / `#ffffff` | **16.3:1** | `#e9edf2` / `#141a22` | **14.9:1** |
| Muted text / Surface | `#5c6673` / `#ffffff` | **5.9:1** | `#9aa5b4` / `#141a22` | **6.9:1** |
| Accent / Surface | `#1a43e1` / `#ffffff` | **7.16:1** | `#7d9df8` / `#141a22` | **6.71:1** |
| Accent / Accent-soft | `#1a43e1` / `#eef2fe` | **6.40:1** | `#7d9df8` / `#172244` | **5.97:1** |
| OK badge | `#156d3b` / `#e7f5ec` | **5.9:1** | `#5bc285` / `#12291c` | **7.4:1** |
| Warn / ESTIMATE badge | `#8a5300` / `#fff4df` | **5.8:1** | `#e0a94f` / `#2c2110` | **7.3:1** |
| Danger badge | `#b4232c` / `#fdecec` | **5.4:1** | `#f0757c` / `#311719` | **5.9:1** |

## Reusable Components (`src/agent_trace/web/static/js/components.js`)

`AppShell`, `PageHeader`, `Card`, `KpiCard`, `DataTable`, `Badge`, `Tabs`, `EmptyState`, `Tooltip`, `SearchInput`, `FilterChips`, `Toolbar`, `CopyButton`.

## Icons (`src/agent_trace/web/static/js/icons.js`)

Hand-written inline SVGs (1.75px stroke, `currentColor`, `aria-hidden="true"`).

## Rules

- Never use `innerHTML`, `outerHTML`, or `dangerouslySetInnerHTML`.
- Never load remote fonts, icons, stylesheets, or scripts.
- Every heuristic metric must show an `ESTIMATE` badge and an explanatory `Tooltip`.
