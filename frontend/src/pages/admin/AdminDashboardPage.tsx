import { Link } from "react-router-dom";
import { AlertTriangle, Boxes, ClipboardList, Store as StoreIcon, Users } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { ErrorState, LoadingState, StatCard, StatusBadge } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { formatCurrency, formatDateTime, titleCase } from "../../lib/format";
import type { AdminAnalytics, AdminOverview } from "../../types/api";

export function AdminDashboardPage() {
  const { token } = useAuth();
  const overview = useResource<AdminOverview>("/admin/overview", token);
  const analytics = useResource<AdminAnalytics>("/analytics/admin", token);

  return (
    <DashboardShell area="Administration" title="Platform overview" description="A live view of users, shops, orders and catalogue health." items={adminNav}>
      {overview.loading && <LoadingState label="Loading overview" />}
      {overview.error && <ErrorState message={overview.error} onRetry={overview.reload} />}
      {overview.data && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="Users" value={overview.data.total_users} hint={`${overview.data.unread_notifications} unread notifications`} icon={<Users className="h-5 w-5" />} />
          <StatCard label="Shops" value={overview.data.total_shops} hint={`${overview.data.pending_shops} pending review`} icon={<StoreIcon className="h-5 w-5" />} />
          <StatCard label="Products" value={overview.data.total_products} hint={`${overview.data.total_reviews} reviews`} icon={<Boxes className="h-5 w-5" />} />
          <StatCard label="Orders" value={overview.data.total_orders} icon={<ClipboardList className="h-5 w-5" />} />
        </div>
      )}
      {overview.data && overview.data.pending_shops > 0 && (
        <Link to="/admin/shops" className="mt-6 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm font-medium text-amber-800">
          <AlertTriangle className="h-5 w-5" /> {overview.data.pending_shops} shop{overview.data.pending_shops > 1 ? "s" : ""} are waiting for verification. Review now →
        </Link>
      )}
      {analytics.loading && <LoadingState label="Loading platform analytics" />}
      {analytics.error && <ErrorState message={analytics.error} onRetry={analytics.reload} />}
      {analytics.data && (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Approved shops" value={analytics.data.approved_stores} hint={`${analytics.data.pending_stores} pending · ${analytics.data.rejected_stores} rejected`} />
            <StatCard label="Customers" value={analytics.data.total_customers} hint={`${analytics.data.total_shopkeepers} shopkeepers`} />
            <StatCard label="Gross merchandise value" value={formatCurrency(analytics.data.total_gmv)} hint="Excludes cancelled orders" />
            <StatCard label="Open complaints" value={analytics.data.open_complaints} hint="Open or under review" />
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Category distribution</h2>
              {analytics.data.category_distribution.length === 0 ? <p className="mt-4 text-sm text-slate-500">No shops have been assigned to categories yet.</p> : (
                <div className="mt-4 space-y-3">
                  {analytics.data.category_distribution.map((item) => (
                    <div key={item.category_id} className="flex items-center justify-between gap-4">
                      <span className="text-sm font-semibold text-ink">{item.name}</span>
                      <span className="chip bg-brand-50 text-brand-700">{item.store_count} shops</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Recent orders</h2>
              {analytics.data.recent_orders.length === 0 ? <p className="mt-4 text-sm text-slate-500">No orders on the platform yet.</p> : (
                <div className="mt-4 divide-y divide-line">
                  {analytics.data.recent_orders.map((order) => (
                    <div key={order.id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0">
                      <div><p className="font-semibold text-ink">{order.order_number}</p><p className="text-xs text-slate-500">{order.customer_name} · {order.store_name} · {formatDateTime(order.created_at)}</p></div>
                      <div className="flex items-center gap-2"><StatusBadge value={order.status} /><span className="font-bold">{formatCurrency(order.total_amount)}</span></div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
          <p className="mt-6 text-xs text-slate-400">Sales figures reflect {titleCase("cash_on_delivery")} orders recorded by the backend.</p>
        </>
      )}
    </DashboardShell>
  );
}
