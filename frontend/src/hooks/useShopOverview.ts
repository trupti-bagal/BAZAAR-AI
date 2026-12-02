import { useMemo } from "react";
import { useAllResource } from "./useAllResource";
import { useResource } from "./useResource";
import type { Order, Product, ShopkeeperAnalytics, Store } from "../types/api";

const ACTIVE_STATUSES = new Set(["placed", "confirmed", "preparing", "ready", "out_for_delivery"]);
const CLOSED_STATUSES = new Set(["cancelled", "rejected"]);

function round(value: number) {
  return Math.round(value * 100) / 100;
}

const NO_STORE_ANALYTICS: ShopkeeperAnalytics = {
  has_store: false,
  total_sales: 0,
  today_sales: 0,
  total_orders: 0,
  active_orders: 0,
  total_products: 0,
  low_stock_count: 0,
  customers_count: 0,
  recent_orders: [],
};

/**
 * Build shopkeeper dashboard figures from real store, catalogue and order APIs.
 * A shopkeeper without a store still receives a valid no-store summary so the
 * pages can render their setup call-to-action instead of a blank dashboard.
 */
export function useShopOverview(token?: string | null) {
  const store = useResource<Store | null>(token ? "/stores/my-store" : null, token);
  const storeId = store.data?.id;
  const products = useAllResource<Product>(
    token && storeId ? `/products?store_id=${storeId}` : null,
    token,
  );
  const orders = useAllResource<Order>(token && storeId ? "/orders/store-orders" : null, token);

  const analytics = useMemo<ShopkeeperAnalytics>(() => {
    if (!store.data) return NO_STORE_ANALYTICS;

    const allOrders = orders.data ?? [];
    const countedOrders = allOrders.filter((order) => !CLOSED_STATUSES.has(order.status));
    const now = new Date();
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const totalSales = countedOrders.reduce((sum, order) => sum + order.total_amount, 0);
    const todaySales = countedOrders
      .filter((order) => new Date(order.created_at).getTime() >= todayStart)
      .reduce((sum, order) => sum + order.total_amount, 0);
    const recentOrders = [...allOrders]
      .sort((left, right) => new Date(right.created_at).getTime() - new Date(left.created_at).getTime())
      .slice(0, 5)
      .map((order) => ({
        id: order.id,
        order_number: order.order_number,
        customer_name: order.customer_name ?? "Customer",
        total_amount: order.total_amount,
        status: order.status,
        order_type: order.order_type,
        payment_status: order.payment_status,
        created_at: order.created_at,
      }));

    return {
      has_store: true,
      store_name: store.data.name,
      store_verified: store.data.is_verified,
      verification_status: store.data.verification_status,
      total_sales: round(totalSales),
      today_sales: round(todaySales),
      total_orders: allOrders.length,
      active_orders: allOrders.filter((order) => ACTIVE_STATUSES.has(order.status)).length,
      total_products: products.data?.length ?? 0,
      low_stock_count: (products.data ?? []).filter(
        (product) => product.stock_quantity <= product.low_stock_threshold,
      ).length,
      customers_count: new Set(countedOrders.map((order) => order.customer_id)).size,
      recent_orders: recentOrders,
    };
  }, [store.data, products.data, orders.data]);

  const loading = store.loading || (storeId ? products.loading || orders.loading : false);
  const error = store.error || products.error || orders.error;

  function reload() {
    store.reload();
    products.reload();
    orders.reload();
  }

  return { store, products, orders, analytics, loading, error, reload };
}
