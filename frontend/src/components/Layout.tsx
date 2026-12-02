import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useResource } from "../hooks/useResource";
import type { Paginated, Product } from "../types/api";
import {
  Bot,
  Heart,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Search,
  ShoppingCart,
  Store,
  User as UserIcon,
  X,
} from "lucide-react";
import { useAuth, homeForRole } from "../lib/auth";
import { useCart } from "../lib/cart";

const publicNav = [
  { to: "/assistant", label: "AI Assistant", icon: Bot },
  { to: "/products", label: "Shop", icon: Package },
  { to: "/categories", label: "Categories", icon: Store },
  { to: "/stores", label: "Nearby shops", icon: MapPinIcon },
];

function MapPinIcon(props: React.ComponentProps<typeof Store>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z" />
      <circle cx="12" cy="10" r="3" />
    </svg>
  );
}

/** Header search with catalogue-backed suggestions. All suggestions come from
 * the public /products endpoint; no fabricated or remote product data is used. */
function HeaderSearch({
  id,
  placeholder,
  className = "",
}: {
  id: string;
  placeholder: string;
  className?: string;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const routeSearch =
    location.pathname === "/products" || location.pathname === "/search"
      ? new URLSearchParams(location.search).get("search") ??
        new URLSearchParams(location.search).get("q") ??
        ""
      : "";
  const [value, setValue] = useState(routeSearch);
  const [query, setQuery] = useState("");

  useEffect(() => setValue(routeSearch), [routeSearch]);

  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(value.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [value]);

  const suggestions = useResource<Paginated<Product>>(
    query.length >= 2
      ? `/products?page=1&page_size=6&available_only=true&search=${encodeURIComponent(query)}`
      : null,
  );
  const names = Array.from(
    new Set(
      (suggestions.data?.data ?? [])
        .map((product) => product.name.trim())
        .filter(Boolean),
    ),
  ).slice(0, 6);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = value.trim();
    navigate(trimmed ? `/products?search=${encodeURIComponent(trimmed)}` : "/products");
  }

  return (
    <form onSubmit={handleSubmit} className={className} role="search">
      <label className="sr-only" htmlFor={id}>Search products</label>
      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
        <input
          id={id}
          list={`${id}-suggestions`}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder={placeholder}
          autoComplete="off"
          className="input-base pl-9"
        />
        <datalist id={`${id}-suggestions`}>
          {names.map((name) => <option key={name} value={name} />)}
        </datalist>
      </div>
    </form>
  );
}

export function Layout() {
  const { user, logout } = useAuth();
  const isCustomer = user?.role === "customer";
  const isCustomerGuest = !user || isCustomer;
  const isManagementRole = user?.role === "shopkeeper" || user?.role === "admin";
  const { count } = useCart();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => setMenuOpen(false), [location.pathname]);

  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <header className="sticky top-0 z-40 border-b border-line bg-white/90 backdrop-blur-lg">
        <div className="container-page flex h-[72px] items-center gap-4">
          <Link to="/" className="flex shrink-0 items-center gap-2.5" aria-label="BAZAAR AI home">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-base font-extrabold text-white shadow-sm">B</span>
            <span className="hidden sm:block">
              <span className="block text-sm font-extrabold tracking-tight text-ink">BAZAAR AI</span>
              <span className="block text-[10px] font-medium text-slate-500">One Marketplace. Every Local Business.</span>
            </span>
          </Link>

          <nav className="ml-4 hidden items-center gap-1 lg:flex" aria-label="Main navigation">
            {publicNav.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition ${
                    isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100 hover:text-ink"
                  }`
                }
              >
                <Icon className="h-4 w-4" aria-hidden="true" /> {label}
              </NavLink>
            ))}
          </nav>

          <HeaderSearch
            id="global-search"
            placeholder="Search products, brands, shops…"
            className="ml-auto hidden max-w-md flex-1 md:block"
          />

          <div className="ml-auto flex items-center gap-1 md:ml-0">
            {isCustomerGuest && (
              <Link to="/cart" className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-ink" aria-label={`Cart with ${count} items`}>
                <ShoppingCart className="h-5 w-5" />
                {count > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-brand-700 px-1 text-[10px] font-bold text-white">{count}</span>
                )}
              </Link>
            )}

            {user ? (
              <details className="relative">
                <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-semibold text-ink hover:bg-slate-100">
                  <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-100 text-xs font-bold text-brand-800">
                    {user.full_name.slice(0, 1).toUpperCase()}
                  </span>
                  <span className="hidden max-w-24 truncate lg:block">{user.full_name}</span>
                </summary>
                <div className="absolute right-0 top-full z-50 mt-2 w-56 overflow-hidden rounded-xl border border-line bg-white py-1 shadow-lift">
                  <div className="border-b border-line px-4 py-3">
                    <p className="truncate text-sm font-semibold text-ink">{user.full_name}</p>
                    <p className="truncate text-xs text-slate-500">{user.email}</p>
                    <p className="mt-1 text-[11px] font-bold uppercase tracking-wide text-brand-700">{user.role}</p>
                  </div>
                  <Link to="/profile" className="flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50"><UserIcon className="h-4 w-4" /> Profile</Link>
                  {isCustomer && <Link to="/orders" className="flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50"><Package className="h-4 w-4" /> Orders</Link>}
                  {user && isManagementRole && (
                    <Link to={homeForRole(user.role)} className="flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50"><LayoutDashboard className="h-4 w-4" /> Dashboard</Link>
                  )}
                  <button onClick={() => { logout(); navigate("/"); }} className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-rose-600 hover:bg-rose-50"><LogOut className="h-4 w-4" /> Sign out</button>
                </div>
              </details>
            ) : (
              <>
                <Link to="/login" className="btn-ghost hidden px-3 py-2 text-sm sm:inline-flex">Sign in</Link>
                <Link to="/register" className="btn-primary px-3 py-2 text-sm">Get started</Link>
              </>
            )}

            <button className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden" onClick={() => setMenuOpen((open) => !open)} aria-label="Toggle menu" aria-expanded={menuOpen}>
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {menuOpen && (
          <div className="border-t border-line bg-white px-4 py-3 lg:hidden">
            <HeaderSearch
              id="mobile-search"
              placeholder="Search products…"
              className="mb-3 md:hidden"
            />
            <nav className="grid gap-1" aria-label="Mobile navigation">
              {publicNav.map(({ to, label, icon: Icon }) => (
                <NavLink key={to} to={to} className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50">
                  <Icon className="h-4 w-4" /> {label}
                </NavLink>
              ))}
              {isCustomer && <Link to="/wishlist" className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"><Heart className="h-4 w-4" /> Wishlist</Link>}
              {isCustomer && <Link to="/orders" className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"><Package className="h-4 w-4" /> Orders</Link>}
              {user && isManagementRole && <Link to={homeForRole(user.role)} className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"><LayoutDashboard className="h-4 w-4" /> Dashboard</Link>}
              {!user && <Link to="/login" className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"><UserIcon className="h-4 w-4" /> Sign in</Link>}
            </nav>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="mt-16 border-t border-line bg-white">
        <div className="container-page grid gap-8 py-12 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand-700 font-extrabold text-white">B</span>
              <span className="font-extrabold tracking-tight text-ink">BAZAAR AI</span>
            </div>
            <p className="mt-3 max-w-xs text-sm leading-relaxed text-slate-500">A modern marketplace connecting neighbourhood shops with the people who love them.</p>
          </div>
          <div>
            <p className="text-sm font-bold text-ink">Shop</p>
            <ul className="mt-3 space-y-2 text-sm text-slate-500">
              <li><Link className="hover:text-brand-700" to="/assistant">AI assistant</Link></li>
              <li><Link className="hover:text-brand-700" to="/products">All products</Link></li>
              <li><Link className="hover:text-brand-700" to="/categories">Categories</Link></li>
              <li><Link className="hover:text-brand-700" to="/stores">Nearby shops</Link></li>
              {isCustomer && <li><Link className="hover:text-brand-700" to="/wishlist">Wishlist</Link></li>}
            </ul>
          </div>
          <div>
            <p className="text-sm font-bold text-ink">Account</p>
            <ul className="mt-3 space-y-2 text-sm text-slate-500">
              {isCustomer && <li><Link className="hover:text-brand-700" to="/orders">Orders</Link></li>}
              <li><Link className="hover:text-brand-700" to="/profile">Profile & addresses</Link></li>
              {user?.role === "shopkeeper" && <li><Link className="hover:text-brand-700" to="/shop/dashboard">Shop owner</Link></li>}
              {user?.role === "admin" && <li><Link className="hover:text-brand-700" to="/admin/dashboard">Admin</Link></li>}
            </ul>
          </div>
          <div>
            <p className="text-sm font-bold text-ink">Built on real data</p>
            <p className="mt-3 text-sm leading-relaxed text-slate-500">Every catalogue, order and status shown here comes from the BAZAAR AI service. No simulated results are used.</p>
          </div>
        </div>
        <div className="border-t border-line py-5 text-center text-xs text-slate-400">© {new Date().getFullYear()} BAZAAR AI. One Marketplace. Every Local Business.</div>
      </footer>
    </div>
  );
}
