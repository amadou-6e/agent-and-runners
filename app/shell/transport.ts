const link = location.hash.slice(1);
if (link) {
  sessionStorage.setItem("agent-and-runners-capability", link);
  history.replaceState(null, "", location.pathname + location.search);
}

export function localFetch(path: string, init?: RequestInit): Promise<Response> {
  const headers = new Headers(init?.headers);
  const capability = sessionStorage.getItem("agent-and-runners-capability");
  if (capability) headers.set("Authorization", "Bearer " + capability);
  return fetch(path, { ...init, headers });
}
