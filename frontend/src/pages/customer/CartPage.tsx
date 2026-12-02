import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Minus, Plus, Trash2 } from "lucide-react";
import { Button, ConfirmDialog, EmptyState, ErrorState, InlineNotice, LoadingState, PageHeader } from "../../components/ui";
import { LocalImage } from "../../components/LocalImage";
import { useAllResource } from "../../hooks/useAllResource";
import { useAuth } from "../../lib/auth";
import { useCart } from "../../lib/cart";
import { errorMessage, formatCurrency } from "../../lib/format";
import type { CartItem, Store } from "../../types/api";

export function CartPage() {
  const { token, user } = useAuth();
  const canCheckout = user?.role === "customer";
  const { cart, loading, error, refresh, updateItem, removeItem, clear } = useCart();
  const stores = useAllResource<Store>(token ? "/stores?page=1&page_size=100" : null, token);
  const storeById = useMemo(
    () => new Map((stores.data ?? []).map((store) => [store.id, store])),
    [stores.data],
  );
  const [busyId, setBusyId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmation, setConfirmation] = useState<
    { kind: "clear" } | { kind: "remove"; item: CartItem } | null
  >(null);

  const groups = (cart?.items ?? []).reduce<Record<number, { name: string; items: CartItem[] }>>((acc, item) => {
    if (!acc[item.shop_id]) acc[item.shop_id] = { name: item.shop_name, items: [] };
    acc[item.shop_id].items.push(item);
    return acc;
  }, {});

  const deliveryEstimate = Object.keys(groups).reduce((sum, shopId) => {
    const store = storeById.get(Number(shopId));
    return sum + (store?.delivery_enabled ? store.delivery_fee : 0);
  }, 0);

  async function run(id: number, action: () => Promise<unknown>) {
    setBusyId(id);
    setNotice(null);
    try {
      await action();
    } catch (cause) {
      setNotice(errorMessage(cause));
    } finally {
      setBusyId(null);
    }
  }

  async function confirmAction() {
    if (!confirmation) return;
    const action = confirmation;
    setConfirmation(null);
    if (action.kind === "clear") {
      await run(0, clear);
    } else {
      await run(action.item.product_id, () => removeItem(action.item.product_id));
    }
  }

  if (!token) {
    return (
      <div className="container-page py-12">
        <PageHeader eyebrow="Cart" title="Your shopping cart" />
        <EmptyState title="Sign in to view your cart" description="Your cart is tied to your BAZAAR AI account." action={<Link to="/login" className="btn-primary mt-2">Sign in</Link>} />
      </div>
    );
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Cart"
        title="Your shopping cart"
        description="Review items by shop before you check out. Each shop is checked out separately with cash on delivery."
        actions={cart && cart.item_count > 0 ? <Button variant="secondary" onClick={() => setConfirmation({ kind: "clear" })}><Trash2 className="h-4 w-4" /> Clear cart</Button> : undefined}
      />

      {notice && <div className="mb-5"><InlineNotice tone="error">{notice}</InlineNotice></div>}
      {!canCheckout && <div className="mb-5"><InlineNotice tone="error">Checkout is available to customer accounts. Use your role dashboard for marketplace management.</InlineNotice></div>}
      {error && <ErrorState message={error} onRetry={() => void refresh()} />}
      {loading && <LoadingState label="Loading cart" />}
      {!loading && !error && cart && cart.item_count === 0 && (
        <EmptyState title="Your cart is empty" description="Browse real products from verified shops and add them here." action={<Link to="/products" className="btn-primary mt-2">Explore products</Link>} />
      )}

      {!loading && cart && cart.items.length > 0 && (
        <div className="grid gap-8 lg:grid-cols-[1fr_320px]">
          <div className="space-y-6">
            {Object.entries(groups).map(([shopId, group]) => (
              <section key={shopId} className="card overflow-hidden">
                <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-slate-50 px-5 py-4">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wide text-brand-700">{group.name}</p>
                    <p className="mt-0.5 text-sm font-bold text-ink">{group.items.length} item{group.items.length > 1 ? "s" : ""}</p>
                    {storeById.get(Number(shopId)) && (
                      <p className="mt-0.5 text-xs text-slate-500">
                        Delivery {formatCurrency(storeById.get(Number(shopId))!.delivery_fee)} · Minimum {formatCurrency(storeById.get(Number(shopId))!.min_order_amount)}
                      </p>
                    )}
                  </div>
                  {canCheckout ? <Link to={`/checkout?shop_id=${shopId}`} className="btn-primary px-4 py-2 text-xs">Checkout this shop <ArrowRight className="h-3.5 w-3.5" /></Link> : <span className="text-xs font-semibold text-slate-500">Customer checkout only</span>}
                </header>
                <div className="divide-y divide-line">
                  {group.items.map((item) => (
                    <article key={item.id} className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
                      <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-slate-100">
                        <LocalImage src={item.image_url} alt={item.product_name} compact className="h-full w-full object-cover" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <h3 className="font-bold text-ink">{item.product_name}</h3>
                        <p className="mt-1 text-sm text-slate-500">{formatCurrency(item.unit_price)} per {item.unit}</p>
                        {!item.is_available && <p className="mt-1 text-xs font-semibold text-rose-600">Currently unavailable</p>}
                      </div>
                      <div className="inline-flex items-center rounded-xl border border-line">
                        <button type="button" className="p-2 text-slate-500 disabled:opacity-40" onClick={() => void run(item.product_id, () => updateItem(item.product_id, item.quantity - 1))} disabled={busyId === item.product_id || item.quantity <= 1} aria-label={`Decrease ${item.product_name} quantity`}><Minus className="h-4 w-4" /></button>
                        <span className="w-8 text-center text-sm font-bold">{item.quantity}</span>
                        <button type="button" className="p-2 text-slate-500 disabled:opacity-40" onClick={() => void run(item.product_id, () => updateItem(item.product_id, item.quantity + 1))} disabled={busyId === item.product_id || !item.is_available || item.quantity >= item.available_stock} aria-label={`Increase ${item.product_name} quantity`}><Plus className="h-4 w-4" /></button>
                      </div>
                      <div className="flex items-center justify-between gap-4 sm:w-40 sm:justify-end">
                        <span className="font-extrabold text-ink">{formatCurrency(item.line_total)}</span>
                        <button type="button" onClick={() => setConfirmation({ kind: "remove", item })} disabled={busyId === item.product_id} className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50" aria-label={`Remove ${item.product_name}`}><Trash2 className="h-4 w-4" /></button>
                      </div>
                    </article>
                  ))}
                </div>
              </section>
            ))}
          </div>

          <aside className="card h-fit p-6 lg:sticky lg:top-24">
            <h2 className="text-lg font-extrabold text-ink">Order summary</h2>
            <div className="mt-5 space-y-3 text-sm">
              <div className="flex justify-between text-slate-500"><span>Items</span><span>{cart.item_count}</span></div>
              <div className="flex justify-between text-slate-500"><span>Shops</span><span>{cart.shop_count}</span></div>
              <div className="flex justify-between text-slate-500"><span>Estimated delivery</span><span>{formatCurrency(deliveryEstimate)}</span></div>
            </div>
            <div className="mt-5 space-y-2 border-t border-line pt-5 text-sm">
              <div className="flex justify-between text-slate-500"><span>Subtotal</span><span>{formatCurrency(cart.subtotal)}</span></div>
              <div className="flex justify-between text-slate-500"><span>Delivery estimate</span><span>{formatCurrency(deliveryEstimate)}</span></div>
              <div className="flex justify-between text-base font-extrabold text-ink"><span>Estimated total</span><span>{formatCurrency(cart.subtotal + deliveryEstimate)}</span></div>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">
              Cash on delivery only. Each shop is checked out separately; the final total and stock are confirmed at checkout.
            </p>
          </aside>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmation)}
        title={confirmation?.kind === "clear" ? "Clear your cart?" : "Remove this item?"}
        message={
          confirmation?.kind === "clear"
            ? "Remove every item from your cart? This cannot be undone."
            : `Remove “${confirmation?.kind === "remove" ? confirmation.item.product_name : ""}” from your cart?`
        }
        confirmLabel={confirmation?.kind === "clear" ? "Clear cart" : "Remove item"}
        busy={busyId !== null}
        onConfirm={() => void confirmAction()}
        onCancel={() => setConfirmation(null)}
      />
    </div>
  );
}
