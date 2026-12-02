import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { DashboardShell } from "../../components/DashboardShell";
import { LocalImage } from "../../components/LocalImage";
import { Button, Field, InlineNotice, LoadingState, Select, StatusBadge, TextInput, Textarea } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { shopNav } from "../../lib/dashboardNav";
import { errorMessage } from "../../lib/format";
import { isLocalAssetPath } from "../../lib/shopExperience";
import type { Category, Store } from "../../types/api";

type StoreForm = {
  name: string;
  category_id: string;
  description: string;
  address: string;
  city: string;
  state: string;
  pincode: string;
  phone: string;
  email: string;
  latitude: string;
  longitude: string;
  banner_url: string;
  logo_url: string;
  opens_at: string;
  closes_at: string;
  delivery_enabled: boolean;
  pickup_enabled: boolean;
  min_order_amount: string;
  delivery_fee: string;
};

type StoreFormErrors = Partial<Record<keyof StoreForm, string>>;

const blankForm: StoreForm = {
  name: "",
  category_id: "",
  description: "",
  address: "",
  city: "",
  state: "",
  pincode: "",
  phone: "",
  email: "",
  latitude: "",
  longitude: "",
  banner_url: "",
  logo_url: "",
  opens_at: "08:00 AM",
  closes_at: "10:00 PM",
  delivery_enabled: true,
  pickup_enabled: true,
  min_order_amount: "0",
  delivery_fee: "30",
};

function storeToForm(detail: Store): StoreForm {
  return {
    name: detail.name,
    category_id: String(detail.category_id),
    description: detail.description ?? "",
    address: detail.address,
    city: detail.city,
    state: detail.state,
    pincode: detail.pincode,
    phone: detail.phone,
    email: detail.email ?? "",
    latitude: detail.latitude === null || detail.latitude === undefined ? "" : String(detail.latitude),
    longitude: detail.longitude === null || detail.longitude === undefined ? "" : String(detail.longitude),
    banner_url: detail.banner_url ?? "",
    logo_url: detail.logo_url ?? "",
    opens_at: detail.opens_at ?? "",
    closes_at: detail.closes_at ?? "",
    delivery_enabled: detail.delivery_enabled,
    pickup_enabled: detail.pickup_enabled,
    min_order_amount: String(detail.min_order_amount),
    delivery_fee: String(detail.delivery_fee),
  };
}

function validateStoreForm(form: StoreForm): StoreFormErrors {
  const errors: StoreFormErrors = {};
  if (!form.name.trim()) errors.name = "Enter a shop name.";
  if (!form.category_id) errors.category_id = "Choose a category.";
  if (!form.address.trim()) errors.address = "Enter the shop address.";
  if (!form.city.trim()) errors.city = "Enter the city.";
  if (!form.state.trim()) errors.state = "Enter the state.";
  if (!form.pincode.trim()) errors.pincode = "Enter the pincode.";
  if (!form.phone.trim()) errors.phone = "Enter a contact number.";

  if (form.latitude.trim()) {
    const latitude = Number(form.latitude);
    if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
      errors.latitude = "Latitude must be between -90 and 90.";
    }
  }
  if (form.longitude.trim()) {
    const longitude = Number(form.longitude);
    if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
      errors.longitude = "Longitude must be between -180 and 180.";
    }
  }
  // Nearby discovery needs both coordinates; accept neither or both.
  if (Boolean(form.latitude.trim()) !== Boolean(form.longitude.trim())) {
    errors.longitude = "Enter both latitude and longitude, or leave both blank.";
  }
  if (!isLocalAssetPath(form.banner_url)) errors.banner_url = "Use a local path beginning with '/'.";
  if (!isLocalAssetPath(form.logo_url)) errors.logo_url = "Use a local path beginning with '/'.";

  const minimum = Number(form.min_order_amount);
  if (!Number.isFinite(minimum) || minimum < 0) errors.min_order_amount = "Enter ₹0 or more.";
  const fee = Number(form.delivery_fee);
  if (!Number.isFinite(fee) || fee < 0) errors.delivery_fee = "Enter ₹0 or more.";
  return errors;
}

export function ShopProfilePage() {
  const { token } = useAuth();
  const store = useResource<Store | null>("/stores/my-store", token);
  const categories = useResource<Category[]>("/categories");
  const [form, setForm] = useState<StoreForm>(blankForm);
  const [formErrors, setFormErrors] = useState<StoreFormErrors>({});
  const [hasStore, setHasStore] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    const detail = store.data;
    if (!detail) return;
    setHasStore(true);
    if (!dirty) setForm(storeToForm(detail));
  }, [store.data, dirty]);

  function set<K extends keyof StoreForm>(key: K, value: StoreForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setFormErrors((current) => ({ ...current, [key]: undefined }));
    setDirty(true);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;

    const errors = validateStoreForm(form);
    if (Object.keys(errors).length > 0) {
      setFormErrors(errors);
      setNotice({ tone: "error", text: "Fix the highlighted fields before saving. Your entries have been kept." });
      return;
    }

    setBusy(true);
    setNotice(null);
    const updating = hasStore;
    try {
      const payload = {
        name: form.name.trim(),
        category_id: Number(form.category_id),
        description: form.description.trim() || null,
        address: form.address.trim(),
        city: form.city.trim(),
        state: form.state.trim(),
        pincode: form.pincode.trim(),
        phone: form.phone.trim(),
        email: form.email.trim() || null,
        latitude: form.latitude.trim() ? Number(form.latitude) : null,
        longitude: form.longitude.trim() ? Number(form.longitude) : null,
        banner_url: form.banner_url.trim() || null,
        logo_url: form.logo_url.trim() || null,
        opens_at: form.opens_at.trim() || null,
        closes_at: form.closes_at.trim() || null,
        delivery_enabled: form.delivery_enabled,
        pickup_enabled: form.pickup_enabled,
        min_order_amount: Number(form.min_order_amount),
        delivery_fee: Number(form.delivery_fee),
      };
      const path = updating && store.data?.id
        ? `/stores/my-store?store_id=${store.data.id}`
        : "/stores/my-store";
      const saved = await apiRequest<Store>(path, {
        method: updating ? "PUT" : "POST",
        token,
        body: payload,
      });
      // Use the authoritative response instead of a second request that could fail.
      store.setData(saved);
      setHasStore(true);
      setForm(storeToForm(saved));
      setDirty(false);
      setNotice({
        tone: "success",
        text: updating ? "Shop profile updated." : "Shop created and submitted for verification.",
      });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell area="Shop owner" title="Shop profile" description="Manage how your shop appears across the marketplace." items={shopNav}>
      {store.loading && <LoadingState label="Loading shop profile" />}
      {store.error && (
        <div className="mb-5">
          <InlineNotice tone="error">
            The shop profile could not be refreshed: {store.error}.{" "}
            {hasStore ? "Showing the last saved details." : "You can still create a shop below."}{" "}
            <button type="button" className="font-bold underline" onClick={() => void store.reload()}>Try again</button>
          </InlineNotice>
        </div>
      )}
      {store.data && (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-white p-5">
          <div className="flex items-center gap-3">
            <span className="h-11 w-11 overflow-hidden rounded-xl bg-brand-50">
              <LocalImage src={store.data.logo_url} alt={`${store.data.name} logo`} compact className="h-full w-full object-cover" />
            </span>
            <div>
              <p className="font-bold text-ink">{store.data.name}</p>
              <div className="mt-1 flex flex-wrap items-center gap-2">
                <StatusBadge value={store.data.verification_status} />
                <span className="text-xs text-slate-500">Shop #{store.data.id}</span>
              </div>
            </div>
          </div>
        </div>
      )}
      {store.data?.verification_status === "rejected" && store.data.rejection_reason && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">Reviewer note: {store.data.rejection_reason}</div>
      )}
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}

      {!store.loading && (
        <form onSubmit={handleSubmit} className="card space-y-6 p-6" noValidate>
          <div className="rounded-xl border border-brand-100 bg-brand-50/60 p-4 text-sm text-brand-800">
            These fields update your <strong>public shop listing</strong>. Your owner login name and account
            contact details are managed separately in <Link to="/profile" className="font-bold underline">Account profile</Link>.
            Verification status is controlled by an administrator.
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Shop name" htmlFor="shop-name" required error={formErrors.name}>
              <TextInput id="shop-name" required value={form.name} onChange={(event) => set("name", event.target.value)} />
            </Field>
            <Field label="Category" htmlFor="shop-category" required error={formErrors.category_id}>
              <Select id="shop-category" required value={form.category_id} onChange={(event) => set("category_id", event.target.value)}>
                <option value="">Select a category</option>
                {categories.data?.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </Select>
            </Field>
          </div>
          <Field label="Description" htmlFor="shop-description">
            <Textarea id="shop-description" value={form.description} onChange={(event) => set("description", event.target.value)} placeholder="Tell customers what makes your shop special" />
          </Field>
          <Field label="Address" htmlFor="shop-address" required error={formErrors.address}>
            <TextInput id="shop-address" required value={form.address} onChange={(event) => set("address", event.target.value)} />
          </Field>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="City" htmlFor="shop-city" required error={formErrors.city}>
              <TextInput id="shop-city" required value={form.city} onChange={(event) => set("city", event.target.value)} />
            </Field>
            <Field label="State" htmlFor="shop-state" required error={formErrors.state}>
              <TextInput id="shop-state" required value={form.state} onChange={(event) => set("state", event.target.value)} />
            </Field>
            <Field label="Pincode" htmlFor="shop-pincode" required error={formErrors.pincode}>
              <TextInput id="shop-pincode" required value={form.pincode} onChange={(event) => set("pincode", event.target.value)} />
            </Field>
            <Field label="Shop contact number" htmlFor="shop-phone" required error={formErrors.phone}>
              <TextInput id="shop-phone" type="tel" required value={form.phone} onChange={(event) => set("phone", event.target.value)} />
            </Field>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Shop contact email" htmlFor="shop-email">
              <TextInput id="shop-email" type="email" value={form.email} onChange={(event) => set("email", event.target.value)} />
            </Field>
            <Field label="Opening hours" htmlFor="shop-hours" hint="Use the format 08:00 AM">
              <div className="grid grid-cols-2 gap-3">
                <TextInput id="shop-hours" value={form.opens_at} onChange={(event) => set("opens_at", event.target.value)} aria-label="Opening time" />
                <TextInput value={form.closes_at} onChange={(event) => set("closes_at", event.target.value)} aria-label="Closing time" />
              </div>
            </Field>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Latitude" htmlFor="shop-latitude" hint="Optional, but needed for nearby-store discovery." error={formErrors.latitude}>
              <TextInput id="shop-latitude" type="number" step="any" value={form.latitude} onChange={(event) => set("latitude", event.target.value)} placeholder="18.5236" />
            </Field>
            <Field label="Longitude" htmlFor="shop-longitude" hint="Enter both coordinates together." error={formErrors.longitude}>
              <TextInput id="shop-longitude" type="number" step="any" value={form.longitude} onChange={(event) => set("longitude", event.target.value)} placeholder="73.8499" />
            </Field>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Banner image path" htmlFor="shop-banner" hint="Use a bundled cover, for example /images/shops/grocery-shop.jpg. Covers are representative, not business photos." error={formErrors.banner_url}>
              <TextInput id="shop-banner" value={form.banner_url} onChange={(event) => set("banner_url", event.target.value)} placeholder="/images/shops/…" />
            </Field>
            <Field label="Logo image path" htmlFor="shop-logo" hint="Use a local asset path from the bundled library." error={formErrors.logo_url}>
              <TextInput id="shop-logo" value={form.logo_url} onChange={(event) => set("logo_url", event.target.value)} placeholder="/images/shops/…" />
            </Field>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Minimum order (₹)" htmlFor="shop-min" error={formErrors.min_order_amount}>
              <TextInput id="shop-min" type="number" min="0" step="0.01" value={form.min_order_amount} onChange={(event) => set("min_order_amount", event.target.value)} />
            </Field>
            <Field label="Delivery fee (₹)" htmlFor="shop-fee" error={formErrors.delivery_fee}>
              <TextInput id="shop-fee" type="number" min="0" step="0.01" value={form.delivery_fee} onChange={(event) => set("delivery_fee", event.target.value)} />
            </Field>
            <label className="flex items-center gap-2 self-end pb-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.delivery_enabled} onChange={(event) => set("delivery_enabled", event.target.checked)} className="h-4 w-4" /> Delivery available</label>
            <label className="flex items-center gap-2 self-end pb-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.pickup_enabled} onChange={(event) => set("pickup_enabled", event.target.checked)} className="h-4 w-4" /> Pickup available</label>
          </div>
          <div className="flex justify-end"><Button type="submit" loading={busy}>{hasStore ? "Save changes" : "Create shop"}</Button></div>
        </form>
      )}
    </DashboardShell>
  );
}
