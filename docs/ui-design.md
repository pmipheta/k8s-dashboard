# UI design — Kubernetes Cluster Dashboard (light theme)

Updated 2026-12-25. The first redesign used a dark OLED palette; the user rejected the dark theme. The current UI is a **light** design system generated with the **ui-ux-pro-max** skill.

## 1. Product reading

- **Product type:** internal DevOps / Kubernetes monitoring dashboard for a laptop operator.
- **Primary jobs:** see cluster health at a glance, find unhealthy pods, read events.
- **Style from the light-first search:** **Accessible & Ethical** — light supported, high contrast, keyboard navigation, semantic colors. Category: B2B Service.
- **Layout pattern:** **App Shell** (sidebar + top filter bar + KPI strip + data tables + detail panels).
- **Dials:** variance 5/10 (balanced), motion 3/10 (subtle), density 8/10 (dense dashboard).

Design system generated into [design-system/kubernetes-cluster-dashboard-light/MASTER.md](../design-system/kubernetes-cluster-dashboard-light/MASTER.md); tokens in [tokens.css](../design-system/kubernetes-cluster-dashboard-light/tokens.css).

## 2. Design tokens

| Role | Value | Used for |
|---|---|---|
| Background | `#F8FAFC` | page background |
| Card | `#FFFFFF` | cards, tables, panels, sidebar |
| Foreground | `#020617` | headings and values |
| Muted foreground | `#475569` | labels, secondary text |
| Muted | `#E8ECF1` | icon tiles, chips, code blocks |
| Border | `#E2E8F0` | separators, card outlines |
| Accent | `#0369A1` | links, active nav, focus ring, primary button |
| Destructive | `#DC2626` | failed state |
| OK text | `#166534` on `#DCFCE7` | running / succeeded badge |
| Warn text | `#92400E` on `#FEF3C7` | pending badge |
| Danger text | `#991B1B` on `#FEE2E2` | failed badge |
| Info text | `#075985` on `#E0F2FE` | neutral KPI icons |

Typography: **Inter** for UI (light design-system choice); **Fira Code** for monospace data — KPI numbers, pod names, images, ages, eyebrow labels. Loaded from Google Fonts with system fallbacks and `display=swap`.

Spacing: 2 / 4 / 8 / 12 / 16 / 24 / 32 px. Radii: 8 px (controls), 12 px (cards/panels), 999 px (badges). Shadows: soft `0 1px 2px rgba(15,23,42,.06)`.

Contrast checks (WCAG ratio, calculated):

| Pair | Ratio |
|---|---|
| Foreground on background | 19.28 : 1 |
| Foreground on card | 20.17 : 1 |
| Muted text on card | 7.58 : 1 |
| Muted text on background | 7.24 : 1 |
| Accent on card | 5.93 : 1 |
| Accent on background | 5.67 : 1 |
| OK text on OK background | 6.49 : 1 |
| Warn text on warn background | 6.37 : 1 |
| Danger text on danger background | 6.80 : 1 |
| Info text on info background | 6.59 : 1 |
| Active nav text on light blue | 8.24 : 1 |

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

- Sidebar is sticky on desktop (236 px), white with a soft border; brand mark, four nav links with icons, local-cluster / scoped-restart footer.
- Deployments page has a primary **Restart** button for `demo-app` deployments only (with a confirmation prompt and a notice explaining the scoped permission). KPI cards have no hover effect because they are not clickable.
- Active nav item: light blue background + 2 px accent bar.
- Topbar holds the namespace filter (visible label + select) and auto-refresh chip.
- Content max width 1280 px with dense dashboard spacing.
- Breakpoints: 1080 px (cards 2 cols, quick links 1 col), 860 px (sidebar becomes top bar), 560 px (smaller heading/value).

## 4. Components and states

- **KPI cards:** icon tile, uppercase label, monospace value, helper text. Tones: ok (green), warn (amber), danger (red), info (blue).
- **Health pill** on Overview: "All systems look healthy" only when no pending/failed pods and all nodes are Ready; otherwise "Needs attention".
- **Quick links:** Pods / Deployments / Events cards with icon and chevron.
- **Status badges:** colored text + dot + text (never color alone). Waiting reasons such as CrashLoopBackOff use the bad style.
- **Tables:** compact rows, uppercase header labels, hover tint, monospace numbers/names, horizontal scroll wrapper on small screens.
- **Pod detail panels:** Labels (chips), Containers, Conditions, Recent events.
- **Error page:** red left border, message, log command, back link.
- **Empty states:** dashed-border message with icon.

## 5. Accessibility and motion

- Skip link to `#main-content`; `main` has `tabindex="-1"`.
- `:focus-visible` ring: 2 px accent outline with 2 px offset.
- `aria-current="page"` on the active nav link; decorative SVG icons are `aria-hidden="true"`.
- Native `<label for="namespace">` for the select; native select and button controls keep keyboard support.
- `prefers-reduced-motion: reduce` disables all transitions and animations.
- Hover only changes color/border (no layout-shift transforms); transitions 150–180 ms.
- Badges combine text + color + dot; no meaning depends on color alone.
- Fonts use `display=swap`; no images in the UI.
- Select border `#94A3B8` and strong borders give clear control edges on white.

## 6. Mobile check

Verified with Playwright at 390 × 844:

- Overview: `window.innerWidth = 390`, `document.documentElement.scrollWidth = 390`
- Pods: same (no horizontal page scroll)

Screenshots: [overview-mobile.png](screenshots/overview-mobile.png), [pods-mobile.png](screenshots/pods-mobile.png).

## 7. What changed from the dark version

- Replaced the dark OLED palette with the light design-system palette: `#F8FAFC` background, white cards, `#020617` text.
- Accent switched from green to the light design system's blue `#0369A1`; green/amber/red are kept as semantic status colors.
- Typography: **Inter** for UI (light design-system choice), **Fira Code** for monospace data.
- Sidebar is white; active nav is light blue with the accent bar; links, focus ring, chips, badges and error page all re-tokenised for light surfaces.
- Structure from the earlier redesign is unchanged: app-shell sidebar, KPI cards with icons, health pill, quick links, data tables, accessibility and reduced-motion support.

## 8. Verification

- Unit tests pass (54 currently; 44 at the time of the theme change).
- Image rebuilt and Deployment restarted (rollout successful; new Pod).
- Screenshots recaptured in the light theme: overview.png, pods.png, pod-detail.png, events.png, overview-mobile.png, pods-mobile.png.
- Mobile Playwright check: innerWidth 390 and scrollWidth 390 on Overview and Pods.
