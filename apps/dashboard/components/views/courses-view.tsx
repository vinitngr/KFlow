"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { Button, Chip, Kpi, Lozenge, Pill, Track } from "@/components/ui/primitives";
import { formatCourseMode } from "@/lib/course-schedule";
import { canManageTeam } from "@/lib/roles";
import { inr, sum } from "@/lib/utils";

export function CoursesView() {
  const router = useRouter();
  const { user } = useAuth();
  const { data, courseActions } = useKFlow();
  const [filter, setFilter] = useState("all");
  const canManageCourses = canManageTeam(user?.role ?? "");

  const lives = data.courses.filter((c) => c.status === "Live");
  const enr = sum(lives.map((c) => c.enrolled)) || 1;
  const list = data.courses.filter(
    (c) => filter === "all" || c.cat === filter || c.mode === filter || (filter === "Draft" && c.status === "Draft")
  );

  const filters = ["all", "Tech", "Non-tech", "Online", "Remote live", "Draft"];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Courses</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Courses</h1>
        <div className="text-[13px] text-mute">Catalog, batches, learner progress and where people drop off.</div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Live courses" value={lives.length} detail={`${data.courses.length - lives.length} in draft`} />
          <Kpi label="Active learners" value={sum(lives.map((c) => c.enrolled)).toLocaleString("en-IN")} detail="across all courses" />
          <Kpi label="Avg completion" value={`${Math.round(sum(lives.map((c) => c.comp * c.enrolled)) / enr)}%`} detail="weighted by learners" />
          <Kpi label="Avg rating" value={(sum(lives.map((c) => c.rating * c.enrolled)) / enr).toFixed(1)} detail="out of 5" />
        </div>

        <div className="mt-[18px] flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {filters.map((k) => (
              <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>
                {k === "all" ? "All" : k === "Draft" ? "Drafts" : formatCourseMode(k)}
              </Chip>
            ))}
          </div>
          <span className="flex-1" />
          {canManageCourses ? (
            <Button variant="pri" onClick={() => router.push("/courses/new")}>+ New course</Button>
          ) : null}
        </div>

        <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
          <thead>
            <tr>
              {["Course", "Format", "Batches", "Price", "Learners", "Avg progress", "Completion", "Rating", "Biggest drop", "Status", ""].map((h) => (
                <th key={h || "actions"} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.map((c) => {
              const demand = c.demand ? data.demand.find((d) => d.id === c.demand) : undefined;
              const open = () => router.push(`/courses/${c.id}`);
              return (
                <tr
                  key={c.id}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") open();
                  }}
                  onClick={open}
                  className="cursor-pointer border-t border-line hover:bg-col/60 focus:bg-col/60 focus:outline-none"
                >
                  <td className="px-3.5 py-2.5 align-top">
                    <b className="text-[13px] font-semibold">{c.title}</b>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <Lozenge tone={c.cat === "Tech" ? "brand" : "accent"}>{c.cat}</Lozenge>
                      <span className="font-mono text-[11px] text-mute">{c.id}</span>
                    </div>
                  </td>
                  <td className="px-3.5 py-2.5 align-top text-[13px]">{formatCourseMode(c.mode)}</td>
                  <td className="px-3.5 py-2.5 align-top text-[13px] tabular-nums">
                    {c.batches.length}
                    <small className="block text-[11px] text-mute">{c.batches.filter((b) => b.status === "enrolling").length} enrolling</small>
                  </td>
                  <td className="px-3.5 py-2.5 align-top text-[13px] font-medium tabular-nums">{inr(c.price)}</td>
                  <td className="px-3.5 py-2.5 align-top text-[13px]">
                    {c.enrolled ? c.enrolled.toLocaleString("en-IN") : <span className="text-mute">{demand ? `${demand.wait} waiting` : "—"}</span>}
                  </td>
                  <td className="px-3.5 py-2.5 align-top">
                    <div className="flex items-center gap-2.5 text-xs">
                      <Track value={c.prog} tone={c.prog >= 60 ? "success" : "brand"} className="w-[92px]" />
                      <em className="w-8 text-right font-mono text-[11px] font-medium not-italic text-mute">{c.prog}%</em>
                    </div>
                  </td>
                  <td className="px-3.5 py-2.5 align-top text-[13px] tabular-nums">{c.enrolled ? `${c.comp}%` : "—"}</td>
                  <td className="px-3.5 py-2.5 align-top text-[13px] tabular-nums">{c.enrolled ? `★ ${c.rating.toFixed(1)}` : "—"}</td>
                  <td className="px-3.5 py-2.5 align-top text-[12.5px]">
                    {c.enrolled ? (
                      <span className={c.rating < 4.3 ? "text-danger" : "text-warn"}>M{c.drop.m} · {c.drop.name}</span>
                    ) : (
                      <span className="text-mute">No data yet</span>
                    )}
                  </td>
                  <td className="px-3.5 py-2.5 align-top">
                    <Pill tone={c.status === "Live" ? "success" : "warn"}>{c.status}</Pill>
                  </td>
                  <td className="px-3.5 py-2.5 align-top text-right">
                    {canManageCourses ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={(e) => {
                          e.stopPropagation();
                          courseActions.deleteCourse(c.id);
                        }}
                      >
                        Delete
                      </Button>
                    ) : null}
                  </td>
                </tr>
              );
            })}
            {list.length === 0 ? (
              <tr><td colSpan={11} className="py-[22px] text-center text-[12.5px] text-mute">No courses</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </>
  );
}
