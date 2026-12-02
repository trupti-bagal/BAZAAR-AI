import { Link } from "react-router-dom";
import { AlertTriangle, Boxes, CircleDollarSign, ClipboardList, Store as StoreIcon, Users } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { EmptyState, ErrorState, LoadingState, StatCard, StatusBadge } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useShopOverview } from "../../hooks/useShopOverview";
import { shopNav } from "../../lib/dashboardNav";
import { formatCurrency, formatDateTime, titleCase } from "../../lib/format";

export function ShopDashboardPage() {
  const { token } = useAuth();
  const { store, analytics, loading, error, reload } = useShopOverview(token);

  return (
    <DashboardShell area="Shop owner" title="Dashboard" description="Your store performance, order activity and catalogue health at a glance." items={shopNav}>
      {loading && <LoadingState label="Loading dashboard" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && analytics && !analytics.has_store && (
        <EmptyState
          title="Complete your shop profile"
          description="Create your store first, then publish products and start receiving orders."
          icon={<StoreIcon className="h-6 w-6" />}
          action={<Link to="/shop/profile" className="btn-primary mt-2">Set up my shop</Link>}
        />
      )}
      {!loading && !error && analytics && analytics.has_store && (
        <>
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-100 bg-brand-50 p-4">
            <div>
              <p className="text-sm font-bold text-brand-900">{analytics.store_name || store.data?.name}</p>
              <p className="mt-0.5 text-xs text-brand-700">Verification: {titleCase(analytics.verification_status || "pending")}</p>
            </div>
            <Link to="/shop/profile" className="btn-secondary px-3 py-2 text-xs">Manage profile</Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total sales" value={formatCurrency(analytics.total_sales)} hint={`Today: ${formatCurrency(analytics.today_sales)}`} icon={<CircleDollarSign className="h-5 w-5" />} />
            <StatCard label="Orders" value={analytics.total_orders} hint={`${analytics.active_orders} active`} icon={<ClipboardList className="h-5 w-5" />} />
            <StatCard label="Products" value={analytics.total_products} hint={`${analytics.low_stock_count} low stock`} icon={<Boxes className="h-5 w-5" />} />
            <StatCard label="Customers" value={analytics.customers_count} hint="Unique buyers" icon={<Users className="h-5 w-5" />} />
          </div>

          {analytics.low_stock_count > 0 && (
            <div className="mt-6 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span>{analytics.low_stock_count} product{analytics.low_stock_count > 1 ? "s are" : " is"} at or below the low-stock threshold.</span>
              <Link to="/shop/inventory" className="ml-auto font-bold underline">Review</Link>
            </div>
          )}

          <section className="card mt-6 p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-ink">Recent orders</h2>
              <Link to="/shop/orders" className="text-xs font-bold text-brand-700 hover:underline">View all</Link>
            </div>
            {analytics.recent_orders.length === 0 ? (
              <p className="text-sm text-slate-500">No orders yet. Publish products to start selling.</p>
            ) : (
              <div className="divide-y divide-line">
                {analytics.recent_orders.map((order) => (
                  <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
                    <div>
                      <p className="font-bold text-ink">{order.order_number}</p>
                      <p className="mt-0.5 text-xs text-slate-500">{order.customer_name} · {titleCase(order.order_type)} · {formatDateTime(order.created_at)}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge value={order.status} />
                      <span className="font-bold text-ink">{formatCurrency(order.total_amount)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </DashboardShell>
  );
}
