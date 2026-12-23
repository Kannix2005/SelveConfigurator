// Reading the data of a page; kept apart from Vue so it can be tested.

/**
 * reload(silent) for { data, loading, error, current } (each { value }). Never two reads at once;
 * one asked for during a read runs after it, because the running one may have read before the
 * change that prompted the call. `current` is true only after a good read with nothing pending.
 */
export function createLoader(load, { data, loading, error, current }) {
  let running = null;
  let next = null; // { silent, promise } of the read waiting behind the running one

  function run(silent) {
    running = load()
      .then((value) => {
        data.value = value;
        error.value = null;
        current.value = !next;
      })
      .catch((err) => {
        current.value = false;
        if (!silent || data.value === null) error.value = err;
      })
      .finally(() => {
        running = null;
        if (!next) loading.value = false;
      });
    return running;
  }

  return function reload(silent = false) {
    current.value = false;
    if (!silent) loading.value = true;
    if (next) {
      next.silent = next.silent && silent;
      return next.promise;
    }
    if (!running) return run(silent);
    next = { silent };
    next.promise = running.then(() => {
      const waiting = next;
      next = null;
      return run(waiting.silent);
    });
    return next.promise;
  };
}
