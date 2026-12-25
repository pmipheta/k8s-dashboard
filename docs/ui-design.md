# UI design — Kubernetes Cluster Dashboard

Redesigned 2026-12-25 using the **ui-ux-pro-max** design skill (design-system search + focused UX checks).

## 1. Product reading

- **Product type:** internal DevOps / Kubernetes monitoring dashboard, used at a laptop (operator scanning cluster health).
- **Primary jobs:** see cluster health at a glance, find unhealthy pods, read events.
- **Style direction chosen by the search:** **Dark Mode (OLED)** — dark tech background, status green accent, high contrast.
- **Layout pattern:** **App Shell** (sidebar + top filter bar + KPI strip + data tables + detail panels).
- **Dials:** variance 5/10 (balanced), motion 3/10 (subtle), density 8/10 (dense dashboard).

Design system generated into [design-system/kubernetes-cluster-dashboard/MASTER.md](../design-system/kubernetes-cluster-dashboard/MASTER.md) and tokens in [tokens.css](../design-system/kubernetes-cluster-dashboard/tokens.css).

## 2. Design tokens

| Role | Value | Used for |
|---|---|---|
| Background | `#0F172A` | page background |
| Card | `#1B2336` | cards, tables, panels |
| Foreground | `#F8FAFC` | headings and values |
| Muted foreground | `#94A3B8` | labels, secondary text |
| Border | `#475569` | inputs, visible borders |
| Accent | `#22C55E` | active nav, healthy status, focus ring |
| Destructive | `#EF4444` | failed state |
| OK text | `#86EFAC` | running/succeeded badge text |
| Warn text | `#FCD34D` | pending badge text |
| Danger text | `#FCA5A5` | failed badge text |
| Info text | `#7DD3FC` | neutral KPI icons |

Typography: **Fira Code** for headings, values and monospace data; **Fira Sans** for body. Loaded from Google Fonts with system fallbacks and `display=swap`.

Spacing scale from the design system: 2 / 4 / 8 / 12 / 16 / 24 / 32 px. Radii: 8 px (controls), 12 px (cards/panels), 999 px (badges).

Contrast checks (WCAG ratio, calculated):

| Pair | Ratio |
|---|---|
| Foreground on background | 17.06 : 1 |
| Muted text on background | 6.96 : 1 |
| Muted text on card | 6.11 : 1 |
| Accent on background | 7.83 : 1 |
| OK text on card | 11.16 : 1 |
| Warn text on card | 10.87 : 1 |
| Danger text on card | 8.26 : 1 |
| Link on card | 8.69 : 1 |

All normal text pairs exceed 4.5:1.

## 3. Layout

```text
+-----------+------------------------------------------------------+
| sidebar   | topbar: Namespace select          Auto-refresh chip |
| brand     +------------------------------------------------------+
| nav       | page head: eyebrow, h1, lede, status pill          |
|           | KPI cards grid (4 columns)                          |
|           | quick links (Pods / Deployments / Events)           |
| footer    | table / detail panels                              |
+-----------+------------------------------------------------------+
```

- Sidebar is sticky on desktop (236 px), contains the brand mark, four nav links with icons, and a local-cluster / read-only footer.
- Topbar holds the namespace filter (visible label + select) and auto-refresh chip.
- Content max width 1280 px, dense padding from the density 8 dial.
- Breakpoints: 1080 px (cards 2 cols, quick links 1 col), 860 px (sidebar becomes a top bar), 560 px (smaller h1/value).

## 4. Components and states

- **KPI cards:** small icon tile, uppercase label, monospace value, helper text. Tones: ok (green), warn (amber), danger (red), info (blue).
- **Health pill** on Overview: "All systems look healthy" only when no pending/failed pods and all nodes are Ready; otherwise "Needs attention".
- **Quick links:** Pods / Deployments / Events cards with icon and chevron.
- **Status badges:** colored text plus a dot and text (never color alone). Waiting reasons such as CrashLoopBackOff use the bad style.
- **Tables:** compact rows, sticky-style header labels, hover tint, monospace numbers/names, horizontal scroll wrapper on small screens.
- **Panels on Pod detail:** Labels (chips), Containers, Conditions, Recent events.
- **Error page:** red left border, message, log command, back link.
- **Empty states:** dashed-border message with icon.

## 5. Accessibility and motion

- Skip link to `#main-content`; `main` has `tabindex="-1"`.
- `:focus-visible` ring: 2 px accent outline, 2 px offset, on links, selects, buttons and programmatic focus targets.
- `aria-current="page"` on the active nav link; decorative SVG icons are `aria-hidden="true"`.
- Native `<label for="namespace">` for the select; native select and button controls keep keyboard support.
- `prefers-reduced-motion: reduce` disables all transitions and animations.
- Hover only changes color/border (no layout-shift transforms); transitions 150–180 ms.
- Badges combine text + color + dot; no meaning depends on color alone.
- Fonts use `display=swap`; no images are used in the UI.

## 6. Mobile check

Verified with Playwright at a 390 × 844 viewport:

- Overview: `window.innerWidth = 390`, `document.documentElement.scrollWidth = 390`
- Pods: same values (no horizontal page scroll)

Screenshots: [overview-mobile.png](screenshots/overview-mobile.png), [pods-mobile.png](screenshots/pods-mobile.png).

## 7. What changed from the first version

- Flat light page → dark OLED app shell with sidebar navigation and active state.
- Text-only cards → icon KPI cards with tone colors and tabular monospace numbers.
- Plain table → styled data tables with badges, hover, monospace identifiers.
- New: health status pill, quick links, skip link, visible focus ring, reduced-motion support, mobile layout.
- Inline SVG icon set (Lucide-style) instead of no icons; no emoji used.

## 8. Verification

- 44 unit tests still pass after the redesign.
- Docker image rebuilt, Deployment restarted, rollout successful.
- Screenshots refreshed: overview.png, pods.png, pod-detail.png, events.png, overview-mobile.png, pods-mobile.png.
