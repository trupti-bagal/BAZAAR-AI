import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, CreditCard, MapPin, PackageCheck } from "lucide-react";
import { Button, EmptyState, Field, InlineNotice, LoadingState, PageHeader, Select, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { useCart } from "../../lib/cart";
import { apiRequest } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { errorMessage, formatCurrency } from "../../lib/format";
import type { Address, CartItem, Order, Store } from "../../types/api";

export function CheckoutPage() {
  const [params] = useSearchParams();
  const shopId = Number(params.get("shop_id"));
  const { token } = useAuth();
  const { cart, refresh } = useCart();
  const navigate = useNavigate();
  const addresses = useResource<Address[]>(token ? "/customers/addresses" : null, token);
  const storeDetails = useResource<Store>(token && shopId ? `/stores/${shopId}` : null, token);
  const [orderType, setOrderType] = useState<"delivery" | "pickup">("delivery");
  const [addressId, setAddressId] = useState("");
  const [deliveryAddress, setDeliveryAddress] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const shopGroups = (cart?.items ?? []).reduce<Record<string, CartItem[]>>((acc, item) => {
    const key = String(item.shop_id);
    if (!acc[key]) acc[key] = [];
    acc[key].push(item);
    return acc;
  }, {} as Record<string, CartItem[]>);
  const items = shopId ? shopGroups[String(shopId)] ?? [] : [];
  const subtotal = items.reduce((sum, item) => sum + item.line_total, 0);
  const minimumOrder = storeDetails.data?.min_order_amount ?? 0;
  const belowMinimum = subtotal < minimumOrder;
  const deliveryFee =
    orderType === "delivery" && storeDetails.data?.delivery_enabled
      ? storeDetails.data.delivery_fee
      : 0;
  const estimatedTotal = subtotal + deliveryFee;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !shopId) return;
    if (belowMinimum) {
      setError(`Minimum order amount for this shop is ${formatCurrency(minimumOrder)}.`);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const order = await apiRequest<Order>("/cart/checkout", {
        method: "POST",
        token,
        body: {
          shop_id: shopId,
          order_type: orderType,
          payment_method: "cash_on_delivery",
          address_id: addressId ? Number(addressId) : null,
          delivery_address: orderType === "delivery" && !addressId ? deliveryAddress : null,
          customer_notes: notes || null,
        },
      });
      await refresh();
      navigate(`/orders/${order.id}`, {
        replace: true,
        state: { placedOrderId: order.id },
      });
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  if (!shopId) {
    return <div className="container-page py-12"><EmptyState title="No shop selected" description="Choose a shop from your cart to continue." action={<Link to="/cart" className="btn-primary mt-2">Back to cart</Link>} /></div>;
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader eyebrow="Checkout" title="Confirm your order" description="Review your items, choose delivery or pickup, and place a cash-on-delivery order." actions={<Link to="/cart" className="btn-secondary"><ArrowLeft className="h-4 w-4" /> Back to cart</Link>} />

      {error && <div className="mb-5"><InlineNotice tone="error">{error}</InlineNotice></div>}

      {items.length === 0 ? (
        <EmptyState title="Nothing to check out for this shop" description="Add products from this shop to your cart first." action={<Link to="/products" className="btn-primary mt-2">Browse products</Link>} />
      ) : (
        <form onSubmit={handleSubmit} className="grid gap-8 lg:grid-cols-[1fr_340px]">
          <div className="space-y-6">
            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Fulfilment</h2>
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                <label className={`cursor-pointer rounded-xl border p-4 ${orderType === "delivery" ? "border-brand-500 bg-brand-50" : "border-line"}`}>
                  <input type="radio" name="order_type" className="sr-only" checked={orderType === "delivery"} onChange={() => setOrderType("delivery")} />
                  <span className="flex items-center gap-2 font-bold text-ink"><MapPin className="h-4 w-4 text-brand-700" /> Delivery</span>
                  <span className="mt-1 block text-xs text-slate-500">Delivered to your saved or entered address.</span>
                </label>
                <label className={`cursor-pointer rounded-xl border p-4 ${orderType === "pickup" ? "border-brand-500 bg-brand-50" : "border-line"}`}>
                  <input type="radio" name="order_type" className="sr-only" checked={orderType === "pickup"} onChange={() => { setOrderType("pickup"); setAddressId(""); }} />
                  <span className="flex items-center gap-2 font-bold text-ink"><PackageCheck className="h-4 w-4 text-brand-700" /> Pickup</span>
                  <span className="mt-1 block text-xs text-slate-500">Collect your order directly from the shop.</span>
                </label>
              </div>

              {orderType === "delivery" && (
                <div className="mt-6 space-y-5">
                  {addresses.loading && <LoadingState label="Loading addresses" />}
                  {addresses.error && <p className="text-sm text-rose-600">{addresses.error}</p>}
                  {addresses.data && addresses.data.length > 0 && (
                    <Field label="Saved address" htmlFor="checkout-address" hint="Selecting a saved address replaces the manual address below.">
                      <Select id="checkout-address" value={addressId} onChange={(event) => setAddressId(event.target.value)}>
                        <option value="">Enter a new address</option>
                        {addresses.data.map((address) => (
                          <option key={address.id} value={address.id}>
                            {address.label.toUpperCase()} — {address.line1}, {address.city} {address.pincode}{address.is_default ? " (default)" : ""}
                          </option>
                        ))}
                      </Select>
                    </Field>
                  )}
                  {!addressId && (
                    <Field label="Delivery address" htmlFor="delivery-address" required>
                      <Textarea id="delivery-address" required maxLength={500} value={deliveryAddress} onChange={(event) => setDeliveryAddress(event.target.value)} placeholder="Flat, building, street, city, pincode" />
                    </Field>
                  )}
                </div>
              )}
            </section>

            <section className="card p-6">
              <h2 className="text-lg font-extrabold text-ink">Items in this order</h2>
              <div className="mt-4 divide-y divide-line">
                {items.map((item) => (
                  <div key={item.id} className="flex items-center justify-between gap-4 py-3">
                    <div className="min-w-0">
                      <p className="font-semibold text-ink">{item.product_name}</p>
                      <p className="text-xs text-slate-500">{item.quantity} × {formatCurrency(item.unit_price)}</p>
                    </div>
                    <span className="font-bold text-ink">{formatCurrency(item.line_total)}</span>
                  </div>
                ))}
              </div>
              <div className="mt-4">
                <Field label="Notes for the shop" htmlFor="customer-notes" hint="Optional, up to 500 characters.">
                  <Textarea id="customer-notes" maxLength={500} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Delivery instructions or other notes" />
                </Field>
              </div>
            </section>
          </div>

          <aside className="card h-fit p-6 lg:sticky lg:top-24">
            <h2 className="text-lg font-extrabold text-ink">Payment</h2>
            <div className="mt-4 flex items-start gap-3 rounded-xl border border-line bg-slate-50 p-4">
              <CreditCard className="h-5 w-5 text-brand-700" aria-hidden="true" />
              <div>
                <p className="font-bold text-ink">Cash on delivery</p>
                <p className="mt-1 text-xs text-slate-500">Pay the shop when your order arrives. No online payment is taken.</p>
              </div>
            </div>
            {storeDetails.data && (
              <div className="mt-5 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                <p className="font-bold text-ink">{storeDetails.data.name}</p>
                <p className="mt-1">Minimum order {formatCurrency(storeDetails.data.min_order_amount)} · Delivery {formatCurrency(storeDetails.data.delivery_fee)}</p>
              </div>
            )}
            {belowMinimum && (
              <div className="mt-4">
                <InlineNotice tone="error">Add {formatCurrency(minimumOrder - subtotal)} more to meet this shop’s minimum order.</InlineNotice>
              </div>
            )}
            <div className="mt-6 space-y-2 border-t border-line pt-5 text-sm">
              <div className="flex justify-between text-slate-500"><span>Subtotal</span><span>{formatCurrency(subtotal)}</span></div>
              <div className="flex justify-between text-slate-500"><span>Delivery</span><span>{formatCurrency(deliveryFee)}</span></div>
              <div className="flex justify-between text-base font-extrabold text-ink"><span>Estimated total</span><span>{formatCurrency(estimatedTotal)}</span></div>
            </div>
            <p className="mt-2 text-xs text-slate-500">Cash is paid on delivery. Stock and final totals are confirmed by the backend when you place the order.</p>
            <Button type="submit" loading={busy} disabled={belowMinimum} className="mt-6 w-full">Place order</Button>
            <p className="mt-4 text-center text-xs text-slate-400">By placing an order you agree to the marketplace terms.</p>
          </aside>
        </form>
      )}
    </div>
  );
}
