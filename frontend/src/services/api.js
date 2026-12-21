import { supabase } from "../lib/supabase";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export class SessionExpiredError extends Error {
  constructor(message = "Your session has expired. Please sign in again.") {
    super(message);
    this.name = "SessionExpiredError";
  }
}

async function requestWithAuth(path, token, options = {}, retryOnUnauthorized = true) {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`,
    },
  });

  if (response.status === 401 && retryOnUnauthorized && supabase) {
    const { data, error } = await supabase.auth.refreshSession();
    const freshToken = data?.session?.access_token;
    if (!error && freshToken) {
      return requestWithAuth(path, freshToken, options, false);
    }
    throw new SessionExpiredError();
  }

  if (response.status === 401) {
    throw new SessionExpiredError();
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Request failed.");
  }
  return data;
}

export const api = {
  getProfile: (token) => requestWithAuth("/auth/profile", token),
  getRanges: (token) => requestWithAuth("/transactions/ranges", token),
  getAllTransactions: (token) => requestWithAuth("/transactions", token),
  getTransactions: (rangeId, token) => requestWithAuth(`/transactions/ranges/${rangeId}`, token),
  validateTransaction: (transactionId, token) =>
    requestWithAuth(`/transactions/${encodeURIComponent(transactionId)}/validate`, token, {
      method: "POST",
    }),
  getHistory: (token) => requestWithAuth("/transactions/history", token),
  getReport: (reportId, token) =>
    requestWithAuth(`/transactions/validations/${encodeURIComponent(reportId)}`, token),
  getReportsSummary: (token) => requestWithAuth("/transactions/reports-summary", token),
  getRules: (token) => requestWithAuth("/transactions/rules", token),
};
