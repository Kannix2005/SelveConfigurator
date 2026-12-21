// Dead man's operation while end positions are set (specification 4.1.3): the drive
// moves from a drive command until it is told that the button was released.

/**
 * Sends the commands in the order the user caused them, one after the other.
 * `send(name)` sends one function to the drive. `state` is kept up to date:
 * held (button held down), pending (commands on their way), moved (driven since
 * the last store), unsure (the drive could not be told to stop).
 */
export function createDeadMan(send, state) {
  Object.assign(state, { held: null, pending: 0, moved: false, unsure: false });
  let queue = Promise.resolve();

  function enqueue(task) {
    state.pending += 1;
    const run = queue.then(task).finally(() => {
      state.pending -= 1;
    });
    queue = run.catch(() => {});
    return run;
  }

  const twice = (name) => send(name).catch(() => send(name));

  // Whatever stops the drive has to arrive; if it does not, the user has to know.
  const stopping = (task) => enqueue(async () => {
    try {
      await task();
      state.unsure = false;
    } catch (err) {
      state.unsure = true;
      throw err;
    }
  });

  return {
    /** A drive button goes down. */
    press(name) {
      if (state.held) return Promise.resolve();
      state.held = name;
      state.moved = true;
      return enqueue(() => send(name));
    },
    /** The button comes up: after the drive command, never before it. */
    release() {
      if (!state.held) return Promise.resolve();
      state.held = null;
      return stopping(() => twice("KEYRELEASE").catch(() => send("DRIVESTOP")));
    },
    /** Stop whatever is going on. */
    stop() {
      state.held = null;
      return stopping(async () => {
        await send("KEYRELEASE").catch(() => {});
        await twice("DRIVESTOP");
      });
    },
    /** Store the position the drive has stopped at. */
    async store() {
      await enqueue(() => send("STOREPOSITION"));
      state.moved = false;
    },
  };
}
