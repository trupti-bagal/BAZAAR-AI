import {
  BarChart3,
  ClipboardList,
  LayoutDashboard,
  Package,
  ShoppingCart,
  Store,
  Tags,
  Users,
  Warehouse,
  type LucideIcon,
} from "lucide-react";

export interface DashboardNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

export const shopNav: DashboardNavItem[] = [
  { to: "/shop/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/shop/profile", label: "Shop profile", icon: Store },
  { to: "/shop/products", label: "Products", icon: Package },
  { to: "/shop/inventory", label: "Inventory", icon: Warehouse },
  { to: "/shop/prices", label: "Prices", icon: Tags },
  { to: "/shop/orders", label: "Orders", icon: ShoppingCart },
  { to: "/shop/analytics", label: "Business insights", icon: BarChart3 },
];

export const adminNav: DashboardNavItem[] = [
  { to: "/admin/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/admin/users", label: "Users", icon: Users },
  { to: "/admin/shops", label: "Shops", icon: Store },
  { to: "/admin/categories", label: "Categories", icon: Tags },
  { to: "/admin/products", label: "Products", icon: Package },
  { to: "/admin/orders", label: "Orders", icon: ClipboardList },
  { to: "/admin/analytics", label: "Analytics", icon: BarChart3 },
];
