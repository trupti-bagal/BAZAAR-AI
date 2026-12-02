import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ClipboardList } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, Textarea, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency, formatDateTime, titleCase } from "../../lib/format";
import { ALL_ORDER_STATUSES, availableTransitions } from "../../lib/orderStatus";
import type { Order, OrderTrack, Paginated, Store } from "../../types/api";

export function AdminOrdersPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const statusFilter = params.get("status") ?? "";
  const search = params.get("search") ?? "";
  const store = params.get("store") ?? "";
  const page = Number(params.get("page") ?? "1");
  const stores = useResource<Paginated<Store>>(`/stores/admin/all${queryString({ page: 1, page_size: 100 })}`, token);
  const orders = useResource<Paginated<Order>>(
    `/orders/admin/all${queryString({ status_filter: statusFilter === "all" ? "" : statusFilter, search, store_id: store ? Number(store) : null, page, page_size: 10 })}`,
    token,
  );
  const [updating, setUpdating] = useState<Order | null>(null);
  const [status, setStatus] = useState("placed");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [detail, setDetail] = useState<Order | null>(null);

  function updateFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  async function handleUpdate() {
    if (!token || !updating) return;
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest(`/orders/${updating.id}/status`, { method: "PUT", token, body: { status, shopkeeper_notes: notes || null } });
      orders.reload();
      setUpdating(null);
      setNotice({ tone: "success", text: "Order status updated." });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Administration" title="Order monitoring" description="Track every order on the platform and intervene when needed." items={adminNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="card mb-5 grid gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
        <div><label className="label-base" htmlFor="admin-order-status">Status</label><Select id="admin-order-status" value={statusFilter} onChange={(event) => updateFilter("status", event.target.value)}><option value="">All orders</option>{ALL_ORDER_STATUSES.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}</Select></div>
        <div><label className="label-base" htmlFor="admin-order-search">Search</label><TextInput id="admin-order-search" value={search} onChange={(event) => updateFilter("search", event.target.value)} placeholder="Order ID, customer or shop" /></div>
        <div><label className="label-base" htmlFor="admin-order-store">Shop</label><Select id="admin-order-store" value={store} onChange={(event) => updateFilter("store", event.target.value)}><option value="">All shops</option>{stores.data?.data.map((item) => <option key={item.id} value={String(item.id)}>{item.name}</option>)}</Select></div>
        <div className="text-sm text-slate-500">{orders.loading ? "Loading…" : `${orders.data?.meta.total ?? 0} orders`}</div>
      </div>
      {orders.loading && <LoadingState label="Loading orders" />}
      {orders.error && <ErrorState message={orders.error} onRetry={orders.reload} />}
      {!orders.loading && !orders.error && !orders.data?.data.length && <EmptyState title="No orders found" icon={<ClipboardList className="h-6 w-6" />} />}
      {orders.data && orders.data.data.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] text-left text-sm">
                <thead className="border-b border-line bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Order</th><th className="px-5 py-3">Customer / Shop</th><th className="px-5 py-3">Total</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Placed</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {orders.data.data.map((order) => (
                    <tr key={order.id}>
                      <td className="px-5 py-4"><p className="font-bold text-ink">{order.order_number}</p><p className="text-xs text-slate-500">{order.items.length} items · {titleCase(order.order_type)}</p></td>
                      <td className="px-5 py-4"><p className="text-ink">{order.customer_name || "Customer"}</p><p className="text-xs text-slate-500">{order.store_name || "Store"}</p></td>
                      <td className="px-5 py-4 font-semibold">{formatCurrency(order.total_amount)}</td>
                      <td className="px-5 py-4"><StatusBadge value={order.status} /></td>
                      <td className="px-5 py-4 text-xs text-slate-500">{formatDateTime(order.created_at)}</td>
                      <td className="px-5 py-4 text-right"><div className="flex justify-end gap-1"><Button variant="ghost" className="px-3 py-2 text-xs" onClick={() => setDetail(order)}>Detail</Button><Button variant="ghost" className="px-3 py-2 text-xs" onClick={() => { setUpdating(order); setStatus(availableTransitions(order.status)[0] ?? order.status); setNotes(order.shopkeeper_notes ?? ""); }}>Update</Button></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination meta={orders.data.meta} onChange={(next) => updateFilter("page", String(next))} />
        </>
      )}

      <Modal open={Boolean(updating)} onClose={() => setUpdating(null)} title={`Update ${updating?.order_number ?? "order"}`}>
        <div className="space-y-5">
          <Field label="New status" htmlFor="admin-update-status" required><Select id="admin-update-status" value={status} onChange={(event) => setStatus(event.target.value)}>{availableTransitions(updating?.status ?? "").map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}</Select></Field>
          <Field label="Notes" htmlFor="admin-update-notes"><Textarea id="admin-update-notes" maxLength={500} value={notes} onChange={(event) => setNotes(event.target.value)} /></Field>
          {availableTransitions(updating?.status ?? "").length === 0 && <InlineNotice tone="error">This order is in a final state and cannot be changed.</InlineNotice>}
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setUpdating(null)}>Cancel</Button><Button onClick={() => void handleUpdate()} loading={busy} disabled={availableTransitions(updating?.status ?? "").length === 0}>Save status</Button></div>
        </div>
      </Modal>

      <OrderDetailModal order={detail} onClose={() => setDetail(null)} />
    </DashboardShell>
  );
}

function OrderDetailModal({ order, onClose }: { order: Order | null; onClose: () => void }) {
  const { token } = useAuth();
  const track = useResource<OrderTrack>(order ? `/orders/${order.id}/track` : null, token);

  if (!order) return null;
  return (
    <Modal open={Boolean(order)} onClose={onClose} title={`Order ${order.order_number}`}>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-2"><StatusBadge value={order.status} /><span className="chip bg-slate-100 capitalize text-slate-600">{order.order_type}</span><span className="chip bg-slate-100 capitalize text-slate-600">{order.payment_method}</span></div>
        <div className="grid gap-2 text-sm sm:grid-cols-2">
          <p><span className="text-slate-500">Customer:</span> {order.customer_name} {order.customer_phone ? `· ${order.customer_phone}` : ""}</p>
          <p><span className="text-slate-500">Customer email:</span> {order.customer_email ?? "—"}</p>
          <p><span className="text-slate-500">Shop:</span> {order.store_name}</p>
          <p><span className="text-slate-500">Placed:</span> {formatDateTime(order.created_at)}</p>
        </div>
        <div>
          <p className="text-sm font-semibold text-slate-600">Items</p>
          {order.items.length === 0 ? <p className="mt-2 text-sm text-slate-500">No items recorded.</p> : (
            <ul className="mt-2 space-y-1 text-sm">
              {order.items.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 rounded-lg border border-line p-2">
                  <span>{item.quantity} × {item.product_name}</span>
                  <span className="font-semibold">{formatCurrency(item.total_price)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="rounded-xl border border-line p-4 text-sm">
          <div className="flex justify-between"><span className="text-slate-500">Subtotal</span><span>{formatCurrency(order.subtotal)}</span></div>
          <div className="mt-1 flex justify-between"><span className="text-slate-500">Delivery fee</span><span>{formatCurrency(order.delivery_fee)}</span></div>
          <div className="mt-1 flex justify-between"><span className="text-slate-500">Discount</span><span>{formatCurrency(order.discount)}</span></div>
          <div className="mt-2 flex justify-between border-t border-line pt-2 text-base font-extrabold text-ink"><span>Total</span><span>{formatCurrency(order.total_amount)}</span></div>
        </div>
        <div>
          <p className="text-sm font-semibold text-slate-600">Status history</p>
          {track.loading ? <p className="mt-2 text-sm text-slate-500">Loading status history…</p> : null}
          {track.error ? <p className="mt-2 text-sm text-rose-600">{track.error}</p> : null}
          {track.data && (
            track.data.events.length === 0 ? <p className="mt-2 text-sm text-slate-500">No tracking events recorded yet.</p> : (
              <ul className="mt-2 space-y-1 text-sm">
                {track.data.events.map((event) => (
                  <li key={event.id} className="flex items-center justify-between gap-3 rounded-lg border border-line p-2">
                    <span className="font-semibold capitalize text-ink">{event.event_type}</span>
                    <span className="text-xs text-slate-500">{formatDateTime(event.created_at)}</span>
                  </li>
                ))}
              </ul>
            )
          )}
        </div>
        <div className="flex justify-end"><Button variant="secondary" onClick={onClose}>Close</Button></div>
      </div>
    </Modal>
  );
}
