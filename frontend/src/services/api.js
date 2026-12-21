import { supabase } from "../lib/supabase";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export class SessionExpiredError extends Error {
  constructor(message = "Your session has expired. Please sign in again.") {
    super(message);
    this.name = "SessionExpiredError";
  }
}

async function fetchAuthRaw(path, token, options = {}, retryOnUnauthorized = true) {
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
      return fetchAuthRaw(path, freshToken, options, false);
    }
    throw new SessionExpiredError();
  }

  if (response.status === 401) {
    throw new SessionExpiredError();
  }
  return response;
}

async function requestWithAuth(path, token, options = {}) {
  const response = await fetchAuthRaw(path, token, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Request failed.");
  }
  return data;
}

async function downloadWithAuth(path, token, fallbackFilename) {
  const response = await fetchAuthRaw(path, token);
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || "Download failed.");
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : fallbackFilename;

  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  // Auth & Profile
  getProfile: (token) => requestWithAuth("/auth/profile", token),

  // Module 1: Transaction Intelligence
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

  // Module 2: Spreadsheet Analytics
  uploadSpreadsheet: (file, token) => {
    const formData = new FormData();
    formData.append("file", file);
    return requestWithAuth("/spreadsheet/upload", token, {
      method: "POST",
      body: formData,
    });
  },
  analyzeSpreadsheet: (datasetId, token) =>
    requestWithAuth(`/spreadsheet/datasets/${encodeURIComponent(datasetId)}/analyze`, token, {
      method: "POST",
    }),
  listSpreadsheets: (token) => requestWithAuth("/spreadsheet/datasets", token),
  getSpreadsheetDataset: (datasetId, token) =>
    requestWithAuth(`/spreadsheet/datasets/${encodeURIComponent(datasetId)}`, token),
  deleteSpreadsheetDataset: (datasetId, token) =>
    requestWithAuth(`/spreadsheet/datasets/${encodeURIComponent(datasetId)}`, token, {
      method: "DELETE",
    }),
  getSpreadsheetReport: (reportId, token) =>
    requestWithAuth(`/spreadsheet/reports/${encodeURIComponent(reportId)}`, token),
  saveSpreadsheetCorrections: (reportId, decisions, token) =>
    requestWithAuth(`/spreadsheet/reports/${encodeURIComponent(reportId)}/corrections`, token, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decisions }),
    }),
  downloadOriginalSpreadsheet: (datasetId, fallbackName, token) =>
    downloadWithAuth(
      `/spreadsheet/datasets/${encodeURIComponent(datasetId)}/download-original`,
      token,
      fallbackName
    ),
  downloadCorrectedSpreadsheet: (reportId, fallbackName, token) =>
    downloadWithAuth(
      `/spreadsheet/reports/${encodeURIComponent(reportId)}/download-corrected`,
      token,
      fallbackName
    ),
  downloadSpreadsheetReport: (reportId, fallbackName, token) =>
    downloadWithAuth(
      `/spreadsheet/reports/${encodeURIComponent(reportId)}/download-report`,
      token,
      fallbackName
    ),
};
