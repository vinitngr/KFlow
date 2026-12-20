"use client";

import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useRefunds } from "@/hooks/use-refunds";
import { useTeam } from "@/hooks/use-team";
import { useOverviewData } from "@/hooks/use-overview-data";
import { canManageTeam } from "@/lib/roles";
import { AttentionPanel, type AttentionItem } from "@/components/overview/attention-panel";
import { MoneyPanel } from "@/components/overview/money-panel";
import { DemandPanel } from "@/components/overview/demand-panel";
import { CoursesPanel } from "@/components/overview/courses-panel";
import { TeamLoadPanel } from "@/components/overview/team-load-panel";
import { ActivityPanel } from "@/components/overview/activity-panel";
import { inr, sum } from "@/lib/utils";

export function OverviewView() {
  const { data, demandDaily, goAndOpen } = useKFlow();
  const { refunds } = useRefunds();
  const { user } = useAuth();
  const { members, loading: teamLoading, error: teamError, reload: reloadTeam } = useTeam();
  const isAdmin = canManageTeam(user?.role ?? "");
  const overview = useOverviewData(isAdmin);

  const openRef = refunds.filter((refund) => refund.status !== "COMPLETED" && refund.status !== "DECLINED");
  const refVal = sum(openRef.map((refund) => refund.amount ?? 0));
  const review = refunds.filter((refund) => refund.status === "MANUAL_REVIEW").length;
  const openRequests = overview.requests.filter((request) => request.status === "open").length;

  const activeMembers = members.filter((member) => member.status === "active");
  const openChats = sum(activeMembers.map((member) => member.openAssignments));

  const lives = data.courses.filter((course) => course.status === "Live");

  const activeDemand = data.demand.filter((signal) => signal.status !== "live");
  const asks = sum(activeDemand.map((signal) => signal.asks));
  const waiting = sum(activeDemand.map((signal) => signal.waitlistCount));
  const potential = sum(activeDemand.map((signal) => signal.potentialRevenue));

  const { awaiting, overdue } = overview.enrollmentCounts;
  const attentionCount = review + openRequests + overdue;
  const attentionItems: AttentionItem[] = [
    {
      key: "refunds",
      label: "Refund claims to review",
      detail: `${openRef.length} open · ${inr(refVal)} matched`,
      count: review,
      href: "/refunds",
    },
    {
      key: "requests",
      label: "Open learner requests",
      detail: "Logged by Kipps, waiting for a reply",
      count: openRequests,
      href: "/requests",
    },
    {
      key: "payments",
      label: "Overdue payments",
      detail: `${awaiting} awaiting · ${overdue} past grace`,
      count: overdue,
      href: "/enrollments",
    },
    {
      key: "demand",
      label: "Demand topics to review",
      detail: `${asks} unmet asks · ${waiting} people waiting`,
      count: data.demand.filter((signal) => signal.status === "detected").length,
      href: "/demand",
    },
  ];

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4 px-8 pt-[22px]">
        <div>
          <div className="text-xs text-mute">Workspace / Overview</div>
          <div className="mt-0.5 flex items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-[-0.02em]">Overview</h1>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-success-bg px-2 py-0.5 text-[10px] font-semibold tracking-wide text-success uppercase">
              <span className="h-1.5 w-1.5 rounded-full bg-success" />
              Live
            </span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-[13px] text-mute">
          <span>
            <b className="mr-1 text-[17px] font-bold tracking-[-0.02em] text-ink">{lives.length}</b>
            live course{lives.length === 1 ? "" : "s"}
          </span>
          <span>
            <b className="mr-1 text-[17px] font-bold tracking-[-0.02em] text-ink">{openChats}</b>
            open chat{openChats === 1 ? "" : "s"}
          </span>
          <span>
            <b className="mr-1 text-[17px] font-bold tracking-[-0.02em] text-ink">{asks}</b>
            unmet ask{asks === 1 ? "" : "s"}
          </span>
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        {overview.error || teamError ? (
          <div
            role="alert"
            className="mb-3.5 flex flex-wrap items-center gap-2 rounded-lg border border-warn/30 bg-warn-bg px-3 py-2 text-[12px] text-warn"
          >
            <span className="flex-1">{overview.error ?? teamError}</span>
            <button
              type="button"
              onClick={() => {
                overview.refresh();
                void reloadTeam();
              }}
              className="rounded border border-warn/40 px-2 py-1 font-medium"
            >
              Retry
            </button>
          </div>
        ) : null}

        <div className="grid gap-3.5 lg:grid-cols-12">
          <div className="min-w-0 lg:col-span-7">
            <AttentionPanel
              items={attentionItems}
              total={attentionCount}
              summary={`${review} refunds · ${openRequests} requests · ${overdue} overdue`}
            />
          </div>

          <div className="min-w-0 lg:col-span-5">
            <MoneyPanel
              openRefCount={openRef.length}
              refVal={refVal}
              review={review}
              counts={overview.enrollmentCounts}
              loading={overview.loading}
            />
          </div>

          <div className="min-w-0 lg:col-span-12">
            <DemandPanel
              days={demandDaily}
              signals={activeDemand}
              asks={asks}
              waiting={waiting}
              potential={potential}
              onOpen={(id) => goAndOpen("/demand", "demand", id)}
            />
          </div>

          <div className="min-w-0 lg:col-span-8">
            <CoursesPanel courses={data.courses} />
          </div>

          <div className="flex min-w-0 flex-col gap-3.5 lg:col-span-4">
            <TeamLoadPanel members={members} loading={teamLoading} error={teamError} />
            {isAdmin ? <ActivityPanel events={overview.activity} loading={overview.loading} /> : null}
          </div>
        </div>
      </div>
    </>
  );
}
