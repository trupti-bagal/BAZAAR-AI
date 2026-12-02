import { useMemo } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Store as StoreIcon, Package } from "lucide-react";
import { LocalImage } from "../../components/LocalImage";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "../../components/ui";
import { useAllResource } from "../../hooks/useAllResource";
import { useResource } from "../../hooks/useResource";
import { categoryIcon, categoryImage, categoryTint } from "../../lib/categoryIcons";
import type { Category, Product, Store } from "../../types/api";

function CategoryTile({
  category,
  index,
  shopCount,
  productCount,
  productCategory,
}: {
  category: Category;
  index: number;
  shopCount: number;
  productCount: number;
  productCategory?: string;
}) {
  const Icon = categoryIcon(category.icon);
  const productLink = productCategory
    ? `/products?category=${encodeURIComponent(productCategory)}`
    : "/products";

  return (
    <article className="card group flex flex-col overflow-hidden transition hover:-translate-y-1 hover:shadow-lift">
      <span className="relative block h-28 overflow-hidden bg-brand-50">
        <LocalImage
          src={categoryImage(category.slug)}
          alt={`Representative ${category.name} category image`}
          compact
          className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
        />
        <span className={`absolute bottom-2 left-2 grid h-10 w-10 place-items-center rounded-xl bg-white/95 ring-1 ${categoryTint(index)}`}>
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
      </span>
      <span className="flex flex-1 flex-col p-6">
        <h2 className="text-lg font-extrabold text-ink">{category.name}</h2>
        <p className="mt-2 flex-1 text-sm leading-relaxed text-slate-500">{category.description || "Browse shops and products in this category."}</p>
        <div className="mt-5 flex items-center gap-4 text-xs font-semibold text-slate-500">
          <span className="inline-flex items-center gap-1.5"><StoreIcon className="h-4 w-4" /> {shopCount} shops</span>
          <span className="inline-flex items-center gap-1.5"><Package className="h-4 w-4" /> {productCount} products</span>
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          <Link to={productLink} className="btn-primary px-3 py-2 text-xs">Products</Link>
          <Link to={`/stores?category=${category.id}`} className="btn-secondary px-3 py-2 text-xs">Shops</Link>
        </div>
        <Link to={productLink} className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-brand-700">
          Explore category <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" aria-hidden="true" />
        </Link>
      </span>
    </article>
  );
}

export function CategoriesPage() {
  const categories = useResource<Category[]>("/categories");
  const stores = useAllResource<Store>("/stores");
  const products = useAllResource<Product>("/products");
  const loading = categories.loading || stores.loading || products.loading;
  const error = categories.error || stores.error || products.error;

  const counts = useMemo(() => {
    const result = new Map<number, { shops: number; products: number; productCategory?: string }>();
    const storeCategory = new Map<number, number>();
    (stores.data ?? []).forEach((store) => {
      storeCategory.set(store.id, store.category_id);
      const current = result.get(store.category_id) ?? { shops: 0, products: 0 };
      current.shops += 1;
      result.set(store.category_id, current);
    });
    (products.data ?? []).forEach((product) => {
      const categoryId = storeCategory.get(product.store_id);
      if (!categoryId) return;
      const current = result.get(categoryId) ?? { shops: 0, products: 0 };
      current.products += 1;
      if (!current.productCategory && product.category_name) current.productCategory = product.category_name;
      result.set(categoryId, current);
    });
    return result;
  }, [stores.data, products.data]);

  function reload() {
    categories.reload();
    stores.reload();
    products.reload();
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Categories"
        title="Shop by category"
        description="Every category is backed by real shops and products from the live marketplace catalogue."
      />
      {loading && <LoadingState label="Loading categories" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && !categories.data?.length && (
        <EmptyState title="No active categories" description="Categories will appear here once an administrator enables them." />
      )}
      {!loading && !error && categories.data && categories.data.length > 0 && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {categories.data.map((category, index) => (
            <CategoryTile
              key={category.id}
              category={category}
              index={index}
              shopCount={counts.get(category.id)?.shops ?? 0}
              productCount={counts.get(category.id)?.products ?? 0}
              productCategory={counts.get(category.id)?.productCategory}
            />
          ))}
        </div>
      )}
    </div>
  );
}
