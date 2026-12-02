import { useParams, useSearchParams } from "react-router-dom";
import { Clock, MapPin, Phone, Star } from "lucide-react";
import { ReviewForm } from "../../components/ReviewForm";
import { EmptyState, ErrorState, LoadingState, Pagination, StatusBadge, TextInput } from "../../components/ui";
import { LocalImage } from "../../components/LocalImage";
import { ProductCard } from "../../components/ProductCard";
import { useResource } from "../../hooks/useResource";
import { queryString } from "../../lib/api";
import { formatCurrency, formatDate } from "../../lib/format";
import { storeHoursLabel } from "../../lib/customerExperience";
import type { Paginated, Product, Store, StoreReviewSummary } from "../../types/api";

interface StoreOffer {
  id: number;
  title: string;
  description: string | null;
  discount_percent: number | null;
}

export function StoreDetailPage() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const storeId = Number(id);
  const page = Number(params.get("page") ?? "1");
  const search = params.get("search") ?? "";

  const store = useResource<Store>(storeId ? `/stores/${storeId}` : null);
  const products = useResource<Paginated<Product>>(
    storeId ? `/products${queryString({ store_id: storeId, page, page_size: 12, search })}` : null,
  );
  const reviews = useResource<StoreReviewSummary>(storeId ? `/ai/reviews/${storeId}` : null);
  const offers = useResource<StoreOffer[]>(storeId ? `/offers?store_id=${storeId}` : null);

  if (!storeId) return <ErrorState message="Invalid shop link." />;
  if (store.loading) return <div className="container-page py-12"><LoadingState label="Loading shop" /></div>;
  if (store.error) return <div className="container-page py-12"><ErrorState message={store.error} onRetry={store.reload} /></div>;
  if (!store.data) return <div className="container-page py-12"><EmptyState title="Shop not found" /></div>;

  const detail = store.data;
  const rating = detail.average_rating ?? detail.rating;
  const hours = storeHoursLabel(detail);

  return (
    <div>
      <div className="relative h-52 w-full overflow-hidden bg-brand-100 sm:h-64">
        <LocalImage
          src={detail.banner_url}
          alt={`Representative ${detail.category_name || "shop"} category image for ${detail.name}`}
          className="h-full w-full object-cover"
        />
        <span className="absolute bottom-2 right-3 rounded-full bg-white/90 px-2.5 py-1 text-[10px] font-semibold text-slate-600">
          Representative category image — not a photo of this business
        </span>
      </div>

      <div className="container-page py-10">
        <div className="card -mt-24 relative p-6 sm:p-8">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex gap-4">
              <span className="h-14 w-14 shrink-0 overflow-hidden rounded-2xl bg-brand-50 ring-1 ring-brand-100">
                <LocalImage src={detail.logo_url} alt={`${detail.name} logo`} compact className="h-full w-full object-cover" />
              </span>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">{detail.name}</h1>
                  <StatusBadge value={detail.verification_status} />
                </div>
                <p className="mt-1 text-sm text-slate-500">{detail.category_name || "Local shop"} · {detail.city}, {detail.state}</p>
                <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-slate-600">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-amber-600"><Star className="h-4 w-4 fill-amber-400 text-amber-400" /> {rating ? rating.toFixed(1) : "New"} <span className="font-normal text-slate-400">({detail.review_count ?? 0})</span></span>
                  <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4 text-slate-400" /> {detail.address}</span>
                  {hours && <span className="inline-flex items-center gap-1.5"><Clock className="h-4 w-4 text-slate-400" /> {hours}</span>}
                  <span className="inline-flex items-center gap-1.5"><Phone className="h-4 w-4 text-slate-400" /> {detail.phone}</span>
                </div>
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 px-4 py-3 text-sm">
              <p className="text-slate-500">Delivery fee</p>
              <p className="text-lg font-extrabold text-ink">{formatCurrency(detail.delivery_fee)}</p>
              <p className="mt-1 text-xs text-slate-500">Minimum order {formatCurrency(detail.min_order_amount)}</p>
            </div>
          </div>
          {detail.description && <p className="mt-6 max-w-3xl text-sm leading-relaxed text-slate-600">{detail.description}</p>}
        </div>

        {offers.data && offers.data.length > 0 && (
          <div className="mt-8 flex flex-wrap gap-3">
            {offers.data.map((offer) => (
              <div key={offer.id} className="rounded-xl border border-gold-200 bg-gold-50 px-4 py-3">
                <p className="text-sm font-bold text-gold-800">{offer.title}</p>
                {offer.description && <p className="mt-0.5 text-xs text-gold-700">{offer.description}</p>}
              </div>
            ))}
          </div>
        )}

        <div className="mt-12 grid gap-10 lg:grid-cols-[1fr_320px]">
          <section>
            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-2xl font-extrabold text-ink">Products from this shop</h2>
                <p className="mt-1 text-sm text-slate-500">{products.data?.meta.total ?? 0} items available</p>
              </div>
              <div className="w-full sm:w-64">
                <TextInput value={search} onChange={(event) => { const next = new URLSearchParams(params); if (event.target.value) next.set("search", event.target.value); else next.delete("search"); next.delete("page"); setParams(next); }} placeholder="Search this shop" aria-label="Search products in this shop" />
              </div>
            </div>
            {products.loading && <LoadingState label="Loading products" />}
            {products.error && <ErrorState message={products.error} onRetry={products.reload} />}
            {!products.loading && !products.error && !products.data?.data.length && <EmptyState title="No products found" description="This shop has not published matching products yet." />}
            {products.data && products.data.data.length > 0 && (
              <>
                <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {products.data.data.map((product) => <ProductCard key={product.id} product={{ ...product, store_name: detail.name }} />)}
                </div>
                <Pagination meta={products.data.meta} onChange={(next) => { const nextParams = new URLSearchParams(params); nextParams.set("page", String(next)); setParams(nextParams); }} />
              </>
            )}
          </section>

          <aside>
            <h2 className="text-xl font-extrabold text-ink">Customer reviews</h2>
            <div className="card mt-4 p-5">
              {reviews.loading && <LoadingState label="Loading reviews" />}
              {reviews.error && <p className="text-sm text-slate-500">Reviews are not available for this shop yet.</p>}
              {reviews.data && reviews.data.review_count === 0 && <p className="text-sm text-slate-500">No reviews yet. Be the first to leave one after an order.</p>}
              {reviews.data && reviews.data.review_count > 0 && (
                <>
                  <div className="flex items-end gap-2 border-b border-line pb-4">
                    <span className="text-4xl font-extrabold text-ink">{reviews.data.average_rating?.toFixed(1) ?? "—"}</span>
                    <span className="pb-1 text-sm text-slate-500">out of 5 · {reviews.data.review_count} reviews</span>
                  </div>
                  <div className="mt-4 space-y-4">
                    {reviews.data.reviews.map((review) => (
                      <div key={review.id} className="border-b border-line pb-4 last:border-0 last:pb-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-bold text-ink">{review.customer_name || "Customer"}</span>
                          <span className="text-xs text-slate-400">{formatDate(review.created_at)}</span>
                        </div>
                        <div className="mt-1 text-sm text-amber-600">{"★".repeat(review.rating)}{"☆".repeat(5 - review.rating)}</div>
                        {review.comment && <p className="mt-1 text-sm text-slate-600">{review.comment}</p>}
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
            <div className="card mt-4 p-5">
              <h3 className="font-extrabold text-ink">Leave a review</h3>
              <ReviewForm storeId={storeId} onSubmitted={reviews.reload} />
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}
