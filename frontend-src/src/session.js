// A search or teach-in of the gateway as a dialog sees it.

/**
 * Stops the gateway's mode when the dialog is left, also when that happens while the
 * start call is still on its way. start() resolves false if the dialog was left by then.
 */
export function createSession(start, stop) {
  let left = 0; // how often the dialog was left
  let active = false; // the gateway is (or may be) in that mode
  return {
    async start() {
      const before = left;
      try {
        await start();
      } finally {
        if (left !== before) await stop(); // a start that failed may still have arrived
      }
      if (left !== before) return false;
      active = true;
      return true;
    },
    /** The gateway has ended the mode itself. */
    ended() {
      active = false;
    },
    async leave() {
      left += 1;
      if (!active) return;
      active = false;
      await stop();
    },
  };
}

/** The entry a teach-in has added: ids before and after it (null if unknown). Null if there is none. */
export function taughtId(before, after) {
  if (!before || !after) return null;
  return after.find((id) => !before.includes(id)) ?? null;
}

/** fn, but a call while the last one is still running does nothing. */
export function oneAtATime(fn) {
  let busy = false;
  return async (...args) => {
    if (busy) return undefined;
    busy = true;
    try {
      return await fn(...args);
    } finally {
      busy = false;
    }
  };
}
