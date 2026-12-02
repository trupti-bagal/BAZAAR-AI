import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ClipboardList } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency, formatDateTime, titleCase } from "../../lib/format";
import { ALL_ORDER_STATUSES } from "../../lib/orderStatus";
import { orderUpdateState } from "../../lib/shopExperience";
import type { Order, Paginated, Store } from "../../types/api";

export function ShopOrdersPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const statusFilter = params.get("status") ?? "";
  const requestedPage = Number(params.get("page") ?? "1");
  const page = Number.isFinite(requestedPage) && requestedPage >= 1 ? Math.floor(requestedPage) : 1;
  const myStore = useResource<Store | null>("/stores/my-store", token);
  const orders = useResource<Paginated<Order>>(
    myStore.data
      ? `/orders/store-orders${queryString({ status_filter: statusFilter === "all" ? "" : statusFilter, page, page_size: 10 })}`
      : null,
    token,
  );
  const [updating, setUpdating] = useState<Order | null>(null);
  const [status, setStatus] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [modalNotice, setModalNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const visibleOrders = (orders.data?.data ?? []).filter(
    (order) => order.store_id === myStore.data?.id,
  );

  const updateState = updating
    ? orderUpdateState({
        currentStatus: updating.status,
        selectedStatus: status,
        currentNotes: updating.shopkeeper_notes,
        notes,
      })
    : null;

  function openUpdate(order: Order) {
    setUpdating(order);
    setStatus(updateStateFor(order).terminal ? order.status : "");
    setNotes(order.shopkeeper_notes ?? "");
    setModalNotice(null);
  }

  function updateStateFor(order: Order) {
    return orderUpdateState({
      currentStatus: order.status,
      selectedStatus: "",
      currentNotes: order.shopkeeper_notes,
      notes: order.shopkeeper_notes ?? "",
    });
  }

  function updateFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  async function sendUpdate(statusValue: string, successText: string) {
    if (!token || !updating) return;
    setBusy(true);
    setModalNotice(null);
    try {
      await apiRequest(`/orders/${updating.id}/status`, {
        method: "PUT",
        token,
        // An empty string explicitly clears the note; null means leave unchanged.
        body: { status: statusValue, shopkeeper_notes: notes },
      });
      const refreshed = await orders.reload();
      setUpdating(null);
      setNotice(
        refreshed
          ? { tone: "success", text: successText }
          : { tone: "error", text: "Saved, but orders could not be refreshed. Reload the page to confirm." },
      );
    } catch (error) {
      setModalNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  function handleStatusUpdate() {
    if (!updating || !updateState?.canUpdateStatus) return;
    void sendUpdate(status, "Order status updated.");
  }

  function handleNoteSave() {
    if (!updating || !updateState?.canSaveNote) return;
    void sendUpdate(updating.status, "Shopkeeper note saved.");
  }

  return (
    <DashboardShell area="Shop owner" title="Order management" description="Review incoming orders and move them through your fulfilment workflow." items={shopNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="card mb-5 flex flex-wrap items-end gap-4 p-5">
        <div className="min-w-52 flex-1">
          <label className="label-base" htmlFor="order-status-filter">Status</label>
          <Select id="order-status-filter" value={statusFilter} onChange={(event) => updateFilter("status", event.target.value)}>
            <option value="">All orders</option>
            {ALL_ORDER_STATUSES.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}
          </Select>
        </div>
        <div className="text-sm text-slate-500">{orders.loading ? "Loading…" : `${orders.data?.meta.total ?? 0} orders`}</div>
      </div>
      {myStore.loading && <LoadingState label="Loading shop" />}
      {!myStore.loading && myStore.error && <ErrorState message={myStore.error} onRetry={myStore.reload} />}
      {!myStore.loading && !myStore.error && !myStore.data && (
        <EmptyState
          title="Create your shop first"
          description="Orders will appear here once your shop profile is set up."
          icon={<ClipboardList className="h-6 w-6" />}
          action={<Link to="/shop/profile" className="btn-primary mt-2">Set up my shop</Link>}
        />
      )}
      {myStore.data && orders.loading && <LoadingState label="Loading orders" />}
      {myStore.data && orders.error && <ErrorState message={orders.error} onRetry={orders.reload} />}
      {myStore.data && !orders.loading && !orders.error && visibleOrders.length === 0 && (
        <EmptyState title="No orders found" description="Orders placed with your shop will appear here." icon={<ClipboardList className="h-6 w-6" />} />
      )}
      {!orders.loading && !orders.error && visibleOrders.length > 0 && (
        <>
          <div className="space-y-4">
            {visibleOrders.map((order) => (
              <article key={order.id} className="card p-5 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-extrabold text-ink">{order.order_number}</h2>
                      <StatusBadge value={order.status} />
                      <span className="chip bg-slate-100 text-slate-600">{titleCase(order.order_type)}</span>
                    </div>
                    <p className="mt-2 text-sm text-slate-500">{order.customer_name || "Customer"} · {formatDateTime(order.created_at)}</p>
                    {order.delivery_address && <p className="mt-1 text-xs text-slate-500">{order.delivery_address}</p>}
                    {order.shopkeeper_notes && <p className="mt-2 text-xs text-brand-700">Shop note: {order.shopkeeper_notes}</p>}
                  </div>
                  <div className="text-right">
                    <p className="text-xl font-extrabold text-ink">{formatCurrency(order.total_amount)}</p>
                    <Button variant="secondary" className="mt-3 px-3 py-2 text-xs" onClick={() => openUpdate(order)}>Update status</Button>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap gap-x-6 gap-y-1 border-t border-line pt-4 text-xs text-slate-500">
                  {order.items.map((item) => <span key={item.id}>{item.quantity} × {item.product_name}</span>)}
                </div>
              </article>
            ))}
          </div>
          {orders.data && <Pagination meta={orders.data.meta} onChange={(next) => updateFilter("page", String(next))} />}
        </>
      )}

      <Modal open={Boolean(updating)} onClose={() => setUpdating(null)} title={`Update ${updating?.order_number ?? "order"}`}>
        <div className="space-y-5">
          {modalNotice && <InlineNotice tone={modalNotice.tone}>{modalNotice.text}</InlineNotice>}
          <Field
            label="New status"
            htmlFor="update-status"
            required
            error={updateState?.explanation ?? undefined}
          >
            {updateState?.terminal ? (
              <Select id="update-status" value={updating?.status ?? ""} disabled>
                <option value={updating?.status ?? ""}>{titleCase(updating?.status ?? "")}</option>
              </Select>
            ) : (
              <Select id="update-status" value={status} onChange={(event) => setStatus(event.target.value)}>
                <option value="">Select a new status</option>
                {updateState?.transitions.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}
              </Select>
            )}
          </Field>
          <Field label="Shopkeeper notes" htmlFor="update-notes" hint="Saved with a status update or with Save note. Clear the text and save to remove it.">
            <Textarea id="update-notes" maxLength={500} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Optional note for the customer" />
          </Field>
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="secondary" onClick={() => setUpdating(null)}>Cancel</Button>
            <Button variant="secondary" onClick={handleNoteSave} loading={busy} disabled={!updateState?.canSaveNote}>Save note</Button>
            <Button onClick={handleStatusUpdate} loading={busy} disabled={!updateState?.canUpdateStatus}>Update status</Button>
          </div>
        </div>
      </Modal>
    </DashboardShell>
  );
}
