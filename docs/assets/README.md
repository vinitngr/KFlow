# Docs assets

All README/documentation media lives under `docs/assets/` (not at the repo
root) so the root stays focused on entry docs and code. Keep filenames
kebab-case and visual assets lightweight.

| Asset | Used for | Notes |
| --- | --- | --- |
| [`kflow-logo.svg`](./kflow-logo.svg) | README logo mark (links to the GitHub repo) | Small standalone mark extracted from the banner |
| [`kflow-banner.svg`](./kflow-banner.svg) | README hero banner | Dark product banner |
| [`kflow-architecture.svg`](./kflow-architecture.svg) | README “Architecture at a glance” | Polished export; editable Mermaid in [`../../ARCHITECTURE.md`](../../ARCHITECTURE.md) |
| [`kflow-tools.png`](./kflow-tools.png) | README “Tools Kipps can call” | Mind map of tool inputs → tools → outputs |
| [`screenshots/`](./screenshots/) | README “Product snapshots” + future GIFs | Redacted product screenshots; keep PII and secrets masked |
| [`../../docs/diagrams/`](../diagrams/) | Technical Mermaid diagrams | Renders on GitHub and stays diffable |

## Rules

- Only add images after masking phone numbers, emails, names, keys, tokens, and
  customer data.
- Prefer SVG for diagrams/banners; PNG or WebP for screenshots; keep files small.
- Export Excalidraw visuals as SVG with **Embed scene** plus the `.excalidraw`
  source under [`../diagrams/excalidraw/`](../diagrams/excalidraw/).
- Link every asset somewhere; don't commit unused images.
