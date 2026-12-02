import type { ReactNode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider, homeForRole } from "../src/lib/auth";
import { adminNav, shopNav } from "../src/lib/dashboardNav";
import {
  haversineDistanceKm,
  locationErrorMessage,
  MANUAL_LOCATION_PRESETS,
  parseManualLocation,
  sortNearbyStores,
} from "../src/lib/location";
import {
  DEMO_ACCOUNTS,
  DEMO_LOGIN_PASSWORD,
  LoginPage,
} from "../src/pages/AuthPages";
import { StoresPage } from "../src/pages/customer/StoresPage";

interface MockCall {
  url: string;
  init?: RequestInit;
}

interface MockResponse {
  ok: boolean;
  status: number;
  json: () => Promise<unknown>;
  text: () => Promise<string>;
}

const TOKEN_KEY = "bazaar_ai_token";
const CREATED_AT = "2026-01-01T00:00:00Z";

const category = {
  id: 1,
  name: "Restaurants",
  slug: "restaurants",
  icon: "utensils",
  is_active: true,
};

const store = {
  id: 1,
  shopkeeper_id: 1,
  category_id: 1,
  name: "Burger King",
  description: "DEMO DATA — sample listing, approximate demo location",
  address: "Approximate demo location: Fatima Nagar, Pune",
  city: "Pune",
  state: "Maharashtra",
  pincode: "411001",
  phone: "+91 90000 10002",
  email: null,
  banner_url: null,
  logo_url: null,
  opens_at: "10:00 AM",
  closes_at: "09:30 PM",
  delivery_enabled: true,
  pickup_enabled: true,
  min_order_amount: 0,
  delivery_fee: 25,
  latitude: 18.484,
  longitude: 73.927,
  rating: null,
  is_verified: true,
  verification_status: "approved",
  created_at: CREATED_AT,
  updated_at: null,
  category_name: "Restaurants",
  category_icon: "utensils",
  distance_km: 8.9,
};

function response(body: unknown, status = 200): MockResponse {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => (body === undefined ? "" : JSON.stringify(body)),
  };
}

function paginated<T>(data: T[]) {
  return {
    success: true,
    data,
    meta: {
      page: 1,
      page_size: 12,
      total: data.length,
      total_pages: 1,
      has_next: false,
      has_prev: false,
    },
    message: null,
  };
}

function mockApi(
  handler: (call: MockCall) => MockResponse | undefined,
  calls: MockCall[] = [],
): MockCall[] {
  vi.mocked(fetch).mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : String(input);
    const call = { url, init };
    calls.push(call);
    const result = handler(call);
    if (!result) throw new Error(`Unexpected fetch call in Stage 4 test: ${url}`);
    return Promise.resolve(result as Response);
  });
  return calls;
}

function bodyOf(call: MockCall | undefined): Record<string, unknown> {
  return call?.init?.body ? JSON.parse(String(call.init.body)) : {};
}

function methodOf(call: MockCall | undefined): string {
  return call?.init?.method ?? "GET";
}

function mockStoresApi(calls: MockCall[] = []): MockCall[] {
  return mockApi((call) => {
    if (call.url.startsWith("/api/categories")) return response([category]);
    if (call.url.startsWith("/api/stores")) return response(paginated([store]));
    return undefined;
  }, calls);
}

let restoreGeolocation: (() => void) | null = null;

afterEach(() => {
  restoreGeolocation?.();
  restoreGeolocation = null;
});

function stubGeolocation(
  getCurrentPosition: Geolocation["getCurrentPosition"],
): void {
  const original = Object.getOwnPropertyDescriptor(navigator, "geolocation");
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { getCurrentPosition },
  });
  restoreGeolocation = () => {
    if (original) {
      Object.defineProperty(navigator, "geolocation", original);
    } else {
      Reflect.deleteProperty(navigator, "geolocation");
    }
  };
}

function renderStores(route = "/stores") {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <StoresPage />
    </MemoryRouter>,
  );
}

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={["/login"]}>
      <Routes>
        <Route
          path="/login"
          element={
            <AuthProvider>
              <LoginPage />
            </AuthProvider>
          }
        />
        <Route path="/products" element={<div>Customer home</div>} />
        <Route path="/shop/dashboard" element={<div>Shop owner home</div>} />
        <Route path="/admin/dashboard" element={<div>Admin home</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Stage 4 location helpers", () => {
  it("calculates haversine distances, sorts nearest first and filters by radius", () => {
    const origin = { latitude: 18.52, longitude: 73.856 };
    expect(haversineDistanceKm(origin, origin)).toBeCloseTo(0, 6);
    expect(
      haversineDistanceKm(origin, { latitude: 19.52, longitude: 73.856 }),
    ).toBeCloseTo(111.19, 1);
    expect(
      haversineDistanceKm(origin, { latitude: 18.523, longitude: 73.842 }),
    ).toBeCloseTo(
      haversineDistanceKm(
        { latitude: 18.523, longitude: 73.842 },
        origin,
      ),
      6,
    );

    const candidates = [
      { id: "far", latitude: 19.52, longitude: 73.856 },
      { id: "middle", latitude: 18.53, longitude: 73.856 },
      { id: "near", latitude: 18.52, longitude: 73.846 },
    ];
    const sorted = sortNearbyStores(candidates, origin, 10);
    expect(sorted.map((item) => item.id)).toEqual(["near", "middle"]);
    expect(sorted.every((item) => (item.distance_km ?? 0) <= 10)).toBe(true);
  });

  it("validates manual demo coordinates and maps geolocation errors", () => {
    expect(parseManualLocation("18.52, 73.856")).toEqual({
      latitude: 18.52,
      longitude: 73.856,
    });
    expect(parseManualLocation("abc,73")).toBeNull();
    expect(parseManualLocation("100,73")).toBeNull();
    expect(locationErrorMessage({ code: 1 })).toMatch(/permission was denied/i);
    expect(locationErrorMessage({ code: 2 })).toMatch(/unavailable/i);
    expect(locationErrorMessage({ code: 3 })).toMatch(/timed out/i);
    expect(locationErrorMessage()).toMatch(/unavailable/i);
    expect(
      MANUAL_LOCATION_PRESETS.every((preset) => preset.label.includes("approximate")),
    ).toBe(true);
  });
});

describe("Stage 4 shop directory location flow", () => {
  it("does not request coordinates until the user grants browser location", async () => {
    const calls = mockStoresApi();
    const getCurrentPosition = vi.fn();
    stubGeolocation(getCurrentPosition);

    renderStores();

    await waitFor(() =>
      expect(calls.some((call) => call.url.startsWith("/api/stores"))).toBe(true),
    );
    expect(getCurrentPosition).not.toHaveBeenCalled();
    expect(calls.some((call) => /[?&]latitude=/.test(call.url))).toBe(false);
    expect(localStorage.length).toBe(0);
  });

  it("uses granted coordinates for this view only and never stores them", async () => {
    const calls = mockStoresApi();
    stubGeolocation((success) =>
      success({
        coords: { latitude: 18.523, longitude: 73.842 },
      } as GeolocationPosition),
    );

    renderStores();
    await waitFor(() =>
      expect(calls.some((call) => call.url.startsWith("/api/stores"))).toBe(true),
    );

    await userEvent.click(screen.getByRole("button", { name: /use my location/i }));

    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.url.includes("latitude=18.523") &&
            call.url.includes("longitude=73.842") &&
            call.url.includes("radius_km=50"),
        ),
      ).toBe(true),
    );
    expect(
      screen.getByText(/does not store it/i),
    ).toBeInTheDocument();
    expect(localStorage.length).toBe(0);
  });

  it("shows a clear error and keeps browsing when permission is denied", async () => {
    const calls = mockStoresApi();
    stubGeolocation((_success, error) =>
      error({ code: 1 } as GeolocationPositionError),
    );

    renderStores();
    await waitFor(() =>
      expect(calls.some((call) => call.url.startsWith("/api/stores"))).toBe(true),
    );

    await userEvent.click(screen.getByRole("button", { name: /use my location/i }));

    expect(
      await screen.findByText(/location permission was denied/i),
    ).toBeInTheDocument();
    expect(calls.some((call) => /[?&]latitude=/.test(call.url))).toBe(false);
  });

  it("falls back to an approximate demo location when geolocation is unavailable", async () => {
    const calls = mockStoresApi();
    stubGeolocation((_success, error) =>
      error({ code: 2 } as GeolocationPositionError),
    );

    renderStores();
    await waitFor(() =>
      expect(calls.some((call) => call.url.startsWith("/api/stores"))).toBe(true),
    );

    await userEvent.click(screen.getByRole("button", { name: /use my location/i }));
    expect(await screen.findByText(/location is unavailable/i)).toBeInTheDocument();

    await userEvent.selectOptions(
      screen.getByLabelText(/manual location/i),
      "18.523,73.842",
    );

    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.url.includes("latitude=18.523") && call.url.includes("longitude=73.842"),
        ),
      ).toBe(true),
    );
    expect(screen.getByText(/using an approximate demo location/i)).toBeInTheDocument();
    expect(localStorage.length).toBe(0);
  });

  it("updates nearby results when the manual location changes", async () => {
    const calls = mockStoresApi();
    renderStores();
    await waitFor(() =>
      expect(calls.some((call) => call.url.startsWith("/api/stores"))).toBe(true),
    );

    await userEvent.selectOptions(
      screen.getByLabelText(/manual location/i),
      "18.548,73.909",
    );

    await waitFor(() =>
      expect(
        calls.some(
          (call) => call.url.includes("latitude=18.548") && call.url.includes("longitude=73.909"),
        ),
      ).toBe(true),
    );

    await userEvent.selectOptions(screen.getByLabelText(/radius \(km\)/i), "5");

    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.url.includes("latitude=18.548") && call.url.includes("radius_km=5"),
        ),
      ).toBe(true),
    );
  });
});

describe("Stage 4 demo login and dashboard routing", () => {
  it.each(DEMO_ACCOUNTS)(
    "signs in as $label and routes to the correct dashboard",
    async (account) => {
      const calls = mockApi((call) => {
        if (call.url === "/api/auth/login" && methodOf(call) === "POST") {
          const role =
            account.id === "customer"
              ? "customer"
              : account.id === "shopkeeper"
                ? "shopkeeper"
                : "admin";
          return response({
            access_token: "demo-token",
            token_type: "bearer",
            user: {
              id: 1,
              email: account.email,
              full_name: account.label,
              role,
              phone: null,
              is_active: true,
              created_at: CREATED_AT,
            },
          });
        }
        return undefined;
      });

      renderLogin();
      await userEvent.click(
        screen.getByRole("button", { name: `Sign in as ${account.label}` }),
      );

      const markers: Record<string, string> = {
        customer: "Customer home",
        shopkeeper: "Shop owner home",
        admin: "Admin home",
      };
      expect(await screen.findByText(markers[account.id])).toBeInTheDocument();
      expect(bodyOf(calls.find((call) => call.url === "/api/auth/login"))).toEqual({
        email: account.email,
        password: DEMO_LOGIN_PASSWORD,
      });
      expect(localStorage.getItem(TOKEN_KEY)).toBe("demo-token");
    },
  );

  it("keeps dashboard navigation scoped to the signed-in role", () => {
    expect(homeForRole("customer")).toBe("/products");
    expect(homeForRole("shopkeeper")).toBe("/shop/dashboard");
    expect(homeForRole("admin")).toBe("/admin/dashboard");

    expect(shopNav.map((item) => item.to)).toContain("/shop/dashboard");
    expect(shopNav.map((item) => item.to)).toContain("/shop/products");
    expect(shopNav.every((item) => item.to.startsWith("/shop/"))).toBe(true);

    expect(adminNav.map((item) => item.to)).toContain("/admin/dashboard");
    expect(adminNav.map((item) => item.to)).toContain("/admin/users");
    expect(adminNav.map((item) => item.to)).toContain("/admin/shops");
    expect(adminNav.every((item) => item.to.startsWith("/admin/"))).toBe(true);
  });
});
