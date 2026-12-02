import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Pencil, Plus, Users } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { Button, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { errorMessage, formatDate, formatCurrency } from "../../lib/format";
import type { Paginated, RoleRecord, Store, User } from "../../types/api";

export function AdminUsersPage() {
  const { token } = useAuth();
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const role = params.get("role") ?? "";
  const active = params.get("active") ?? "";
  const page = Number(params.get("page") ?? "1");
  const users = useResource<Paginated<User>>(
    `/admin/users${queryString({ search, role, is_active: active === "" ? null : active === "true", page, page_size: 10 })}`,
    token,
  );
  const roles = useResource<RoleRecord[]>("/admin/roles", token);
  const [modal, setModal] = useState<"create" | "edit" | null>(null);
  const [viewing, setViewing] = useState<User | null>(null);
  const [editing, setEditing] = useState<User | null>(null);
  const [form, setForm] = useState({ email: "", full_name: "", phone: "", password: "", role: "shopkeeper" as User["role"], is_active: true });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  function updateFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  function openCreate() {
    setEditing(null);
    setForm({ email: "", full_name: "", phone: "", password: "", role: "shopkeeper", is_active: true });
    setModal("create");
  }

  function openEdit(user: User) {
    setEditing(user);
    setForm({ email: user.email, full_name: user.full_name, phone: user.phone ?? "", password: "", role: user.role, is_active: user.is_active });
    setModal("edit");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setBusy(true);
    setNotice(null);
    try {
      if (editing) {
        await apiRequest(`/admin/users/${editing.id}`, { method: "PUT", token, body: { full_name: form.full_name, role: form.role, is_active: form.is_active } });
      } else {
        await apiRequest("/admin/users", { method: "POST", token, body: { email: form.email, full_name: form.full_name, phone: form.phone || null, password: form.password, role: form.role } });
      }
      users.reload();
      setModal(null);
      setNotice({ tone: "success", text: editing ? "User updated." : "User created." });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Administration" title="User management" description="Create staff accounts and manage roles and account status." items={adminNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="card mb-5 grid gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
        <div><label className="label-base" htmlFor="user-search">Search</label><TextInput id="user-search" value={search} onChange={(event) => updateFilter("search", event.target.value)} placeholder="Name or email" /></div>
        <div><label className="label-base" htmlFor="user-role">Role</label><Select id="user-role" value={role} onChange={(event) => updateFilter("role", event.target.value)}><option value="">All roles</option><option value="customer">Customer</option><option value="shopkeeper">Shopkeeper</option><option value="admin">Admin</option></Select></div>
        <div><label className="label-base" htmlFor="user-active">Status</label><Select id="user-active" value={active} onChange={(event) => updateFilter("active", event.target.value)}><option value="">All</option><option value="true">Active</option><option value="false">Inactive</option></Select></div>
        <div className="flex items-end"><Button onClick={openCreate} className="w-full"><Plus className="h-4 w-4" /> Create user</Button></div>
      </div>
      {roles.data && roles.data.length > 0 && <p className="mb-4 text-xs text-slate-500">Configured roles: {roles.data.map((item) => item.name).join(", ")}</p>}
      {users.loading && <LoadingState label="Loading users" />}
      {users.error && <ErrorState message={users.error} onRetry={users.reload} />}
      {!users.loading && !users.error && !users.data?.data.length && <EmptyState title="No users found" description="Try changing the filters." icon={<Users className="h-6 w-6" />} />}
      {users.data && users.data.data.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="border-b border-line bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">User</th><th className="px-5 py-3">Role</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Joined</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {users.data.data.map((user) => (
                    <tr key={user.id}>
                      <td className="px-5 py-4"><p className="font-bold text-ink">{user.full_name}</p><p className="text-xs text-slate-500">{user.email}</p></td>
                      <td className="px-5 py-4"><span className="chip bg-slate-100 capitalize text-slate-600">{user.role}</span></td>
                      <td className="px-5 py-4"><StatusBadge value={user.is_active ? "active" : "inactive"} /></td>
                      <td className="px-5 py-4 text-xs text-slate-500">{formatDate(user.created_at)}</td>
                      <td className="px-5 py-4 text-right"><div className="flex justify-end gap-2"><Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setViewing(user)}>View</Button><button className="rounded-lg p-2 text-slate-400 hover:bg-brand-50 hover:text-brand-700" onClick={() => openEdit(user)} aria-label={`Edit ${user.full_name}`}><Pencil className="h-4 w-4" /></button></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination meta={users.data.meta} onChange={(next) => updateFilter("page", String(next))} />
        </>
      )}

      <UserDetailModal user={viewing} onClose={() => setViewing(null)} />

      <Modal open={Boolean(modal)} onClose={() => setModal(null)} title={editing ? "Edit user" : "Create user"}>
        <form onSubmit={handleSubmit} className="space-y-4">
          {!editing && (
            <>
              <Field label="Full name" htmlFor="new-user-name" required><TextInput id="new-user-name" required minLength={2} value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></Field>
              <Field label="Email" htmlFor="new-user-email" required><TextInput id="new-user-email" type="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></Field>
              <Field label="Phone" htmlFor="new-user-phone"><TextInput id="new-user-phone" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></Field>
              <Field label="Password" htmlFor="new-user-password" required hint="At least 8 characters"><TextInput id="new-user-password" type="password" required minLength={8} value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></Field>
            </>
          )}
          {editing && <div className="rounded-xl bg-slate-50 p-4 text-sm"><p className="font-bold text-ink">{editing.full_name}</p><p className="text-slate-500">{editing.email}</p></div>}
          {editing && <Field label="Full name" htmlFor="edit-user-name" required><TextInput id="edit-user-name" required minLength={2} value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></Field>}
          <Field label="Role" htmlFor="user-role-form" required><Select id="user-role-form" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value as User["role"] })}><option value="customer">Customer</option><option value="shopkeeper">Shopkeeper</option><option value="admin">Admin</option></Select></Field>
          {editing && <label className="flex items-center gap-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.is_active} onChange={(event) => setForm({ ...form, is_active: event.target.checked })} className="h-4 w-4" /> Account active</label>}
          <div className="flex justify-end gap-2 pt-2"><Button type="button" variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button type="submit" loading={busy}>{editing ? "Save changes" : "Create user"}</Button></div>
        </form>
      </Modal>
    </DashboardShell>
  );
}

function UserDetailModal({ user, onClose }: { user: User | null; onClose: () => void }) {
  const { token } = useAuth();
  const ownerId = user?.role === "shopkeeper" ? user.id : null;
  const ownerShops = useResource<unknown>(ownerId ? `/admin/users/${ownerId}/shops` : null, token);
  const userOrders = useResource<unknown>(user ? `/admin/users/${user.id}/orders${queryString({ page: 1, page_size: 10 })}` : null, token);

  if (!user) return null;
  const shops = Array.isArray(ownerShops.data) ? (ownerShops.data as Store[]) : [];
  const orders = (userOrders.data as { data?: Array<Record<string, unknown>> } | null)?.data;

  return (
    <Modal open={Boolean(user)} onClose={onClose} title={`User · ${user.full_name}`}>
      <div className="space-y-5">
        <div className="rounded-xl bg-slate-50 p-4 text-sm"><p className="font-bold text-ink">{user.full_name}</p><p className="text-slate-500">{user.email}</p><p className="text-slate-500">{user.phone ?? "No phone"}</p></div>
        <div className="flex items-center gap-2 text-sm"><StatusBadge value={user.is_active ? "active" : "inactive"} /><span className="chip bg-slate-100 capitalize text-slate-600">{user.role}</span></div>
        <div>
          <p className="text-sm font-semibold text-slate-600">Shops</p>
          {ownerShops.loading ? <p className="mt-2 text-sm text-slate-500">Loading shops…</p> : shops.length === 0 ? <p className="mt-2 text-sm text-slate-500">No shops registered for this user.</p> : (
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
        <div>
          <p className="text-sm font-semibold text-slate-600">Orders</p>
          {userOrders.loading ? <p className="mt-2 text-sm text-slate-500">Loading orders…</p> : !orders || orders.length === 0 ? <p className="mt-2 text-sm text-slate-500">No orders recorded.</p> : (
            <ul className="mt-2 space-y-1 text-sm">
              {orders.map((order) => (
                <li key={String(order.id)} className="flex items-center justify-between gap-3 rounded-lg border border-line p-2">
                  <span className="font-semibold text-ink">{String(order.order_number)}</span>
                  <span className="text-xs text-slate-500">{formatCurrency(Number(order.total_amount ?? 0))}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Modal>
  );
}
