import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CheckCircle2, Pencil, Store as StoreIcon, XCircle } from "lucide-react";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, ConfirmDialog, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, Pagination, Select, StatusBadge, TextInput, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest, queryString } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { adminNav } from "../../lib/dashboardNav";
import { errorMessage, formatDateTime } from "../../lib/format";
import type { Paginated, Store, StorePayload } from "../../types/api";

export function AdminShopsPage() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const search = params.get("search") ?? "";
  const page = Number(params.get("page") ?? "1");
  const shops = useResource<Paginated<Store>>(`/stores/admin/all${queryString({ status_filter: status, search, page, page_size: 10 })}`, token);
  const [reviewing, setReviewing] = useState<Store | null>(null);
  const [decision, setDecision] = useState<"approved" | "rejected">("approved");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [suspending, setSuspending] = useState<Store | null>(null);
  const [editing, setEditing] = useState<Store | null>(null);
  const [editForm, setEditForm] = useState<StorePayload>({});

  function updateFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  async function submitReview() {
    if (!token || !reviewing) return;
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest(`/stores/admin/${reviewing.id}/verify`, {
        method: "POST",
        token,
        body: { status: decision, rejection_reason: decision === "rejected" ? reason || null : null },
      });
      shops.reload();
      setReviewing(null);
      setNotice({ tone: "success", text: `Shop ${decision}.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function submitSuspend() {
    if (!token || !suspending) return;
    setBusy(true);
    setNotice(null);
    try {
      const path = `/stores/admin/${suspending.id}/suspend`;
      await apiRequest(path, { method: "POST", token });
      shops.reload();
      setSuspending(null);
      setNotice({ tone: "success", text: `Shop ${suspending.name} suspended.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function submitReactivate() {
    if (!token || !suspending) return;
    setBusy(true);
    setNotice(null);
    try {
      const path = `/stores/admin/${suspending.id}/reactivate`;
      await apiRequest(path, { method: "POST", token });
      shops.reload();
      setSuspending(null);
      setNotice({ tone: "success", text: `Shop ${suspending.name} reactivated.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  function openEdit(shop: Store) {
    setEditing(shop);
    setEditForm({
      name: shop.name,
      description: shop.description ?? "",
      address: shop.address,
      city: shop.city,
      state: shop.state,
      pincode: shop.pincode,
      phone: shop.phone,
      email: shop.email ?? "",
      delivery_enabled: shop.delivery_enabled,
      pickup_enabled: shop.pickup_enabled,
      min_order_amount: shop.min_order_amount,
      delivery_fee: shop.delivery_fee,
      opens_at: shop.opens_at ?? undefined,
      closes_at: shop.closes_at ?? undefined,
    });
  }

  async function submitEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !editing) return;
    setBusy(true);
    setNotice(null);
    const payload: StorePayload = {
      name: editForm.name ?? editing.name,
      description: editForm.description ?? undefined,
      address: editForm.address ?? editing.address,
      city: editForm.city ?? editing.city,
      state: editForm.state ?? editing.state,
      pincode: editForm.pincode ?? editing.pincode,
      phone: editForm.phone ?? editing.phone,
      email: editForm.email ?? undefined,
      delivery_enabled: editForm.delivery_enabled ?? editing.delivery_enabled,
      pickup_enabled: editForm.pickup_enabled ?? editing.pickup_enabled,
      min_order_amount: editForm.min_order_amount ?? editing.min_order_amount,
      delivery_fee: editForm.delivery_fee ?? editing.delivery_fee,
      opens_at: editForm.opens_at,
      closes_at: editForm.closes_at,
    };
    try {
      await apiRequest(`/stores/admin/${editing.id}`, { method: "PUT", token, body: payload });
      shops.reload();
      setEditing(null);
      setNotice({ tone: "success", text: `Shop ${editing.name} updated.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Administration" title="Shop management" description="Review shop applications and control which businesses appear in the marketplace." items={adminNav}>
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      <div className="card mb-5 grid gap-4 p-5 sm:grid-cols-3">
        <div><label className="label-base" htmlFor="shop-status-filter">Verification status</label><Select id="shop-status-filter" value={status} onChange={(event) => updateFilter("status", event.target.value)}><option value="">All shops</option><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="suspended">Suspended</option></Select></div>
        <div className="sm:col-span-2"><label className="label-base" htmlFor="shop-search">Search shops</label><TextInput id="shop-search" value={search} onChange={(event) => updateFilter("search", event.target.value)} placeholder="Name, owner or location" /></div>
        <div className="text-sm text-slate-500">{shops.loading ? "Loading…" : `${shops.data?.meta.total ?? 0} shops`}</div>
      </div>
      {shops.loading && <LoadingState label="Loading shops" />}
      {shops.error && <ErrorState message={shops.error} onRetry={shops.reload} />}
      {!shops.loading && !shops.error && !shops.data?.data.length && <EmptyState title="No shops found" icon={<StoreIcon className="h-6 w-6" />} />}
      {shops.data && shops.data.data.length > 0 && (
        <>
          <div className="space-y-4">
            {shops.data.data.map((shop) => (
              <article key={shop.id} className="card p-5 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex gap-3">
                    <span className="h-11 w-11 shrink-0 overflow-hidden rounded-xl bg-brand-50"><LocalImage src={shop.logo_url} alt={`${shop.name} logo`} compact className="h-full w-full object-cover" /></span>
                    <div><div className="flex flex-wrap items-center gap-2"><h2 className="font-extrabold text-ink">{shop.name}</h2><StatusBadge value={shop.verification_status} /></div><p className="mt-1 text-sm text-slate-500">{shop.category_name || "Uncategorised"} · {shop.city}, {shop.state}</p><p className="mt-1 text-xs text-slate-400">Owner #{shop.shopkeeper_id} · {shop.owner_full_name ?? "Unknown owner"} · {shop.owner_email ?? shop.email ?? shop.phone}</p></div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => navigate(`/admin/shops/${shop.id}`)}>View profile</Button>
                    <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => { setReviewing(shop); setDecision(shop.verification_status === "approved" ? "rejected" : "approved"); setReason(""); }}>Review shop</Button>
                    {shop.verification_status === "approved" ? (
                      <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setSuspending(shop)}>Suspend</Button>
                    ) : (
                      <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => setSuspending(shop)}>Reactivate</Button>
                    )}
                    <Button variant="secondary" className="px-3 py-2 text-xs" onClick={() => openEdit(shop)}><Pencil className="h-3.5 w-3.5" /> Edit</Button>
                  </div>
                </div>
                {shop.rejection_reason && <p className="mt-3 text-xs text-rose-600">Rejection reason: {shop.rejection_reason}</p>}
                <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-500">
                  <span>Address: {shop.address}</span>
                  <span>Hours: {shop.opens_at ?? "—"} – {shop.closes_at ?? "—"}</span>
                  <span>Delivery/pickup: {shop.delivery_enabled ? "Delivery" : "No delivery"} · {shop.pickup_enabled ? "Pickup" : "No pickup"}</span>
                  <span>Min order / fee: ₹{shop.min_order_amount} / ₹{shop.delivery_fee}</span>
                  <span>Created: {formatDateTime(shop.created_at)}</span>
                </div>
              </article>
            ))}
          </div>
          <Pagination meta={shops.data.meta} onChange={(next) => updateFilter("page", String(next))} />
        </>
      )}

      <Modal open={Boolean(reviewing)} onClose={() => setReviewing(null)} title={`Review ${reviewing?.name ?? "shop"}`}>
        <div className="space-y-5">
          <Field label="Decision" htmlFor="verify-decision" required><Select id="verify-decision" value={decision} onChange={(event) => setDecision(event.target.value as "approved" | "rejected")}><option value="approved">Approve shop</option><option value="rejected">Reject shop</option></Select></Field>
          {decision === "rejected" && <Field label="Rejection reason" htmlFor="verify-reason"><Textarea id="verify-reason" maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Explain what the shopkeeper should fix" /></Field>}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setReviewing(null)}>Cancel</Button>
            <Button onClick={() => void submitReview()} loading={busy}>{decision === "approved" ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />} Confirm</Button>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(suspending)}
        title={suspending?.verification_status === "approved" ? "Suspend shop" : "Reactivate shop"}
        message={suspending?.verification_status === "approved" ? `Suspend ${suspending?.name}? Customers will no longer see this shop in discovery.` : `Reactivate ${suspending?.name}? Customers will see this shop again.`}
        confirmLabel={suspending?.verification_status === "approved" ? "Suspend shop" : "Reactivate shop"}
        busy={busy}
        onCancel={() => setSuspending(null)}
        onConfirm={() => (suspending?.verification_status === "approved" ? void submitSuspend() : void submitReactivate())}
      />

      <Modal open={Boolean(editing)} onClose={() => setEditing(null)} title={`Edit ${editing?.name ?? "shop"}`}>
        <form onSubmit={submitEdit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name" htmlFor="edit-shop-name" required><TextInput id="edit-shop-name" required minLength={1} maxLength={255} value={editForm.name ?? ""} onChange={(event) => setEditForm({ ...editForm, name: event.target.value })} /></Field>
            <Field label="Phone" htmlFor="edit-shop-phone" required><TextInput id="edit-shop-phone" required maxLength={50} value={editForm.phone ?? ""} onChange={(event) => setEditForm({ ...editForm, phone: event.target.value })} /></Field>
          </div>
          <Field label="Description" htmlFor="edit-shop-description"><Textarea id="edit-shop-description" maxLength={2000} value={editForm.description ?? ""} onChange={(event) => setEditForm({ ...editForm, description: event.target.value })} /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Address" htmlFor="edit-shop-address" required><TextInput id="edit-shop-address" required maxLength={255} value={editForm.address ?? ""} onChange={(event) => setEditForm({ ...editForm, address: event.target.value })} /></Field>
            <Field label="City" htmlFor="edit-shop-city" required><TextInput id="edit-shop-city" required maxLength={100} value={editForm.city ?? ""} onChange={(event) => setEditForm({ ...editForm, city: event.target.value })} /></Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="State" htmlFor="edit-shop-state" required><TextInput id="edit-shop-state" required maxLength={100} value={editForm.state ?? ""} onChange={(event) => setEditForm({ ...editForm, state: event.target.value })} /></Field>
            <Field label="Pincode" htmlFor="edit-shop-pincode" required><TextInput id="edit-shop-pincode" required maxLength={20} value={editForm.pincode ?? ""} onChange={(event) => setEditForm({ ...editForm, pincode: event.target.value })} /></Field>
            <Field label="Email" htmlFor="edit-shop-email"><TextInput id="edit-shop-email" type="email" maxLength={255} value={editForm.email ?? ""} onChange={(event) => setEditForm({ ...editForm, email: event.target.value })} /></Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Delivery enabled" htmlFor="edit-shop-delivery"><Select id="edit-shop-delivery" value={String(editForm.delivery_enabled ?? true)} onChange={(event) => setEditForm({ ...editForm, delivery_enabled: event.target.value === "true" })}><option value="true">Delivery enabled</option><option value="false">Delivery disabled</option></Select></Field>
            <Field label="Pickup enabled" htmlFor="edit-shop-pickup"><Select id="edit-shop-pickup" value={String(editForm.pickup_enabled ?? true)} onChange={(event) => setEditForm({ ...editForm, pickup_enabled: event.target.value === "true" })}><option value="true">Pickup enabled</option><option value="false">Pickup disabled</option></Select></Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Minimum order amount" htmlFor="edit-shop-min-order"><TextInput id="edit-shop-min-order" type="number" min={0} step="0.01" value={String(editForm.min_order_amount ?? 0)} onChange={(event) => setEditForm({ ...editForm, min_order_amount: Number(event.target.value) || 0 })} /></Field>
            <Field label="Delivery fee" htmlFor="edit-shop-delivery-fee"><TextInput id="edit-shop-delivery-fee" type="number" min={0} step="0.01" value={String(editForm.delivery_fee ?? 0)} onChange={(event) => setEditForm({ ...editForm, delivery_fee: Number(event.target.value) || 0 })} /></Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Opens at" htmlFor="edit-shop-opens"><TextInput id="edit-shop-opens" value={editForm.opens_at ?? ""} onChange={(event) => setEditForm({ ...editForm, opens_at: event.target.value })} placeholder="08:00 AM" /></Field>
            <Field label="Closes at" htmlFor="edit-shop-closes"><TextInput id="edit-shop-closes" value={editForm.closes_at ?? ""} onChange={(event) => setEditForm({ ...editForm, closes_at: event.target.value })} placeholder="10:00 PM" /></Field>
          </div>
          <div className="flex justify-end gap-2 pt-2"><Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button type="submit" loading={busy}>Save changes</Button></div>
        </form>
      </Modal>
    </DashboardShell>
  );
}
