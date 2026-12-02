import { Link } from "react-router-dom";
import { AlertTriangle, BarChart3, Boxes, TrendingUp, Users } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { Button, EmptyState, ErrorState, InlineNotice, LoadingState, StatCard } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useShopOverview } from "../../hooks/useShopOverview";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { formatCurrency, formatDate, titleCase } from "../../lib/format";
import { salesTrendCaption } from "../../lib/shopExperience";
import type { PredictiveBI, ShopkeeperCustomerStat, StockAlerts } from "../../types/api";

export function ShopAnalyticsPage() {
  const { token } = useAuth();
  const { store, analytics, loading, error, reload } = useShopOverview(token);
  const customers = useResource<ShopkeeperCustomerStat[]>(
    token && store.data ? "/analytics/shopkeeper/customers" : null,
    token,
  );
  const storeId = store.data?.id;
  const predictive = useResource<PredictiveBI>(storeId ? `/ai/predictive-bi/${storeId}` : null, token);
  const alerts = useResource<StockAlerts>(storeId ? `/ai/stock-alerts/${storeId}` : null, token);

  return (
    <DashboardShell area="Shop owner" title="Business insights" description="Sales analytics and demand signals generated from real store activity." items={shopNav}>
      {loading && <LoadingState label="Loading insights" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && analytics && !analytics.has_store && (
        <EmptyState title="Create your shop first" description="Insights become available once your store is live." action={<Link to="/shop/profile" className="btn-primary mt-2">Set up shop</Link>} />
      )}
      {!loading && !error && analytics && analytics.has_store && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Lifetime sales" value={formatCurrency(analytics.total_sales)} hint={`Today ${formatCurrency(analytics.today_sales)}`} icon={<TrendingUp className="h-5 w-5" />} />
            <StatCard label="Orders" value={analytics.total_orders} hint={`${analytics.active_orders} active`} icon={<BarChart3 className="h-5 w-5" />} />
            <StatCard label="Catalogue" value={analytics.total_products} hint={`${analytics.low_stock_count} low stock`} icon={<Boxes className="h-5 w-5" />} />
            <StatCard label="Customers" value={analytics.customers_count} icon={<Users className="h-5 w-5" />} />
          </div>

          {predictive.loading && <LoadingState label="Loading demand forecast" />}
          {predictive.error && <ErrorState message={predictive.error} onRetry={predictive.reload} />}
          {predictive.data && (
            <>
              <section className="card mt-6 p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div><h2 className="text-lg font-extrabold text-ink">Sales trend</h2><p className="text-xs text-slate-500">{salesTrendCaption(predictive.data.daily_sales_series.length)}</p></div>
                  <span className="chip bg-brand-50 text-brand-700">{titleCase(predictive.data.sales_trend)} · {predictive.data.sales_velocity_score} velocity</span>
                </div>
                {predictive.data.daily_sales_series.length === 0 ? (
                  <p className="mt-6 text-sm text-slate-500">No sales data yet.</p>
                ) : (
                  <div className="mt-6 flex h-52 items-end gap-2 overflow-x-auto pb-2">
                    {(() => {
                      const max = Math.max(...predictive.data!.daily_sales_series.map((point) => point.amount), 1);
                      return predictive.data!.daily_sales_series.map((point) => (
                        <div key={point.date} className="flex min-w-12 flex-1 flex-col items-center gap-2" title={`${point.date}: ${formatCurrency(point.amount)}`}>
                          <div className="flex h-36 w-full items-end">
                            <div className="w-full rounded-t-lg bg-brand-500 transition hover:bg-brand-700" style={{ height: `${Math.max((point.amount / max) * 100, 3)}%` }} />
                          </div>
                          <span className="text-[10px] text-slate-400">{point.date.slice(5)}</span>
                        </div>
                      ));
                    })()}
                  </div>
                )}
              </section>

              <div className="mt-6 grid gap-6 lg:grid-cols-2">
                <section className="card p-6">
                  <h2 className="text-lg font-extrabold text-ink">Fast-moving products</h2>
                  {predictive.data.fast_moving_products.length === 0 ? <p className="mt-4 text-sm text-slate-500">No completed sales yet.</p> : (
                    <div className="mt-4 divide-y divide-line">
                      {predictive.data.fast_moving_products.map((item) => (
                        <div key={item.id} className="flex items-center justify-between gap-3 py-3 first:pt-0">
                          <div><p className="font-semibold text-ink">{item.name}</p><p className="text-xs text-slate-500">{item.units_sold} sold · {item.current_stock} in stock</p></div>
                          <span className="font-bold text-brand-700">{formatCurrency(item.revenue_generated)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
                <section className="card p-6">
                  <h2 className="text-lg font-extrabold text-ink">Restock recommendations</h2>
                  {predictive.data.restock_recommendations.length === 0 ? <p className="mt-4 text-sm text-slate-500">No restock actions needed right now.</p> : (
                    <div className="mt-4 divide-y divide-line">
                      {predictive.data.restock_recommendations.map((item) => (
                        <div key={item.product_id} className="py-3 first:pt-0">
                          <div className="flex items-center justify-between gap-3"><p className="font-semibold text-ink">{item.product_name}</p><span className={`chip ${item.urgency === "High" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-700"}`}>{item.urgency}</span></div>
                          <p className="mt-1 text-xs text-slate-500">Stock {item.current_stock} · reorder {item.recommended_reorder_qty} · est. {formatCurrency(item.estimated_procurement_cost)}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              <div className="mt-6 grid gap-6 lg:grid-cols-2">
                <section className="card p-6">
                  <h2 className="text-lg font-extrabold text-ink">Slow-moving products</h2>
                  {predictive.data.slow_moving_products.length === 0 ? <p className="mt-4 text-sm text-slate-500">No slow-moving products identified.</p> : (
                    <div className="mt-4 divide-y divide-line">
                      {predictive.data.slow_moving_products.map((item) => (
                        <div key={item.id} className="py-3 first:pt-0">
                          <div className="flex items-center justify-between gap-3"><p className="font-semibold text-ink">{item.name}</p><span className="chip bg-amber-50 text-amber-700">Slow moving</span></div>
                          <p className="mt-1 text-xs text-slate-500">{item.units_sold} sold · {item.current_stock} in stock</p>
                          <p className="mt-1 text-xs text-slate-600">{item.recommendation}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
                <section className="card p-6">
                  <h2 className="text-lg font-extrabold text-ink">7-day demand forecast</h2>
                  <p className="mt-1 text-xs text-slate-500">Estimates from recorded order history, not guaranteed demand.</p>
                  {predictive.data.demand_forecast_7d.length === 0 ? <p className="mt-4 text-sm text-slate-500">No catalogue products to forecast.</p> : (
                    <div className="mt-4 max-h-80 divide-y divide-line overflow-y-auto">
                      {predictive.data.demand_forecast_7d.map((item) => (
                        <div key={item.product_id} className="py-3 first:pt-0">
                          <div className="flex items-center justify-between gap-3"><p className="font-semibold text-ink">{item.product_name}</p><span className="font-bold text-brand-700">{item.forecast_demand_7d} forecast · {item.unit}</span></div>
                          <p className="mt-1 text-xs text-slate-500">
                            {item.historical_sold} sold historically · {item.current_stock} in stock · {item.days_until_stockout === null ? "stockout date unavailable" : `about ${item.days_until_stockout} days to stockout`}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                  {predictive.data.forecast_note && <p className="mt-4 text-xs text-slate-500">{predictive.data.forecast_note}</p>}
                </section>
              </div>
            </>
          )}

          {alerts.loading && <LoadingState label="Loading stock alerts" />}
          {alerts.error && (
            <div className="mt-6">
              <InlineNotice tone="error">Stock alerts could not be loaded: {alerts.error}</InlineNotice>
              <Button variant="secondary" className="mt-2" onClick={alerts.reload}>Try again</Button>
            </div>
          )}
          {alerts.data && alerts.data.notifications.length === 0 && !alerts.loading && !alerts.error && (
            <p className="mt-6 text-sm text-slate-500" role="status">No low-stock alerts right now.</p>
          )}
          {alerts.data && alerts.data.notifications.length > 0 && (
            <section className="card mt-6 p-6">
              <div className="flex items-center gap-2"><AlertTriangle className="h-5 w-5 text-amber-600" /><h2 className="text-lg font-extrabold text-ink">Stock alerts</h2></div>
              <div className="mt-4 divide-y divide-line">
                {alerts.data.notifications.map((item, index) => (
                  <div key={`${item.product_id}-${index}`} className="py-3 first:pt-0"><p className="font-semibold text-ink">{item.product_name}</p><p className="mt-1 text-sm text-slate-500">{item.message}</p></div>
                ))}
              </div>
            </section>
          )}

          <section className="card mt-6 p-6">
            <h2 className="text-lg font-extrabold text-ink">Top customers</h2>
            {customers.loading && <LoadingState label="Loading customers" />}
            {customers.error && <p className="mt-4 text-sm text-rose-600">{customers.error}</p>}
            {customers.data && customers.data.length === 0 && <p className="mt-4 text-sm text-slate-500">No customer history yet.</p>}
            {customers.data && customers.data.length > 0 && (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-sm">
                  <thead className="border-b border-line text-xs uppercase text-slate-500"><tr><th className="py-2">Customer</th><th className="py-2">Orders</th><th className="py-2">Spent</th><th className="py-2">Last order</th></tr></thead>
                  <tbody className="divide-y divide-line">
                    {customers.data.map((customer) => (
                      <tr key={customer.id}><td className="py-3"><p className="font-semibold text-ink">{customer.name}</p><p className="text-xs text-slate-500">{customer.email}</p></td><td className="py-3">{customer.orders_count}</td><td className="py-3 font-semibold">{formatCurrency(customer.total_spent)}</td><td className="py-3 text-xs text-slate-500">{formatDate(customer.last_order_date)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </DashboardShell>
  );
}
