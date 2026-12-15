/**
 * Coalesce saves from controlled inputs.
 *
 * Batch and demo forms call their action on every keystroke. Without this, one
 * PATCH per character reaches the API and responses can land out of order.
 * `schedule` keeps one timer per logical field (usually a batch id): the last
 * change wins, earlier ones never leave the browser.
 */
export class SaveQueue {
  private timers = new Map<string, ReturnType<typeof setTimeout>>();

  constructor(private readonly delay = 400) {}

  schedule(key: string, run: () => Promise<void>): void {
    const existing = this.timers.get(key);
    if (existing) clearTimeout(existing);
    this.timers.set(
      key,
      setTimeout(() => {
        this.timers.delete(key);
        void run();
      }, this.delay),
    );
  }

  cancel(key: string): void {
    const existing = this.timers.get(key);
    if (existing) clearTimeout(existing);
    this.timers.delete(key);
  }
}
