import { Link } from "react-router-dom";
import { MapPin, Star } from "lucide-react";
import { LocalImage } from "./LocalImage";
import type { Store } from "../types/api";
import { formatCurrency } from "../lib/format";

export function StoreCard({ store }: { store: Store }) {
  return (
    <article className="card group flex h-full flex-col overflow-hidden transition duration-300 hover:-translate-y-1 hover:shadow-lift">
      <Link to={`/stores/${store.id}`} className="relative block h-36 overflow-hidden bg-brand-50">
        <LocalImage
          src={store.banner_url}
          alt={`Representative ${store.category_name || "shop"} category image for ${store.name}`}
          className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
        />
        <span className="absolute bottom-3 left-3 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-bold text-ink shadow-sm">
          {store.category_name || "Local shop"}
        </span>
      </Link>
      <div className="flex flex-1 flex-col p-4">
        <Link to={`/stores/${store.id}`} className="font-bold text-ink hover:text-brand-700">{store.name}</Link>
        <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
          <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          {store.city}, {store.state}
          {store.distance_km !== undefined && store.distance_km !== null && ` · ${store.distance_km.toFixed(1)} km`}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
          <span className="inline-flex items-center gap-1 font-semibold text-amber-600">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
            {store.rating || store.average_rating ? (store.rating ?? store.average_rating)?.toFixed(1) : "New"}
          </span>
          <span className="text-slate-500">Delivery {formatCurrency(store.delivery_fee)}</span>
        </div>
        <p className="mt-3 line-clamp-2 flex-1 text-sm text-slate-500">{store.description || "Explore this shop’s catalogue."}</p>
        <Link to={`/stores/${store.id}`} className="btn-secondary mt-4 w-full py-2 text-xs">View shop</Link>
      </div>
    </article>
  );
}
