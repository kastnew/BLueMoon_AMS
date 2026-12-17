/**
 * HTTP API Client cho BlueMoon AMS v1.0
 */

export class ApiError extends Error {
  constructor(message, status, field = null, code = null, details = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.field = field;
    this.code = code;
    this.details = details;
    this.isNetworkError = status === 0;
  }
}

export function isNetworkError(err) {
  return Boolean(err && (err.isNetworkError || err.status === 0));
}

let unauthorizedHandler = null;
let unauthorizedNotified = false;

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

export function resetUnauthorizedState() {
  unauthorizedNotified = false;
}

export async function apiRequest(url, options = {}) {
  const { method = "GET", body = null, skipAuthRedirect = false } = options;
  const fetchOpts = {
    method,
    credentials: "same-origin",
    headers: {},
  };
  if (body !== null) {
    fetchOpts.headers["Content-Type"] = "application/json";
    fetchOpts.body = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(url, fetchOpts);
  } catch {
    throw new ApiError(
      "Không thể kết nối tới máy chủ. Vui lòng kiểm tra kết nối mạng hoặc trạng thái dịch vụ.",
      0,
      null,
      "NETWORK_ERROR"
    );
  }

  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    const msg = (data && data.error) || `Yêu cầu thất bại (Mã ${res.status}).`;
    const err = new ApiError(msg, res.status, data?.field || null, data?.code || null, data?.details || null);
    if (res.status === 401 && !skipAuthRedirect && typeof unauthorizedHandler === "function") {
      if (!unauthorizedNotified) {
        unauthorizedNotified = true;
        unauthorizedHandler(err);
      }
    }
    throw err;
  }
  return data;
}

export function buildQuery(params) {
  const sp = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      sp.set(k, String(v).trim());
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export function downloadFile(url) {
  const a = document.createElement("a");
  a.href = url;
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}
