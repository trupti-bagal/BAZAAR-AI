import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  type ReactNode,
} from "react";
import { useAuth } from "./auth";
import { useCart } from "./cart";
import { apiRequest } from "./api";
import { useResource } from "../hooks/useResource";
import type { Cart, WishlistItem } from "../types/api";

interface WishlistContextValue {
  entries: WishlistItem[];
  savedProductIds: Set<number>;
  loading: boolean;
  error: string | null;
  isSaved: (productId: number) => boolean;
  refresh: () => void;
  addProduct: (productId: number, storeId: number) => Promise<void>;
  removeEntry: (entryId: number) => Promise<void>;
  addToCart: (entryId: number) => Promise<Cart>;
}

const WishlistContext = createContext<WishlistContextValue | null>(null);

export function WishlistProvider({ children }: { children: ReactNode }) {
  const { token, user } = useAuth();
  const { refresh: refreshCart } = useCart();
  const canUse = Boolean(token && user?.role === "customer");
  const resource = useResource<WishlistItem[]>(canUse ? "/wishlist" : null, token);
  const entries = resource.data ?? [];

  const savedProductIds = useMemo(
    () => new Set(entries.map((entry) => entry.product_id)),
    [entries],
  );

  const addProduct = useCallback(
    async (productId: number, storeId: number) => {
      if (!token) throw new Error("Please sign in to save products.");
      const created = await apiRequest<WishlistItem>(
        `/wishlist?product_id=${productId}&store_id=${storeId}`,
        { method: "POST", token },
      );
      resource.setData([created, ...entries.filter((entry) => entry.id !== created.id)]);
    },
    [entries, resource, token],
  );

  const removeEntry = useCallback(
    async (entryId: number) => {
      if (!token) throw new Error("Please sign in to update your wishlist.");
      await apiRequest(`/wishlist/${entryId}`, { method: "DELETE", token });
      resource.setData(entries.filter((entry) => entry.id !== entryId));
    },
    [entries, resource, token],
  );

  const addToCart = useCallback(
    async (entryId: number) => {
      if (!token) throw new Error("Please sign in to use your wishlist.");
      const cart = await apiRequest<Cart>(`/wishlist/${entryId}/reorder`, {
        method: "POST",
        token,
      });
      await refreshCart();
      return cart;
    },
    [refreshCart, token],
  );

  const value = useMemo<WishlistContextValue>(
    () => ({
      entries,
      savedProductIds,
      loading: resource.loading,
      error: resource.error,
      isSaved: (productId: number) => savedProductIds.has(productId),
      refresh: resource.reload,
      addProduct,
      removeEntry,
      addToCart,
    }),
    [
      addProduct,
      addToCart,
      entries,
      removeEntry,
      resource.error,
      resource.loading,
      resource.reload,
      savedProductIds,
    ],
  );

  return <WishlistContext.Provider value={value}>{children}</WishlistContext.Provider>;
}

export function useWishlist(): WishlistContextValue {
  const context = useContext(WishlistContext);
  if (!context) throw new Error("useWishlist must be used inside WishlistProvider");
  return context;
}
