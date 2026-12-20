const base = import.meta.env.VITE_API_URL || "http://localhost:8000";
async function req(path, token) {
  const response = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Transaction analysis failed.");
  return data;
}
export const api = { runTransaction: (runId, token) => req(`/transaction-runs/${runId}`, token) };
