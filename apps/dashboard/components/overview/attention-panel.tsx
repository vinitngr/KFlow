import Link from "next/link";
import { Icon } from "@/components/ui/icons";

export interface AttentionItem {
  key: string;
  label: string;
  detail: string;
  count: number;
  href: string;
}

const COUNT_CLASS: Record<string, string> = {
  refunds: "text-amber",
  requests: "text-[#8fb2ff]",
  payments: "text-[#ff9b91]",
  demand: "text-[#7ee0a0]",
};

export function AttentionPanel({
  items,
  total,
  summary,
}: {
  items: AttentionItem[];
  total: number;
  summary: string;
}) {
  const waiting = items.filter((item) => item.count > 0);

  return (
    <div className="flex h-full w-full flex-col rounded-xl bg-nav px-5 py-4 text-white">
      <div className="flex items-start gap-3.5">
        <b className="text-[44px] leading-none font-bold tracking-[-0.03em] text-amber">{total}</b>
        <div className="min-w-0 pt-0.5">
          <h3 className="text-[14px] font-semibold tracking-[-0.01em]">Needs your attention</h3>
          <p className="mt-0.5 text-[12px] text-nav-2">{summary}</p>
        </div>
      </div>

      {waiting.length ? (
        <div className="mt-4 grid flex-1 content-center gap-2">
          {waiting.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              className="group flex items-center gap-3 rounded-lg bg-white/[0.07] px-3.5 py-2.5 transition-colors hover:bg-white/[0.14]"
            >
              <b className={`w-7 flex-none text-[20px] leading-none font-bold tracking-[-0.02em] ${COUNT_CLASS[item.key] ?? "text-white"}`}>
                {item.count}
              </b>
              <span className="min-w-0 flex-1">
                <b className="block truncate text-[12.5px] font-semibold">{item.label}</b>
                <span className="mt-0.5 block truncate text-[11px] text-nav-2">{item.detail}</span>
              </span>
              <span aria-hidden="true" className="text-[15px] text-nav-2 transition-colors group-hover:text-white">
                →
              </span>
            </Link>
          ))}
        </div>
      ) : (
        <div className="mt-4 grid flex-1 place-items-center rounded-lg bg-white/[0.06] px-4 py-7 text-center">
          <div>
            <span className="mx-auto mb-2 grid h-8 w-8 place-items-center rounded-full bg-white/10 text-white">
              <Icon name="check" size={15} />
            </span>
            <div className="text-[13px] font-semibold">Nothing waiting right now</div>
            <div className="mt-0.5 text-[11px] text-nav-2">Refunds, requests and payments are clear.</div>
          </div>
        </div>
      )}
    </div>
  );
}
