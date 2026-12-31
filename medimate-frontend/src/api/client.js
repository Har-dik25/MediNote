const base = import.meta.env?.DEV && import.meta.env.VITE_API_BASE_URL || '/api';

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function apiFetch(path, data, signal) {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  const timeout = setTimeout(cancel, 110000);
  signal?.addEventListener('abort', cancel);
  try {
    const upload = data instanceof FormData;
    const response = await fetch(base + path, {
      signal: controller.signal,
      method: data ? 'POST' : 'GET',
      headers: data && !upload ? { 'Content-Type': 'application/json' } : {},
      body: upload ? data : JSON.stringify(data)
    });
    const result = await response.json().catch(() => null);
    if (!response.ok || !result) {
      throw new ApiError(response.status, typeof result?.detail === 'string'
        ? result.detail : 'The clinical service is unavailable. Try again in a minute.');
    }
    return result;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(0, 'Could not reach the clinical service. Check your connection and try again.');
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener('abort', cancel);
  }
}
