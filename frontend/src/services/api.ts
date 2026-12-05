export async function api<T = unknown>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const r = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) {
    let reason = `Request failed (${r.status})`;
    try {
      reason = JSON.stringify((await r.json()).detail ?? reason);
    } catch {
      /* non-JSON proxy response */
    }
    throw new Error(reason);
  }
  return r.json();
}
