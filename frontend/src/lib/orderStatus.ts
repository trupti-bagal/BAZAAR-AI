export const ALL_ORDER_STATUSES = [
  "placed",
  "confirmed",
  "preparing",
  "ready",
  "out_for_delivery",
  "delivered",
  "cancelled",
  "rejected",
] as const;

/** Keep this map in sync with app.routers.orders in the backend. */
export const ALLOWED_ORDER_TRANSITIONS: Record<string, readonly string[]> = {
  placed: ["confirmed", "cancelled", "rejected"],
  confirmed: ["preparing", "cancelled", "rejected"],
  preparing: ["ready", "cancelled", "rejected"],
  ready: ["out_for_delivery", "cancelled"],
  out_for_delivery: ["delivered", "cancelled"],
  delivered: [],
  cancelled: [],
  rejected: [],
};

export const TERMINAL_ORDER_STATUSES = new Set(["delivered", "cancelled", "rejected"]);

export function availableTransitions(status: string): readonly string[] {
  return ALLOWED_ORDER_TRANSITIONS[status] ?? [];
}
