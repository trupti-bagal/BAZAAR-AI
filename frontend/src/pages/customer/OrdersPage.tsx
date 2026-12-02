import { Link, useSearchParams } from "react-router-dom";
import { ArrowRight, CalendarDays, Package } from "lucide-react";
import { EmptyState, ErrorState, LoadingState, PageHeader, Pagination, StatusBadge } from "../../components/ui";
import { useResource } from "../../hooks/useResource";
import { queryString } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { formatCurrency, formatDateTime } from "../../lib/format";
import type { Order, Paginated } from "../../types/api";

export function OrdersPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page") ?? "1");
  const orders = useResource<Paginated<Order>>(
    token ? `/orders/my-orders${queryString({ page, page_size: 10 })}` : null,
    token,
  );

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader eyebrow="Orders" title="Your order history" description="Every order placed through your account, with its recorded status and delivery events." />

      {orders.loading && <LoadingState label="Loading orders" />}
      {orders.error && <ErrorState message={orders.error} onRetry={orders.reload} />}
      {!orders.loading && !orders.error && !orders.data?.data.length && (
        <EmptyState title="No orders yet" description="When you place an order it will appear here with its status and recorded delivery events." action={<Link to="/products" className="btn-primary mt-2">Start shopping</Link>} />
      )}
      {orders.data && orders.data.data.length > 0 && (
        <>
          <div className="space-y-4">
            {orders.data.data.map((order) => (
              <article key={order.id} className="card p-5 sm:p-6">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-extrabold text-ink">{order.order_number}</h2>
                      <StatusBadge value={order.status} />
                      <StatusBadge value={order.payment_status} tone="slate" />
                    </div>
                    <p className="mt-2 text-sm text-slate-500">{order.store_name || "Store"} · {order.items.length} item{order.items.length > 1 ? "s" : ""}</p>
                    <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-400">
                      <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-3.5 w-3.5" /> {formatDateTime(order.created_at)}</span>
                      <span className="inline-flex items-center gap-1.5"><Package className="h-3.5 w-3.5" /> {order.order_type}</span>
                      <span>Cash on delivery</span>
                    </div>
                  </div>
                  <div className="text-left sm:text-right">
                    <p className="text-xs text-slate-500">Order total</p>
                    <p className="text-xl font-extrabold text-ink">{formatCurrency(order.total_amount)}</p>
                    <Link to={`/orders/${order.id}`} className="btn-secondary mt-3 px-3 py-2 text-xs">View details <ArrowRight className="h-3.5 w-3.5" /></Link>
                  </div>
                </div>
              </article>
            ))}
          </div>
          <Pagination meta={orders.data.meta} onChange={(next) => { const nextParams = new URLSearchParams(params); nextParams.set("page", String(next)); setParams(nextParams); }} />
        </>
      )}
    </div>
  );
}
