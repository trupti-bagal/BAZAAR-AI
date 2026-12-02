import type { ReactNode } from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../src/lib/auth";
import {
  isLocalAssetPath,
  orderUpdateState,
  salesTrendCaption,
  validateInventoryForm,
  validatePriceForm,
  validateProductForm,
} from "../src/lib/shopExperience";
import { OrderDetailPage } from "../src/pages/customer/OrderDetailPage";
import { ShopAnalyticsPage } from "../src/pages/shop/ShopAnalyticsPage";
import { ShopInventoryPage } from "../src/pages/shop/ShopInventoryPage";
import { ShopOrdersPage } from "../src/pages/shop/ShopOrdersPage";
import { ShopPricesPage } from "../src/pages/shop/ShopPricesPage";
import { ShopProductsPage } from "../src/pages/shop/ShopProductsPage";
import { ShopProfilePage } from "../src/pages/shop/ShopProfilePage";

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
const CREATED_AT = "2026-02-01T00:00:00Z";

const shopkeeper = {
  id: 2,
  email: "shop@example.test",
  full_name: "Shop Owner",
  role: "shopkeeper",
  phone: null,
  is_active: true,
  created_at: CREATED_AT,
};

const customer = {
  id: 1,
  email: "buyer@example.test",
  full_name: "Test Buyer",
  role: "customer",
  phone: null,
  is_active: true,
  created_at: CREATED_AT,
};

const store = {
  id: 5,
  shopkeeper_id: 2,
  category_id: 1,
  name: "Test Shop",
  description: "A shop",
  address: "1 Test Street",
  city: "Bengaluru",
  state: "Karnataka",
  pincode: "560001",
  phone: "+91 90000 00000",
  email: null,
  banner_url: null,
  logo_url: null,
  is_verified: true,
  verification_status: "approved",
  rejection_reason: null,
  opens_at: null,
  closes_at: null,
  delivery_enabled: true,
  pickup_enabled: true,
  min_order_amount: 0,
  delivery_fee: 0,
  latitude: 18.5236,
  longitude: 73.8499,
  created_at: CREATED_AT,
  updated_at: null,
  category_name: "Essentials",
  category_icon: "Store",
  distance_km: null,
};

function response(body: unknown, status = 200): MockResponse {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => (body === undefined ? "" : JSON.stringify(body)),
  };
}

function pendingResponse(): MockResponse {
  return { ok: true, status: 200, json: () => new Promise(() => {}), text: async () => "" };
}

function paginated<T>(data: T[], overrides: Record<string, unknown> = {}) {
  return {
    success: true,
    data,
    meta: {
      page: 1,
      page_size: 100,
      total: data.length,
      total_pages: 1,
      has_next: false,
      has_prev: false,
    },
    message: null,
    ...overrides,
  };
}

function product(overrides: Record<string, unknown> = {}) {
  return {
    id: 11,
    store_id: 5,
    name: "Test Product",
    description: "A catalogue product",
    sku: "SKU-11",
    brand: "Test Brand",
    category_name: "Essentials",
    price: 50,
    compare_at_price: null,
    cost_price: null,
    stock_quantity: 2,
    low_stock_threshold: 3,
    is_available: true,
    image_url: "/images/products/test.jpg",
    unit: "pcs",
    created_at: CREATED_AT,
    updated_at: null,
    store_name: "Test Shop",
    ...overrides,
  };
}

function order(overrides: Record<string, unknown> = {}) {
  return {
    id: 7,
    order_number: "ORD-STAGE3",
    customer_id: 1,
    customer_name: "Test Buyer",
    customer_phone: null,
    store_id: 5,
    store_name: "Test Shop",
    store_phone: null,
    store_address: null,
    subtotal: 50,
    delivery_fee: 0,
    discount: 0,
    total_amount: 50,
    status: "placed",
    order_type: "pickup",
    payment_method: "cash_on_delivery",
    payment_status: "pending",
    payment_ref: null,
    delivery_address: null,
    customer_notes: null,
    shopkeeper_notes: null,
    created_at: CREATED_AT,
    updated_at: null,
    items: [
      {
        id: 1,
        product_id: 11,
        product_name: "Test Product",
        unit_price: 50,
        quantity: 1,
        total_price: 50,
        unit: "pcs",
      },
    ],
    ...overrides,
  };
}

function categories() {
  return [
    { id: 1, name: "Essentials", slug: "essentials", icon: "Store", is_active: true },
    { id: 2, name: "Beverages", slug: "beverages", icon: "Cup", is_active: true },
  ];
}

function predictive() {
  return {
    store_id: 5,
    store_name: "Test Shop",
    sales_velocity_score: "Moderate",
    sales_trend: "steady",
    total_active_orders: 1,
    daily_sales_series: [
      { date: "2026-02-02", amount: 50 },
      { date: "2026-02-01", amount: 25 },
    ],
    category_breakdown: [],
    fast_moving_products: [],
    slow_moving_products: [
      {
        id: 12,
        name: "Quiet Product",
        units_sold: 0,
        current_stock: 8,
        recommendation: "Bundle with bestsellers or run a short-term combo offer.",
      },
    ],
    demand_forecast_7d: [
      {
        product_id: 12,
        product_name: "Quiet Product",
        current_stock: 8,
        historical_sold: 0,
        forecast_demand_7d: 2,
        unit: "pcs",
        days_until_stockout: 4,
      },
    ],
    restock_recommendations: [],
    strategic_insights: [],
    forecast_note: "Forecasts are estimates from recorded orders.",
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
    if (!result) throw new Error(`Unexpected fetch call in frontend regression test: ${url}`);
    return Promise.resolve(result as Response);
  });
  return calls;
}

function renderShop(ui: ReactNode, options: { route?: string; routePattern?: string } = {}) {
  localStorage.setItem(TOKEN_KEY, "test-token");
  const content = options.routePattern ? (
    <Routes>
      <Route path={options.routePattern} element={ui} />
    </Routes>
  ) : (
    ui
  );
  return render(
    <MemoryRouter initialEntries={[options.route ?? "/shop/dashboard"]}>
      <AuthProvider>{content}</AuthProvider>
    </MemoryRouter>,
  );
}

function methodOf(call: MockCall | undefined): string {
  return call?.init?.method ?? "GET";
}

function bodyOf(call: MockCall | undefined): Record<string, unknown> {
  return call?.init?.body ? JSON.parse(String(call.init.body)) : {};
}

function defaultHandler({
  user = shopkeeper,
  storeResponse = store,
  orders = [],
  lowStock = [],
  categoryResponse = categories(),
}: {
  user?: typeof shopkeeper | typeof customer;
  storeResponse?: typeof store | null;
  orders?: ReturnType<typeof order>[];
  lowStock?: ReturnType<typeof product>[];
  categoryResponse?: ReturnType<typeof categories>;
} = {}) {
  return ({ url }: MockCall): MockResponse | undefined => {
    if (url.startsWith("/api/auth/me")) return response(user);
    if (url.startsWith("/api/stores/my-store")) return response(storeResponse);
    if (url.startsWith("/api/categories")) return response(categoryResponse);
    if (url.startsWith("/api/products/store/low-stock")) return response(lowStock);
    if (url.startsWith("/api/products")) return response(paginated([]));
    if (url.startsWith("/api/orders/store-orders")) return response(paginated(orders));
    if (url.startsWith("/api/orders/")) return response(order());
    return undefined;
  };
}

// ---------------------------------------------------------------------------
// Pure helper regression tests
// ---------------------------------------------------------------------------

describe("shop owner helpers", () => {
  const validForm = {
    name: "Fresh Milk",
    category_name: "Essentials",
    price: "50",
    compare_at_price: "",
    cost_price: "",
    stock_quantity: "10",
    low_stock_threshold: "2",
    image_url: "/images/products/milk.jpg",
    unit: "L",
  };

  it("validates product forms and blocks submission when categories fail to load", () => {
    expect(validateProductForm(validForm, true)).toEqual({});
    expect(validateProductForm(validForm, false).category_name).toMatch(/load the category list/i);
    expect(validateProductForm({ ...validForm, category_name: "" }, true).category_name).toMatch(/choose a category/i);
    expect(validateProductForm({ ...validForm, image_url: "https://x.test/a.jpg" }, true).image_url).toMatch(/local image path/i);
    expect(validateProductForm({ ...validForm, price: "-1" }, true).price).toMatch(/price/i);
  });

  it("allows only valid status changes and keeps note saves separate", () => {
    const active = orderUpdateState({
      currentStatus: "placed",
      selectedStatus: "confirmed",
      currentNotes: null,
      notes: "Accepted",
    });
    expect(active.canUpdateStatus).toBe(true);
    expect(active.canSaveNote).toBe(true);

    const unchanged = orderUpdateState({
      currentStatus: "placed",
      selectedStatus: "",
      currentNotes: null,
      notes: "",
    });
    expect(unchanged.canUpdateStatus).toBe(false);
    expect(unchanged.canSaveNote).toBe(false);

    const invalid = orderUpdateState({
      currentStatus: "placed",
      selectedStatus: "delivered",
      currentNotes: null,
      notes: "",
    });
    expect(invalid.transitions).not.toContain("delivered");
    expect(invalid.canUpdateStatus).toBe(false);
    expect(invalid.explanation).toMatch(/cannot change status/i);

    const terminal = orderUpdateState({
      currentStatus: "delivered",
      selectedStatus: "delivered",
      currentNotes: "Old note",
      notes: "Old note",
    });
    expect(terminal.terminal).toBe(true);
    expect(terminal.canUpdateStatus).toBe(false);
    expect(terminal.canSaveNote).toBe(false);
    expect(terminal.explanation).toMatch(/cannot be changed/i);
  });

  it("describes the real sales-date window instead of a fixed fourteen days", () => {
    expect(salesTrendCaption(2)).toBe("Daily revenue on the 2 most recent days with recorded sales.");
    expect(salesTrendCaption(0)).toBe("No recorded sales dates yet.");
  });
});

// ---------------------------------------------------------------------------
// Rendered-page regression tests
// ---------------------------------------------------------------------------

describe("shop owner pages", () => {
  it("keeps product form data visible when an API error occurs inside the modal", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (call.url.startsWith("/api/categories")) return response(categories());
      if (call.url.startsWith("/api/products?")) return response(paginated([]));
      if (call.url === "/api/products" && methodOf(call) === "POST") {
        return response({ detail: "Shop rejected this product: price must be positive." }, 400);
      }
      return undefined;
    });

    renderShop(<ShopProductsPage />, { route: "/shop/products" });

    await user.click((await screen.findAllByRole("button", { name: /add product/i }))[0]);
    const dialog = screen.getByRole("dialog");
    await user.type(within(dialog).getByLabelText(/product name/i), "Stage3 Error Product");
    await user.type(within(dialog).getByLabelText(/^Price \(₹\)/), "12");
    await user.selectOptions(within(dialog).getByLabelText(/^category/i), "Essentials");
    await user.click(within(dialog).getByRole("button", { name: /publish product/i }));

    expect(
      await within(dialog).findByText("Shop rejected this product: price must be positive."),
    ).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/product name/i)).toHaveValue("Stage3 Error Product");
    expect(within(dialog).getByLabelText(/^Price \(₹\)/)).toHaveValue(12);
    expect(within(dialog).getByLabelText(/^category/i)).toHaveValue("Essentials");
    expect(dialog).toBeInTheDocument();
    expect(calls.some((call) => call.url === "/api/products" && methodOf(call) === "POST")).toBe(true);
  });

  it("blocks product submission and explains a failed category dropdown", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (call.url.startsWith("/api/categories")) return response({ detail: "Category service unavailable" }, 500);
      if (call.url.startsWith("/api/products")) return response(paginated([]));
      return undefined;
    });

    renderShop(<ShopProductsPage />, { route: "/shop/products" });
    await user.click((await screen.findAllByRole("button", { name: /add product/i }))[0]);

    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByText(/categories could not be loaded/i)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /publish product/i })).toBeDisabled();
    expect(calls.some((call) => call.url === "/api/products" && methodOf(call) === "POST")).toBe(false);
  });

  it("explains an empty category list instead of allowing a blank category", async () => {
    const user = userEvent.setup();
    mockApi(defaultHandler({ categoryResponse: [] }));

    renderShop(<ShopProductsPage />, { route: "/shop/products" });
    await user.click((await screen.findAllByRole("button", { name: /add product/i }))[0]);

    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByText(/no categories are available/i)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /publish product/i })).toBeDisabled();
  });

  it("offers only valid transitions and prevents an unchanged status update", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (urlCall(call, "/api/orders/store-orders")) return response(paginated([order()]));
      if (call.url.startsWith("/api/orders/7/status") && methodOf(call) === "PUT") {
        return response(order({ status: "confirmed", shopkeeper_notes: "Accepted" }));
      }
      return undefined;
    });

    renderShop(<ShopOrdersPage />, { route: "/shop/orders" });
    await user.click(await screen.findByRole("button", { name: "Update status" }));

    const dialog = screen.getByRole("dialog");
    const select = within(dialog).getByLabelText(/new status/i);
    expect(within(select).queryByRole("option", { name: "Delivered" })).not.toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Update status" })).toBeDisabled();
    expect(within(dialog).getByRole("button", { name: "Save note" })).toBeDisabled();

    await user.selectOptions(select, "confirmed");
    await user.type(within(dialog).getByLabelText(/shopkeeper notes/i), "Accepted");
    expect(within(dialog).getByRole("button", { name: "Update status" })).toBeEnabled();
    await user.click(within(dialog).getByRole("button", { name: "Update status" }));

    await waitFor(() => {
      const put = calls.find(
        (call) => call.url === "/api/orders/7/status" && methodOf(call) === "PUT",
      );
      expect(bodyOf(put)).toEqual({ status: "confirmed", shopkeeper_notes: "Accepted" });
    });
  });

  it("explains terminal orders but still allows a shopkeeper note to be saved", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (urlCall(call, "/api/orders/store-orders")) {
        return response(paginated([order({ status: "delivered" })]));
      }
      if (call.url.startsWith("/api/orders/7/status") && methodOf(call) === "PUT") {
        return response(order({ status: "delivered", shopkeeper_notes: "Left at the counter" }));
      }
      return undefined;
    });

    renderShop(<ShopOrdersPage />, { route: "/shop/orders" });
    await user.click(await screen.findByRole("button", { name: "Update status" }));

    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByText(/cannot be changed/i)).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/new status/i)).toBeDisabled();
    expect(within(dialog).getByRole("button", { name: "Update status" })).toBeDisabled();

    await user.type(within(dialog).getByLabelText(/shopkeeper notes/i), "Left at the counter");
    expect(within(dialog).getByRole("button", { name: "Save note" })).toBeEnabled();
    await user.click(within(dialog).getByRole("button", { name: "Save note" }));

    await waitFor(() => {
      const put = calls.find(
        (call) => call.url === "/api/orders/7/status" && methodOf(call) === "PUT",
      );
      expect(bodyOf(put)).toEqual({ status: "delivered", shopkeeper_notes: "Left at the counter" });
    });
  });

  it("shows saved shopkeeper notes in the customer's order details", async () => {
    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(customer);
      if (call.url.startsWith("/api/orders/7/track")) {
        return response({
          success: true,
          data: {
            order_id: 7,
            order_number: "ORD-STAGE3",
            order_status: "confirmed",
            tracker_status: "placed",
            eta_label: null,
            estimated_arrival_at: null,
            events: [],
          },
        });
      }
      if (call.url.startsWith("/api/orders/7")) {
        return response(order({ status: "confirmed", shopkeeper_notes: "Ready for pickup" }));
      }
      return undefined;
    });

    renderShop(<OrderDetailPage />, { route: "/orders/7", routePattern: "/orders/:id" });

    expect(await screen.findByText("Ready for pickup")).toBeInTheDocument();
    expect(screen.getByText(/shop note/i)).toBeInTheDocument();
  });

  it("shows real slow movers and forecast data with an accurate sales caption", async () => {
    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (call.url.startsWith("/api/products")) return response(paginated([]));
      if (call.url.startsWith("/api/orders/store-orders")) return response(paginated([]));
      if (call.url.startsWith("/api/analytics/shopkeeper/customers")) return response([]);
      if (call.url.startsWith("/api/ai/predictive-bi/5")) return response(predictive());
      if (call.url.startsWith("/api/ai/stock-alerts/5")) {
        return response({
          store_id: 5,
          store_name: "Test Shop",
          total_low_stock: 0,
          total_predicted_stockouts: 0,
          notifications: [],
        });
      }
      return undefined;
    });

    renderShop(<ShopAnalyticsPage />, { route: "/shop/analytics" });

    expect(await screen.findByText(/daily revenue on the 2 most recent days with recorded sales/i)).toBeInTheDocument();
    expect(screen.queryByText(/last 14 days/i)).not.toBeInTheDocument();
    expect(screen.getByText("Slow-moving products")).toBeInTheDocument();
    expect(screen.getAllByText("Quiet Product").length).toBeGreaterThan(0);
    expect(screen.getByText("7-day demand forecast")).toBeInTheDocument();
    expect(screen.getByText(/forecasts are estimates from recorded orders/i)).toBeInTheDocument();
    expect(await screen.findByText(/no low-stock alerts right now/i)).toBeInTheDocument();
  });

  it("distinguishes low-stock loading, error and empty states", async () => {
    const user = userEvent.setup();
    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (call.url.startsWith("/api/products/store/low-stock")) return pendingResponse();
      if (call.url.startsWith("/api/products")) return response(paginated([product()]));
      return undefined;
    });

    const { unmount } = renderShop(<ShopInventoryPage />, { route: "/shop/inventory" });
    expect(await screen.findByText(/checking low-stock items/i)).toBeInTheDocument();
    unmount();

    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (call.url.startsWith("/api/products/store/low-stock")) {
        return response({ detail: "Stock service unavailable" }, 500);
      }
      if (call.url.startsWith("/api/products")) return response(paginated([]));
      return undefined;
    });

    renderShop(<ShopInventoryPage />, { route: "/shop/inventory" });
    expect(await screen.findByText(/low-stock items could not be loaded: stock service unavailable/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /try again/i }));
  });

  it("guides shopkeepers without a store on products, inventory and prices", async () => {
    const pages = [
      { page: <ShopProductsPage />, title: "Product management" },
      { page: <ShopInventoryPage />, title: "Inventory management" },
      { page: <ShopPricesPage />, title: "Price management" },
    ];

    for (const { page, title } of pages) {
      mockApi(defaultHandler({ storeResponse: null }));
      const { unmount } = renderShop(page, { route: "/shop/products" });
      expect(await screen.findByText(title)).toBeInTheDocument();
      const cta = await screen.findByRole("link", { name: /set up my shop/i });
      expect(cta).toHaveAttribute("href", "/shop/profile");
      unmount();
    }
  });
});

describe("Stage 5 shop owner regressions", () => {
  it("saves the full profile with coordinates using the authoritative PUT response", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/categories")) return response(categories());
      if (call.url.startsWith("/api/stores/my-store") && methodOf(call) === "GET") {
        return response(store);
      }
      if (call.url.startsWith("/api/stores/my-store") && methodOf(call) === "PUT") {
        return response({ ...store, name: "Renamed Shop", city: "Pune" });
      }
      return undefined;
    });

    renderShop(<ShopProfilePage />, { route: "/shop/profile" });
    const name = await screen.findByLabelText(/shop name/i);
    await user.clear(name);
    await user.type(name, "Renamed Shop");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      const put = calls.find(
        (call) =>
          call.url.startsWith("/api/stores/my-store") && methodOf(call) === "PUT",
      );
      expect(bodyOf(put)).toMatchObject({
        name: "Renamed Shop",
        latitude: 18.5236,
        longitude: 73.8499,
        delivery_enabled: true,
        delivery_fee: 0,
      });
    });
    expect(await screen.findByText(/shop profile updated/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/shop name/i)).toHaveValue("Renamed Shop");
    expect(calls.some((call) => methodOf(call) === "POST")).toBe(false);
  });

  it("blocks invalid profile coordinates and backend failures without a false success", async () => {
    const user = userEvent.setup();
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/categories")) return response(categories());
      if (call.url.startsWith("/api/stores/my-store") && methodOf(call) === "GET") {
        return response(store);
      }
      if (call.url.startsWith("/api/stores/my-store") && methodOf(call) === "PUT") {
        return response({ detail: "Invalid shop profile values." }, 422);
      }
      return undefined;
    });

    renderShop(<ShopProfilePage />, { route: "/shop/profile" });
    await user.clear(await screen.findByLabelText(/latitude/i));
    await user.type(screen.getByLabelText(/latitude/i), "100");
    await user.click(screen.getByRole("button", { name: /save changes/i }));
    expect(await screen.findByText(/latitude must be between -90 and 90/i)).toBeInTheDocument();
    expect(
      calls.some(
        (call) =>
          call.url.startsWith("/api/stores/my-store") && methodOf(call) === "PUT",
      ),
    ).toBe(false);

    await user.clear(screen.getByLabelText(/latitude/i));
    await user.type(screen.getByLabelText(/latitude/i), "18.5236");
    await user.click(screen.getByRole("button", { name: /save changes/i }));
    expect(await screen.findByText(/invalid shop profile values/i)).toBeInTheDocument();
    expect(screen.queryByText(/shop profile updated/i)).not.toBeInTheDocument();
  });

  it("uses an accessible delete confirmation and hides products owned by another store", async () => {
    const user = userEvent.setup();
    const base = defaultHandler();
    const calls = mockApi((call) => {
      if (urlCall(call, "/api/products") && call.url.includes("store_id=5")) {
        return response(
          paginated([
            product(),
            product({ id: 12, name: "Foreign Product", store_id: 99 }),
          ]),
        );
      }
      if (call.url === "/api/products/11" && methodOf(call) === "DELETE") {
        return response({ success: true, data: null });
      }
      return base(call);
    });

    renderShop(<ShopProductsPage />, { route: "/shop/products" });
    expect(await screen.findByText("Test Product")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete foreign product/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /delete test product/i }));
    const dialog = await screen.findByRole("dialog");
    expect(
      calls.filter(
        (call) => call.url === "/api/products/11" && methodOf(call) === "DELETE",
      ),
    ).toHaveLength(0);

    await user.click(within(dialog).getByTestId("confirm-action"));
    await waitFor(() => {
      expect(
        calls.filter(
          (call) => call.url === "/api/products/11" && methodOf(call) === "DELETE",
        ),
      ).toHaveLength(1);
    });
  });

  it("validates price edits against backend rules and accepts only local asset paths", () => {
    expect(validatePriceForm({ price: "", compare_at_price: "", cost_price: "" }).price).toBeDefined();
    expect(
      validatePriceForm({ price: "100", compare_at_price: "90", cost_price: "" })
        .compare_at_price,
    ).toBeDefined();
    expect(
      validatePriceForm({ price: "100", compare_at_price: "120", cost_price: "40" }),
    ).toEqual({});
    expect(isLocalAssetPath("/images/shops/grocery-shop.jpg")).toBe(true);
    expect(isLocalAssetPath("https://example.test/shop.jpg")).toBe(false);
  });

  it("validates inventory edits before sending a stock update", () => {
    expect(
      validateInventoryForm({
        quantity: "-1",
        low_stock_threshold: "3",
        reorder_level: "2",
        unit_cost: "",
      }).quantity,
    ).toBeDefined();
    expect(
      validateInventoryForm({
        quantity: "10",
        low_stock_threshold: "3.5",
        reorder_level: "2",
        unit_cost: "",
      }).low_stock_threshold,
    ).toBeDefined();
    expect(
      validateInventoryForm({
        quantity: "10",
        low_stock_threshold: "3",
        reorder_level: "2",
        unit_cost: "12.5",
      }),
    ).toEqual({});
  });

  it("refreshes the low-stock banner after a stock update", async () => {
    const user = userEvent.setup();
    let lowStockCalls = 0;
    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (urlCall(call, "/api/products/store/low-stock")) {
        lowStockCalls += 1;
        return response(lowStockCalls === 1 ? [product()] : []);
      }
      if (call.url.startsWith("/api/products/11/inventory")) {
        return response({
          id: 1,
          product_id: 11,
          quantity: 2,
          reserved_quantity: 0,
          available_quantity: 2,
          low_stock_threshold: 3,
          reorder_level: 1,
          unit_cost: null,
          updated_at: CREATED_AT,
        });
      }
      if (urlCall(call, "/api/products")) {
        return response(paginated([product({ stock_quantity: 10, low_stock_threshold: 3 })]));
      }
      return undefined;
    });

    renderShop(<ShopInventoryPage />, { route: "/shop/inventory" });
    expect(await screen.findByText(/1 low-stock item/i)).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: /update stock/i }));
    expect(await screen.findByText(/no low-stock items right now/i)).toBeInTheDocument();
    expect(await screen.findByText(/stock updated/i)).toBeInTheDocument();
  });

  it("renders a retry state when the owner's store cannot be loaded for orders", async () => {
    mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) {
        return response({ detail: "Store service unavailable" }, 500);
      }
      return undefined;
    });

    renderShop(<ShopOrdersPage />, { route: "/shop/orders" });
    expect(await screen.findByRole("button", { name: /try again/i })).toBeInTheDocument();
    expect(screen.queryByText(/create your shop first/i)).not.toBeInTheDocument();
  });

  it("clears a shopkeeper note when the owner saves an empty note", async () => {
    const user = userEvent.setup();
    let notes = "Old note";
    const calls = mockApi((call) => {
      if (call.url.startsWith("/api/auth/me")) return response(shopkeeper);
      if (call.url.startsWith("/api/stores/my-store")) return response(store);
      if (urlCall(call, "/api/orders/store-orders")) {
        return response(paginated([order({ shopkeeper_notes: notes })]));
      }
      if (call.url.startsWith("/api/orders/7/status") && methodOf(call) === "PUT") {
        notes = String(bodyOf(call).shopkeeper_notes ?? "");
        return response(order({ shopkeeper_notes: notes }));
      }
      return undefined;
    });

    renderShop(<ShopOrdersPage />, { route: "/shop/orders" });
    await user.click(await screen.findByRole("button", { name: "Update status" }));
    const dialog = screen.getByRole("dialog");
    await user.clear(within(dialog).getByLabelText(/shopkeeper notes/i));
    await user.click(within(dialog).getByRole("button", { name: /save note/i }));

    await waitFor(() => {
      const put = calls.find(
        (call) => call.url === "/api/orders/7/status" && methodOf(call) === "PUT",
      );
      expect(bodyOf(put).shopkeeper_notes).toBe("");
    });
    await waitFor(() => {
      expect(screen.queryByText(/shop note: old note/i)).not.toBeInTheDocument();
    });
  });
});

function urlCall(call: MockCall, prefix: string): boolean {
  return call.url.startsWith(prefix) && methodOf(call) === "GET";
}
