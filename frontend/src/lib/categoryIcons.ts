import {
  BookOpen,
  Cpu,
  HeartPulse,
  Package,
  Shirt,
  ShoppingBag,
  Sparkles,
  Store,
  UtensilsCrossed,
  Wrench,
  type LucideIcon,
} from "lucide-react";

const icons: Record<string, LucideIcon> = {
  shoppingbag: ShoppingBag,
  bag: ShoppingBag,
  grocery: ShoppingBag,
  shirt: Shirt,
  clothing: Shirt,
  bookopen: BookOpen,
  book: BookOpen,
  heartpulse: HeartPulse,
  medical: HeartPulse,
  cpu: Cpu,
  electronics: Cpu,
  wrench: Wrench,
  hardware: Wrench,
  sparkles: Sparkles,
  beauty: Sparkles,
  utensilscrossed: UtensilsCrossed,
  utensils: UtensilsCrossed,
  restaurant: UtensilsCrossed,
  store: Store,
  package: Package,
};

/** Representative bundled shop cover for a broad store category.
 * These are category illustrations, not photographs of the individual shop. */
const categoryImages: Record<string, string> = {
  grocery: "/images/shops/grocery-shop.jpg",
  clothing: "/images/shops/clothing-shop.jpg",
  stationery: "/images/shops/stationery-shop.jpg",
  medical: "/images/shops/medical-shop.jpg",
  electronics: "/images/shops/electronics-shop.jpg",
  hardware: "/images/shops/hardware-shop.jpg",
  beauty: "/images/shops/beauty-shop.jpg",
  restaurants: "/images/shops/cafe-shop.jpg",
};

const tints = [
  "bg-brand-50 text-brand-700 ring-brand-100",
  "bg-sky-50 text-sky-700 ring-sky-100",
  "bg-violet-50 text-violet-700 ring-violet-100",
  "bg-rose-50 text-rose-700 ring-rose-100",
  "bg-cyan-50 text-cyan-700 ring-cyan-100",
  "bg-orange-50 text-orange-700 ring-orange-100",
  "bg-pink-50 text-pink-700 ring-pink-100",
  "bg-emerald-50 text-emerald-700 ring-emerald-100",
];

export function categoryIcon(name: string | null | undefined): LucideIcon {
  if (!name) return Store;
  return icons[name.toLowerCase().replace(/[^a-z]/g, "")] ?? Store;
}

export function categoryTint(index: number): string {
  return tints[index % tints.length];
}

export function categoryImage(slug: string | null | undefined): string | null {
  if (!slug) return null;
  return categoryImages[slug.toLowerCase()] ?? null;
}
