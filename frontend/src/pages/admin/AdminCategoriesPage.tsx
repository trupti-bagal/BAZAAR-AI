import { useState, type FormEvent } from "react";
import { Pencil, Plus, Tags } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, StatusBadge, TextInput, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { categoryIcon, categoryTint } from "../../lib/categoryIcons";
import { errorMessage } from "../../lib/format";
import type { Category, CategoryPayload } from "../../types/api";

export function AdminCategoriesPage() {
  const { token } = useAuth();
  const categories = useResource<{ success: boolean; data: Category[] }>("/admin/categories", token);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Category | null>(null);
  const [form, setForm] = useState({ name: "", slug: "", icon: "Store", description: "", is_active: true });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  function openCreate() {
    setEditing(null);
    setForm({ name: "", slug: "", icon: "Store", description: "", is_active: true });
    setModalOpen(true);
  }

  function openEdit(category: Category) {
    setEditing(category);
    setForm({ name: category.name, slug: category.slug, icon: category.icon, description: category.description ?? "", is_active: category.is_active });
    setModalOpen(true);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setBusy(true);
    setNotice(null);
    try {
      const payload: CategoryPayload = {
        name: form.name,
        slug: form.slug,
        icon: form.icon || "Store",
        description: form.description || null,
        is_active: form.is_active,
      };
      if (editing) await apiRequest(`/categories/${editing.id}`, { method: "PUT", token, body: payload });
      else await apiRequest("/categories", { method: "POST", token, body: payload });
      categories.reload();
      setModalOpen(false);
      setNotice({ tone: "success", text: editing ? "Category updated." : "Category created." });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Administration" title="Category management" description="Control the eight marketplace categories shown to customers and shops." items={adminNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="mb-5 flex justify-end"><Button onClick={openCreate}><Plus className="h-4 w-4" /> Add category</Button></div>
      {categories.loading && <LoadingState label="Loading categories" />}
      {categories.error && <ErrorState message={categories.error} onRetry={categories.reload} />}
      {!categories.loading && !categories.error && !categories.data?.data.length && <EmptyState title="No categories found" icon={<Tags className="h-6 w-6" />} />}
      {categories.data && categories.data.data.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {categories.data.data.map((category, index) => {
            const Icon = categoryIcon(category.icon);
            return (
              <article key={category.id} className="card p-5">
                <div className="flex items-start justify-between gap-3">
                  <span className={`grid h-11 w-11 place-items-center rounded-xl ring-1 ${categoryTint(index)}`}><Icon className="h-5 w-5" /></span>
                  <div className="flex items-center gap-2"><StatusBadge value={category.is_active ? "active" : "inactive"} /><button className="rounded-lg p-2 text-slate-400 hover:bg-brand-50 hover:text-brand-700" onClick={() => openEdit(category)} aria-label={`Edit ${category.name}`}><Pencil className="h-4 w-4" /></button></div>
                </div>
                <h2 className="mt-4 font-extrabold text-ink">{category.name}</h2>
                <p className="mt-1 text-xs text-slate-400">/{category.slug}</p>
                <p className="mt-2 text-xs font-semibold text-slate-500">{category.store_count ?? 0} shops · {category.product_count ?? 0} products</p>
                <p className="mt-1 text-sm text-slate-500">{category.description || "No description provided."}</p>
              </article>
            );
          })}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit category" : "Add category"}>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name" htmlFor="category-name" required><TextInput id="category-name" required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>
            <Field label="Slug" htmlFor="category-slug" required hint="Lowercase letters and hyphens"><TextInput id="category-slug" required value={form.slug} onChange={(event) => setForm({ ...form, slug: event.target.value })} /></Field>
          </div>
          <Field label="Icon name" htmlFor="category-icon" hint="Lucide icon name, for example ShoppingBag"><TextInput id="category-icon" value={form.icon} onChange={(event) => setForm({ ...form, icon: event.target.value })} /></Field>
          <Field label="Description" htmlFor="category-description"><Textarea id="category-description" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></Field>
          <label className="flex items-center gap-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.is_active} onChange={(event) => setForm({ ...form, is_active: event.target.checked })} className="h-4 w-4" /> Active and visible to customers</label>
          <div className="flex justify-end gap-2 pt-2"><Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button><Button type="submit" loading={busy}>{editing ? "Save changes" : "Create category"}</Button></div>
        </form>
      </Modal>
    </DashboardShell>
  );
}
