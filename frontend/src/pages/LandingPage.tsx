import { Link } from "react-router-dom";
import {
  ArrowRight,
  BadgeCheck,
  MapPin,
  PackageSearch,
  ShieldCheck,
  Sparkles,
  Store as StoreIcon,
} from "lucide-react";
import { LocalImage } from "../components/LocalImage";
import { EmptyState, ErrorState, LoadingState } from "../components/ui";
import { ProductCard } from "../components/ProductCard";
import { StoreCard } from "../components/StoreCard";
import { useResource } from "../hooks/useResource";
import { categoryIcon, categoryImage, categoryTint } from "../lib/categoryIcons";
import { MANUAL_LOCATION_PRESETS } from "../lib/location";
import type { Category, HealthResponse, Paginated, Product, Store } from "../types/api";

const DEMO_ORIGIN = MANUAL_LOCATION_PRESETS[0];
const SHOWCASE_IMAGE_LIMIT = 4;

function imageBacked(products: Product[] | undefined): Product[] {
  return (products ?? []).filter((product) => Boolean(product.image_url)).slice(0, SHOWCASE_IMAGE_LIMIT);
}

export function LandingPage() {
  const categories = useResource<Category[]>("/categories");
  const featuredProducts = useResource<Paginated<Product>>(
    "/products?page=1&page_size=100&available_only=true",
  );
  const newArrivals = useResource<Paginated<Product>>(
    "/products?page=1&page_size=100&available_only=true&sort_by=created_at&sort_order=desc",
  );
  const stores = useResource<Paginated<Store>>(
    `/stores?page=1&page_size=4&latitude=${DEMO_ORIGIN.latitude}&longitude=${DEMO_ORIGIN.longitude}&radius_km=50`,
  );
  const health = useResource<HealthResponse>("/health");

  const productCount = featuredProducts.data?.meta.total;
  const storeCount = stores.data?.meta.total;
  const categoryCount = categories.data?.length;
  const featured = imageBacked(featuredProducts.data?.data);
  const arrivals = imageBacked(newArrivals.data?.data);

  return (
    <div>
      <section className="relative overflow-hidden bg-ink text-white">
        <div className="pointer-events-none absolute -right-24 -top-32 h-[28rem] w-[28rem] rounded-full bg-brand-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-40 -left-24 h-[28rem] w-[28rem] rounded-full bg-gold-500/10 blur-3xl" />
        <div className="container-page relative grid gap-12 py-16 sm:py-24 lg:grid-cols-[1.1fr_0.9fr] lg:items-center lg:py-28">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-xs font-bold uppercase tracking-[0.16em] text-brand-200 ring-1 ring-white/15">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> AI-powered local commerce
            </span>
            <h1 className="mt-6 max-w-3xl text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl lg:text-6xl">
              One Marketplace.
              <span className="block bg-gradient-to-r from-brand-300 via-emerald-200 to-gold-400 bg-clip-text text-transparent">
                Every Local Business.
              </span>
            </h1>
            <p className="mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
              Discover nearby shops, compare real catalogue prices, place orders and track
              deliveries — all in one polished marketplace built around your neighbourhood.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/products" className="btn bg-brand-500 px-5 py-3 text-white hover:bg-brand-400">
                Explore products <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link to="/stores" className="btn border border-white/20 bg-white/5 px-5 py-3 text-white hover:bg-white/10">
                <MapPin className="h-4 w-4" aria-hidden="true" /> Find shops near you
              </Link>
            </div>
            <div className="mt-10 flex flex-wrap gap-x-8 gap-y-4 text-sm text-slate-300">
              <span className="inline-flex items-center gap-2"><BadgeCheck className="h-4 w-4 text-brand-300" /> Verified shops</span>
              <span className="inline-flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-brand-300" /> Secure accounts</span>
              <span className="inline-flex items-center gap-2"><PackageSearch className="h-4 w-4 text-brand-300" /> Live inventory</span>
            </div>
          </div>

          <div className="rounded-3xl border border-white/10 bg-white/[0.06] p-6 backdrop-blur-sm sm:p-8">
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm font-bold text-white">Marketplace pulse</p>
                <p className="mt-1 text-xs text-slate-400">Read directly from the live API</p>
              </div>
              <span className={`chip ${health.data ? "bg-brand-400/15 text-brand-200 ring-1 ring-brand-300/30" : "bg-white/10 text-slate-300"}`}>
                {health.loading ? "Checking" : health.error ? "Offline" : "Connected"}
              </span>
            </div>
            <div className="mt-6 grid grid-cols-3 gap-3">
              <div className="rounded-2xl bg-white/[0.06] p-4">
                <p className="text-2xl font-extrabold text-white">{categoryCount ?? "—"}</p>
                <p className="mt-1 text-[11px] text-slate-400">Categories</p>
              </div>
              <div className="rounded-2xl bg-white/[0.06] p-4">
                <p className="text-2xl font-extrabold text-white">{productCount ?? "—"}</p>
                <p className="mt-1 text-[11px] text-slate-400">Products</p>
              </div>
              <div className="rounded-2xl bg-white/[0.06] p-4">
                <p className="text-2xl font-extrabold text-white">{storeCount ?? "—"}</p>
                <p className="mt-1 text-[11px] text-slate-400">Shops</p>
              </div>
            </div>
            <div className="mt-6 space-y-3 text-sm">
              <div className="flex items-center gap-3 rounded-xl bg-white/[0.04] p-3">
                <StoreIcon className="h-5 w-5 text-gold-400" aria-hidden="true" />
                <span className="text-slate-300">Independent shops, one seamless checkout experience.</span>
              </div>
              <div className="flex items-center gap-3 rounded-xl bg-white/[0.04] p-3">
                <PackageSearch className="h-5 w-5 text-brand-300" aria-hidden="true" />
                <span className="text-slate-300">Real stock, real prices and real order tracking.</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="container-page py-16 sm:py-20">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-600">Browse by category</p>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-ink">
              {categoryCount ? `${categoryCount} ways to shop locally` : "Ways to shop locally"}
            </h2>
          </div>
          <Link to="/categories" className="btn-secondary">View all categories <ArrowRight className="h-4 w-4" /></Link>
        </div>
        {categories.loading && <LoadingState label="Loading categories" />}
        {categories.error && <ErrorState message={categories.error} onRetry={categories.reload} />}
        {!categories.loading && !categories.error && !categories.data?.length && (
          <EmptyState title="No active categories yet" description="Categories appear here once an administrator activates them." />
        )}
        {categories.data && categories.data.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {categories.data.map((category, index) => {
              const Icon = categoryIcon(category.icon);
              const image = categoryImage(category.slug);
              return (
                <Link
                  key={category.id}
                  to={`/stores?category=${category.id}`}
                  className="card group overflow-hidden transition hover:-translate-y-1 hover:shadow-lift"
                >
                  <span className="relative block h-24 overflow-hidden bg-brand-50">
                    <LocalImage
                      src={image}
                      alt={`Representative ${category.name} category image`}
                      compact
                      className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                    />
                    <span className={`absolute bottom-2 left-2 grid h-9 w-9 place-items-center rounded-lg bg-white/95 ring-1 ${categoryTint(index)}`}>
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                  </span>
                  <span className="block p-5">
                    <span className="block font-bold text-ink group-hover:text-brand-700">{category.name}</span>
                    <span className="mt-1.5 line-clamp-2 block text-sm text-slate-500">{category.description || "Explore shops in this category."}</span>
                    <span className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-brand-700">
                      Explore shops <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" />
                    </span>
                  </span>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      <section className="border-y border-line bg-white">
        <div className="container-page py-16 sm:py-20">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-600">Featured from the catalogue</p>
              <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-ink">Real products with bundled images</h2>
              <p className="mt-2 text-sm text-slate-500">Selected from the current catalogue; no unrelated or fabricated product photos are used.</p>
            </div>
            <Link to="/products" className="btn-secondary">Browse all products <ArrowRight className="h-4 w-4" /></Link>
          </div>
          {featuredProducts.loading && <LoadingState label="Loading featured products" />}
          {featuredProducts.error && <ErrorState message={featuredProducts.error} onRetry={featuredProducts.reload} />}
          {!featuredProducts.loading && !featuredProducts.error && featured.length === 0 && (
            <EmptyState title="No pictured products yet" description="Featured products need a bundled image from the shop catalogue." />
          )}
          {featured.length > 0 && (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {featured.map((product) => <ProductCard key={product.id} product={product} />)}
            </div>
          )}
        </div>
      </section>

      <section className="container-page py-16 sm:py-20">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-600">New arrivals</p>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-ink">Recently added catalogue items</h2>
            <p className="mt-2 text-sm text-slate-500">Sorted by the backend creation timestamp and limited to items with bundled images.</p>
          </div>
          <Link to="/products?sort=created_at&order=desc" className="btn-secondary">See all new items <ArrowRight className="h-4 w-4" /></Link>
        </div>
        {newArrivals.loading && <LoadingState label="Loading new arrivals" />}
        {newArrivals.error && <ErrorState message={newArrivals.error} onRetry={newArrivals.reload} />}
        {!newArrivals.loading && !newArrivals.error && arrivals.length === 0 && (
          <EmptyState title="No new pictured products yet" description="Recently added items appear here once they have a bundled image." />
        )}
        {arrivals.length > 0 && (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {arrivals.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        )}
      </section>

      <section className="border-y border-line bg-white">
        <div className="container-page py-16 sm:py-20">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-600">Nearby shops · approximate demo area</p>
              <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-ink">Shops near Pune centre</h2>
              <p className="mt-2 text-sm text-slate-500">
                Ordered by distance from {DEMO_ORIGIN.label}. Open the shop directory to search from your own location.
              </p>
            </div>
            <Link to="/stores" className="btn-secondary">Shop directory <ArrowRight className="h-4 w-4" /></Link>
          </div>
          {stores.loading && <LoadingState label="Loading nearby shops" />}
          {stores.error && <ErrorState message={stores.error} onRetry={stores.reload} />}
          {!stores.loading && !stores.error && !stores.data?.data.length && (
            <EmptyState title="No nearby shops found" description="Approved shops with saved coordinates will appear here." />
          )}
          {stores.data && stores.data.data.length > 0 && (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {stores.data.data.map((store) => <StoreCard key={store.id} store={store} />)}
            </div>
          )}
        </div>
      </section>

      <section className="container-page pb-20">
        <div className="mt-16 overflow-hidden rounded-3xl bg-brand-800 px-6 py-12 text-center text-white sm:px-12 sm:py-16">
          <h2 className="text-3xl font-extrabold sm:text-4xl">Ready to shop closer to home?</h2>
          <p className="mx-auto mt-3 max-w-2xl text-brand-100">
            Join BAZAAR AI to save products, manage addresses, place orders and review recorded delivery status and events.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Link to="/register" className="btn bg-white text-brand-800 hover:bg-brand-50">Create your account</Link>
            <Link to="/products" className="btn border border-white/30 text-white hover:bg-white/10">Start browsing</Link>
          </div>
        </div>
        <p className="mt-6 text-center text-xs text-slate-400">
          All prices are shown in Indian rupees and come from live shop catalogues.
        </p>
      </section>
    </div>
  );
}
