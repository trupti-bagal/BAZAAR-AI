import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest } from "../../lib/api";
import { useAllResource } from "../../hooks/useAllResource";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { errorMessage, formatDate } from "../../lib/format";
import { validateInventoryForm, type InventoryFormErrors } from "../../lib/shopExperience";
import type { Inventory, Product, Store } from "../../types/api";

function InventoryRow({
  product,
  token,
  onSaved,
}: {
  product: Product;
  token: string;
  onSaved: () => Promise<boolean>;
}) {
  const inventory = useResource<Inventory>(`/products/${product.id}/inventory`, token);
  const [quantity, setQuantity] = useState("");
  const [threshold, setThreshold] = useState("");
  const [reorder, setReorder] = useState("");
  const [unitCost, setUnitCost] = useState("");
  const [errors, setErrors] = useState<InventoryFormErrors>({});
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (!inventory.data || dirty) return;
    setQuantity(String(inventory.data.quantity));
    setThreshold(String(inventory.data.low_stock_threshold));
    setReorder(String(inventory.data.reorder_level));
    setUnitCost(inventory.data.unit_cost === null ? "" : String(inventory.data.unit_cost));
  }, [inventory.data, dirty]);

  function change(setter: (value: string) => void, key: keyof InventoryFormErrors, value: string) {
    setter(value);
    setDirty(true);
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validationErrors = validateInventoryForm({
      quantity,
      low_stock_threshold: threshold,
      reorder_level: reorder,
      unit_cost: unitCost,
    });
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      setMessage({ tone: "error", text: "Fix the highlighted stock fields before saving." });
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      await apiRequest(`/products/${product.id}/inventory`, {
        method: "PUT",
        token,
        body: {
          quantity: Number(quantity),
          low_stock_threshold: Number(threshold),
          reorder_level: Number(reorder),
          unit_cost: unitCost ? Number(unitCost) : null,
        },
      });
      const refreshed = await onSaved();
      setDirty(false);
      setMessage(
        refreshed
          ? { tone: "success", text: "Stock updated." }
          : { tone: "error", text: "Saved, but stock levels could not be refreshed. Reload the page to confirm." },
      );
    } catch (error) {
      setMessage({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="h-12 w-12 shrink-0 overflow-hidden rounded-xl bg-slate-100"><LocalImage src={product.image_url} alt={product.name} compact className="h-full w-full object-cover" /></span>
          <div><p className="font-bold text-ink">{product.name}</p><p className="text-xs text-slate-500">{product.sku || `SKU #${product.id}`} · {product.unit}</p></div>
        </div>
        {inventory.data && (
          <div className="flex flex-wrap gap-4 text-xs text-slate-500">
            <span>Available: <strong className="text-ink">{inventory.data.available_quantity}</strong></span>
            <span>Reserved: <strong className="text-ink">{inventory.data.reserved_quantity}</strong></span>
            <span>Updated: {formatDate(inventory.data.updated_at)}</span>
          </div>
        )}
      </div>
      {inventory.loading && <LoadingState label="Loading stock" />}
      {inventory.error && <div className="mt-3"><InlineNotice tone="error">Stock details could not be loaded: {inventory.error}</InlineNotice></div>}
      {inventory.data && (
        <form onSubmit={handleSubmit} className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end" noValidate>
          <Field label="On hand" htmlFor={`qty-${product.id}`} error={errors.quantity}>
            <TextInput id={`qty-${product.id}`} type="number" min="0" required value={quantity} onChange={(event) => change(setQuantity, "quantity", event.target.value)} />
          </Field>
          <Field label="Low-stock alert" htmlFor={`threshold-${product.id}`} error={errors.low_stock_threshold}>
            <TextInput id={`threshold-${product.id}`} type="number" min="0" required value={threshold} onChange={(event) => change(setThreshold, "low_stock_threshold", event.target.value)} />
          </Field>
          <Field label="Reorder level" htmlFor={`reorder-${product.id}`} error={errors.reorder_level}>
            <TextInput id={`reorder-${product.id}`} type="number" min="0" required value={reorder} onChange={(event) => change(setReorder, "reorder_level", event.target.value)} />
          </Field>
          <Field label="Unit cost (₹)" htmlFor={`cost-${product.id}`} error={errors.unit_cost}>
            <TextInput id={`cost-${product.id}`} type="number" min="0" step="0.01" value={unitCost} onChange={(event) => change(setUnitCost, "unit_cost", event.target.value)} />
          </Field>
          <Button type="submit" loading={busy}>Update stock</Button>
        </form>
      )}
      {message && <div className="mt-3"><InlineNotice tone={message.tone}>{message.text}</InlineNotice></div>}
    </div>
  );
}

export function ShopInventoryPage() {
  const { token } = useAuth();
  const myStore = useResource<Store | null>("/stores/my-store", token);
  const storeId = myStore.data?.id;
  const products = useAllResource<Product>(
    storeId ? `/products?store_id=${storeId}` : null,
    token,
  );
  const lowStock = useResource<Product[]>(storeId ? "/products/store/low-stock" : null, token);
  const visibleProducts = (products.data ?? []).filter((product) => product.store_id === storeId);

  return (
    <DashboardShell area="Shop owner" title="Inventory management" description="Update real stock levels, reorder points and low-stock alerts." items={shopNav}>
      {storeId && lowStock.loading && <p className="mb-4 text-sm text-slate-500" role="status">Checking low-stock items…</p>}
      {storeId && lowStock.error && (
        <div className="mb-6">
          <InlineNotice tone="error">Low-stock items could not be loaded: {lowStock.error}</InlineNotice>
          <Button variant="secondary" className="mt-2" onClick={() => void lowStock.reload()}>Try again</Button>
        </div>
      )}
      {storeId && !lowStock.loading && !lowStock.error && lowStock.data?.length === 0 && (
        <p className="mb-6 text-sm text-slate-500" role="status">No low-stock items right now.</p>
      )}
      {lowStock.data && lowStock.data.length > 0 && (
        <div className="mb-6 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <div><strong className="font-bold">{lowStock.data.length} low-stock item{lowStock.data.length > 1 ? "s" : ""}:</strong> {lowStock.data.slice(0, 5).map((item) => item.name).join(", ")}{lowStock.data.length > 5 ? "…" : ""}</div>
        </div>
      )}
      {myStore.loading && <LoadingState label="Loading shop" />}
      {myStore.error && <ErrorState message={myStore.error} onRetry={myStore.reload} />}
      {!myStore.loading && !myStore.error && !myStore.data && (
        <EmptyState
          title="Create your shop first"
          description="Complete shop setup before managing stock. Inventory tools will unlock as soon as your shop exists."
          action={<Link to="/shop/profile" className="btn-primary mt-2">Set up my shop</Link>}
        />
      )}
      {myStore.data && products.loading && <LoadingState label="Loading inventory" />}
      {myStore.data && products.error && <ErrorState message={products.error} onRetry={products.reload} />}
      {myStore.data && !products.loading && !products.error && visibleProducts.length === 0 && <EmptyState title="No inventory to manage" description="Add products first, then manage their stock here." />}
      {!products.loading && !products.error && visibleProducts.length > 0 && token && (
        <div className="space-y-4">
          {visibleProducts.map((product) => (
            <InventoryRow
              key={product.id}
              product={product}
              token={token}
              onSaved={async () => {
                const [catalogueRefreshed, alertsRefreshed] = await Promise.all([
                  products.reload(),
                  lowStock.reload(),
                ]);
                return catalogueRefreshed && alertsRefreshed;
              }}
            />
          ))}
        </div>
      )}
    </DashboardShell>
  );
}
