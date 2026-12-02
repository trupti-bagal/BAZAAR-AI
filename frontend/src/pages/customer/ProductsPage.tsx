import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Filter, Search, SlidersHorizontal } from "lucide-react";
import { EmptyState, ErrorState, LoadingState, PageHeader, Pagination, Select, TextInput } from "../../components/ui";
import { ProductCard } from "../../components/ProductCard";
import { useAllResource } from "../../hooks/useAllResource";
import { useResource } from "../../hooks/useResource";
import { catalogueQuery } from "../../lib/customerExperience";
import type { Paginated, PaginationMeta, Product } from "../../types/api";

const PAGE_SIZE = 12;

export function ProductsPage() {
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? params.get("q") ?? "";
  const category = params.get("category") ?? "";
  const minPrice = params.get("min") ?? "";
  const maxPrice = params.get("max") ?? "";
  const sortBy = params.get("sort") ?? "name";
  const sortOrder = params.get("order") ?? "asc";
  const availableOnly = params.get("available") === "true";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  const catalogue = useAllResource<Product>("/products");
  const products = useResource<Paginated<Product>>(
    `/products${catalogueQuery({
      search,
      category,
      minPrice,
      maxPrice,
      sortBy,
      sortOrder,
      availableOnly,
      page,
      pageSize: PAGE_SIZE,
    })}`,
  );

  const loading = catalogue.loading || products.loading;
  const error = catalogue.error || products.error;
  const [searchInput, setSearchInput] = useState(search);

  // The category dropdown must use the fine-grained product labels returned by
  // /api/products, not the broad shop categories from /api/categories.
  const productCategories = useMemo(
    () =>
      Array.from(
        new Set(
          (catalogue.data ?? [])
            .map((item) => item.category_name?.trim())
            .filter((value): value is string => Boolean(value)),
        ),
      ).sort((a, b) => a.localeCompare(b)),
    [catalogue.data],
  );
  const meta: PaginationMeta = products.data?.meta ?? {
    page,
    page_size: PAGE_SIZE,
    total: 0,
    total_pages: 1,
    has_next: false,
    has_prev: false,
  };
  const pageItems = products.data?.data ?? [];

  function reload() {
    void catalogue.reload();
    void products.reload();
  }

  function update(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  useEffect(() => setSearchInput(search), [search]);

  useEffect(() => {
    if (searchInput === search) return;
    const timer = window.setTimeout(() => update("search", searchInput), 250);
    return () => window.clearTimeout(timer);
    // update() is intentionally excluded: it reads the latest params at fire time.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchInput, search]);

  function toggleAvailable() {
    update("available", availableOnly ? "" : "true");
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Product discovery"
        title={search ? `Results for “${search}”` : "Explore the marketplace"}
        description="Browse real catalogue items from verified local shops. Filter by product category, price and availability."
      />

      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <aside className="card h-fit p-5 lg:sticky lg:top-24" aria-label="Product filters">
          <div className="mb-5 flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-brand-700" aria-hidden="true" />
            <h2 className="font-bold text-ink">Filters</h2>
          </div>
          <div className="space-y-5">
            <div>
              <label className="label-base" htmlFor="product-search">Search</label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
                <TextInput id="product-search" value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="Name, brand, SKU…" className="pl-9" />
              </div>
            </div>
            <div>
              <label className="label-base" htmlFor="product-category">Category</label>
              <Select id="product-category" value={category} onChange={(event) => update("category", event.target.value)}>
                <option value="">All product categories</option>
                {productCategories.map((name) => <option key={name} value={name}>{name}</option>)}
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label-base" htmlFor="min-price">Min ₹</label>
                <TextInput id="min-price" type="number" min="0" value={minPrice} onChange={(event) => update("min", event.target.value)} placeholder="0" />
              </div>
              <div>
                <label className="label-base" htmlFor="max-price">Max ₹</label>
                <TextInput id="max-price" type="number" min="0" value={maxPrice} onChange={(event) => update("max", event.target.value)} placeholder="Any" />
              </div>
            </div>
            <div>
              <label className="label-base" htmlFor="product-sort">Sort by</label>
              <Select id="product-sort" value={sortBy} onChange={(event) => update("sort", event.target.value)}>
                <option value="name">Name</option>
                <option value="price">Price</option>
                <option value="stock_quantity">Stock</option>
                <option value="created_at">Newest</option>
              </Select>
            </div>
            <div>
              <label className="label-base" htmlFor="sort-order">Order</label>
              <Select id="sort-order" value={sortOrder} onChange={(event) => update("order", event.target.value)}>
                <option value="asc">Ascending</option>
                <option value="desc">Descending</option>
              </Select>
            </div>
            <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-line p-3 text-sm font-medium text-ink">
              <input type="checkbox" checked={availableOnly} onChange={toggleAvailable} className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-500" />
              In stock only
            </label>
            <button type="button" className="btn-secondary w-full" onClick={() => setParams(new URLSearchParams())}>
              <Filter className="h-4 w-4" aria-hidden="true" /> Clear filters
            </button>
          </div>
        </aside>

        <section aria-live="polite">
          <div className="mb-5 flex items-center justify-between gap-3">
            <p className="text-sm text-slate-500">
              {loading ? "Loading products…" : `${meta.total} products found`}
            </p>
            <span className="hidden text-xs text-slate-400 sm:block">Page {meta.page} of {meta.total_pages}</span>
          </div>
          {loading && <LoadingState label="Loading products" />}
          {error && <ErrorState message={error} onRetry={reload} />}
          {!loading && !error && !pageItems.length && (
            <EmptyState
              title="No products match these filters"
              description="Try widening your search or clearing a filter."
              action={<button type="button" className="btn-primary mt-2" onClick={() => setParams(new URLSearchParams())}>Clear filters</button>}
            />
          )}
          {!loading && !error && pageItems.length > 0 && (
            <>
              <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                {pageItems.map((product) => <ProductCard key={product.id} product={product} />)}
              </div>
              <Pagination meta={meta} onChange={(next) => update("page", String(next))} />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
