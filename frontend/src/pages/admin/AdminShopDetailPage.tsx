import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Ban, CheckCircle2, RotateCcw, Store as StoreIcon, XCircle } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, ConfirmDialog, EmptyState, ErrorState, InlineNotice, LoadingState, StatusBadge } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency, formatDateTime, titleCase } from "../../lib/format";
import type { Order, Paginated, Product, Store } from "../../types/api";

type ShopTab = "overview" | "products" | "orders" | "owner";

type ShopDecision = "approve" | "reject" | "suspend" | "reactivate";

const TABS: Array<{ key: ShopTab; label: string }> = [
  { key: "overview", label: "Overview" },
  { key: "products", label: "Products" },
  { key: "orders", label: "Orders" },
  { key: "owner", label: "Owner" },
];

export function AdminShopDetailPage() {
  const { token } = useAuth();
  const { shopId } = useParams<{ shopId: string }>();
  const shopIdNumber = Number(shopId);
  const navigate = useNavigate();
  const [tab, setTab] = useState<ShopTab>("overview");

  return (
    <DashboardShell area="Administration" title="Shop profile" description="Full marketplace profile for one registered shop." items={adminNav}>
      <div className="mb-5">
        <Button variant="secondary" onClick={() => navigate("/admin/shops")}><ArrowLeft className="h-4 w-4" /> Back to shops</Button>
      </div>
      <ShopHeader shopId={shopIdNumber} />
      <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label="Shop detail sections">
        {TABS.map((item) => (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={tab === item.key}
            onClick={() => setTab(item.key)}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${tab === item.key ? "bg-brand-700 text-white" : "border border-line bg-white text-slate-600 hover:border-brand-300"}`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "overview" && <ShopOverview shopId={shopIdNumber} />}
      {tab === "products" && <ShopProducts shopId={shopIdNumber} />}
      {tab === "orders" && <ShopOrders shopId={shopIdNumber} />}
      {tab === "owner" && <ShopOwner shopId={shopIdNumber} token={token} />}
    </DashboardShell>
  );
}

function ShopHeader({ shopId }: { shopId: number }) {
  const { token } = useAuth();
  const shop = useResource<Store>(shopId ? `/stores/${shopId}` : null, token);
  const [shopDecision, setShopDecision] = useState<ShopDecision | null>(null);
  const [shopBusy, setShopBusy] = useState(false);
  const [shopNotice, setShopNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  async function runShopDecision() {
    if (!token || !shop.data) return;
    const status = shopDecision === "approve" ? "approved" : shopDecision === "reject" ? "rejected" : null;
    if (!status) return;
    setShopBusy(true);
    setShopNotice(null);
    try {
      if (shopDecision === "suspend") {
        await apiRequest(`/stores/admin/${shopId}/suspend`, { method: "POST", token });
      } else if (shopDecision === "reactivate") {
        await apiRequest(`/stores/admin/${shopId}/reactivate`, { method: "POST", token });
      } else {
        await apiRequest(`/stores/admin/${shopId}/verify`, { method: "POST", token, body: { status, rejection_reason: shopDecision === "reject" ? "Does not meet marketplace guidelines." : null } });
      }
      await shop.reload();
      setShopDecision(null);
      setShopNotice({ tone: "success", text: shopDecision === "approve" ? "Shop approved." : shopDecision === "reject" ? "Shop rejected." : shopDecision === "suspend" ? "Shop suspended." : "Shop reactivated." });
    } catch (error) {
      setShopNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setShopBusy(false);
    }
  }

  const decisionMeta: Record<ShopDecision, { title: string; message: string; confirmLabel: string }> = {
    approve: { title: "Approve shop", message: "Approve this shop? Its pending product submissions will go live.", confirmLabel: "Approve shop" },
    reject: { title: "Reject shop", message: "Reject this shop? The registration will be closed and its products hidden.", confirmLabel: "Reject shop" },
    suspend: { title: "Suspend shop", message: "Suspend this shop? Customers will no longer see it in discovery.", confirmLabel: "Suspend shop" },
    reactivate: { title: "Reactivate shop", message: "Reactivate this shop? Customers will see it again.", confirmLabel: "Reactivate shop" },
  };
  const currentDecision = shopDecision ? decisionMeta[shopDecision] : null;

  if (shop.loading) return <LoadingState label="Loading shop" />;
  if (shop.error) return <ErrorState message={shop.error} onRetry={shop.reload} />;
  if (!shop.data) return <EmptyState title="Shop not found" icon={<StoreIcon className="h-6 w-6" />} />;

  const data = shop.data;
  const status = data.verification_status;
  const canApprove = status === "pending" || status === "rejected";
  const canSuspend = status === "approved";
  const canReactivate = status === "suspended";

  return (
    <section className="card p-5 sm:p-6">
      {shopNotice && <div className="mb-4"><InlineNotice tone={shopNotice.tone}>{shopNotice.text}</InlineNotice></div>}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex gap-3">
          <span className="h-14 w-14 shrink-0 overflow-hidden rounded-2xl bg-brand-50"><LocalImage src={data.logo_url} alt={`${data.name} logo`} compact className="h-full w-full object-cover" /></span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-extrabold text-ink text-xl">{data.name}</h2>
              <StatusBadge value={data.verification_status} />
            </div>
            <p className="mt-1 text-sm text-slate-500">{data.category_name || "Uncategorised"} · {data.city}, {data.state}</p>
            <p className="mt-1 text-xs text-slate-400">Owner #{data.shopkeeper_id} · {data.phone}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {canApprove && <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setShopDecision("approve")}><CheckCircle2 className="h-3.5 w-3.5" /> Approve shop</Button>}
          {canApprove && <Button variant="danger" className="px-3 py-2 text-xs" onClick={() => setShopDecision("reject")}><XCircle className="h-3.5 w-3.5" /> Reject shop</Button>}
          {canSuspend && <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setShopDecision("suspend")}><Ban className="h-3.5 w-3.5" /> Suspend shop</Button>}
          {canReactivate && <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setShopDecision("reactivate")}><RotateCcw className="h-3.5 w-3.5" /> Reactivate shop</Button>}
        </div>
      </div>
      <div className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
        <p><span className="text-slate-500">Address:</span> {data.address}, {data.city}</p>
        <p><span className="text-slate-500">Pincode:</span> {data.pincode}</p>
        <p><span className="text-slate-500">Hours:</span> {data.opens_at ?? "—"} – {data.closes_at ?? "—"}</p>
        <p><span className="text-slate-500">Delivery / pickup:</span> {data.delivery_enabled ? "Delivery" : "No delivery"} · {data.pickup_enabled ? "Pickup" : "No pickup"}</p>
        <p><span className="text-slate-500">Minimum order / delivery fee:</span> ₹{data.min_order_amount} · ₹{data.delivery_fee}</p>
        <p><span className="text-slate-500">Coordinates:</span> {data.latitude ?? "—"}, {data.longitude ?? "—"}</p>
      </div>
      <ConfirmDialog
        open={Boolean(currentDecision)}
        title={currentDecision?.title ?? "Confirm action"}
        message={currentDecision?.message ?? ""}
        confirmLabel={currentDecision?.confirmLabel ?? "Confirm"}
        busy={shopBusy}
        onCancel={() => setShopDecision(null)}
        onConfirm={() => void runShopDecision()}
      />
    </section>
  );
}

function ShopOverview({ shopId }: { shopId: number }) {
  const { token } = useAuth();
  const shop = useResource<Store>(shopId ? `/stores/${shopId}` : null, token);
  if (shop.loading) return <LoadingState label="Loading shop" />;
  if (shop.error) return <ErrorState message={shop.error} onRetry={shop.reload} />;
  if (!shop.data) return <EmptyState title="Shop not found" icon={<StoreIcon className="h-6 w-6" />} />;
  const data = shop.data;
  return (
    <section className="card p-6">
      <h2 className="text-lg font-extrabold text-ink">Overview</h2>
      <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <p><span className="text-slate-500">Status:</span> <StatusBadge value={data.verification_status} /></p>
        <p><span className="text-slate-500">Registered:</span> {formatDateTime(data.created_at)}</p>
        <p><span className="text-slate-500">Last updated:</span> {formatDateTime(data.updated_at ?? undefined)}</p>
        <p><span className="text-slate-500">Owner since:</span> {formatDateTime(data.owner_joined_at ?? undefined)}</p>
      </div>
      {data.rejection_reason && <p className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">Rejection reason: {data.rejection_reason}</p>}
    </section>
  );
}

function ShopProducts({ shopId }: { shopId: number }) {
  const { token } = useAuth();
  const products = useResource<Paginated<Product>>(`/products${queryString({ store_id: shopId, page: 1, page_size: 50 })}`, token);
  const [productDecision, setProductDecision] = useState<{ product: Product; action: "approve" | "reject" } | null>(null);
  const [productBusy, setProductBusy] = useState(false);
  const [productNotice, setProductNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  async function decideProduct() {
    if (!token || !productDecision) return;
    const status = productDecision.action === "approve" ? "approved" : "rejected";
    setProductBusy(true);
    setProductNotice(null);
    try {
      await apiRequest(`/products/admin/${productDecision.product.id}/approval`, {
        method: "PUT",
        token,
        body: { status, rejection_reason: status === "rejected" ? "Does not meet marketplace guidelines." : undefined },
      });
      await products.reload();
      setProductDecision(null);
      setProductNotice({ tone: "success", text: `${productDecision.product.name} ${status}.` });
    } catch (error) {
      setProductNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setProductBusy(false);
    }
  }

  if (products.loading) return <LoadingState label="Loading shop products" />;
  if (products.error) return <ErrorState message={products.error} onRetry={products.reload} />;
  if (!products.data?.data.length) return <EmptyState title="No products" description="This shop has no catalogue products yet." icon={<StoreIcon className="h-6 w-6" />} />;

  const decisionMeta = productDecision
    ? productDecision.action === "approve"
      ? { title: "Approve product", message: `Approve ${productDecision.product.name}? It will become visible in the customer catalogue.`, confirmLabel: "Approve product" }
      : { title: "Reject product", message: `Reject ${productDecision.product.name}? It will stay hidden from customers.`, confirmLabel: "Reject product" }
    : null;

  return (
    <section className="card overflow-hidden">
      {productNotice && <div className="p-5 pb-0"><InlineNotice tone={productNotice.tone}>{productNotice.text}</InlineNotice></div>}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[860px] text-left text-sm">
          <thead className="border-b border-line bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Product</th><th className="px-5 py-3">Price</th><th className="px-5 py-3">Stock</th><th className="px-5 py-3">Approval</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
          <tbody className="divide-y divide-line">
            {products.data.data.map((product) => (
              <tr key={product.id}>
                <td className="px-5 py-4">
                  <div className="flex items-center gap-3">
                    <span className="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-slate-100"><LocalImage src={product.image_url} alt={product.name} compact className="h-full w-full object-cover" /></span>
                    <div>
                      <p className="font-bold text-ink">{product.name}</p>
                      <p className="text-xs text-slate-500">{product.category_name || "Uncategorised"}{product.description ? ` · ${product.description}` : ""}</p>
                    </div>
                  </div>
                </td>
                <td className="px-5 py-4 font-semibold">{formatCurrency(product.price)}</td>
                <td className="px-5 py-4">{product.stock_quantity <= product.low_stock_threshold ? `Low stock (${product.stock_quantity})` : `${product.stock_quantity} in stock`}</td>
                <td className="px-5 py-4"><StatusBadge value={product.approval_status ?? "pending"} /></td>
                <td className="px-5 py-4 text-right">
                  <div className="flex justify-end gap-2">
                    {product.approval_status !== "approved" && (
                      <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setProductDecision({ product, action: "approve" })}>Approve</Button>
                    )}
                    {product.approval_status !== "rejected" && (
                      <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setProductDecision({ product, action: "reject" })}>Reject</Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ConfirmDialog
        open={Boolean(decisionMeta)}
        title={decisionMeta?.title ?? "Confirm product decision"}
        message={decisionMeta?.message ?? ""}
        confirmLabel={decisionMeta?.confirmLabel ?? "Confirm"}
        busy={productBusy}
        onCancel={() => setProductDecision(null)}
        onConfirm={() => void decideProduct()}
      />
    </section>
  );
}

function ShopOrders({ shopId }: { shopId: number }) {
  const { token } = useAuth();
  const orders = useResource<Paginated<Order>>(`/orders/admin/all${queryString({ store_id: shopId, page: 1, page_size: 50 })}`, token);
  if (orders.loading) return <LoadingState label="Loading shop orders" />;
  if (orders.error) return <ErrorState message={orders.error} onRetry={orders.reload} />;
  if (!orders.data?.data.length) return <EmptyState title="No orders" description="No orders have been placed with this shop yet." icon={<StoreIcon className="h-6 w-6" />} />;
  return (
    <section className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-line bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Order</th><th className="px-5 py-3">Customer</th><th className="px-5 py-3">Total</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Placed</th></tr></thead>
          <tbody className="divide-y divide-line">
            {orders.data.data.map((order) => (
              <tr key={order.id}>
                <td className="px-5 py-4"><p className="font-bold text-ink">{order.order_number}</p><p className="text-xs text-slate-500">{order.items.length} items · {titleCase(order.order_type)}</p></td>
                <td className="px-5 py-4">{order.customer_name}</td>
                <td className="px-5 py-4 font-semibold">{formatCurrency(order.total_amount)}</td>
                <td className="px-5 py-4"><StatusBadge value={order.status} /></td>
                <td className="px-5 py-4 text-xs text-slate-500">{formatDateTime(order.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ShopOwner({ shopId, token }: { shopId: number; token?: string | null }) {
  const shop = useResource<Store>(shopId ? `/stores/${shopId}` : null, token);
  const ownerId = shop.data?.shopkeeper_id ?? null;
  const owner = useResource<unknown>(ownerId ? `/admin/users/${ownerId}` : null, token);
  const ownerShops = useResource<unknown>(ownerId ? `/admin/users/${ownerId}/shops` : null, token);

  if (shop.loading) return <LoadingState label="Loading shop" />;
  if (shop.error) return <ErrorState message={shop.error} onRetry={shop.reload} />;
  if (!shop.data) return <EmptyState title="Shop not found" icon={<StoreIcon className="h-6 w-6" />} />;
  if (!ownerId) return <EmptyState title="Owner unavailable" description="This shop record has no linked owner." icon={<StoreIcon className="h-6 w-6" />} />;

  if (owner.loading) return <LoadingState label="Loading owner" />;
  if (owner.error) return <ErrorState message={owner.error} onRetry={owner.reload} />;
  if (!owner.data) return <EmptyState title="Owner not found" icon={<StoreIcon className="h-6 w-6" />} />;

  const ownerRecord = owner.data as { id: number; full_name: string; email: string; phone?: string | null; role: string; is_active: boolean; created_at?: string };
  const shops = Array.isArray(ownerShops.data) ? (ownerShops.data as Store[]) : [];

  return (
    <section className="card p-6">
      <h2 className="text-lg font-extrabold text-ink">Owner</h2>
      <div className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
        <p><span className="text-slate-500">Name:</span> {ownerRecord.full_name}</p>
        <p><span className="text-slate-500">Email:</span> {ownerRecord.email}</p>
        <p><span className="text-slate-500">Phone:</span> {ownerRecord.phone ?? "—"}</p>
        <p><span className="text-slate-500">Role:</span> <span className="capitalize">{ownerRecord.role}</span></p>
        <p><span className="text-slate-500">Account status:</span> {ownerRecord.is_active ? "Active" : "Inactive"}</p>
        <p><span className="text-slate-500">Joined:</span> {formatDateTime(ownerRecord.created_at ?? undefined)}</p>
      </div>
      <div className="mt-4">
        <p className="text-sm font-semibold text-slate-600">Shops owned by this user</p>
        {shops.length === 0 ? <p className="mt-2 text-sm text-slate-500">No shops registered.</p> : (
          <ul className="mt-2 space-y-1 text-sm">
            {shops.map((shop) => (
              <li key={shop.id} className="flex items-center justify-between gap-3 rounded-lg border border-line p-2">
                <span className="font-semibold text-ink">{shop.name}</span>
                <span className="text-xs text-slate-500">{shop.verification_status}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
