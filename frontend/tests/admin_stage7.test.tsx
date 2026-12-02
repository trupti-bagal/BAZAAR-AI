import type { ReactNode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../src/lib/auth";
import { adminNav } from "../src/lib/dashboardNav";
import { AdminAnalyticsPage } from "../src/pages/admin/AdminAnalyticsPage";
import { AdminShopsPage } from "../src/pages/admin/AdminShopsPage";
import { AdminShopDetailPage } from "../src/pages/admin/AdminShopDetailPage";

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

const adminUser = {
  id: 1,
  email: "admin@example.test",
  full_name: "Platform Admin",
  role: "admin",
  phone: null,
  is_active: true,
  created_at: CREATED_AT,
};

const approvedShop = {
  id: 7,
  shopkeeper_id: 3,
  category_id: 1,
  name: "Croma Test Shop",
  description: null,
  address: "Test Address 7",
  city: "Pune",
  state: "Maharashtra",
  pincode: "411007",
  phone: "+91 90000 77777",
  email: null,
  banner_url: null,
  logo_url: null,
  opens_at: "09:00 AM",
  closes_at: "09:00 PM",
  delivery_enabled: true,
  pickup_enabled: true,
  min_order_amount: 0,
  delivery_fee: 25,
  latitude: 18.52,
  longitude: 73.856,
  rating: null,
  average_rating: null,
  review_count: 0,
  is_verified: true,
  verification_status: "approved",
  rejection_reason: null,
  created_at: CREATED_AT,
  updated_at: CREATED_AT,
  category_name: "Electronics",
  category_icon: "electronics",
  distance_km: 8.9,
  owner_full_name: "Shop Owner",
  owner_email: "owner@example.test",
  owner_phone: "+91 90000 66666",
  owner_joined_at: CREATED_AT,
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

function mockApi(handler: (call: MockCall) => MockResponse | undefined, calls: MockCall[] = []): MockCall[] {
  vi.mocked(fetch).mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : String(input);
    const call = { url, init };
    calls.push(call);
    const result = handler(call);
    if (!result) throw new Error(`Unexpected fetch call in admin Stage 7 test: ${url}`);
    return Promise.resolve(result as Response);
  });
  return calls;
}

const pendingProduct = {
  id: 55,
  store_id: 7,
  name: "Croma Test Product",
  description: "A pending catalogue item awaiting marketplace approval.",
  sku: "COMA-TEST-1",
  brand: "Croma",
  category_name: "Electronics",
  price: 199,
  compare_at_price: null,
  cost_price: 90,
  stock_quantity: 5,
  low_stock_threshold: 2,
  is_available: true,
  approval_status: "pending",
  approval_rejected_reason: null,
  image_url: null,
  unit: "pcs",
  created_at: CREATED_AT,
  updated_at: CREATED_AT,
  store_name: "Croma Test Shop",
};

function analyticsPayload() {
  return {
    total_stores: 2,
    approved_stores: 1,
    pending_stores: 1,
    rejected_stores: 0,
    suspended_stores: 0,
    total_customers: 5,
    total_shopkeepers: 2,
    total_products: 9,
    active_products: 7,
    inactive_products: 2,
    low_stock_products: 1,
    total_orders: 4,
    total_gmv: 4200,
    cod_order_value: 3000,
    orders_by_status: [{ status: "placed", order_count: 2, revenue: 1200 }],
    most_popular_categories: [{ category_name: "Dairy", units_sold: 12, revenue: 900 }],
    top_performing_shops: [{ store_id: 7, store_name: "Croma Test Shop", total_sales: 1200, order_count: 2 }],
    open_complaints: 1,
    category_distribution: [{ category_id: 1, name: "Electronics", icon: "electronics", store_count: 1 }],
    recent_orders: [
      { id: 1, order_number: "ORD-TEST", customer_name: "Test Customer", store_name: "Croma Test Shop", total_amount: 1200, status: "placed", created_at: CREATED_AT },
    ],
    recent_registrations: [
      { id: 2, full_name: "New Shop Owner", email: "owner2@example.test", role: "shopkeeper", is_active: true, created_at: CREATED_AT },
    ],
  };
}

function renderWithProviders(ui: ReactNode, route = "/admin/analytics") {
  if (localStorage.getItem(TOKEN_KEY)) localStorage.setItem(TOKEN_KEY, "test-token");
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>
        <Routes>
          <Route path="/admin/analytics" element={ui} />
          <Route path="/admin/shops" element={<div>Admin shops page</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("Stage 7 admin management (frontend)", () => {
  beforeEach(() => {
    localStorage.setItem(TOKEN_KEY, "test-token");
  });

  it("exposes the analytics section in the admin navigation", () => {
    expect(adminNav.map((item) => item.to)).toContain("/admin/analytics");
    expect(adminNav.every((item) => item.to.startsWith("/admin/"))).toBe(true);
  });

  it("renders marketplace analytics from the live backend payload", async () => {
    const calls = mockApi((call) => {
      if (call.url === "/api/auth/me") {
        return response(adminUser);
      }
      if (call.url === "/api/analytics/admin") {
        return response(analyticsPayload());
      }
      return undefined;
    });

    renderWithProviders(<AdminAnalyticsPage />);

    expect(await screen.findByText("Marketplace analytics")).toBeInTheDocument();
    expect(await screen.findByText("Gross merchandise value")).toBeInTheDocument();
    expect(screen.getByText("Cash on delivery order value")).toBeInTheDocument();
    expect(screen.getByText("Most popular product categories")).toBeInTheDocument();
    expect(screen.getByText("Top performing shops")).toBeInTheDocument();
    expect(screen.getByText("Recent registrations")).toBeInTheDocument();
    expect(calls.some((call) => call.url === "/api/analytics/admin")).toBe(true);
  });

  it("suspends a shop after confirming the moderation action", async () => {
    const calls = mockApi((call) => {
      if (call.url === "/api/auth/me") {
        return response(adminUser);
      }
      if (call.url.startsWith("/api/stores/admin/all")) {
        return response(paginated([approvedShop]));
      }
      return undefined;
    });

    render(
      <MemoryRouter initialEntries={["/admin/shops"]}>
        <AuthProvider>
          <AdminShopsPage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Croma Test Shop")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Suspend" }));
    expect(await screen.findByTestId("confirm-action")).toBeInTheDocument();

    await userEvent.click(screen.getByTestId("confirm-action"));

    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.url === "/api/stores/admin/7/suspend" && call.init?.method === "POST",
        ),
      ).toBe(true),
    );
    expect(await screen.findByText(/suspended/i)).toBeInTheDocument();
  });

  it("approves a shop product after reviewing the pending catalogue", async () => {
    const calls = mockApi((call) => {
      if (call.url === "/api/auth/me") {
        return response(adminUser);
      }
      if (call.url === "/api/stores/7") {
        return response(approvedShop);
      }
      if (call.url.startsWith("/api/products")) {
        return response(paginated([pendingProduct]));
      }
      return undefined;
    });

    render(
      <MemoryRouter initialEntries={["/admin/shops/7"]}>
        <AuthProvider>
          <Routes>
            <Route path="/admin/shops/:shopId" element={<AdminShopDetailPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    await userEvent.click(await screen.findByRole("tab", { name: "Products" }));
    expect(await screen.findByText("Croma Test Product")).toBeInTheDocument();
    expect(screen.getByText("pending")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /approve/i }));
    expect(await screen.findByTestId("confirm-action")).toBeInTheDocument();

    await userEvent.click(screen.getByTestId("confirm-action"));

    await waitFor(() =>
      expect(
        calls.some(
          (call) =>
            call.url === "/api/products/admin/55/approval" &&
            call.init?.method === "PUT" &&
            JSON.parse(String(call.init.body ?? "{}")).status === "approved",
        ),
      ).toBe(true),
    );
  });
});
