import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { useAuth, homeForRole } from "./lib/auth";
import type { Role } from "./types/api";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { ProductsPage } from "./pages/customer/ProductsPage";
import { CategoriesPage } from "./pages/customer/CategoriesPage";
import { StoresPage } from "./pages/customer/StoresPage";
import { StoreDetailPage } from "./pages/customer/StoreDetailPage";
import { ProductDetailPage } from "./pages/customer/ProductDetailPage";
import { CartPage } from "./pages/customer/CartPage";
import { CheckoutPage } from "./pages/customer/CheckoutPage";
import { OrdersPage } from "./pages/customer/OrdersPage";
import { OrderDetailPage } from "./pages/customer/OrderDetailPage";
import { WishlistPage } from "./pages/customer/WishlistPage";
import { ProfilePage } from "./pages/customer/ProfilePage";
import { AssistantPage } from "./pages/customer/AssistantPage";
import { ShopDashboardPage } from "./pages/shop/ShopDashboardPage";
import { ShopProfilePage } from "./pages/shop/ShopProfilePage";
import { ShopProductsPage } from "./pages/shop/ShopProductsPage";
import { ShopInventoryPage } from "./pages/shop/ShopInventoryPage";
import { ShopPricesPage } from "./pages/shop/ShopPricesPage";
import { ShopOrdersPage } from "./pages/shop/ShopOrdersPage";
import { ShopAnalyticsPage } from "./pages/shop/ShopAnalyticsPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { AdminShopsPage } from "./pages/admin/AdminShopsPage";
import { AdminCategoriesPage } from "./pages/admin/AdminCategoriesPage";
import { AdminProductsPage } from "./pages/admin/AdminProductsPage";
import { AdminOrdersPage } from "./pages/admin/AdminOrdersPage";
import { AdminAnalyticsPage } from "./pages/admin/AdminAnalyticsPage";
import { AdminShopDetailPage } from "./pages/admin/AdminShopDetailPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { UnauthorizedPage } from "./pages/UnauthorizedPage";

function RequireAuth({ children, roles }: { children: ReactNode; roles?: Role[] }) {
  const { user, ready } = useAuth();
  const location = useLocation();

  if (!ready) return <Spinner label="Checking your session" />;
  if (!user) return <Navigate to="/login" state={{ from: `${location.pathname}${location.search}` }} replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/unauthorized" replace />;
  return <>{children}</>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  if (!ready) return <Spinner label="Checking your session" />;
  if (user) return <Navigate to={homeForRole(user.role)} replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<GuestOnly><LoginPage /></GuestOnly>} />
        <Route path="register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
        <Route path="products" element={<ProductsPage />} />
        <Route path="search" element={<ProductsPage />} />
        <Route path="categories" element={<CategoriesPage />} />
        <Route path="stores" element={<StoresPage />} />
        <Route path="stores/:id" element={<StoreDetailPage />} />
        <Route path="products/:id" element={<ProductDetailPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="checkout" element={<RequireAuth roles={["customer"]}><CheckoutPage /></RequireAuth>} />
        <Route path="orders" element={<RequireAuth roles={["customer"]}><OrdersPage /></RequireAuth>} />
        <Route path="orders/:id" element={<RequireAuth><OrderDetailPage /></RequireAuth>} />
        <Route path="wishlist" element={<RequireAuth roles={["customer"]}><WishlistPage /></RequireAuth>} />
        <Route path="profile" element={<RequireAuth><ProfilePage /></RequireAuth>} />
        <Route path="assistant" element={<AssistantPage />} />

        <Route path="shop/dashboard" element={<RequireAuth roles={["shopkeeper"]}><ShopDashboardPage /></RequireAuth>} />
        <Route path="shop/profile" element={<RequireAuth roles={["shopkeeper"]}><ShopProfilePage /></RequireAuth>} />
        <Route path="shop/products" element={<RequireAuth roles={["shopkeeper"]}><ShopProductsPage /></RequireAuth>} />
        <Route path="shop/inventory" element={<RequireAuth roles={["shopkeeper"]}><ShopInventoryPage /></RequireAuth>} />
        <Route path="shop/prices" element={<RequireAuth roles={["shopkeeper"]}><ShopPricesPage /></RequireAuth>} />
        <Route path="shop/orders" element={<RequireAuth roles={["shopkeeper"]}><ShopOrdersPage /></RequireAuth>} />
        <Route path="shop/analytics" element={<RequireAuth roles={["shopkeeper"]}><ShopAnalyticsPage /></RequireAuth>} />

        <Route path="admin/dashboard" element={<RequireAuth roles={["admin"]}><AdminDashboardPage /></RequireAuth>} />
        <Route path="admin/users" element={<RequireAuth roles={["admin"]}><AdminUsersPage /></RequireAuth>} />
        <Route path="admin/shops" element={<RequireAuth roles={["admin"]}><AdminShopsPage /></RequireAuth>} />
        <Route path="admin/shops/:shopId" element={<RequireAuth roles={["admin"]}><AdminShopDetailPage /></RequireAuth>} />
        <Route path="admin/categories" element={<RequireAuth roles={["admin"]}><AdminCategoriesPage /></RequireAuth>} />
        <Route path="admin/products" element={<RequireAuth roles={["admin"]}><AdminProductsPage /></RequireAuth>} />
        <Route path="admin/orders" element={<RequireAuth roles={["admin"]}><AdminOrdersPage /></RequireAuth>} />
        <Route path="admin/analytics" element={<RequireAuth roles={["admin"]}><AdminAnalyticsPage /></RequireAuth>} />

        <Route path="unauthorized" element={<UnauthorizedPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
