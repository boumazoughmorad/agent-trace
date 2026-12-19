export async function fetchJson(url) {
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body && body.detail) detail = String(body.detail);
    } catch (_err) {
      // ignore non-JSON error body
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

export function fmtBytes(bytes) {
  if (bytes == null) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function fmtDate(epochSeconds) {
  if (!epochSeconds) return "-";
  return new Date(epochSeconds * 1000).toISOString().replace("T", " ").slice(0, 16);
}
