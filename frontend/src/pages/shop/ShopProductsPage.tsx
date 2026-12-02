import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Package, Pencil, Plus, Trash2 } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, ConfirmDialog, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, TextInput, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency } from "../../lib/format";
import { validateProductForm } from "../../lib/shopExperience";
import type { Category, Paginated, Product, ProductPayload, Store } from "../../types/api";

type ProductForm = {
  name: string;
  description: string;
  sku: string;
  brand: string;
  category_name: string;
  price: string;
  compare_at_price: string;
  cost_price: string;
  stock_quantity: string;
  low_stock_threshold: string;
  is_available: boolean;
  image_url: string;
  unit: string;
};

const blankProduct: ProductForm = {
  name: "",
  description: "",
  sku: "",
  brand: "",
  category_name: "",
  price: "",
  compare_at_price: "",
  cost_price: "",
  stock_quantity: "0",
  low_stock_threshold: "5",
  is_available: true,
  image_url: "",
  unit: "item",
};

type ProductFormErrors = Partial<Record<keyof ProductForm, string>>;

export function ShopProductsPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const requestedPage = Number(params.get("page") ?? "1");
  const page = Number.isFinite(requestedPage) && requestedPage >= 1 ? Math.floor(requestedPage) : 1;
  const myStore = useResource<Store | null>("/stores/my-store", token);
  const storeId = myStore.data?.id;
  const products = useResource<Paginated<Product>>(
    storeId ? `/products${queryString({ store_id: storeId, page, page_size: 10 })}` : null,
    token,
  );
  const categories = useResource<Category[]>("/categories");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [form, setForm] = useState<ProductForm>(blankProduct);
  const [formErrors, setFormErrors] = useState<ProductFormErrors>({});
  const [dirty, setDirty] = useState(false);
  const [modalNotice, setModalNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState<Product | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const categoryOptions = Array.from(
    new Set(
      [
        ...(categories.data ?? []).map((category) => category.name),
        ...(editing?.category_name ? [editing.category_name] : []),
      ].filter(Boolean),
    ),
  );
  const categoriesReady = !categories.loading && !categories.error && Boolean(categories.data?.length);
  const visibleProducts = (products.data?.data ?? []).filter(
    (product) => product.store_id === storeId,
  );

  useEffect(() => {
    if (!modalOpen || dirty) return;
    if (!editing) {
      setForm(blankProduct);
      return;
    }
    setForm({
      name: editing.name,
      description: editing.description ?? "",
      sku: editing.sku ?? "",
      brand: editing.brand ?? "",
      category_name: editing.category_name ?? "",
      price: String(editing.price),
      compare_at_price: editing.compare_at_price ? String(editing.compare_at_price) : "",
      cost_price: editing.cost_price ? String(editing.cost_price) : "",
      stock_quantity: String(editing.stock_quantity),
      low_stock_threshold: String(editing.low_stock_threshold),
      is_available: editing.is_available,
      image_url: editing.image_url ?? "",
      unit: editing.unit,
    });
    // Hydrate on identity change only; a background reload must not erase edits.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editing?.id, modalOpen, dirty]);

  function set<K extends keyof ProductForm>(key: K, value: ProductForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setFormErrors((current) => ({ ...current, [key]: undefined }));
    setDirty(true);
  }

  function openNew() {
    setEditing(null);
    setForm(blankProduct);
    setFormErrors({});
    setDirty(false);
    setModalNotice(null);
    setModalOpen(true);
  }

  function openEdit(product: Product) {
    setEditing(product);
    setFormErrors({});
    setDirty(false);
    setModalNotice(null);
    setModalOpen(true);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;

    const errors = validateProductForm(form, categoriesReady);
    if (Object.keys(errors).length > 0) {
      setFormErrors(errors);
      setModalNotice({ tone: "error", text: "Fix the highlighted fields before saving. Your entries have been kept." });
      return;
    }

    setBusy(true);
    setModalNotice(null);
    try {
      const base: ProductPayload = {
        name: form.name,
        description: form.description || null,
        sku: form.sku || null,
        category_name: form.category_name || null,
        price: Number(form.price),
        compare_at_price: form.compare_at_price ? Number(form.compare_at_price) : null,
        cost_price: form.cost_price ? Number(form.cost_price) : null,
        stock_quantity: Number(form.stock_quantity),
        low_stock_threshold: Number(form.low_stock_threshold),
        is_available: form.is_available,
        image_url: form.image_url || null,
        unit: form.unit,
      };
      const wasEditing = Boolean(editing);
      if (editing) {
        await apiRequest(`/products/${editing.id}`, { method: "PUT", token, body: base });
      } else {
        await apiRequest("/products", { method: "POST", token, body: { ...base, brand: form.brand || null } });
      }
      const refreshed = await products.reload();
      setModalOpen(false);
      setNotice(
        refreshed
          ? { tone: "success", text: wasEditing ? "Product updated." : "Product published." }
          : { tone: "error", text: "Saved, but the catalogue could not be refreshed. Reload the page to confirm." },
      );
    } catch (error) {
      setModalNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function confirmDelete() {
    if (!token || !deleting || deletingBusy) return;
    setDeletingBusy(true);
    try {
      await apiRequest(`/products/${deleting.id}`, { method: "DELETE", token });
      const refreshed = await products.reload();
      setDeleting(null);
      setNotice(
        refreshed
          ? { tone: "success", text: "Product deleted." }
          : { tone: "error", text: "Deleted, but the catalogue could not be refreshed. Reload the page to confirm." },
      );
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setDeletingBusy(false);
    }
  }

  return (
    <DashboardShell area="Shop owner" title="Product management" description="Publish, edit and remove products from your real shop catalogue." items={shopNav} >
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      {myStore.data && (
        <div className="mb-5 flex justify-end"><Button onClick={openNew}><Plus className="h-4 w-4" /> Add product</Button></div>
      )}
      {myStore.loading && <LoadingState label="Loading shop" />}
      {myStore.error && <ErrorState message={myStore.error} onRetry={myStore.reload} />}
      {!myStore.loading && !myStore.error && !myStore.data && (
        <EmptyState
          title="Create your shop first"
          description="Complete shop setup before publishing products. Your catalogue will appear here once your shop exists."
          icon={<Package className="h-6 w-6" />}
          action={<Link to="/shop/profile" className="btn-primary mt-2">Set up my shop</Link>}
        />
      )}
      {products.loading && <LoadingState label="Loading products" />}
      {products.error && <ErrorState message={products.error} onRetry={products.reload} />}
      {!products.loading && !products.error && myStore.data && visibleProducts.length === 0 && (
        <EmptyState title="No products yet" description="Add your first product to start selling." icon={<Package className="h-6 w-6" />} action={<Button className="mt-2" onClick={openNew}><Plus className="h-4 w-4" /> Add product</Button>} />
      )}
      {!products.loading && !products.error && visibleProducts.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="border-b border-line bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr><th className="px-5 py-3">Product</th><th className="px-5 py-3">Price</th><th className="px-5 py-3">Stock</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {visibleProducts.map((product) => (
                    <tr key={product.id}>
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          <span className="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-slate-100"><LocalImage src={product.image_url} alt={product.name} compact className="h-full w-full object-cover" /></span>
                          <div><p className="font-bold text-ink">{product.name}</p><p className="text-xs text-slate-500">{product.category_name || "Uncategorised"} · {product.unit}</p></div>
                        </div>
                      </td>
                      <td className="px-5 py-4 font-semibold text-ink">{formatCurrency(product.price)}</td>
                      <td className="px-5 py-4"><span className={product.stock_quantity <= product.low_stock_threshold ? "font-bold text-rose-600" : "text-slate-600"}>{product.stock_quantity}</span></td>
                      <td className="px-5 py-4"><StatusBadge value={product.is_available ? "available" : "inactive"} /></td>
                      <td className="px-5 py-4">
                        <div className="flex justify-end gap-1">
                          <button className="rounded-lg p-2 text-slate-400 hover:bg-brand-50 hover:text-brand-700" onClick={() => openEdit(product)} aria-label={`Edit ${product.name}`}><Pencil className="h-4 w-4" /></button>
                          <button className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => setDeleting(product)} aria-label={`Delete ${product.name}`}><Trash2 className="h-4 w-4" /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          {products.data && <Pagination meta={products.data.meta} onChange={(next) => { const nextParams = new URLSearchParams(params); nextParams.set("page", String(next)); setParams(nextParams); }} />}
        </>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit product" : "Add a product"}>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {modalNotice && <InlineNotice tone={modalNotice.tone}>{modalNotice.text}</InlineNotice>}
          <Field label="Product name" htmlFor="product-name" required error={formErrors.name}>
            <TextInput id="product-name" required value={form.name} onChange={(event) => set("name", event.target.value)} />
          </Field>
          <Field label="Description" htmlFor="product-description">
            <Textarea id="product-description" value={form.description} onChange={(event) => set("description", event.target.value)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Price (₹)" htmlFor="product-price" required error={formErrors.price}>
              <TextInput id="product-price" required type="number" min="0" step="0.01" value={form.price} onChange={(event) => set("price", event.target.value)} />
            </Field>
            <Field label="Compare-at price (₹)" htmlFor="product-compare" error={formErrors.compare_at_price}>
              <TextInput id="product-compare" type="number" min="0" step="0.01" value={form.compare_at_price} onChange={(event) => set("compare_at_price", event.target.value)} />
            </Field>
            <Field label="Cost price (₹)" htmlFor="product-cost" error={formErrors.cost_price}>
              <TextInput id="product-cost" type="number" min="0" step="0.01" value={form.cost_price} onChange={(event) => set("cost_price", event.target.value)} />
            </Field>
            <Field label="Unit" htmlFor="product-unit"><TextInput id="product-unit" value={form.unit} onChange={(event) => set("unit", event.target.value)} placeholder="kg, piece, pack…" /></Field>
            <Field label="Stock quantity" htmlFor="product-stock" error={formErrors.stock_quantity}>
              <TextInput id="product-stock" type="number" min="0" value={form.stock_quantity} onChange={(event) => set("stock_quantity", event.target.value)} />
            </Field>
            <Field label="Low-stock threshold" htmlFor="product-threshold" error={formErrors.low_stock_threshold}>
              <TextInput id="product-threshold" type="number" min="0" value={form.low_stock_threshold} onChange={(event) => set("low_stock_threshold", event.target.value)} />
            </Field>
            <Field label="SKU" htmlFor="product-sku"><TextInput id="product-sku" value={form.sku} onChange={(event) => set("sku", event.target.value)} /></Field>
            <Field label="Brand" htmlFor="product-brand" hint={editing ? "Brand cannot be changed here." : undefined}><TextInput id="product-brand" value={form.brand} onChange={(event) => set("brand", event.target.value)} disabled={Boolean(editing)} /></Field>
            <Field label="Category" htmlFor="product-category" required error={formErrors.category_name}>
              {categories.loading ? (
                <p className="text-sm text-slate-500" role="status">Loading categories…</p>
              ) : categories.error ? (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700" role="alert">
                  <p>Categories could not be loaded: {categories.error}</p>
                  <Button type="button" variant="secondary" className="mt-2 px-3 py-1 text-xs" onClick={categories.reload}>Try again</Button>
                </div>
              ) : categoryOptions.length === 0 ? (
                <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800" role="alert">No categories are available. Ask an administrator to add one before publishing products.</p>
              ) : (
                <Select id="product-category" required value={form.category_name} onChange={(event) => set("category_name", event.target.value)}>
                  <option value="">Choose a category</option>
                  {categoryOptions.map((name) => <option key={name} value={name}>{name}</option>)}
                </Select>
              )}
            </Field>
          </div>
          <Field label="Product image path" htmlFor="product-image" hint="Use a local asset from the bundled library, such as /images/products/amul-taaza-1l.jpg." error={formErrors.image_url}>
            <TextInput id="product-image" value={form.image_url} onChange={(event) => set("image_url", event.target.value)} placeholder="/images/products/…" />
          </Field>
          <label className="flex items-center gap-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.is_available} onChange={(event) => set("is_available", event.target.checked)} className="h-4 w-4" /> Available for purchase</label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" loading={busy} disabled={!categoriesReady}>{editing ? "Save changes" : "Publish product"}</Button>
          </div>
        </form>
      </Modal>
      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete product"
        message={`Delete “${deleting?.name ?? "this product"}”? This cannot be undone.`}
        confirmLabel="Delete product"
        busy={deletingBusy}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleting(null)}
      />
    </DashboardShell>
  );
}
