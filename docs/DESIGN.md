# Design notes

**Identity: "radar".** An instrument panel looking outward: a deep violet sidebar and hero, a light lavender work surface, and amber for the blips that need attention. It is distinct from the other cyber packs (cobalt blueprint, teal SOC, GitHub blue).

**Palette.**

| Role | Light | Dark |
| --- | --- | --- |
| Primary (violet) | `#5B34C7` | `#A68CFF` |
| Sidebar and hero | `#1E1838` | `#0D0B17` |
| Surface / panel | `#FAF9FC` / `#FFFFFF` | `#13101F` / `#1A1629` |
| Text / muted | `#221E2E` / `#5C566E` | `#ECE8F7` / `#B0A8C8` |
| Accent (amber) | `#8A6100` text, `#F2C94C` on dark | `#F2C94C` |

**Status colors**, most urgent first, used for chart series, badges and pills everywhere: Dangling DNS red `#B42318`, Shadow IT orange `#B54708` (`#A3460A` as text on light), Ownership gap violet `#6D3FD6`, Unprotected teal `#0B6E8A`, Managed gray `#6B7280`. Lighter variants in dark mode keep at least 4.5:1 contrast on the panel.

**Type and shape.** System sans-serif, monospace for hostnames, ports and IDs. Rounded 12px cards and fully rounded buttons, pills and navigation, to set it apart from square-cornered packs.

**Layout.** Overview: five KPIs, then gaps by business unit next to the status legend, then the source coverage matrix and the most urgent gaps. Gap queue: filters, KPIs for the filtered view, one sortable table. Asset detail: evidence and severity on the left, the owner suggestion and decision on the right.

**Motion.** Page fade and skeleton shimmer, both turned off under `prefers-reduced-motion`. AI steps tick off one by one.

**Accessibility.** Hostname links in tables are real buttons, and opening one moves focus to the asset picker. The suggestion button uses `aria-disabled` while busy so focus stays on it; a result for a previously selected asset is dropped. Results and filtered counts are announced with `aria-live`. Text is at least 11px. `scripts/check_try.py` checks these in both color schemes and at 390px.
