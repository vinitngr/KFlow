"use client";

import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/cn";

export interface SelectOption {
  value: string;
  label: ReactNode;
  group?: string;
  disabled?: boolean;
}

/** Styled select trigger + portal popup. Native <select> popups are painted by
 *  the OS/browser and can't be themed, so we render our own listbox. */
export function Select({
  value,
  onChange,
  options,
  className,
  disabled,
  placeholder = "Select…",
  id,
  minWidth = 180,
  "aria-label": ariaLabel,
}: {
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  className?: string;
  disabled?: boolean;
  placeholder?: string;
  id?: string;
  minWidth?: number;
  "aria-label"?: string;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [menuStyle, setMenuStyle] = useState<CSSProperties>({});
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  const selectedIndex = options.findIndex((option) => option.value === value);
  const selected = selectedIndex >= 0 ? options[selectedIndex] : undefined;

  const enabledIndexes = options.reduce<number[]>((acc, option, index) => {
    if (!option.disabled) acc.push(index);
    return acc;
  }, []);

  const updatePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const width = Math.min(Math.max(rect.width, minWidth), window.innerWidth - 16);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const spaceBelow = window.innerHeight - rect.bottom - 8;
    const spaceAbove = rect.top - 8;
    const estimated = Math.min(300, options.length * 34 + 12);
    const up = spaceBelow < Math.min(estimated, 180) && spaceAbove > spaceBelow;
    const maxHeight = Math.max(120, Math.min(300, up ? spaceAbove : spaceBelow));
    setMenuStyle(
      up
        ? { left, width, bottom: window.innerHeight - rect.top + 4, maxHeight }
        : { left, width, top: rect.bottom + 4, maxHeight }
    );
  }, [minWidth, options.length]);

  useLayoutEffect(() => {
    if (!open) return;
    updatePosition();
    const handle = () => updatePosition();
    window.addEventListener("resize", handle);
    window.addEventListener("scroll", handle, true);
    return () => {
      window.removeEventListener("resize", handle);
      window.removeEventListener("scroll", handle, true);
    };
  }, [open, updatePosition]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (triggerRef.current?.contains(target) || menuRef.current?.contains(target)) return;
      setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown, true);
    return () => document.removeEventListener("pointerdown", onPointerDown, true);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const item = menuRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`);
    item?.scrollIntoView({ block: "nearest" });
  }, [open, active]);

  function openMenu() {
    if (disabled) return;
    setActive(selectedIndex >= 0 ? selectedIndex : (enabledIndexes[0] ?? 0));
    setOpen(true);
  }

  function choose(index: number) {
    const option = options[index];
    if (!option || option.disabled) return;
    onChange(option.value);
    setOpen(false);
    triggerRef.current?.focus();
  }

  function move(direction: 1 | -1) {
    if (!enabledIndexes.length) return;
    const current = enabledIndexes.indexOf(active);
    const next =
      current === -1
        ? direction === 1
          ? 0
          : enabledIndexes.length - 1
        : (current + direction + enabledIndexes.length) % enabledIndexes.length;
    setActive(enabledIndexes[next]);
  }

  function onTriggerKeyDown(event: ReactKeyboardEvent<HTMLButtonElement>) {
    if (disabled) return;
    switch (event.key) {
      case "ArrowDown":
      case "ArrowUp":
        event.preventDefault();
        if (!open) openMenu();
        else move(event.key === "ArrowDown" ? 1 : -1);
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        if (!open) openMenu();
        else choose(active);
        break;
      case "Home":
        if (open) {
          event.preventDefault();
          setActive(enabledIndexes[0] ?? 0);
        }
        break;
      case "End":
        if (open) {
          event.preventDefault();
          setActive(enabledIndexes[enabledIndexes.length - 1] ?? 0);
        }
        break;
      case "Escape":
        if (open) {
          event.preventDefault();
          setOpen(false);
        }
        break;
      case "Tab":
        if (open) setOpen(false);
        break;
    }
  }

  let lastGroup: string | undefined;
  const rows: ReactNode[] = [];
  options.forEach((option, index) => {
    if (option.group && option.group !== lastGroup) {
      rows.push(
        <div
          key={`group-${option.group}-${index}`}
          className="px-2.5 pt-2 pb-1 text-[10.5px] font-semibold tracking-[0.06em] text-mute uppercase"
        >
          {option.group}
        </div>
      );
    }
    lastGroup = option.group;
    const isSelected = index === selectedIndex;
    const isActive = index === active;
    rows.push(
      <button
        key={`${option.value}-${index}`}
        type="button"
        role="option"
        aria-selected={isSelected}
        disabled={option.disabled}
        data-index={index}
        onMouseEnter={() => setActive(index)}
        onClick={() => choose(index)}
        className={cn(
          "flex w-full items-center justify-between gap-3 rounded-lg px-2.5 py-1.5 text-left text-[13px] transition-colors",
          isSelected
            ? "bg-brand-bg font-medium text-brand-dark"
            : isActive
              ? "bg-col text-ink"
              : "text-ink",
          option.disabled && "pointer-events-none opacity-40"
        )}
      >
        <span className="min-w-0 truncate">{option.label}</span>
        {isSelected ? (
          <svg
            className="flex-none text-brand"
            width="14"
            height="14"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M3.5 8.5l3 3 6-7" />
          </svg>
        ) : null}
      </button>
    );
  });

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        id={id}
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        onClick={() => (open ? setOpen(false) : openMenu())}
        onKeyDown={onTriggerKeyDown}
        className={cn(
          "inline-flex min-w-0 cursor-pointer items-center justify-between gap-2 text-left outline-none transition-[border-color,box-shadow] focus:border-brand focus:ring-2 focus:ring-brand/20 disabled:cursor-not-allowed disabled:opacity-60",
          className
        )}
      >
        <span className={cn("min-w-0 flex-1 truncate", !selected && "text-mute")}>
          {selected ? selected.label : placeholder}
        </span>
        <svg
          className={cn("pointer-events-none flex-none text-mute transition-transform duration-150", open && "rotate-180")}
          width="12"
          height="12"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M4 6l4 4 4-4" />
        </svg>
      </button>
      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={menuRef}
              id={listId}
              role="listbox"
              aria-label={ariaLabel}
              className="fixed z-[1000] overflow-y-auto rounded-xl border border-line bg-card p-1 shadow-[0_12px_36px_-8px_rgba(9,30,66,0.3),0_0_0_1px_rgba(9,30,66,0.04)] animate-[pop_.12s_ease-out]"
              style={menuStyle}
            >
              {rows.length ? rows : <div className="px-2.5 py-2 text-[12.5px] text-mute">No options</div>}
            </div>,
            document.body
          )
        : null}
    </>
  );
}
