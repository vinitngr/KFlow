export function RefundPolicyAlerts({
  outsideWindow,
  processingOverdue,
  progressOverLimit,
}: {
  outsideWindow: boolean;
  processingOverdue: boolean;
  progressOverLimit: boolean;
}) {
  if (!outsideWindow && !processingOverdue && !progressOverLimit) return null;
  return (
    <div className="flex flex-wrap gap-1.5" aria-label="Refund policy alerts">
      {outsideWindow && <span className="rounded bg-danger-bg px-1.5 py-0.5 text-[10px] font-semibold text-danger">Outside refund window</span>}
      {processingOverdue && <span className="rounded bg-danger-bg px-1.5 py-0.5 text-[10px] font-semibold text-danger">Processing overdue</span>}
      {progressOverLimit && <span className="rounded bg-danger-bg px-1.5 py-0.5 text-[10px] font-semibold text-danger">Over progress limit</span>}
    </div>
  );
}
