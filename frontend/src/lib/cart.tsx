import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiRequest } from "./api";
import { errorMessage } from "./format";
import type { Cart } from "../types/api";
import { useAuth } from "./auth";

interface CartContextValue {
  cart: Cart | null;
  count: number;
  subtotal: number;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  addItem: (productId: number, quantity?: number) => Promise<Cart>;
  updateItem: (productId: number, quantity: number) => Promise<Cart>;
  removeItem: (productId: number) => Promise<Cart>;
  clear: () => Promise<void>;
}

const CartContext = createContext<CartContextValue | null>(null);

const EMPTY_CART: Cart = {
  id: 0,
  items: [],
  item_count: 0,
  shop_count: 0,
  subtotal: 0,
  created_at: "",
  updated_at: "",
};

export function CartProvider({ children }: { children: ReactNode }) {
  const { token } = useAuth();
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!token) {
      setCart(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<Cart>("/cart", { token });
      setCart(data);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const mutate = useCallback(
    async (path: string, body?: unknown, method: "POST" | "PUT" | "DELETE" = "POST") => {
      if (!token) throw new Error("Please sign in to use your cart.");
      const data = await apiRequest<Cart>(path, { method, body, token });
      setCart(data);
      setError(null);
      return data;
    },
    [token],
  );

  const addItem = useCallback(
    (productId: number, quantity = 1) =>
      mutate("/cart/items", { product_id: productId, quantity }, "POST"),
    [mutate],
  );

  const updateItem = useCallback(
    (productId: number, quantity: number) =>
      mutate(`/cart/items/${productId}`, { quantity }, "PUT"),
    [mutate],
  );

  const removeItem = useCallback(
    (productId: number) => mutate(`/cart/items/${productId}`, undefined, "DELETE"),
    [mutate],
  );

  const clear = useCallback(async () => {
    if (!token) return;
    await apiRequest("/cart", { method: "DELETE", token });
    setCart(EMPTY_CART);
  }, [token]);

  const value = useMemo<CartContextValue>(
    () => ({
      cart: cart ?? EMPTY_CART,
      count: cart?.item_count ?? 0,
      subtotal: cart?.subtotal ?? 0,
      loading,
      error,
      refresh,
      addItem,
      updateItem,
      removeItem,
      clear,
    }),
    [cart, loading, error, refresh, addItem, updateItem, removeItem, clear],
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartContextValue {
  const context = useContext(CartContext);
  if (!context) throw new Error("useCart must be used inside CartProvider");
  return context;
}
