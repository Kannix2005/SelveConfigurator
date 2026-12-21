// Calls to the add-on backend, which forwards them to the Selve integration.

export class ApiError extends Error {
  /** kind: invalid | refused | gateway | integration | auth | unreachable | unknown_service | network */
  constructor(kind, detail) {
    super(detail || kind);
    this.kind = kind;
    this.detail = detail || "";
  }
}

const post = (body) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// The backend answers every call within its own time limit; this one is for a backend that hangs.
const TIMEOUT = 150000;

async function request(path, body) {
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), TIMEOUT);
  let response;
  let data = null;
  try {
    response = await fetch(path, { ...(body === undefined ? {} : post(body)), signal: abort.signal });
    data = await response.json().catch(() => null);
  } catch (err) {
    throw new ApiError("network", abort.signal.aborted ? "timeout" : String(err.message || err));
  } finally {
    clearTimeout(timer);
  }
  // Every answer of the backend is JSON; anything else comes from something in between.
  if (data === null || (!response.ok && !data.kind)) throw new ApiError("network", `HTTP ${response.status}`);
  return data;
}

/** A call the browser still sends while the page is being closed; nobody waits for the answer. */
export const callOnLeave = (service, data) =>
  fetch(`api/call/${service}`, { ...post(data), keepalive: true }).catch(() => {});

/** Call selve.<service>; resolves with its response, rejects with ApiError. */
export async function call(service, data = {}) {
  const answer = await request(`api/call/${service}`, data);
  if (!answer.ok) throw new ApiError(answer.kind, answer.error);
  return answer.result;
}

/** Several calls in one request. Resolves with one {ok, result | kind, error} per call. */
export const batch = (calls) => (calls.length ? request("api/batch", calls) : Promise.resolve([]));

export const getLog = (since = 0) => request(`api/log?since=${since}`);
export const clearLog = () => request("api/log/clear", {});
export const getInfo = () => request("api/info");
