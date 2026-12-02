/** Pure helpers for customer-facing bug fixes, shared by pages and tests. */

import { queryString } from "./api";
import type {
  AIStatusResponse,
  GenerateShoppingListItem,
  PriceComparisonResponse,
  PriceComparisonResult,
  Product,
  ProductImage,
} from "../types/api";

export interface CatalogueFilters {
  search: string;
  category: string;
  minPrice: string;
  maxPrice: string;
  sortBy: string;
  sortOrder: string;
  availableOnly: boolean;
  page: number;
  pageSize: number;
}

function positiveNumber(raw: string): number | undefined {
  const value = Number(raw.trim());
  return raw.trim() && Number.isFinite(value) && value >= 0 ? value : undefined;
}

/** One query string so search, category, sort and pagination always travel together. */
export function catalogueQuery(filters: CatalogueFilters): string {
  const page = Number.isFinite(filters.page) && filters.page > 0 ? Math.floor(filters.page) : 1;
  return queryString({
    search: filters.search.trim() || undefined,
    category_name: filters.category.trim() || undefined,
    min_price: positiveNumber(filters.minPrice),
    max_price: positiveNumber(filters.maxPrice),
    available_only: filters.availableOnly || undefined,
    sort_by: filters.sortBy || "name",
    sort_order: filters.sortOrder === "desc" ? "desc" : "asc",
    page,
    page_size: filters.pageSize,
  });
}

export function galleryUrls(
  product: { image_url?: string | null },
  images: ProductImage[] | null | undefined,
): string[] {
  const gallery = (images ?? [])
    .map((image) => image.image_url)
    .filter((url): url is string => Boolean(url && url.trim()));
  if (gallery.length) return gallery;
  return product.image_url && product.image_url.trim() ? [product.image_url] : [];
}

export function selectedGalleryUrl(urls: string[], index: number): string | null {
  if (!urls.length) return null;
  const safe = Math.min(Math.max(Math.floor(index), 0), urls.length - 1);
  return urls[safe] ?? null;
}

export function storeHoursLabel(store: {
  opens_at?: string | null;
  closes_at?: string | null;
}): string | null {
  if (store.opens_at?.trim() && store.closes_at?.trim()) {
    return `${store.opens_at.trim()} – ${store.closes_at.trim()}`;
  }
  return null;
}

export function isComparisonPrompt(text: string): boolean {
  return /\bcompare\b/i.test(text);
}

export function comparisonQueryFromPrompt(text: string): string {
  const cleaned = text
    .replace(/^(please\s+)?compare\s+/i, "")
    .replace(/\s+(prices?|across\s+(all\s+)?shops?)\b.*$/i, "")
    .replace(/[?.!]+$/g, "")
    .trim();
  return cleaned || "milk";
}

export function bestComparisonRow(
  comparison: PriceComparisonResponse | null,
): PriceComparisonResult | null {
  if (!comparison?.best_option) return null;
  const { product_id, store_id } = comparison.best_option as {
    product_id?: number;
    store_id?: number;
  };
  return (
    comparison.stores.find(
      (row) => row.product_id === product_id && row.store_id === store_id,
    ) ?? null
  );
}

export interface CartCandidate {
  id?: number;
  product_id?: number;
  stock_quantity?: number;
  is_available?: boolean;
}

export interface CartAvailability {
  canAdd: boolean;
  reason: string;
  product?: Product;
}

/** Verify AI-suggested IDs against the live catalogue before adding to cart. */
export function cartAvailability(
  candidate: CartCandidate,
  catalogue: Product[] | null | undefined,
): CartAvailability {
  const id = candidate.id ?? candidate.product_id;
  if (!id) return { canAdd: false, reason: "No catalogue product ID" };
  const product = (catalogue ?? []).find((item) => item.id === id);
  if (!product) return { canAdd: false, reason: "Not in the current catalogue" };
  if (!product.is_available || product.stock_quantity <= 0) {
    return { canAdd: false, reason: "Out of stock", product };
  }
  if (candidate.is_available === false || (candidate.stock_quantity ?? 1) <= 0) {
    return { canAdd: false, reason: "Suggestion is unavailable", product };
  }
  return { canAdd: true, reason: "In stock", product };
}

export interface ShoppingListMatch {
  item: GenerateShoppingListItem;
  product?: Product;
}

/** Match suggested list items to real, in-stock catalogue products only. */
export function shoppingListMatches(
  items: GenerateShoppingListItem[] | null | undefined,
  catalogue: Product[] | null | undefined,
  limit = 8,
): ShoppingListMatch[] {
  const products = (catalogue ?? []).filter(
    (product) => product.is_available && product.stock_quantity > 0,
  );
  const used = new Set<number>();

  return (items ?? []).slice(0, limit).map((item) => {
    const name = item.name.trim().toLowerCase();
    const words = name.split(/[^a-z0-9]+/).filter((word) => word.length >= 3);
    let best: { product: Product; score: number } | null = null;
    for (const product of products) {
      if (used.has(product.id)) continue;
      const haystack = [product.name, product.brand, product.category_name]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      const direct = haystack.includes(name);
      const hits = words.filter((word) => haystack.includes(word)).length;
      const score = direct ? 1 : words.length ? hits / words.length : 0;
      if (score >= 0.6 && (!best || score > best.score || (score === best.score && product.price < best.product.price))) {
        best = { product, score };
      }
    }
    if (!best) return { item };
    used.add(best.product.id);
    return { item, product: best.product };
  });
}

export function validateReviewInput(
  rating: number,
  comment: string,
): string | null {
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    return "Choose a rating from 1 to 5 stars.";
  }
  if (comment.trim().length < 3) {
    return "Write a short review of at least 3 characters.";
  }
  if (comment.trim().length > 500) {
    return "Keep your review under 500 characters.";
  }
  return null;
}

/** The frontend never supplies approval state; the backend owns review state. */
export function reviewPayload(
  targetType: "store" | "product",
  targetId: number,
  rating: number,
  comment: string,
) {
  return {
    target_type: targetType,
    target_id: targetId,
    rating,
    comment: comment.trim(),
  };
}

export interface AssistantStatusView {
  label: string;
  detail: string;
  showModel: boolean;
}

export function assistantStatusView(
  status: AIStatusResponse | null,
  loading: boolean,
  error: string | null,
): AssistantStatusView {
  if (loading) {
    return { label: "Checking assistant service…", detail: "Loading status", showModel: false };
  }
  if (!status) {
    return {
      label: "Assistant status unavailable",
      detail: error ?? "The assistant service could not be reached.",
      showModel: false,
    };
  }
  if (status.configured && status.mode === "llm" && status.degraded) {
    return { label: "LLM configured · last call failed", detail: status.notice, showModel: false };
  }
  if (status.configured && status.mode === "llm") {
    return { label: "LLM configured", detail: status.notice, showModel: true };
  }
  return {
    label: "Catalogue fallback · no LLM model",
    detail: status.notice,
    showModel: false,
  };
}
