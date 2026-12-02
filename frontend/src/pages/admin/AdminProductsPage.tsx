import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ExternalLink, Package, Trash2 } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, ConfirmDialog, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, TextInput, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { errorMessage, formatCurrency } from "../../lib/format";
import type { Category, Paginated, Product, Store } from "../../types/api";

export function AdminProductsPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const category = params.get("category") ?? "";
  const available = params.get("available") ?? "";
  const stockStatus = params.get("stock_status") ?? "";
  const store = params.get("store") ?? "";
  const page = Number(params.get("page") ?? "1");
  const categories = useResource<Category[]>("/categories", token);
  const stores = useResource<Paginated<Store>>(`/stores/admin/all${queryString({ page: 1, page_size: 100 })}`, token);
  const products = useResource<Paginated<Product>>(
    `/products${queryString({ search, category_name: category, available_only: available === "true" ? true : null, stock_status: stockStatus || null, store_id: store ? Number(store) : null, page, page_size: 12 })}`,
    token,
  );
  const [toggling, setToggling] = useState<Product | null>(null);
  const [removing, setRemoving] = useState<Product | null>(null);
  const [editing, setEditing] = useState<Product | null>(null);
  const [editForm, setEditForm] = useState({ name: "", description: "", sku: "", brand: "", category_name: "", unit: "" });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  function updateFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  async function toggleAvailability(product: Product) {
    if (!token) return;
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest(`/products/admin/${product.id}/availability`, { method: "PUT", token, body: { is_available: !product.is_available } });
      products.reload();
      setToggling(null);
      setNotice({ tone: "success", text: `${product.name} ${!product.is_available ? "activated" : "deactivated"}.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function removeProduct(product: Product) {
    if (!token) return;
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest(`/products/admin/${product.id}`, { method: "DELETE", token });
      products.reload();
      setRemoving(null);
      setNotice({ tone: "success", text: `${product.name} removed.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  function openEdit(product: Product) {
    setEditing(product);
    setEditForm({
      name: product.name,
      description: product.description ?? "",
      sku: product.sku ?? "",
      brand: product.brand ?? "",
      category_name: product.category_name ?? "",
      unit: product.unit,
    });
  }

  async function submitEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !editing) return;
    setBusy(true);
    setNotice(null);
    const payload = {
      name: editForm.name,
      description: editForm.description || null,
      sku: editForm.sku || null,
      brand: editForm.brand || null,
      category_name: editForm.category_name || null,
      unit: editForm.unit || "item",
    };
    try {
      await apiRequest(`/products/admin/${editing.id}`, { method: "PUT", token, body: payload });
      products.reload();
      setEditing(null);
      setNotice({ tone: "success", text: `${editing.name} updated.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Administration" title="Product moderation" description="Monitor the live catalogue for product accuracy, availability and stock health." items={adminNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="card mb-5 grid gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
        <div><label className="label-base" htmlFor="admin-product-search">Search products</label><TextInput id="admin-product-search" value={search} onChange={(event) => updateFilter("search", event.target.value)} placeholder="Name, SKU or brand" /></div>
        <div><label className="label-base" htmlFor="admin-product-category">Category</label><Select id="admin-product-category" value={category} onChange={(event) => updateFilter("category", event.target.value)}><option value="">All categories</option>{categories.data?.map((item) => <option key={item.id} value={item.name}>{item.name}</option>)}</Select></div>
        <div><label className="label-base" htmlFor="admin-product-available">Availability</label><Select id="admin-product-available" value={available} onChange={(event) => updateFilter("available", event.target.value)}><option value="">All products</option><option value="true">In stock only</option></Select></div>
        <div><label className="label-base" htmlFor="admin-product-stock">Stock status</label><Select id="admin-product-stock" value={stockStatus} onChange={(event) => updateFilter("stock_status", event.target.value)}><option value="">Any stock</option><option value="in_stock">In stock</option><option value="low_stock">Low stock</option><option value="out_of_stock">Out of stock</option></Select></div>
        <div><label className="label-base" htmlFor="admin-product-shop">Shop</label><Select id="admin-product-shop" value={store} onChange={(event) => updateFilter("store", event.target.value)}><option value="">All shops</option>{stores.data?.data.map((item) => <option key={item.id} value={String(item.id)}>{item.name}</option>)}</Select></div>
      </div>
      {products.loading && <LoadingState label="Loading catalogue" />}
      {products.error && <ErrorState message={products.error} onRetry={products.reload} />}
      {!products.loading && !products.error && !products.data?.data.length && <EmptyState title="No products match these filters" icon={<Package className="h-6 w-6" />} />}
      {products.data && products.data.data.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] text-left text-sm">
                <thead className="border-b border-line bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Product</th><th className="px-5 py-3">Shop</th><th className="px-5 py-3">Price</th><th className="px-5 py-3">Stock</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {products.data.data.map((product) => (
                    <tr key={product.id}>
                      <td className="px-5 py-4"><div className="flex items-center gap-3"><span className="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-slate-100"><LocalImage src={product.image_url} alt={product.name} compact className="h-full w-full object-cover" /></span><div><p className="font-bold text-ink">{product.name}</p><p className="text-xs text-slate-500">{product.category_name || "Uncategorised"} · #{product.id}</p></div></div></td>
                      <td className="px-5 py-4 text-slate-600">{product.store_name || `Shop #${product.store_id}`}</td>
                      <td className="px-5 py-4 font-semibold">{formatCurrency(product.price)}</td>
                      <td className="px-5 py-4"><span className={product.stock_quantity <= product.low_stock_threshold ? "font-bold text-rose-600" : "text-slate-600"}>{product.stock_quantity}</span></td>
                      <td className="px-5 py-4"><StatusBadge value={product.is_available && product.stock_quantity > 0 ? "available" : "inactive"} /></td>
                      <td className="px-5 py-4 text-right"><div className="flex justify-end gap-2"><Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => openEdit(product)}>Edit</Button><Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setToggling(product)}>{product.is_available ? "Deactivate" : "Activate"}</Button><Button variant="danger" className="px-3 py-2 text-xs" onClick={() => setRemoving(product)}><Trash2 className="h-3.5 w-3.5" /> Remove</Button><Link to={`/products/${product.id}`} className="btn-secondary px-3 py-2 text-xs"><ExternalLink className="h-3.5 w-3.5" /> Detail</Link></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination meta={products.data.meta} onChange={(next) => updateFilter("page", String(next))} />
        </>
      )}

      <ConfirmDialog
        open={Boolean(toggling)}
        title={toggling?.is_available ? "Deactivate product" : "Activate product"}
        message={toggling ? `${toggling.name} will be ${toggling.is_available ? "deactivated" : "activated"}. Price and stock are not changed.` : ""}
        confirmLabel={toggling?.is_available ? "Deactivate" : "Activate"}
        busy={busy}
        onCancel={() => setToggling(null)}
        onConfirm={() => toggling && void toggleAvailability(toggling)}
      />

      <ConfirmDialog
        open={Boolean(removing)}
        title="Remove product"
        message={removing ? `${removing.name} will be permanently removed from the catalogue. This cannot be undone.` : ""}
        confirmLabel="Remove product"
        busy={busy}
        onCancel={() => setRemoving(null)}
        onConfirm={() => removing && void removeProduct(removing)}
      />

      <Modal open={Boolean(editing)} onClose={() => setEditing(null)} title={`Edit ${editing?.name ?? "product"}`}>
        <form onSubmit={submitEdit} className="space-y-4">
          <Field label="Name" htmlFor="admin-edit-product-name" required><TextInput id="admin-edit-product-name" required minLength={1} maxLength={255} value={editForm.name} onChange={(event) => setEditForm({ ...editForm, name: event.target.value })} /></Field>
          <Field label="Description" htmlFor="admin-edit-product-description"><Textarea id="admin-edit-product-description" maxLength={2000} value={editForm.description} onChange={(event) => setEditForm({ ...editForm, description: event.target.value })} /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="SKU" htmlFor="admin-edit-product-sku"><TextInput id="admin-edit-product-sku" value={editForm.sku} onChange={(event) => setEditForm({ ...editForm, sku: event.target.value })} /></Field>
            <Field label="Brand" htmlFor="admin-edit-product-brand"><TextInput id="admin-edit-product-brand" value={editForm.brand} onChange={(event) => setEditForm({ ...editForm, brand: event.target.value })} /></Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Category" htmlFor="admin-edit-product-category"><TextInput id="admin-edit-product-category" value={editForm.category_name} onChange={(event) => setEditForm({ ...editForm, category_name: event.target.value })} /></Field>
            <Field label="Unit" htmlFor="admin-edit-product-unit"><TextInput id="admin-edit-product-unit" value={editForm.unit} onChange={(event) => setEditForm({ ...editForm, unit: event.target.value })} /></Field>
          </div>
          <div className="flex justify-end gap-2 pt-2"><Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button type="submit" loading={busy}>Save changes</Button></div>
        </form>
      </Modal>
    </DashboardShell>
  );
}
