import type { ReactNode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider, useAuth } from "../src/lib/auth";
import { CartProvider } from "../src/lib/cart";
import { WishlistProvider } from "../src/lib/wishlist";
import { ProductCard } from "../src/components/ProductCard";
import { ReviewForm } from "../src/components/ReviewForm";
import { AssistantPage } from "../src/pages/customer/AssistantPage";
import { CartPage } from "../src/pages/customer/CartPage";
import { OrdersPage } from "../src/pages/customer/OrdersPage";
import { ProductDetailPage } from "../src/pages/customer/ProductDetailPage";
import { ProductsPage } from "../src/pages/customer/ProductsPage";
import { ProfilePage } from "../src/pages/customer/ProfilePage";
import { StoreDetailPage } from "../src/pages/customer/StoreDetailPage";
import { WishlistPage } from "../src/pages/customer/WishlistPage";
import {
  assistantStatusView,
  bestComparisonRow,
  cartAvailability,
  catalogueQuery,
  comparisonQueryFromPrompt,
  galleryUrls,
  isComparisonPrompt,
  reviewPayload,
  selectedGalleryUrl,
  shoppingListMatches,
  storeHoursLabel,
  validateReviewInput,
} from "../src/lib/customerExperience";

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

const customer = {
  id: 1,
  email: "customer@example.test",
  full_name: "Old Name",
  role: "customer",
  phone: null,
  is_active: true,
  created_at: CREATED_AT,
};

function response(body: unknown, status = 200): MockResponse {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => (body === undefined ? "" : JSON.stringify(body)),
  };
}

function noContent(): MockResponse {
  return { ok: true, status: 204, json: async () => undefined, text: async () => "" };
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
    store_id: 1,
    name: "Test Milk",
    description: "A catalogue product",
    sku: "SKU-11",
    brand: "Test Brand",
    category_name: "Dairy",
    price: 50,
    compare_at_price: null,
    cost_price: null,
    stock_quantity: 5,
    low_stock_threshold: 1,
    is_available: true,
    image_url: "/images/milk.jpg",
    unit: "L",
    created_at: CREATED_AT,
    updated_at: null,
    store_name: "Example Shop",
    ...overrides,
  };
}

function emptyCart() {
  return {
    id: 1,
    items: [],
    item_count: 0,
    shop_count: 0,
    subtotal: 0,
    created_at: CREATED_AT,
    updated_at: CREATED_AT,
  };
}

function cartWithProduct(itemOverrides: Record<string, unknown> = {}) {
  return {
    ...emptyCart(),
    items: [
      {
        id: 1,
        product_id: 11,
        product_name: "Test Milk",
        shop_id: 1,
        shop_name: "Example Shop",
        image_url: "/images/milk.jpg",
        unit: "L",
        unit_price: 50,
        quantity: 1,
        line_total: 50,
        available_stock: 5,
        is_available: true,
        ...itemOverrides,
      },
    ],
    item_count: 1,
    shop_count: 1,
    subtotal: 50,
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

function renderWithProviders(
  ui: ReactNode,
  options: { route?: string; token?: boolean } = {},
) {
  const { route = "/", token = false } = options;
  if (token) localStorage.setItem(TOKEN_KEY, "test-token");
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>
        <CartProvider>
          <WishlistProvider>{ui}</WishlistProvider>
        </CartProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

function methodOf(call: MockCall | undefined): string {
  return call?.init?.method ?? "GET";
}

function bodyOf(call: MockCall | undefined): Record<string, unknown> {
  return call?.init?.body ? JSON.parse(String(call.init.body)) : {};
}

// ---------------------------------------------------------------------------
// Pure helper regression tests
// ---------------------------------------------------------------------------

describe("customer experience helpers", () => {
  const filters = {
    search: "milk",
    category: "Dairy",
    minPrice: "10",
    maxPrice: "100",
    sortBy: "price",
    sortOrder: "desc",
    availableOnly: true,
    page: 2,
    pageSize: 12,
  };

  it("builds /products queries from product categories and keeps every filter", () => {
    const query = catalogueQuery(filters);
    expect(query).toContain("category_name=Dairy");
    expect(query).toContain("search=milk");
    expect(query).toContain("min_price=10");
    expect(query).toContain("max_price=100");
    expect(query).toContain("available_only=true");
    expect(query).toContain("sort_by=price");
    expect(query).toContain("sort_order=desc");
    expect(query).toContain("page=2");
    expect(query).toContain("page_size=12");
  });

  it("matches shopping list suggestions only to real in-stock products", () => {
    const matches = shoppingListMatches(
      [{ name: "Test Milk" }, { name: "Imaginary Biscuit" }],
      [
        product({ id: 11, name: "Test Milk" }),
        product({ id: 12, name: "Out Of Stock Milk", is_available: false }),
        product({ id: 13, name: "Zero Stock Milk", stock_quantity: 0 }),
      ],
    );
    expect(matches[0].product?.id).toBe(11);
    expect(matches[1].product).toBeUndefined();
  });

  it("reports a configured LLM that last failed as degraded, not healthy", () => {
    const view = assistantStatusView(
      {
        configured: true,
        provider: "gemini",
        model: "test-model",
        mode: "llm",
        notice: "LLM configured but the last call failed; answers are falling back to verified catalogue matching.",
        degraded: true,
      },
      false,
      null,
    );
    expect(view.label).toContain("last call failed");
    expect(view.showModel).toBe(false);
  });

  it("builds a gallery from real images and clamps the selected index", () => {
    const urls = galleryUrls(
      { image_url: "/images/primary.jpg" },
      [
        { image_url: "/images/one.jpg" },
        { image_url: "" },
        { image_url: "/images/two.jpg" },
      ] as never,
    );
    expect(urls).toEqual(["/images/one.jpg", "/images/two.jpg"]);
    expect(selectedGalleryUrl(urls, 1)).toBe("/images/two.jpg");
    expect(selectedGalleryUrl(urls, 99)).toBe("/images/two.jpg");
    expect(galleryUrls({ image_url: "/images/primary.jpg" }, [])).toEqual(["/images/primary.jpg"]);
  });

  it("recognises comparison prompts and extracts the product name", () => {
    expect(isComparisonPrompt("Compare milk across shops")).toBe(true);
    expect(isComparisonPrompt("Find amul milk")).toBe(false);
    expect(comparisonQueryFromPrompt("Compare milk across shops")).toBe("milk");
    expect(comparisonQueryFromPrompt("compare milk prices across shops")).toBe("milk");
  });

  it("uses best_option to find the winning comparison row", () => {
    const cheapest = { product_id: 11, product_name: "Milk", store_id: 1, store_name: "Shop A", total: 40 };
    const dearest = { product_id: 12, product_name: "Milk", store_id: 2, store_name: "Shop B", total: 60 };
    const comparison = {
      product: "milk",
      quantity: 1,
      stores: [dearest, cheapest],
      best_option: { product_id: 11, store_id: 1, price: 40, total: 40 },
    } as never;
    expect(bestComparisonRow(comparison)).toMatchObject({ store_name: "Shop A", total: 40 });
  });

  it("verifies AI-suggested products against catalogue stock before adding to cart", () => {
    const catalogue = [product({ id: 11, stock_quantity: 4 }), product({ id: 12, stock_quantity: 0 })];
    expect(cartAvailability({ product_id: 11 }, catalogue)).toMatchObject({ canAdd: true });
    expect(cartAvailability({ product_id: 12 }, catalogue)).toMatchObject({
      canAdd: false,
      reason: "Out of stock",
    });
    expect(cartAvailability({ product_id: 999 }, catalogue)).toMatchObject({
      canAdd: false,
      reason: "Not in the current catalogue",
    });
    expect(cartAvailability({ id: 11, stock_quantity: 0 }, catalogue)).toMatchObject({
      canAdd: false,
      reason: "Suggestion is unavailable",
    });
  });

  it("validates reviews and never lets the client set approval state", () => {
    expect(validateReviewInput(3, "Good shop")).toBeNull();
    expect(validateReviewInput(6, "Good shop")).toMatch(/rating/i);
    expect(validateReviewInput(5, "hi")).toMatch(/at least 3/i);
    expect(reviewPayload("store", 9, 4, "  Good shop  ")).toEqual({
      target_type: "store",
      target_id: 9,
      rating: 4,
      comment: "Good shop",
    });
  });

  it("reports fallback status honestly and only shows a model in LLM mode", () => {
    const fallback = assistantStatusView(
      { configured: false, provider: "gemini", model: "gemini-2.5", mode: "catalogue_fallback", notice: "Catalogue only" },
      false,
      null,
    );
    expect(fallback).toMatchObject({
      label: "Catalogue fallback · no LLM model",
      showModel: false,
    });
    const llm = assistantStatusView(
      { configured: true, provider: "gemini", model: "gemini-2.5", mode: "llm", notice: "LLM ready" },
      false,
      null,
    );
    expect(llm.showModel).toBe(true);
  });

  it("only shows opening hours the store actually supplied", () => {
    expect(storeHoursLabel({ opens_at: null, closes_at: null })).toBeNull();
    expect(storeHoursLabel({ opens_at: " 09:00 AM ", closes_at: " 06:00 PM " })).toBe(
      "09:00 AM – 06:00 PM",
    );
  });
});

// ---------------------------------------------------------------------------
// Rendered-page regression tests
// ---------------------------------------------------------------------------

describe("customer pages", () => {
  it("filters products by product category through /products", async () => {
    const calls = mockApi(({ url }) => {
      if (url.startsWith("/api/categories")) return response([{ id: 1, name: "Dairy", slug: "dairy", icon: "Milk", is_active: true }]);
      if (url.startsWith("/api/products")) return response(paginated([product({ category_name: "Dairy" })]));
      return undefined;
    });

    renderWithProviders(<ProductsPage />, { route: "/products?category=Dairy" });

    expect(await screen.findByText("Test Milk")).toBeInTheDocument();
    const productCall = calls.find(
      (call) => call.url.startsWith("/api/products?") && call.url.includes("category_name=Dairy"),
    );
    expect(productCall?.url).toContain("category_name=Dairy");
    expect(productCall?.url).toContain("sort_by=name");
    expect(productCall?.url).toContain("page=1");
  });

  it("changes the main product image when a thumbnail is clicked", async () => {
    mockApi(({ url }) => {
      if (url === "/api/products/7") return response(product({ id: 7, name: "Gallery Product", image_url: "/images/one.jpg" }));
      if (url === "/api/products/7/images") {
        return response([
          { id: 1, product_id: 7, image_url: "/images/one.jpg", sort_order: 0, is_primary: true, created_at: CREATED_AT },
          { id: 2, product_id: 7, image_url: "/images/two.jpg", sort_order: 1, is_primary: false, created_at: CREATED_AT },
        ]);
      }
      if (url === "/api/products/7/inventory") {
        return response({
          id: 1,
          product_id: 7,
          quantity: 5,
          reserved_quantity: 0,
          available_quantity: 5,
          low_stock_threshold: 1,
          reorder_level: 1,
          unit_cost: null,
          updated_at: CREATED_AT,
        });
      }
      return undefined;
    });

    renderWithProviders(
      <Routes>
        <Route path="/products/:id" element={<ProductDetailPage />} />
      </Routes>,
      { route: "/products/7" },
    );

    expect(await screen.findByAltText("Gallery Product")).toHaveAttribute("src", "/images/one.jpg");
    await userEvent.click(screen.getByRole("button", { name: /Show Gallery Product image 2/i }));
    await waitFor(() =>
      expect(screen.getByAltText("Gallery Product")).toHaveAttribute("src", "/images/two.jpg"),
    );
  });

  it("keeps wishlist hearts in sync when a product is saved", async () => {
    const calls: MockCall[] = [];
    mockApi(({ url }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/cart") return response(emptyCart());
      if (url === "/api/wishlist") {
        return response([
          {
            id: 1,
            store_id: 1,
            product_id: 11,
            added_at: CREATED_AT,
            product: product({ id: 11, name: "Milk One" }),
          },
        ]);
      }
      if (url.startsWith("/api/wishlist?product_id=12")) {
        return response({
          id: 2,
          store_id: 1,
          product_id: 12,
          added_at: CREATED_AT,
          product: product({ id: 12, name: "Bread Two" }),
        }, 201);
      }
      return undefined;
    }, calls);

    renderWithProviders(
      <>
        <ProductCard product={product({ id: 11, name: "Milk One" })} />
        <ProductCard product={product({ id: 12, name: "Bread Two" })} />
      </>,
      { token: true },
    );

    expect(
      await screen.findByRole("button", { name: /Milk One is saved to your wishlist/i }),
    ).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /Save Bread Two to wishlist/i }));
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: /Bread Two is saved to your wishlist/i }),
      ).toHaveAttribute("aria-pressed", "true"),
    );
    expect(calls.some((call) => call.url.includes("product_id=12"))).toBe(true);
  });

  it("adds a wishlist product to cart without deleting it and confirms removal", async () => {
    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/cart") return response(emptyCart());
      if (url === "/api/wishlist" && !calls.some((call) => call.url.includes("/reorder"))) {
        return response([
          {
            id: 1,
            store_id: 1,
            product_id: 11,
            added_at: CREATED_AT,
            product: product({ name: "Test Milk" }),
          },
        ]);
      }
      if (url === "/api/wishlist/1/reorder") return response(cartWithProduct());
      if (url === "/api/wishlist/1" && init?.method === "DELETE") return noContent();
      return undefined;
    });

    renderWithProviders(<WishlistPage />, { token: true });

    await userEvent.click(await screen.findByRole("button", { name: "Add to cart" }));
    expect(await screen.findByText(/added to your cart\. It is still saved here\./i)).toBeInTheDocument();
    expect(screen.getByText("Test Milk")).toBeInTheDocument();
    expect(calls.some((call) => call.url === "/api/wishlist/1/reorder")).toBe(true);

    await userEvent.click(screen.getByRole("button", { name: /Remove Test Milk from wishlist/i }));
    expect(screen.getByText("Remove from wishlist?")).toBeInTheDocument();
    expect(calls.some((call) => call.url === "/api/wishlist/1" && methodOf(call) === "DELETE")).toBe(false);
    await userEvent.click(screen.getByTestId("confirm-action"));
    await waitFor(() =>
      expect(calls.some((call) => call.url === "/api/wishlist/1" && methodOf(call) === "DELETE")).toBe(true),
    );
  });

  it("requires confirmation before removing a cart item", async () => {
    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/cart" && methodOf({ url, init }) === "GET") return response(cartWithProduct());
      if (url === "/api/cart/items/11" && init?.method === "DELETE") return response(emptyCart());
      return undefined;
    });

    renderWithProviders(<CartPage />, { token: true });

    await userEvent.click(await screen.findByRole("button", { name: /Remove Test Milk/i }));
    expect(screen.getByText("Remove this item?")).toBeInTheDocument();
    expect(calls.some((call) => methodOf(call) === "DELETE")).toBe(false);
    await userEvent.click(screen.getByTestId("confirm-action"));
    await waitFor(() =>
      expect(calls.some((call) => call.url === "/api/cart/items/11" && methodOf(call) === "DELETE")).toBe(true),
    );
  });

  it("requires confirmation before clearing the cart", async () => {
    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/cart" && methodOf({ url, init }) === "GET") return response(cartWithProduct());
      if (url === "/api/cart" && init?.method === "DELETE") return response(emptyCart());
      return undefined;
    });

    renderWithProviders(<CartPage />, { token: true });

    await userEvent.click(await screen.findByRole("button", { name: /Clear cart/i }));
    expect(screen.getByText("Clear your cart?")).toBeInTheDocument();
    expect(calls.some((call) => methodOf(call) === "DELETE")).toBe(false);
    await userEvent.click(screen.getByTestId("confirm-action"));
    await waitFor(() =>
      expect(calls.some((call) => call.url === "/api/cart" && methodOf(call) === "DELETE")).toBe(true),
    );
  });

  it("refreshes the header after a profile save and confirms address deletion", async () => {
    function HeaderSpy() {
      const { user } = useAuth();
      return <span data-testid="header-name">{user?.full_name}</span>;
    }

    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/customers/me" && methodOf({ url, init }) === "GET") return response(customer);
      if (url === "/api/customers/me" && init?.method === "PUT") {
        return response({ ...customer, full_name: "New Name", phone: "9876543210" });
      }
      if (url === "/api/customers/addresses" && methodOf({ url, init }) === "GET") {
        return response([
          {
            id: 4,
            user_id: 1,
            label: "home",
            line1: "12 Test Layout",
            line2: null,
            city: "Bengaluru",
            state: "Karnataka",
            pincode: "560001",
            country: "India",
            phone: null,
            is_default: true,
            created_at: CREATED_AT,
            updated_at: CREATED_AT,
          },
        ]);
      }
      if (url === "/api/customers/addresses/4" && init?.method === "DELETE") return noContent();
      return undefined;
    });

    renderWithProviders(
      <>
        <HeaderSpy />
        <ProfilePage />
      </>,
      { token: true },
    );

    expect(await screen.findByTestId("header-name")).toHaveTextContent("Old Name");
    const nameInput = await screen.findByLabelText(/Full name/i);
    await userEvent.clear(nameInput);
    await userEvent.type(nameInput, "New Name");
    await userEvent.click(screen.getByRole("button", { name: /Save profile/i }));
    await waitFor(() => expect(screen.getByTestId("header-name")).toHaveTextContent("New Name"));
    const updateCall = calls.find(
      (call) => call.url === "/api/customers/me" && methodOf(call) === "PUT",
    );
    expect(bodyOf(updateCall)).toMatchObject({ full_name: "New Name" });

    await userEvent.click(screen.getByRole("button", { name: /Delete home address/i }));
    expect(screen.getByText("Remove this address?")).toBeInTheDocument();
    expect(calls.some((call) => call.url === "/api/customers/addresses/4" && methodOf(call) === "DELETE")).toBe(false);
    await userEvent.click(screen.getByTestId("confirm-action"));
    await waitFor(() =>
      expect(
        calls.some((call) => call.url === "/api/customers/addresses/4" && methodOf(call) === "DELETE"),
      ).toBe(true),
    );
  });

  it("submits a store review without sending approval state", async () => {
    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/reviews" && init?.method === "POST") {
        return response({ id: 3, store_id: 9, rating: 3, comment: "Great shop", is_approved: true, created_at: CREATED_AT }, 201);
      }
      return undefined;
    });
    const onSubmitted = vi.fn();

    localStorage.setItem(TOKEN_KEY, "test-token");
    render(
      <AuthProvider>
        <ReviewForm storeId={9} onSubmitted={onSubmitted} />
      </AuthProvider>,
    );

    await userEvent.click(await screen.findByRole("button", { name: "3 stars" }));
    await userEvent.type(screen.getByRole("textbox", { name: /^Review/i }), "Great shop");
    await userEvent.click(screen.getByRole("button", { name: /Submit review/i }));

    await waitFor(() => expect(onSubmitted).toHaveBeenCalledTimes(1));
    const reviewCall = calls.find((call) => call.url === "/api/reviews");
    expect(bodyOf(reviewCall)).toEqual({
      target_type: "store",
      target_id: 9,
      rating: 3,
      comment: "Great shop",
    });
  });

  it("verifies assistant products, hides fallback models, uses best_option and shows empty baskets", async () => {
    const calls = mockApi(({ url, init }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url === "/api/cart" && !init?.method) return response(emptyCart());
      if (url === "/api/cart/items" && init?.method === "POST") return response(cartWithProduct());
      if (url === "/api/ai/status") {
        return response({
          configured: false,
          provider: "gemini",
          model: "gemini-2.5-pro",
          mode: "catalogue_fallback",
          notice: "No usable LLM API is configured.",
        });
      }
      if (url.startsWith("/api/stores")) {
        return response(paginated([
          { id: 1, name: "Example Shop", category_id: 1, city: "Bengaluru", state: "Karnataka" },
        ]));
      }
      if (url.startsWith("/api/products")) {
        return response(paginated([
          product({ id: 11, name: "Milk One", stock_quantity: 4 }),
          product({ id: 12, name: "Broken Bread", stock_quantity: 0 }),
        ]));
      }
      if (url === "/api/categories") return response([]);
      if (url === "/api/ai/recommendations") {
        return response({
          store_id: null,
          source: "history",
          recommendations: [
            { id: 11, name: "Milk One", price: 50, unit: "L", reason: "Bought before", stock_quantity: 4 },
            { id: 12, name: "Broken Bread", price: 30, unit: "pcs", reason: "Bought before", stock_quantity: 0 },
          ],
          complementary_products: [],
          past_orders_summary: [],
        });
      }
      if (url.startsWith("/api/ai/budget-basket")) {
        return response({ target_budget: 10, total_spent: 0, remaining_balance: 10, basket_items: [] });
      }
      if (url.startsWith("/api/ai/price-comparison")) {
        return response({
          product: "milk",
          quantity: 1,
          stores: [
            { product_id: 12, product_name: "Milk", unit: "L", store_id: 2, store_name: "Shop B", city: "Bengaluru", price: 60, total: 60, stock_quantity: 2, is_available: true },
            { product_id: 11, product_name: "Milk", unit: "L", store_id: 1, store_name: "Shop A", city: "Bengaluru", price: 40, total: 40, stock_quantity: 4, is_available: true },
          ],
          best_option: { product_id: 11, store_id: 1, product_name: "Milk", store_name: "Shop A", price: 40, total: 40 },
          note: "Prices sourced from live catalogues.",
        });
      }
      return undefined;
    });

    renderWithProviders(<AssistantPage />, { token: true });

    expect(await screen.findByText("Catalogue fallback · no LLM model")).toBeInTheDocument();
    expect(screen.queryByText(/gemini-2\.5-pro/)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Get recommendations/i }));
    expect(await screen.findByRole("button", { name: "Add Milk One to cart" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Out of stock" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Add Milk One to cart" }));
    await waitFor(() =>
      expect(
        calls.some((call) => call.url === "/api/cart/items" && bodyOf(call).product_id === 11),
      ).toBe(true),
    );

    await userEvent.click(screen.getByRole("button", { name: /Compare milk across shops/i }));
    expect(await screen.findByLabelText("Best price option")).toHaveTextContent("Best option");
    expect(calls.some((call) => call.url.includes("/ai/price-comparison?product_name=milk"))).toBe(true);
    expect(calls.some((call) => call.url.includes("/ai/chat"))).toBe(false);

    await userEvent.selectOptions(screen.getByLabelText("Shop"), "1");
    await userEvent.type(screen.getByLabelText(/Target budget/i), "10");
    await userEvent.click(screen.getByRole("button", { name: /Build basket/i }));
    expect(await screen.findByText("No products fit this basket")).toBeInTheDocument();
  });

  it("describes order history as recorded status rather than live tracking", async () => {
    mockApi(({ url }) => {
      if (url === "/api/auth/me") return response(customer);
      if (url.startsWith("/api/orders/my-orders")) return response(paginated([]));
      return undefined;
    });

    renderWithProviders(<OrdersPage />, { token: true });

    expect(await screen.findByText("Your order history")).toBeInTheDocument();
    expect(screen.getByText(/recorded status and delivery events/i)).toBeInTheDocument();
    expect(screen.queryByText(/live status and delivery tracking/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/View & track/)).not.toBeInTheDocument();
  });

  it.each([
    [null, null],
    ["09:00 AM", "06:00 PM"],
  ])("only renders store opening hours that exist (%s – %s)", async (opensAt, closesAt) => {
    mockApi(({ url }) => {
      if (url === "/api/stores/9") {
        return response({
          id: 9,
          shopkeeper_id: 1,
          category_id: 1,
          name: "Example Shop",
          address: "1 Test Street",
          city: "Bengaluru",
          state: "Karnataka",
          pincode: "560001",
          phone: "9000000000",
          opens_at: opensAt,
          closes_at: closesAt,
          delivery_enabled: true,
          pickup_enabled: true,
          min_order_amount: 0,
          delivery_fee: 10,
          rating: null,
          average_rating: null,
          review_count: 0,
          is_verified: true,
          verification_status: "approved",
          created_at: CREATED_AT,
          category_name: "Dairy",
        });
      }
      if (url.startsWith("/api/products")) return response(paginated([]));
      if (url.startsWith("/api/ai/reviews/9")) {
        return response({ store_id: 9, average_rating: null, review_count: 0, reviews: [] });
      }
      if (url.startsWith("/api/offers")) return response([]);
      return undefined;
    });

    renderWithProviders(
      <Routes>
        <Route path="/stores/:id" element={<StoreDetailPage />} />
      </Routes>,
      { route: "/stores/9" },
    );

    expect(await screen.findByText("Example Shop")).toBeInTheDocument();
    if (opensAt && closesAt) {
      expect(screen.getByText("09:00 AM – 06:00 PM")).toBeInTheDocument();
    } else {
      expect(screen.queryByText("08:00 AM")).not.toBeInTheDocument();
      expect(screen.queryByText("10:00 PM")).not.toBeInTheDocument();
    }
  });
});
