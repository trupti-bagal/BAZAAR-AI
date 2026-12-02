import { Link, useLocation, useParams } from "react-router-dom";
import { ArrowLeft, CalendarDays, MapPin, Package, Phone, ReceiptText, Truck } from "lucide-react";
import { EmptyState, ErrorState, InlineNotice, LoadingState, PageHeader, StatusBadge } from "../../components/ui";
import { useResource } from "../../hooks/useResource";
import { useAuth } from "../../lib/auth";
import { formatCurrency, formatDateTime, titleCase } from "../../lib/format";
import type { Order, OrderTrack } from "../../types/api";

export function OrderDetailPage() {
  const { token } = useAuth();
  const { id } = useParams();
  const location = useLocation();
  const orderId = Number(id);
  const justPlaced = (location.state as { placedOrderId?: number } | null)?.placedOrderId === orderId;
  const order = useResource<Order>(token && orderId ? `/orders/${orderId}` : null, token);
  const track = useResource<{ success: boolean; data: OrderTrack }>(
    token && orderId ? `/orders/${orderId}/track` : null,
    token,
  );

  if (!orderId) return <div className="container-page py-12"><ErrorState message="Invalid order link." /></div>;
  if (order.loading) return <div className="container-page py-12"><LoadingState label="Loading order" /></div>;
  if (order.error) return <div className="container-page py-12"><ErrorState message={order.error} onRetry={order.reload} /></div>;
  if (!order.data) return <div className="container-page py-12"><EmptyState title="Order not found" /></div>;

  const detail = order.data;
  const tracking = track.data?.data;

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Order detail"
        title={detail.order_number}
        description={`Placed ${formatDateTime(detail.created_at)} with ${detail.store_name || "Store"}`}
        actions={<Link to="/orders" className="btn-secondary"><ArrowLeft className="h-4 w-4" /> All orders</Link>}
      />

      {justPlaced && (
        <div className="mb-6">
          <InlineNotice tone="success">
            Order {detail.order_number} placed successfully. Cash is due on delivery.
          </InlineNotice>
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <section className="card p-6">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge value={detail.status} />
              <StatusBadge value={detail.payment_status} tone="slate" />
              <span className="chip bg-slate-100 text-slate-600">{titleCase(detail.order_type)}</span>
            </div>
            <div className="mt-6 divide-y divide-line">
              {detail.items.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-4 py-4 first:pt-0">
                  <div>
                    <p className="font-bold text-ink">{item.product_name}</p>
                    <p className="mt-1 text-xs text-slate-500">{item.quantity} × {formatCurrency(item.unit_price)} per {item.unit}</p>
                  </div>
                  <span className="font-bold text-ink">{formatCurrency(item.total_price)}</span>
                </div>
              ))}
            </div>
            <div className="mt-4 space-y-2 border-t border-line pt-4 text-sm">
              <div className="flex justify-between text-slate-500"><span>Subtotal</span><span>{formatCurrency(detail.subtotal)}</span></div>
              <div className="flex justify-between text-slate-500"><span>Delivery fee</span><span>{formatCurrency(detail.delivery_fee)}</span></div>
              {detail.discount > 0 && <div className="flex justify-between text-brand-700"><span>Discount</span><span>-{formatCurrency(detail.discount)}</span></div>}
              <div className="flex justify-between border-t border-line pt-3 text-base font-extrabold text-ink"><span>Total</span><span>{formatCurrency(detail.total_amount)}</span></div>
            </div>
          </section>

          <section className="card p-6">
            <div className="flex items-center gap-2">
              <Truck className="h-5 w-5 text-brand-700" aria-hidden="true" />
              <h2 className="text-lg font-extrabold text-ink">Delivery status & recorded events</h2>
            </div>
            <p className="mt-2 text-xs text-slate-500">Status comes from events saved by the backend; there is no live location stream.</p>
            {track.loading && <LoadingState label="Loading tracking events" />}
            {track.error && <p className="mt-4 text-sm text-rose-600">{track.error}</p>}
            {tracking && (
              <>
                <div className="mt-5 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs text-slate-500">Order status</p>
                    <p className="mt-1 font-bold text-ink">{titleCase(tracking.order_status)}</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs text-slate-500">Delivery status</p>
                    <p className="mt-1 font-bold text-ink">{tracking.tracker_status ? titleCase(tracking.tracker_status) : "Not started"}</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs text-slate-500">ETA</p>
                    <p className="mt-1 font-bold text-ink">{tracking.eta_label || "To be confirmed"}</p>
                  </div>
                </div>
                <div className="mt-6 space-y-0">
                  {tracking.events.length === 0 ? (
                    <p className="text-sm text-slate-500">No tracking events have been recorded yet.</p>
                  ) : (
                    tracking.events.map((event, index) => (
                      <div key={event.id} className="flex gap-4">
                        <div className="flex flex-col items-center">
                          <span className={`mt-1 h-3 w-3 rounded-full ${index === 0 ? "bg-brand-600" : "bg-slate-300"}`} aria-hidden="true" />
                          {index < tracking.events.length - 1 && <span className="h-full w-px bg-line" aria-hidden="true" />}
                        </div>
                        <div className="pb-6">
                          <p className="font-bold capitalize text-ink">{titleCase(event.event_type)}</p>
                          <p className="mt-0.5 text-xs text-slate-500">{formatDateTime(event.created_at)}</p>
                          {event.note && <p className="mt-1 text-sm text-slate-600">{event.note}</p>}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </section>
        </div>

        <aside className="space-y-6">
          <section className="card p-6">
            <h2 className="text-lg font-extrabold text-ink">Shop</h2>
            <p className="mt-3 font-bold text-ink">{detail.store_name || "Store"}</p>
            {detail.store_phone && <p className="mt-1 flex items-center gap-2 text-sm text-slate-500"><Phone className="h-4 w-4" /> {detail.store_phone}</p>}
            {detail.store_address && <p className="mt-2 flex items-start gap-2 text-sm text-slate-500"><MapPin className="mt-0.5 h-4 w-4 shrink-0" /> {detail.store_address}</p>}
            <Link to={`/stores/${detail.store_id}`} className="btn-secondary mt-4 w-full py-2 text-xs">View shop</Link>
          </section>

          <section className="card p-6">
            <h2 className="text-lg font-extrabold text-ink">Order details</h2>
            <div className="mt-4 space-y-3 text-sm">
              <div className="flex items-center gap-2 text-slate-500"><CalendarDays className="h-4 w-4" /> {formatDateTime(detail.created_at)}</div>
              <div className="flex items-center gap-2 text-slate-500"><Package className="h-4 w-4" /> {titleCase(detail.order_type)}</div>
              <div className="flex items-center gap-2 text-slate-500"><ReceiptText className="h-4 w-4" /> {titleCase(detail.payment_method)}</div>
            </div>
            {detail.delivery_address && (
              <div className="mt-4 rounded-xl bg-slate-50 p-3">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Delivery address</p>
                <p className="mt-1 text-sm text-slate-600">{detail.delivery_address}</p>
              </div>
            )}
            {detail.customer_notes && (
              <div className="mt-3 rounded-xl bg-slate-50 p-3">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Your notes</p>
                <p className="mt-1 text-sm text-slate-600">{detail.customer_notes}</p>
              </div>
            )}
            {detail.shopkeeper_notes && (
              <div className="mt-3 rounded-xl border border-brand-100 bg-brand-50 p-3">
                <p className="text-xs font-bold uppercase tracking-wide text-brand-700">Shop note</p>
                <p className="mt-1 text-sm text-brand-900">{detail.shopkeeper_notes}</p>
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
