/** Location helpers for the shop directory. Coordinates are used only in the
 * current URL for the session; they are never persisted by BAZAAR AI. */

export interface LatLng {
  latitude: number;
  longitude: number;
}

export interface NearbyCandidate extends LatLng {
  distance_km?: number | null;
}

export interface ManualLocationPreset extends LatLng {
  id: string;
  label: string;
}

/** Rounded locality points for the Pune demo. These are approximate, not
 * verified premises coordinates or stored customer locations. */
export const MANUAL_LOCATION_PRESETS: ManualLocationPreset[] = [
  { id: "pune", label: "Pune centre (approximate demo location)", latitude: 18.52, longitude: 73.856 },
  { id: "fatima-nagar", label: "Fatima Nagar (approximate demo location)", latitude: 18.484, longitude: 73.927 },
  { id: "shewalwadi", label: "Shewalwadi (approximate demo location)", latitude: 18.466, longitude: 73.824 },
  { id: "fc-road", label: "FC Road (approximate demo location)", latitude: 18.523, longitude: 73.842 },
  { id: "viman-nagar", label: "Viman Nagar (approximate demo location)", latitude: 18.548, longitude: 73.909 },
];

export function haversineDistanceKm(from: LatLng, to: LatLng): number {
  const radiusKm = 6371;
  const toRadians = (value: number) => (value * Math.PI) / 180;
  const lat1 = toRadians(from.latitude);
  const lat2 = toRadians(to.latitude);
  const deltaLat = toRadians(to.latitude - from.latitude);
  const deltaLng = toRadians(to.longitude - from.longitude);
  const a =
    Math.sin(deltaLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(deltaLng / 2) ** 2;
  return 2 * radiusKm * Math.asin(Math.sqrt(Math.min(1, a)));
}

/** Filter and sort shops by distance. The backend performs the same check;
 * this pure helper is used for tests and local display consistency. */
export function sortNearbyStores<T extends NearbyCandidate>(
  stores: T[],
  origin: LatLng,
  radiusKm: number,
): T[] {
  return stores
    .filter((store) => Number.isFinite(store.latitude) && Number.isFinite(store.longitude))
    .map((store) => ({
      store,
      distanceKm: haversineDistanceKm(origin, store),
    }))
    .filter((row) => row.distanceKm <= radiusKm)
    .sort((left, right) => left.distanceKm - right.distanceKm)
    .map((row) => ({ ...row.store, distance_km: Number(row.distanceKm.toFixed(2)) }));
}

export function parseManualLocation(value: string): LatLng | null {
  const [latitude, longitude] = value.split(",").map((part) => Number(part.trim()));
  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    latitude < -90 ||
    latitude > 90 ||
    longitude < -180 ||
    longitude > 180
  ) {
    return null;
  }
  return { latitude, longitude };
}

export function locationErrorMessage(error?: { code?: number } | null): string {
  if (error?.code === 1) {
    return "Location permission was denied. You can still browse all shops or choose an approximate demo location.";
  }
  if (error?.code === 2) {
    return "Your location is unavailable right now. You can browse all shops or choose an approximate demo location.";
  }
  if (error?.code === 3) {
    return "Location lookup timed out. You can browse all shops or choose an approximate demo location.";
  }
  return "Location is unavailable. You can browse all shops or choose an approximate demo location.";
}
