const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export async function api(path, body) {
  const response = await fetch(`${API_URL}${path}`, body ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  } : undefined);
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

export const inr = (v) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(v || 0);
export const views = (v) => new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 }).format(v || 0);
export const PREFERENCES = { balanced: "Balanced", safer: "Safer", reach: "Reach first", fit: "Content match first" };
