# Diagrams

Visual explanations of KFlow. Most diagrams are **Mermaid** so they live in
Markdown, render on GitHub, and change in the same commit as the code.

> Polished architecture export: [`../assets/kflow-architecture.svg`](../assets/kflow-architecture.svg)
> (embedded in the README). Editable Mermaid source: [`../../ARCHITECTURE.md`](../../ARCHITECTURE.md).
>
> **Live Excalidraw whiteboard** (payment, refund, escalation, demand, and tool flows):
> [open in Excalidraw](https://excalidraw.com/#json=rpoRsICPfhBDTNddSODY8,RoHX_h0a7eFgPFAWwQiFww).

## Diagram index

| Diagram | What it shows | Source |
| --- | --- | --- |
| System context | Kipps, KFlow API, dashboard, DB, Razorpay, email | [`system-context.md`](./system-context.md) |
| Architecture layers | Monorepo apps/packages and dependency rules | [`architecture.md`](./architecture.md) |
| Tool call flow | Kipps → `/api/tools/*` auth, validation, service, response | [`tool-call-flow.md`](./tool-call-flow.md) |
| Payment & enrollment | Enroll → order → Razorpay link → signed webhook | [`payment-and-enrollment.md`](./payment-and-enrollment.md) |
| Data model | Core tables and relationships | [`data-model.md`](./data-model.md) |
| Auth & roles | Owner claim bootstrap, session gate, role ladder | [`auth-and-roles.md`](./auth-and-roles.md) |
| Demand & tags | Waitlist capture, dedupe, Kipps tag mirror | [`demand-and-tags.md`](./demand-and-tags.md) |
| Deployment | Local dev and Docker Compose topologies | [`deployment.md`](./deployment.md) |

## Mermaid or Excalidraw? Use both, for different jobs

| Use Mermaid when… | Use Excalidraw when… |
| --- | --- |
| The diagram explains code/architecture and should be reviewed in PRs | The diagram is a polished story slide, demo visual, or whiteboard sketch |
| You want it to render inline on GitHub with zero build step | You want hand-drawn styling, freeform layout, or annotated screenshots |
| The source should stay a diffable code block | You want to edit it visually and share an image |

**Rule of thumb:** keep the technical source of truth in Mermaid; add
Excalidraw when a visual is worth showing in a pitch/video or README hero.

### Adding your Excalidraw diagrams (recommended workflow)

1. **Export and commit the image**, don't rely only on a share link. In
   Excalidraw: menu → **Export image** → choose **SVG** (crisp at any size,
   works in GitHub Markdown) or **PNG** if you need raster.
   - Tick **Embed scene** if you export SVG/PNG; that embeds the editable
     Excalidraw data inside the image, so anyone can drag-drop it back into
     Excalidraw later.
2. **Also save the source** as `docs/diagrams/excalidraw/<name>.excalidraw`
   (it is plain JSON and diffs acceptably), or keep a link to the editable
   file in the caption. The share link alone is fragile — it can expire or
   point at a private room.
3. Put files under `docs/diagrams/excalidraw/` with kebab-case names, e.g.:

   ```text
   docs/diagrams/excalidraw/
     system-overview.svg
     demo-flow.svg
     roadmap.svg
   ```

4. Embed in Markdown:

   ```markdown
   ![KFlow system overview](./diagrams/excalidraw/system-overview.svg)

   > Editable source: [`system-overview.excalidraw`](./diagrams/excalidraw/system-overview.excalidraw)
   ```

5. Link the Excalidraw diagram from the relevant doc (README hero, use-case
   doc, or video script) and keep the Mermaid version for technical detail if
   both exist. Don't duplicate the same explanation twice without a reason.

### Product screenshots (add later)

For real screenshots/GIFs, save them under `docs/assets/screenshots/` with
kebab-case names (e.g. `overview.png`, `courses.png`, `enrollment-flow.gif`)
and embed them in the README product tour or as a gallery table. Prefer
screenshots + Excalidraw exports for the README; keep Mermaid for technical
diagrams and deep links. Optimize PNGs (or use WebP) so the repo stays light.

See [`excalidraw/README.md`](./excalidraw/README.md) for the drop-in checklist.

### Current boundary diagrams

The readiness and video-era diagrams you draw in Excalidraw can cover the
story arcs that Mermaid doesn't tell well:

- **Hero / product one-pager** — learner → WhatsApp → Kipps AI → KFlow → team.
- **5-minute demo arc** — what to click in the dashboard for the demo.
- **Before / after** — manual ops chaos vs KFlow workspace.
- **Roadmap** — shipped vs next vs blocked-on-Kipps.

Keep the live contracts and flows in the Mermaid files above.
