import type { AccountSession } from "./accountSession";
import type { SavedImageView } from "./savedImageState";

type Waiter = { key: string; view: SavedImageView; start: () => void; cancel: () => void };
type Queue = { active: string | null; closed: boolean; waiting: Waiter[] };
const queues = new WeakMap<AccountSession, Queue>();
const MAX_WAITING = 16;
const MAX_WAIT_MS = 30_000;

function advance(queue: Queue): void {
  if (!queue.closed && !queue.active) queue.waiting.shift()?.start();
}
function ownedQueue(account: AccountSession): Queue {
  let queue = queues.get(account);
  if (!queue) {
    const owned: Queue = { active: null, closed: false, waiting: [] };
    queue = owned; queues.set(account, owned);
    account.cleanupOnInvalidation(() => {
      owned.closed = true;
      for (const item of [...owned.waiting]) item.cancel();
      queues.delete(account);
    });
  }
  return queue;
}

/** Tab-local backpressure only: no credentials, cached bytes, retries or server authority. */
export function acquirePresentationTurn(
  account: AccountSession, signal: AbortSignal, view: SavedImageView, reportId: string
): Promise<() => void> {
  if (signal.aborted) return Promise.reject(new Error("Artwork request cancelled."));
  const queue = ownedQueue(account), key = view + ":" + reportId;
  if (queue.active === key || queue.waiting.some(item => item.key === key))
    return Promise.reject(new Error("Artwork is already scheduled."));
  if (queue.waiting.length >= MAX_WAITING) return Promise.reject(new Error("Artwork queue is full."));
  return new Promise((resolve, reject) => {
    let waiting = true;
    const clear = () => { clearTimeout(timer); signal.removeEventListener("abort", cancel); };
    const remove = () => {
      const index = queue.waiting.indexOf(item);
      if (index >= 0) queue.waiting.splice(index, 1);
    };
    const cancel = () => {
      if (!waiting) return;
      waiting = false; remove(); clear();
      reject(new Error("Artwork request did not start."));
      advance(queue);
    };
    const timer = setTimeout(cancel, MAX_WAIT_MS);
    const item: Waiter = {
      key, view, cancel,
      start: () => {
        if (!waiting) return;
        waiting = false; clear(); queue.active = key;
        let released = false;
        resolve(() => {
          if (released) return;
          released = true; queue.active = null; advance(queue);
        });
      }
    };
    signal.addEventListener("abort", cancel, { once: true });
    // Current report artwork precedes unsent Library decoration.
    const nextThumbnail = view !== "thumbnail" ? queue.waiting.findIndex(value => value.view === "thumbnail") : -1;
    if (nextThumbnail < 0) queue.waiting.push(item);
    else queue.waiting.splice(nextThumbnail, 0, item);
    advance(queue);
  });
}
