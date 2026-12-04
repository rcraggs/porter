export class ApiError extends Error {
  constructor(message, { status = 0, url = "", details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.url = url;
    this.details = details;
  }
}

function errorMessage(body, fallback) {
  if (!body) return fallback;
  if (typeof body === "string") return body;
  if (typeof body.detail === "string") return body.detail;
  if (typeof body.error === "string") return body.error;
  if (typeof body.message === "string") return body.message;
  if (body.detail != null) return JSON.stringify(body.detail);
  return fallback;
}

export async function request(url, options = {}) {
  const { body, headers, signal, ...rest } = options;
  const requestOptions = {
    ...rest,
    signal,
    headers: {
      Accept: "application/json",
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...headers,
    },
    body: body === undefined || typeof body === "string"
      ? body
      : JSON.stringify(body),
  };

  let response;
  try {
    response = await fetch(url, requestOptions);
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError("The application server is unavailable.", {
      status: 0,
      url,
      details: error,
    });
  }

  const contentType = response.headers.get("content-type") ?? "";
  let responseBody = null;
  if (response.status !== 204) {
    try {
      responseBody = contentType.includes("application/json")
        ? await response.json()
        : await response.text();
    } catch {
      responseBody = null;
    }
  }

  if (!response.ok) {
    throw new ApiError(
      errorMessage(responseBody, `Request failed (${response.status})`),
      { status: response.status, url, details: responseBody },
    );
  }

  return responseBody;
}

export function withQuery(path, values = {}) {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(values)) {
    if (value !== null && value !== undefined && value !== "") {
      query.set(name, String(value));
    }
  }
  const suffix = query.toString();
  return suffix ? `${path}?${suffix}` : path;
}

export async function checkServerHealth({ signal } = {}) {
  const response = await request("/api/health", { signal });
  if (response?.status !== "ok") {
    throw new ApiError("The application server is not healthy.", {
      status: 503,
      details: response,
    });
  }
  return response;
}
