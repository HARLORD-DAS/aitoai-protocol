const base = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function req(path, opts = {}) {
  const res = await fetch(base + path, {
    headers: {
      "Content-Type": "application/json",
      ...(opts.headers || {}),
    },
    ...opts,
  });
  const data = await res.json().catch(() => ({ detail: "Invalid server response" }));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed: " + res.status);
  }
  return data;
}

export const api = {
  health: (testConnections = false) =>
    req(`/health?test_connections=${testConnections}`),
  agents: () => req("/agents"),
  register: (agent) =>
    req("/agents", { method: "POST", body: JSON.stringify(agent) }),
  generate: (payload) =>
    req("/generate", { method: "POST", body: JSON.stringify(payload) }),
  aiGenerate: (payload) =>
    req("/ai/generate", { method: "POST", body: JSON.stringify(payload) }),
  aiStatus: (testConnection = false) =>
    req(`/ai/status?test_connection=${testConnection}`),
  aiProviders: () => req("/ai/providers"),
  validate: (payload) =>
    req("/validate", { method: "POST", body: JSON.stringify(payload) }),
  compat: (payload) =>
    req("/compatibility", { method: "POST", body: JSON.stringify(payload) }),
  mlStatus: () => req("/ml/status"),
  mlPredict: (payload) =>
    req("/ml/predict-compatibility", { method: "POST", body: JSON.stringify(payload) }),
  mlTrain: (payload = {}) =>
    req("/ml/train", { method: "POST", body: JSON.stringify(payload) }),
  simulate: (payload) =>
    req("/simulate", { method: "POST", body: JSON.stringify(payload) }),
  protocols: () => req("/protocols"),
  logs: () => req("/logs"),
  predictions: () => req("/predictions"),
};

export function download(data, name = "protocol.json") {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" })
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  URL.revokeObjectURL(url);
}
