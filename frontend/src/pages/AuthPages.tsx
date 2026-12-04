import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";
import { Button, Field, InlineNotice, Select, TextInput } from "../components/ui";
import { homeForRole, useAuth } from "../lib/auth";
import { errorMessage } from "../lib/format";

/**
 * Public, development-only demo credentials. The password must be configured
 * through the local Vite environment (`VITE_DEMO_LOGIN_PASSWORD`); there is no
 * built-in default. Never used for real accounts.
 */
export const DEMO_ACCOUNTS = [
  { id: "customer", label: "Customer demo", email: "demo.customer@bazaar.ai" },
  { id: "shopkeeper", label: "Shop owner demo", email: "demo.owner@bazaar.ai" },
  { id: "admin", label: "Admin demo", email: "demo.admin@bazaar.ai" },
] as const;

export const DEMO_LOGIN_PASSWORD =
  import.meta.env.VITE_DEMO_LOGIN_PASSWORD || "";

const showDemoLogin =
  import.meta.env.MODE !== "production" ||
  import.meta.env.VITE_SHOW_DEMO_LOGIN === "true";

function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="container-page grid gap-10 py-10 sm:py-12 lg:grid-cols-[1fr_1fr] lg:items-center lg:py-16">
      <div className="mx-auto w-full max-w-md animate-fade-up">
        <div className="mb-8">
          <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 px-3 py-1.5 text-xs font-bold uppercase tracking-[0.18em] text-brand-700 ring-1 ring-brand-100">
            <span className="h-1.5 w-1.5 rounded-full bg-brand-500" aria-hidden="true" />
            Welcome to BAZAAR AI
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">{title}</h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-500">{subtitle}</p>
        </div>
        <div className="card p-6 shadow-lift sm:p-8">{children}</div>
        <div className="mt-6 text-center text-sm text-slate-500">{footer}</div>
      </div>
      <div className="relative hidden min-h-[620px] overflow-hidden rounded-3xl bg-ink p-10 text-white shadow-lift lg:block">
        <div
          className="pointer-events-none absolute inset-0 bg-cover bg-center opacity-30"
          style={{ backgroundImage: "url('/images/shops/clothing-shop.jpg')" }}
          aria-hidden="true"
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-ink via-ink/95 to-brand-900/85" aria-hidden="true" />
        <div className="pointer-events-none absolute -right-24 -top-32 h-[28rem] w-[28rem] rounded-full bg-brand-500/20 blur-3xl" aria-hidden="true" />
        <div className="relative">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-500/20 text-brand-200 ring-1 ring-brand-300/30">
            <ShieldCheck className="h-6 w-6" aria-hidden="true" />
          </span>
          <h2 className="mt-6 max-w-lg text-3xl font-extrabold leading-snug">
            A marketplace built on{" "}
            <span className="bg-gradient-to-r from-brand-300 via-emerald-200 to-gold-400 bg-clip-text text-transparent">
              recorded data.
            </span>
          </h2>
          <p className="mt-4 max-w-lg leading-relaxed text-slate-300">
            Your account connects you to approved shops, shop-recorded inventory, orders and
            delivery status. Pune demo listings are explicitly labelled as sample data.
          </p>
          <div className="mt-10 space-y-4">
            {[
              "Shop from verified neighbourhood businesses",
              "Review recorded delivery events for every order",
              "Keep addresses and preferences in one secure place",
            ].map((point) => (
              <div key={point} className="flex items-start gap-3 rounded-xl bg-white/[0.06] p-4 text-sm text-slate-200 ring-1 ring-white/5 backdrop-blur-sm">
                <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-300" aria-hidden="true" />
                {point}
              </div>
            ))}
          </div>
          <p className="mt-10 text-[11px] text-slate-400">
            Representative local shop image — not a business endorsement.
          </p>
        </div>
      </div>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function signIn(emailValue: string, passwordValue: string) {
    setBusy(true);
    setError(null);
    try {
      const response = await login({ email: emailValue, password: passwordValue });
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from || homeForRole(response.user.role), { replace: true });
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await signIn(email, password);
  }

  return (
    <AuthShell
      title="Sign in"
      subtitle="Use the account you created on BAZAAR AI."
      footer={<>New here? <Link to="/register" className="font-bold text-brand-700 hover:underline">Create an account</Link></>}
    >
      {showDemoLogin && (
        <div className="mb-6 rounded-xl border border-brand-200 bg-brand-50/70 p-4">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-700">Development demo</p>
          <p className="mt-1 text-xs text-brand-800">
            One-click sign-in for the small Pune demo. Listings use sample prices, stock and approximate locations.
          </p>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            {DEMO_ACCOUNTS.map((account) => (
              <button
                key={account.id}
                type="button"
                className="btn-secondary py-2 text-xs"
                disabled={busy}
                aria-label={`Sign in as ${account.label}`}
                onClick={() => {
                  setEmail(account.email);
                  setPassword(DEMO_LOGIN_PASSWORD);
                  void signIn(account.email, DEMO_LOGIN_PASSWORD);
                }}
              >
                {account.label}
              </button>
            ))}
          </div>
          <p className="mt-2 text-[11px] text-brand-700">
            Demo only — not available in a production deployment.
          </p>
        </div>
      )}
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {error && <InlineNotice tone="error">{error}</InlineNotice>}
        <Field label="Email address" htmlFor="login-email" required>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <TextInput id="login-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} className="pl-9" placeholder="you@example.com" />
          </div>
        </Field>
        <Field label="Password" htmlFor="login-password" required>
          <div className="relative">
            <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <TextInput id="login-password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} className="pl-9" placeholder="Your password" />
          </div>
        </Field>
        <Button type="submit" loading={busy} className="w-full">
          Sign in <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Button>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"customer" | "shopkeeper">("customer");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await register({
        full_name: fullName,
        email,
        phone: phone || undefined,
        password,
        role,
      });
      navigate(homeForRole(response.user.role), { replace: true });
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Choose how you want to use the marketplace. Admin accounts are created by an existing admin."
      footer={<>Already have an account? <Link to="/login" className="font-bold text-brand-700 hover:underline">Sign in</Link></>}
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {error && <InlineNotice tone="error">{error}</InlineNotice>}
        <Field label="Full name" htmlFor="register-name" required>
          <div className="relative">
            <UserRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <TextInput id="register-name" required minLength={2} maxLength={255} autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} className="pl-9" placeholder="Your name" />
          </div>
        </Field>
        <Field label="Email address" htmlFor="register-email" required>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <TextInput id="register-email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} className="pl-9" placeholder="you@example.com" />
          </div>
        </Field>
        <Field label="Phone" htmlFor="register-phone" hint="Optional">
          <TextInput id="register-phone" type="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="10-digit mobile number" />
        </Field>
        <Field label="Account type" htmlFor="register-role" required>
          <Select id="register-role" value={role} onChange={(event) => setRole(event.target.value as "customer" | "shopkeeper")}>
            <option value="customer">Customer — shop and place orders</option>
            <option value="shopkeeper">Shop owner — manage a store</option>
          </Select>
        </Field>
        <Field label="Password" htmlFor="register-password" hint="At least 8 characters" required>
          <div className="relative">
            <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <TextInput id="register-password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} className="pl-9" placeholder="Create a password" />
          </div>
        </Field>
        <Button type="submit" loading={busy} className="w-full">
          Create account <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Button>
      </form>
    </AuthShell>
  );
}
