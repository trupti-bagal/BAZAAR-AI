import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../src/lib/auth";
import { LoginPage, RegisterPage } from "../src/pages/AuthPages";
import { InlineNotice } from "../src/components/ui";

const TOKEN_KEY = "bazaar_ai_token";

function apiResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
  };
}

function mockApi(handler: (url: string, init?: RequestInit) => ReturnType<typeof apiResponse>) {
  vi.mocked(fetch).mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : String(input);
    return Promise.resolve(handler(url, init) as Response);
  });
}

function renderAuth(page: "login" | "register") {
  const Component = page === "login" ? LoginPage : RegisterPage;
  return render(
    <MemoryRouter initialEntries={[`/${page}`]}>
      <Routes>
        <Route
          path={`/${page}`}
          element={
            <AuthProvider>
              <Component />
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

describe("Stage 5 auth and shared UI", () => {
  beforeEach(() => {
    localStorage.removeItem(TOKEN_KEY);
    vi.mocked(fetch).mockReset();
  });

  it("renders a restrained marketplace proof panel with honest local imagery", async () => {
    mockApi(() => apiResponse({}));
    renderAuth("login");
    expect(await screen.findByText(/welcome to bazaar ai/i)).toBeInTheDocument();
    expect(screen.getByText(/a marketplace built on/i)).toBeInTheDocument();
    expect(
      screen.getByText(/representative local shop image/i),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /create an account/i })).toHaveAttribute("href", "/register");
  });

  it("announces login errors as an alert and keeps the submitted values", async () => {
    const user = userEvent.setup();
    mockApi((url) => {
      if (url === "/api/auth/login") {
        return apiResponse({ detail: "Invalid email or password" }, 401);
      }
      return apiResponse({});
    });
    renderAuth("login");
    await user.type(await screen.findByLabelText(/email address/i), "buyer@example.test");
    await user.type(screen.getByLabelText(/^password/i), "WrongPass123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/invalid email or password/i);
    expect(screen.getByLabelText(/email address/i)).toHaveValue("buyer@example.test");
  });

  it("registers a customer with the expected payload and routes to products", async () => {
    const user = userEvent.setup();
    const calls: Array<{ url: string; body: Record<string, unknown> }> = [];
    mockApi((url, init) => {
      if (url === "/api/auth/register") {
        calls.push({ url, body: JSON.parse(String(init?.body)) as Record<string, unknown> });
        return apiResponse({
          access_token: "stage5-token",
          token_type: "bearer",
          user: {
            id: 1,
            email: "buyer@example.test",
            full_name: "Stage Five Buyer",
            role: "customer",
            phone: "9000000000",
            is_active: true,
            created_at: "2026-01-01T00:00:00Z",
          },
        }, 201);
      }
      return apiResponse({});
    });

    renderAuth("register");
    await user.type(await screen.findByLabelText(/full name/i), "Stage Five Buyer");
    await user.type(screen.getByLabelText(/email address/i), "buyer@example.test");
    await user.type(screen.getByLabelText(/phone/i), "9000000000");
    await user.selectOptions(screen.getByLabelText(/account type/i), "customer");
    await user.type(screen.getByLabelText(/^password/i), "StagePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => expect(screen.getByText("Customer home")).toBeInTheDocument());
    expect(calls[0].body).toEqual({
      full_name: "Stage Five Buyer",
      email: "buyer@example.test",
      phone: "9000000000",
      password: "StagePass123",
      role: "customer",
    });
  });

  it("registers a shop owner and routes to the shop dashboard", async () => {
    const user = userEvent.setup();
    mockApi((url) => {
      if (url === "/api/auth/register") {
        return apiResponse({
          access_token: "stage5-owner-token",
          token_type: "bearer",
          user: {
            id: 2,
            email: "owner@example.test",
            full_name: "Stage Five Owner",
            role: "shopkeeper",
            phone: null,
            is_active: true,
            created_at: "2026-01-01T00:00:00Z",
          },
        }, 201);
      }
      return apiResponse({});
    });

    renderAuth("register");
    await user.type(await screen.findByLabelText(/full name/i), "Stage Five Owner");
    await user.type(screen.getByLabelText(/email address/i), "owner@example.test");
    await user.selectOptions(screen.getByLabelText(/account type/i), "shopkeeper");
    await user.type(screen.getByLabelText(/^password/i), "StagePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => expect(screen.getByText("Shop owner home")).toBeInTheDocument());
  });

  it("uses status semantics for informational notices", () => {
    render(<InlineNotice tone="success">Saved.</InlineNotice>);
    expect(screen.getByRole("status")).toHaveTextContent("Saved.");
  });
});
