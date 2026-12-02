import { AlertTriangle, Banknote, Boxes, ClipboardList, Store as StoreIcon, TrendingUp, Users } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { ErrorState, LoadingState, StatCard, StatusBadge } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { formatCurrency, formatDateTime } from "../../lib/format";
import type { AdminAnalytics } from "../../types/api";

export function AdminAnalyticsPage() {
  const { token } = useAuth();
  const analytics = useResource<AdminAnalytics>("/analytics/admin", token);

  return (
    <DashboardShell area="Administration" title="Marketplace analytics" description="Live platform metrics computed from real orders, shops and catalogue records. Demo values are never invented." items={adminNav}>
      {analytics.loading && <LoadingState label="Loading analytics" />}
      {analytics.error && <ErrorState message={analytics.error} onRetry={analytics.reload} />}
      {analytics.data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total shops" value={analytics.data.total_stores} hint={`${analytics.data.approved_stores} approved · ${analytics.data.pending_stores} pending · ${analytics.data.rejected_stores} rejected${analytics.data.suspended_stores ? ` · ${analytics.data.suspended_stores} suspended` : ""}`} icon={<StoreIcon className="h-5 w-5" />} />
            <StatCard label="Registered users" value={analytics.data.total_customers} hint={`${analytics.data.total_shopkeepers} shopkeepers on the platform`} icon={<Users className="h-5 w-5" />} />
            <StatCard label="Products" value={analytics.data.total_products} hint={`${analytics.data.active_products} active · ${analytics.data.inactive_products} inactive · ${analytics.data.low_stock_products} low stock`} icon={<Boxes className="h-5 w-5" />} />
            <StatCard label="Orders" value={analytics.data.total_orders} hint={`${formatCurrency(analytics.data.total_gmv)} gross merchandise value`} icon={<ClipboardList className="h-5 w-5" />} />
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Gross merchandise value" value={formatCurrency(analytics.data.total_gmv)} hint="Order value only; excludes cancelled and rejected orders." icon={<TrendingUp className="h-5 w-5" />} />
            <StatCard label="Cash on delivery order value" value={formatCurrency(analytics.data.cod_order_value)} hint="Value of COD orders awaiting or awaiting collection; not yet collected revenue." icon={<Banknote className="h-5 w-5" />} />
            <StatCard label="Open complaints" value={analytics.data.open_complaints} hint="Open or under review" icon={<AlertTriangle className="h-5 w-5" />} />
            <div className="card p-5">
              <p className="text-sm font-medium text-slate-500">Orders by status</p>
              <div className="mt-3 space-y-2">
                {analytics.data.orders_by_status.length === 0 && <p className="text-sm text-slate-500">No recorded orders.</p>}
                {analytics.data.orders_by_status.map((row) => (
                  <div key={row.status} className="flex items-center justify-between gap-3 text-sm">
                    <StatusBadge value={row.status} />
                    <span className="font-semibold text-ink">{row.order_count} orders</span>
                    <span className="font-bold text-ink">{formatCurrency(row.revenue)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Most popular product categories</h2>
              {analytics.data.most_popular_categories.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">No category sales recorded yet.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {analytics.data.most_popular_categories.map((row) => (
                    <div key={row.category_name} className="flex items-center justify-between gap-4">
                      <span className="text-sm font-semibold text-ink">{row.category_name}</span>
                      <span className="chip bg-brand-50 text-brand-700">{row.units_sold} units sold</span>
                      <span className="text-sm font-bold text-ink">{formatCurrency(row.revenue)}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Top performing shops</h2>
              {analytics.data.top_performing_shops.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">No shop sales recorded yet.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {analytics.data.top_performing_shops.map((row) => (
                    <div key={row.store_id} className="flex items-center justify-between gap-4">
                      <span className="text-sm font-semibold text-ink">{row.store_name}</span>
                      <span className="text-xs text-slate-500">{row.order_count} orders</span>
                      <span className="text-sm font-bold text-ink">{formatCurrency(row.total_sales)}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Recent registrations</h2>
              {analytics.data.recent_registrations.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">No registrations recorded yet.</p>
              ) : (
                <div className="mt-4 divide-y divide-line">
                  {analytics.data.recent_registrations.map((user) => (
                    <div key={user.id} className="flex items-center justify-between gap-3 py-3 first:pt-0">
                      <div>
                        <p className="font-semibold text-ink">{user.full_name}</p>
                        <p className="text-xs text-slate-500">{user.email}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="chip bg-slate-100 capitalize text-slate-600">{user.role}</span>
                        <span className="text-xs text-slate-500">{formatDateTime(user.created_at ?? undefined)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Recent orders</h2>
              {analytics.data.recent_orders.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">No orders on the platform yet.</p>
              ) : (
                <div className="mt-4 divide-y divide-line">
                  {analytics.data.recent_orders.map((order) => (
                    <div key={order.id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0">
                      <div>
                        <p className="font-semibold text-ink">{order.order_number}</p>
                        <p className="text-xs text-slate-500">{order.customer_name} · {order.store_name} · {formatDateTime(order.created_at)}</p>
                      </div>
                      <div className="flex items-center gap-2"><StatusBadge value={order.status} /><span className="font-bold">{formatCurrency(order.total_amount)}</span></div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <p className="mt-6 text-xs text-slate-400">Figures come from live platform records; cancelled and rejected orders are never counted as sales.</p>
        </>
      )}
    </DashboardShell>
  );
}
