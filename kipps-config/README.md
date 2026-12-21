# `kipps-config/`

Artifacts we hand to Kipps for the agent workspace. Nothing here calls Kipps or
contains secrets. `docs/kipps-setup.md` is the setup guide; this file is the
quick index.

## Paste order

1. **Prompt**
   - Production: [`PROMPT_PROD.md`](./PROMPT_PROD.md)
   - Development/test: prepend the block in [`PROMPT_DEV.md`](./PROMPT_DEV.md)
     to `PROMPT_PROD.md`
2. **Prompt variables** — [`prompt-variables.md`](./prompt-variables.md)
   explains the `{{...}}` block and the fallback rules. Kipps injects these
   values **inside the agent prompt only**, not into headers or tool arguments.
3. **Tools** — [`tools/`](./tools/) contains one OpenAI-style function JSON per
   tool. [`tools/Tool.md`](./tools/Tool.md) is the index and rules.
4. **Knowledge base** — [`kb/`](./kb/) holds the KFlow Edu learner KB: 8
   content docs + [`kb/00-index.md`](./kb/00-index.md) (document map, not
   required in Kipps). Attach all 8 to separate KB documents in Kipps; if only
   one KB document is allowed, upload [`kb/kflow-edu-kb.md`](./kb/kflow-edu-kb.md).
5. **Templates** — [`templates/templates.json`](./templates/templates.json)

## Rules

- No real tokens, phone numbers, emails, or customer data here.
- Do not invent Kipps endpoints, headers, or payload shapes. Record discoveries
  in [`../docs/kipps/discovery-log.md`](../docs/kipps/discovery-log.md) first.
- Keep tool names and arguments in sync with the dashboard/API contract docs.
- The tool JSON files describe the agent-facing contract; the backend routes are
  documented in [`../docs/kipps/tools-api.md`](../docs/kipps/tools-api.md).
- Prompt variable names and the injection block live in
  [`prompt-variables.md`](./prompt-variables.md).
