import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { LocateFixed, MapPin, Navigation } from "lucide-react";
import {
  EmptyState,
  ErrorState,
  InlineNotice,
  LoadingState,
  PageHeader,
  Pagination,
  Select,
  TextInput,
} from "../../components/ui";
import { StoreCard } from "../../components/StoreCard";
import { useResource } from "../../hooks/useResource";
import { queryString } from "../../lib/api";
import {
  locationErrorMessage,
  MANUAL_LOCATION_PRESETS,
  parseManualLocation,
} from "../../lib/location";
import type { Category, Paginated, Store } from "../../types/api";

interface LocationNotice {
  tone: "info" | "success" | "error";
  message: string;
}

export function StoresPage() {
  const [params, setParams] = useSearchParams();
  const [notice, setNotice] = useState<LocationNotice | null>(null);
  const search = params.get("search") ?? "";
  const category = params.get("category") ?? "";
  const latitude = params.get("lat") ?? "";
  const longitude = params.get("lng") ?? "";
  const radius = params.get("radius") ?? "50";
  const page = Number(params.get("page") ?? "1");
  const categories = useResource<Category[]>("/categories");

  const path = `/stores${queryString({
    page,
    page_size: 12,
    search,
    category_id: category ? Number(category) : null,
    latitude: latitude ? Number(latitude) : null,
    longitude: longitude ? Number(longitude) : null,
    radius_km: latitude && longitude ? Number(radius) : null,
  })}`;
  const stores = useResource<Paginated<Store>>(path);

  function update(key: string, value: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) next.set(key, value);
      else next.delete(key);
      if (key !== "page") next.delete("page");
      return next;
    });
  }

  function applyLocation(nextLatitude: number, nextLongitude: number) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set("lat", String(nextLatitude));
      next.set("lng", String(nextLongitude));
      next.delete("page");
      return next;
    });
  }

  function useMyLocation() {
    if (!navigator.geolocation) {
      setNotice({
        tone: "error",
        message: "Geolocation is not available in this browser. Choose an approximate demo location below.",
      });
      return;
    }
    setNotice(null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        applyLocation(
          Number(position.coords.latitude.toFixed(6)),
          Number(position.coords.longitude.toFixed(6)),
        );
        setNotice({
          tone: "success",
          message: "Using your browser location for this view only. BAZAAR AI does not store it.",
        });
      },
      (error) => setNotice({ tone: "error", message: locationErrorMessage(error) }),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  const manualValue = latitude && longitude ? `${latitude},${longitude}` : "";

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="Shop directory"
        title="Find shops near you"
        description="DEMO DATA: Pune listings use approximate locations, sample prices and illustrative stock. No official partnerships or live inventory are implied."
        actions={<button type="button" className="btn-secondary" onClick={useMyLocation}><LocateFixed className="h-4 w-4" /> Use my location</button>}
      />

      {notice && <div className="mb-6"><InlineNotice tone={notice.tone}>{notice.message}</InlineNotice></div>}

      <div className="card mb-8 grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label className="label-base" htmlFor="shop-search">Search shops</label>
          <TextInput id="shop-search" value={search} onChange={(event) => update("search", event.target.value)} placeholder="Name, city or description" />
        </div>
        <div>
          <label className="label-base" htmlFor="shop-category">Category</label>
          <Select id="shop-category" value={category} onChange={(event) => update("category", event.target.value)}>
            <option value="">All categories</option>
            {categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select>
        </div>
        <div>
          <label className="label-base" htmlFor="shop-radius">Radius (km)</label>
          <Select id="shop-radius" value={radius} onChange={(event) => update("radius", event.target.value)} disabled={!latitude || !longitude}>
            <option value="5">5 km</option>
            <option value="10">10 km</option>
            <option value="25">25 km</option>
            <option value="50">50 km</option>
            <option value="100">100 km</option>
          </Select>
        </div>
        <div>
          <label className="label-base" htmlFor="manual-location">Manual location</label>
          <Select
            id="manual-location"
            value={manualValue}
            onChange={(event) => {
              const point = parseManualLocation(event.target.value);
              if (point) {
                applyLocation(point.latitude, point.longitude);
                setNotice({
                  tone: "info",
                  message: "Using an approximate demo location. Change it any time to compare nearby shops.",
                });
              }
            }}
          >
            <option value="">Choose a demo area…</option>
            {MANUAL_LOCATION_PRESETS.map((preset) => (
              <option key={preset.id} value={`${preset.latitude},${preset.longitude}`}>{preset.label}</option>
            ))}
          </Select>
        </div>
      </div>

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-500">
        <span>{stores.loading ? "Loading shops…" : `${stores.data?.meta.total ?? 0} shops found`}</span>
        {latitude && longitude ? (
          <span className="inline-flex items-center gap-1.5"><Navigation className="h-3.5 w-3.5" /> Showing shops within {radius} km</span>
        ) : (
          <span className="inline-flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5" /> Showing all demo shops</span>
        )}
      </div>
      {stores.loading && <LoadingState label="Loading shops" />}
      {stores.error && <ErrorState message={stores.error} onRetry={stores.reload} />}
      {!stores.loading && !stores.error && !stores.data?.data.length && (
        <EmptyState title="No shops found" description="Try a different search, category, radius or demo location." />
      )}
      {stores.data && stores.data.data.length > 0 && (
        <>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {stores.data.data.map((store) => <StoreCard key={store.id} store={store} />)}
          </div>
          <Pagination meta={stores.data.meta} onChange={(next) => update("page", String(next))} />
        </>
      )}
    </div>
  );
}
