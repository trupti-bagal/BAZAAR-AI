import { useEffect, useState, type FormEvent } from "react";
import { MapPinned, Pencil, Plus, Star, Trash2, UserRound } from "lucide-react";
import { Button, ConfirmDialog, EmptyState, ErrorState, Field, InlineNotice, LoadingState, Modal, PageHeader, Select, TextInput } from "../../components/ui";
import { useAuth } from "../../lib/auth";
import { apiRequest } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import { errorMessage, formatDate } from "../../lib/format";
import type { Address, User } from "../../types/api";

type AddressFormState = {
  label: "home" | "work" | "other";
  line1: string;
  line2: string;
  city: string;
  state: string;
  pincode: string;
  country: string;
  phone: string;
  is_default: boolean;
};

const emptyAddress: AddressFormState = {
  label: "home",
  line1: "",
  line2: "",
  city: "",
  state: "",
  pincode: "",
  country: "India",
  phone: "",
  is_default: false,
};

export function ProfilePage() {
  const { token, user, updateUser } = useAuth();
  const profile = useResource<User>(token ? "/customers/me" : null, token);
  const addresses = useResource<Address[]>(token ? "/customers/addresses" : null, token);
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [profileBusy, setProfileBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Address | null>(null);
  const [form, setForm] = useState<AddressFormState>(emptyAddress);
  const [addressBusy, setAddressBusy] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Address | null>(null);

  useEffect(() => {
    if (!profile.data) return;
    setFullName(profile.data.full_name ?? "");
    setPhone(profile.data.phone ?? "");
  }, [profile.data]);

  function showNotice(tone: "success" | "error", text: string) {
    setNotice({ tone, text });
    window.setTimeout(() => setNotice(null), 3500);
  }

  function openNew() {
    setEditing(null);
    setForm(emptyAddress);
    setModalOpen(true);
  }

  function openEdit(address: Address) {
    setEditing(address);
    setForm({
      label: address.label,
      line1: address.line1,
      line2: address.line2 ?? "",
      city: address.city,
      state: address.state,
      pincode: address.pincode,
      country: address.country,
      phone: address.phone ?? "",
      is_default: address.is_default,
    });
    setModalOpen(true);
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setProfileBusy(true);
    try {
      const updated = await apiRequest<User>("/customers/me", {
        method: "PUT",
        token,
        body: { full_name: fullName, phone: phone || null },
      });
      profile.setData(updated);
      updateUser(updated);
      showNotice("success", "Profile updated.");
    } catch (error) {
      showNotice("error", errorMessage(error));
    } finally {
      setProfileBusy(false);
    }
  }

  async function saveAddress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setAddressBusy(true);
    try {
      const payload = { ...form, line2: form.line2 || null, phone: form.phone || null };
      if (editing) {
        await apiRequest(`/customers/addresses/${editing.id}`, { method: "PUT", token, body: payload });
      } else {
        await apiRequest("/customers/addresses", { method: "POST", token, body: payload });
      }
      addresses.reload();
      setModalOpen(false);
      showNotice("success", editing ? "Address updated." : "Address added.");
    } catch (error) {
      showNotice("error", errorMessage(error));
    } finally {
      setAddressBusy(false);
    }
  }

  async function makeDefault(address: Address) {
    if (!token) return;
    try {
      await apiRequest(`/customers/addresses/${address.id}/default`, { method: "PUT", token });
      addresses.reload();
      showNotice("success", "Default address updated.");
    } catch (error) {
      showNotice("error", errorMessage(error));
    }
  }

  async function deleteAddress(address: Address) {
    if (!token) return;
    try {
      await apiRequest(`/customers/addresses/${address.id}`, { method: "DELETE", token });
      addresses.reload();
      showNotice("success", "Address removed.");
    } catch (error) {
      showNotice("error", errorMessage(error));
    }
  }

  async function confirmDeleteAddress() {
    if (!pendingDelete) return;
    const address = pendingDelete;
    setPendingDelete(null);
    await deleteAddress(address);
  }

  if (!token) return <div className="container-page py-12"><EmptyState title="Sign in to view your profile" /></div>;

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader eyebrow="Account" title="Profile & addresses" description="Keep your contact details and delivery addresses ready for faster checkout." actions={<Button onClick={openNew}><Plus className="h-4 w-4" /> Add address</Button>} />
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}

      <div className="grid gap-8 lg:grid-cols-[360px_1fr]">
        <section className="card h-fit p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-xl bg-brand-50 text-brand-700"><UserRound className="h-5 w-5" /></span>
            <div>
              <h2 className="text-lg font-extrabold text-ink">Personal details</h2>
              <p className="text-xs text-slate-500">Role: {user?.role}</p>
            </div>
          </div>
          {profile.loading && <LoadingState label="Loading profile" />}
          {profile.error && <ErrorState message={profile.error} onRetry={profile.reload} />}
          {profile.data && (
            <form onSubmit={saveProfile} className="mt-6 space-y-5">
              <Field label="Full name" htmlFor="profile-name" required>
                <TextInput id="profile-name" required minLength={2} value={fullName} onChange={(event) => setFullName(event.target.value)} />
              </Field>
              <Field label="Phone" htmlFor="profile-phone">
                <TextInput id="profile-phone" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="Mobile number" />
              </Field>
              <div className="rounded-xl bg-slate-50 p-4 text-sm">
                <p className="text-slate-500">Email</p>
                <p className="font-semibold text-ink">{profile.data.email}</p>
                <p className="mt-3 text-slate-500">Member since</p>
                <p className="font-semibold text-ink">{formatDate(profile.data.created_at)}</p>
              </div>
              <Button type="submit" loading={profileBusy} className="w-full">Save profile</Button>
            </form>
          )}
        </section>

        <section>
          <div className="mb-4 flex items-center gap-2">
            <MapPinned className="h-5 w-5 text-brand-700" aria-hidden="true" />
            <h2 className="text-lg font-extrabold text-ink">Saved addresses</h2>
          </div>
          {addresses.loading && <LoadingState label="Loading addresses" />}
          {addresses.error && <ErrorState message={addresses.error} onRetry={addresses.reload} />}
          {!addresses.loading && !addresses.error && !addresses.data?.length && (
            <EmptyState title="No saved addresses" description="Add an address to speed up delivery checkout." action={<Button className="mt-2" onClick={openNew}><Plus className="h-4 w-4" /> Add address</Button>} />
          )}
          {addresses.data && addresses.data.length > 0 && (
            <div className="grid gap-4 sm:grid-cols-2">
              {addresses.data.map((address) => (
                <article key={address.id} className={`card p-5 ${address.is_default ? "ring-2 ring-brand-200" : ""}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-extrabold capitalize text-ink">{address.label}</h3>
                        {address.is_default && <span className="chip bg-brand-50 text-brand-700"><Star className="h-3 w-3 fill-brand-600" /> Default</span>}
                      </div>
                      <p className="mt-2 text-sm leading-relaxed text-slate-600">{address.line1}{address.line2 ? `, ${address.line2}` : ""}<br />{address.city}, {address.state} {address.pincode}<br />{address.country}</p>
                      {address.phone && <p className="mt-2 text-xs text-slate-500">Phone: {address.phone}</p>}
                    </div>
                    <div className="flex shrink-0 gap-1">
                      <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-brand-700" onClick={() => openEdit(address)} aria-label={`Edit ${address.label} address`}><Pencil className="h-4 w-4" /></button>
                      <button className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => setPendingDelete(address)} aria-label={`Delete ${address.label} address`}><Trash2 className="h-4 w-4" /></button>
                    </div>
                  </div>
                  {!address.is_default && <button className="mt-4 text-xs font-bold text-brand-700 hover:underline" onClick={() => void makeDefault(address)}>Set as default</button>}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit address" : "Add a new address"}>
        <form onSubmit={saveAddress} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Label" htmlFor="address-label" required>
              <Select id="address-label" value={form.label} onChange={(event) => setForm({ ...form, label: event.target.value as AddressFormState["label"] })}>
                <option value="home">Home</option>
                <option value="work">Work</option>
                <option value="other">Other</option>
              </Select>
            </Field>
            <Field label="Phone" htmlFor="address-phone">
              <TextInput id="address-phone" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} placeholder="Optional" />
            </Field>
          </div>
          <Field label="Address line 1" htmlFor="address-line1" required>
            <TextInput id="address-line1" required value={form.line1} onChange={(event) => setForm({ ...form, line1: event.target.value })} placeholder="Flat, building, street" />
          </Field>
          <Field label="Address line 2" htmlFor="address-line2">
            <TextInput id="address-line2" value={form.line2} onChange={(event) => setForm({ ...form, line2: event.target.value })} placeholder="Landmark, area" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="City" htmlFor="address-city" required><TextInput id="address-city" required value={form.city} onChange={(event) => setForm({ ...form, city: event.target.value })} /></Field>
            <Field label="State" htmlFor="address-state" required><TextInput id="address-state" required value={form.state} onChange={(event) => setForm({ ...form, state: event.target.value })} /></Field>
            <Field label="Pincode" htmlFor="address-pincode" required><TextInput id="address-pincode" required pattern="\d{4,10}" value={form.pincode} onChange={(event) => setForm({ ...form, pincode: event.target.value })} /></Field>
          </div>
          <Field label="Country" htmlFor="address-country" required><TextInput id="address-country" required value={form.country} onChange={(event) => setForm({ ...form, country: event.target.value })} /></Field>
          <label className="flex items-center gap-2 text-sm font-medium text-ink"><input type="checkbox" checked={form.is_default} onChange={(event) => setForm({ ...form, is_default: event.target.checked })} className="h-4 w-4 rounded border-slate-300 text-brand-700" /> Make this my default address</label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" loading={addressBusy}>{editing ? "Save changes" : "Add address"}</Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Remove this address?"
        message={`Delete your ${pendingDelete?.label ?? "saved"} address? Checkout can still use an address you enter manually.`}
        confirmLabel="Remove address"
        onConfirm={() => void confirmDeleteAddress()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  );
}
