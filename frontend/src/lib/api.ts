export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      detail = body.detail || detail;
    } catch {
      // Keep the HTTP status when the response body is not JSON.
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function formatPercent(value?: number): string {
  return typeof value === "number" ? `${(value * 100).toFixed(1)}%` : "N/A";
}

export function formatDecimal(value?: number, digits = 4): string {
  return typeof value === "number" ? value.toFixed(digits) : "N/A";
}
