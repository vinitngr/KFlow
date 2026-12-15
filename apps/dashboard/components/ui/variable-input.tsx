"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { cn } from "@/lib/cn";

export interface VariableDef {
  /** Token path inserted as `{{path}}`, e.g. `contact.name`. */
  path: string;
  label: string;
  /** Recipient variables resolve per person; shared ones resolve once for the whole send. */
  scope: "recipient" | "shared";
  hint: string;
  example: string;
}

/** Replace `{{path}}` tokens with resolved values; unknown tokens stay as they are. */
export function resolveVariableTokens(text: string, resolve: (path: string) => string): string {
  return text.replace(/{{([\w.]+)}}/g, (match, path: string) => resolve(path) || match);
}

interface SlashState {
  /** Index in the value where the replacement starts (the `/`, or the caret when opened by button). */
  start: number;
  /** Caret index when the menu opened. */
  end: number;
  query: string;
}

/** Find a `/query` fragment right before the caret, anchored at start or after whitespace. */
function detectSlash(value: string, caret: number): SlashState | null {
  let i = caret - 1;
  while (i >= 0 && /[\w.]/.test(value[i])) i--;
  if (i < 0 || value[i] !== "/") return null;
  if (i > 0 && !/\s/.test(value[i - 1])) return null;
  return { start: i, end: caret, query: value.slice(i + 1, caret) };
}

/**
 * Drop-in text input with a `/` variable picker.
 * Type `/` (or click the `/` button) to list `variables`; arrows navigate, Enter/Tab
 * insert `{{path}}`, Esc dismisses, typing filters by path or label.
 * Swap any plain <input> for this and pass the variables available to that field.
 */
export function VariableInput({
  id,
  value,
  onChange,
  variables,
  placeholder,
  className,
  autoFocus,
  "aria-label": ariaLabel,
}: {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  variables: VariableDef[];
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
  "aria-label"?: string;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [slash, setSlash] = useState<SlashState | null>(null);
  const [active, setActive] = useState(0);

  const query = (slash?.query ?? "").toLowerCase();
  const matches = slash
    ? variables.filter(
        (v) => !query || v.path.toLowerCase().includes(query) || v.label.toLowerCase().includes(query),
      )
    : [];
  const activeIdx = matches.length ? Math.min(active, matches.length - 1) : 0;

  const onPick = (v: VariableDef) => {
    if (!slash) return;
    const el = inputRef.current;
    const current = el?.value ?? value;
    const token = `{{${v.path}}}`;
    const next = current.slice(0, slash.start) + token + current.slice(slash.end);
    const caret = slash.start + token.length;
    onChange(next);
    setSlash(null);
    setActive(0);
    // Restore focus/caret after React applies the new value.
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(caret, caret);
    });
  };

  const openMenu = () => {
    const el = inputRef.current;
    if (!el) return;
    el.focus();
    const caret = el.selectionStart ?? el.value.length;
    setSlash({ start: caret, end: caret, query: "" });
    setActive(0);
  };

  const handleChange = (nextValue: string, caret: number) => {
    onChange(nextValue);
    setSlash(detectSlash(nextValue, caret));
    setActive(0);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (!slash) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (matches.length) setActive((activeIdx + 1) % matches.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (matches.length) setActive((activeIdx - 1 + matches.length) % matches.length);
    } else if (e.key === "Enter" || e.key === "Tab") {
      if (matches[activeIdx]) {
        e.preventDefault();
        onPick(matches[activeIdx]);
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      setSlash(null);
    }
  };

  return (
    <div className="relative">
      <input
        ref={inputRef}
        id={id}
        value={value}
        autoFocus={autoFocus}
        aria-label={ariaLabel}
        placeholder={placeholder}
        className={cn(
          "h-9 w-full rounded-md border border-line-2 pr-9 pl-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg",
          className,
        )}
        onChange={(e) => handleChange(e.target.value, e.currentTarget.selectionStart ?? e.target.value.length)}
        onKeyDown={onKeyDown}
        onKeyUp={(e) => {
          if (["ArrowDown", "ArrowUp", "Enter", "Tab", "Escape"].includes(e.key)) return;
          const el = e.currentTarget;
          setSlash(detectSlash(el.value, el.selectionStart ?? el.value.length));
          setActive(0);
        }}
        onClick={(e) => {
          const el = e.currentTarget;
          setSlash(detectSlash(el.value, el.selectionStart ?? el.value.length));
          setActive(0);
        }}
        onBlur={() => setSlash(null)}
      />
      <button
        type="button"
        aria-label="Insert variable"
        title="Insert a variable (or type / in the field)"
        onMouseDown={(e) => e.preventDefault()}
        onClick={openMenu}
        className="absolute top-1/2 right-1.5 grid h-6 w-6 -translate-y-1/2 place-items-center rounded border border-line bg-col font-mono text-[12px] font-semibold text-mute transition-colors hover:text-ink"
      >
        /
      </button>

      {slash ? (
        <div
          role="listbox"
          aria-label="Available variables"
          className="absolute top-full left-0 z-30 mt-1 w-[max(100%,290px)] overflow-hidden rounded-lg border border-line bg-card shadow-modal"
        >
          {matches.length ? (
            <div className="max-h-[250px] overflow-auto py-1">
              {matches.map((v, i) => (
                <button
                  key={v.path}
                  type="button"
                  role="option"
                  aria-selected={i === activeIdx}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onPick(v);
                  }}
                  onMouseEnter={() => setActive(i)}
                  className={cn(
                    "flex w-full items-center gap-2 px-2.5 py-1.5 text-left",
                    i === activeIdx ? "bg-brand-bg/60" : "hover:bg-col/60",
                  )}
                >
                  <span
                    className={cn(
                      "h-1.5 w-1.5 flex-none rounded-full",
                      v.scope === "recipient" ? "bg-brand" : "bg-amber",
                    )}
                  />
                  <span className="min-w-0">
                    <code className="block font-mono text-[11.5px] font-semibold text-ink">{v.path}</code>
                    <span className="block truncate text-[11px] text-mute">
                      {v.label} · {v.hint}
                    </span>
                  </span>
                  <span className="ml-auto max-w-[96px] flex-none truncate text-[10.5px] text-mute italic">
                    {v.example}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <div className="px-3 py-2.5 text-xs text-mute">No variable matches “/{slash.query}”</div>
          )}
          <div className="flex items-center justify-between gap-2 border-t border-line bg-col/50 px-2.5 py-1.5 text-[10px] text-mute">
            <span>
              <span className="text-brand">●</span> per recipient&ensp;
              <span className="text-amber">●</span> shared
            </span>
            <span>↑↓ · Enter · Esc</span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
