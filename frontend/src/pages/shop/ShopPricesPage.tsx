import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest } from "../../lib/api";
import { useAllResource } from "../../hooks/useAllResource";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency } from "../../lib/format";
import { validatePriceForm, type PriceFormErrors } from "../../lib/shopExperience";
import type { Product, Store } from "../../types/api";

function PriceRow({
  product,
  token,
  onSaved,
}: {
  product: Product;
  token: string;
  onSaved: () => Promise<boolean>;
}) {
  const [price, setPrice] = useState(String(product.price));
  const [compare, setCompare] = useState(product.compare_at_price ? String(product.compare_at_price) : "");
  const [cost, setCost] = useState(product.cost_price ? String(product.cost_price) : "");
  const [errors, setErrors] = useState<PriceFormErrors>({});
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (dirty) return;
    setPrice(String(product.price));
    setCompare(product.compare_at_price ? String(product.compare_at_price) : "");
    setCost(product.cost_price ? String(product.cost_price) : "");
  }, [
    product.id,
    product.price,
    product.compare_at_price,
    product.cost_price,
    dirty,
  ]);

  function change(setter: (value: string) => void, key: keyof PriceFormErrors, value: string) {
    setter(value);
    setDirty(true);
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validationErrors = validatePriceForm({ price, compare_at_price: compare, cost_price: cost });
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      setMessage({ tone: "error", text: "Fix the highlighted price fields before saving." });
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      await apiRequest(`/products/${product.id}/price`, {
        method: "PUT",
        token,
        body: {
          price: Number(price),
          compare_at_price: compare ? Number(compare) : null,
          cost_price: cost ? Number(cost) : null,
        },
      });
      const refreshed = await onSaved();
      setDirty(false);
      setMessage(
        refreshed
          ? { tone: "success", text: "Price updated." }
          : { tone: "error", text: "Saved, but prices could not be refreshed. Reload the page to confirm." },
      );
    } catch (error) {
      setMessage({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-slate-100"><LocalImage src={product.image_url} alt={product.name} compact className="h-full w-full object-cover" /></span>
          <div><p className="font-bold text-ink">{product.name}</p><p className="text-xs text-slate-500">Current price {formatCurrency(product.price)}</p></div>
        </div>
      </div>
      <form onSubmit={handleSubmit} className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end" noValidate>
        <Field label="Selling price (₹)" htmlFor={`price-${product.id}`} required error={errors.price}>
          <TextInput id={`price-${product.id}`} required type="number" min="0.01" step="0.01" value={price} onChange={(event) => change(setPrice, "price", event.target.value)} />
        </Field>
        <Field label="Compare-at price (₹)" htmlFor={`compare-${product.id}`} hint="Must be at least the selling price." error={errors.compare_at_price}>
          <TextInput id={`compare-${product.id}`} type="number" min="0" step="0.01" value={compare} onChange={(event) => change(setCompare, "compare_at_price", event.target.value)} />
        </Field>
        <Field label="Product cost price (₹)" htmlFor={`cost-${product.id}`} error={errors.cost_price}>
          <TextInput id={`cost-${product.id}`} type="number" min="0" step="0.01" value={cost} onChange={(event) => change(setCost, "cost_price", event.target.value)} />
        </Field>
        <Button type="submit" loading={busy}>Update price</Button>
      </form>
      {message && <div className="mt-3"><InlineNotice tone={message.tone}>{message.text}</InlineNotice></div>}
    </div>
  );
}

export function ShopPricesPage() {
  const { token } = useAuth();
  const myStore = useResource<Store | null>("/stores/my-store", token);
  const storeId = myStore.data?.id;
  const products = useAllResource<Product>(
    storeId ? `/products?store_id=${storeId}` : null,
    token,
  );
  const visibleProducts = (products.data ?? []).filter((product) => product.store_id === storeId);

  return (
    <DashboardShell area="Shop owner" title="Price management" description="Update selling prices, discounts and cost prices across your catalogue." items={shopNav}>
      {myStore.loading && <LoadingState label="Loading shop" />}
      {myStore.error && <ErrorState message={myStore.error} onRetry={myStore.reload} />}
      {!myStore.loading && !myStore.error && !myStore.data && (
        <EmptyState
          title="Create your shop first"
          description="Complete shop setup before pricing products. Your catalogue prices will appear here once your shop exists."
          action={<Link to="/shop/profile" className="btn-primary mt-2">Set up my shop</Link>}
        />
      )}
      {myStore.data && products.loading && <LoadingState label="Loading prices" />}
      {myStore.data && products.error && <ErrorState message={products.error} onRetry={products.reload} />}
      {myStore.data && !products.loading && !products.error && visibleProducts.length === 0 && <EmptyState title="No products to price" description="Publish products first, then manage their prices here." />}
      {!products.loading && !products.error && visibleProducts.length > 0 && token && (
        <div className="space-y-4">
          {visibleProducts.map((product) => <PriceRow key={product.id} product={product} token={token} onSaved={products.reload} />)}
        </div>
      )}
    </DashboardShell>
  );
}
