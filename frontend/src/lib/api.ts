import type {
  AIChatResponse,
  AIStatusResponse,
  AIRecommendationsResponse,
  BudgetBasketResponse,
  GenerateShoppingListResponse,
  HealthResponse,
  NearbyStoresResponse,
  PriceComparisonResponse,
} from "../types/api";

const DEFAULT_BASE_URL = "/api";

/** Same-origin by default; set VITE_API_BASE_URL only for cross-origin APIs. */
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? DEFAULT_BASE_URL
).replace(/\/+$/, "");

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ApiRequestOptions {
  method?: HttpMethod;
  body?: unknown;
  token?: string;
  signal?: AbortSignal;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function extractDetail(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const record = payload as Record<string, unknown>;

  if (typeof record.error === "object" && record.error !== null) {
    const error = record.error as Record<string, unknown>;
    if (typeof error.message === "string") return error.message;
  }
  if (typeof record.detail === "string") return record.detail;
  if (Array.isArray(record.detail)) {
    const messages = record.detail
      .map((item) => {
        if (item && typeof item === "object" && "message" in item) {
          return String((item as Record<string, unknown>).message);
        }
        return null;
      })
      .filter((item): item is string => Boolean(item));
    if (messages.length) return messages.join("; ");
  }
  if (typeof record.message === "string") return record.message;
  return fallback;
}

/** Small typed fetch wrapper with consistent error handling. */
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (options.token) {
    headers["Authorization"] = `Bearer ${options.token}`;
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(
      "Unable to reach the BAZAAR AI service. Check that the backend is running.",
      0,
    );
  }

  if (!response.ok) {
    const raw = await response.text();
    let payload: unknown = null;
    try {
      payload = raw ? JSON.parse(raw) : null;
    } catch {
      // Keep the raw response text when the body is not JSON.
    }
    throw new ApiError(
      extractDetail(payload, raw || `Request failed (${response.status})`),
      response.status,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

/** Convert an object into a query string, dropping empty values. */
export function queryString(
  params: Record<string, string | number | boolean | null | undefined>,
): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === null || value === undefined || value === "") return;
    search.set(key, String(value));
  });
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

/** Real backend health check. */
export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { signal });
}

export interface AssistantChatPayload {
  message: string;
  store_id?: number | null;
  budget_limit?: number | null;
  language?: string;
  conversation_history?: Array<{ role: string; text: string }>;
}

/** Real AI assistant call. Errors are surfaced, never replaced with fake output. */
export function assistantChat(
  payload: AssistantChatPayload,
  token?: string | null,
  signal?: AbortSignal,
): Promise<AIChatResponse> {
  return apiRequest<AIChatResponse>("/ai/chat", {
    method: "POST",
    body: payload,
    token: token ?? undefined,
    signal,
  });
}

export function getAssistantStatus(signal?: AbortSignal): Promise<AIStatusResponse> {
  return apiRequest<AIStatusResponse>("/ai/status", { signal });
}

export function getAssistantRecommendations(
  token: string,
  storeId?: number | null,
  signal?: AbortSignal,
): Promise<AIRecommendationsResponse> {
  return apiRequest<AIRecommendationsResponse>(
    `/ai/recommendations${queryString({ store_id: storeId })}`,
    { token, signal },
  );
}

export function getBudgetBasket(
  storeId: number,
  targetBudget: number,
  signal?: AbortSignal,
): Promise<BudgetBasketResponse> {
  return apiRequest<BudgetBasketResponse>(
    `/ai/budget-basket${queryString({ store_id: storeId, target_budget: targetBudget })}`,
    { signal },
  );
}

export function getPriceComparison(
  productName: string,
  quantity = 1,
  signal?: AbortSignal,
): Promise<PriceComparisonResponse> {
  return apiRequest<PriceComparisonResponse>(
    `/ai/price-comparison${queryString({ product_name: productName, quantity })}`,
    { signal },
  );
}

/** Approved shops within a radius, using the backend's saved coordinates. */
export function getNearbyStores(
  latitude: number,
  longitude: number,
  radiusKm = 50,
  signal?: AbortSignal,
): Promise<NearbyStoresResponse> {
  return apiRequest<NearbyStoresResponse>(
    `/ai/nearby-stores${queryString({ latitude, longitude, radius_km: radiusKm })}`,
    { signal },
  );
}

/** Catalogue-grounded shopping-list suggestions (heuristic unless an LLM is configured). */
export function generateShoppingList(
  query: string,
  signal?: AbortSignal,
): Promise<GenerateShoppingListResponse> {
  return apiRequest<GenerateShoppingListResponse>("/ai/generate-shopping-list", {
    method: "POST",
    body: { query },
    signal,
  });
}
