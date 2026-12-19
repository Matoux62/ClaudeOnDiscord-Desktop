export const state = {};

export const ready = window.pywebview?.api
  ? Promise.resolve()
  : new Promise((resolve) => window.addEventListener("pywebviewready", resolve, { once: true }));

export async function call(method, ...args) {
  const result = await window.pywebview.api[method](...args);
  if (!result.ok) throw new Error(result.error);
  return result.data;
}

export async function refresh() {
  const snapshot = await call("snapshot");
  Object.assign(state, snapshot, { calls: new Map(snapshot.calls.map((c) => [c.id, c])) });
}

export async function save(changes) {
  state.settings = await call("update_settings", changes);
}
