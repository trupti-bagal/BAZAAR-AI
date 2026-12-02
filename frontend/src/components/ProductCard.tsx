import { useState } from "react";
import { Link } from "react-router-dom";
import { Heart, Plus, ShoppingCart } from "lucide-react";
import { LocalImage } from "./LocalImage";
import type { Product } from "../types/api";
import { useCart } from "../lib/cart";
import { useAuth } from "../lib/auth";
import { useWishlist } from "../lib/wishlist";
import { errorMessage, formatCurrency } from "../lib/format";

export function ProductCard({ product }: { product: Product }) {
  const { addItem } = useCart();
  const { token, user } = useAuth();
  const isOtherRole = Boolean(user && user.role !== "customer");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const { isSaved, addProduct } = useWishlist();
  const wished = isSaved(product.id);
  const inStock = product.is_available && product.stock_quantity > 0;

  const showNotice = (message: string) => {
    setNotice(message);
    window.setTimeout(() => setNotice(null), 2600);
  };

  async function handleAdd() {
    if (!token) {
      showNotice("Sign in to add items to your cart.");
      return;
    }
    if (isOtherRole) {
      showNotice("A customer account is required to shop.");
      return;
    }
    setBusy(true);
    try {
      await addItem(product.id, 1);
      showNotice("Added to cart");
    } catch (error) {
      showNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function handleWishlist() {
    if (!token) {
      showNotice("Sign in to save products.");
      return;
    }
    if (isOtherRole) {
      showNotice("A customer account is required to save products.");
      return;
    }
    if (wished) {
      showNotice("Already saved to your wishlist");
      return;
    }
    setBusy(true);
    try {
      await addProduct(product.id, product.store_id);
      showNotice("Saved to wishlist");
    } catch (error) {
      showNotice(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="card group flex h-full flex-col overflow-hidden transition duration-300 hover:-translate-y-1 hover:shadow-lift">
      <Link to={`/products/${product.id}`} className="relative block aspect-[4/3] overflow-hidden bg-slate-100">
        <LocalImage
          src={product.image_url}
          alt={product.name}
          className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.04]"
        />
        <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-bold text-ink shadow-sm backdrop-blur">
          {product.category_name || "Product"}
        </span>
        {!inStock ? (
          <span className="absolute right-3 top-3 rounded-full bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white">
            Out of stock
          </span>
        ) : (
          product.stock_quantity <= (product.low_stock_threshold ?? 0) && (
            <span className="absolute right-3 top-3 rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-bold text-amber-800">
              Only {product.stock_quantity} left
            </span>
          )
        )}
      </Link>

      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-start justify-between gap-2">
          <Link to={`/products/${product.id}`} className="line-clamp-2 font-bold leading-snug text-ink hover:text-brand-700">
            {product.name}
          </Link>
          {!isOtherRole && (
            <button
              type="button"
              onClick={handleWishlist}
              disabled={busy}
              className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-500 disabled:opacity-50"
              aria-label={wished ? `${product.name} is saved to your wishlist` : `Save ${product.name} to wishlist`}
              aria-pressed={wished}
            >
              <Heart className={`h-4 w-4 ${wished ? "fill-rose-500 text-rose-500" : ""}`} aria-hidden="true" />
            </button>
          )}
        </div>
        <div className="mt-1 text-xs text-slate-500">
          <Link to={`/stores/${product.store_id}`} className="hover:text-brand-700 hover:underline">
            {product.store_name ? `by ${product.store_name}` : "View shop"}
          </Link>
        </div>

        <div className="mt-3 flex items-end gap-2">
          <span className="text-lg font-extrabold text-ink">{formatCurrency(product.price)}</span>
          {product.compare_at_price && product.compare_at_price > product.price && (
            <span className="pb-0.5 text-xs text-slate-400 line-through">{formatCurrency(product.compare_at_price)}</span>
          )}
        </div>

        <div className="mt-1 text-xs text-slate-500">
          {product.stock_quantity > 0 ? `${product.stock_quantity} ${product.unit} available` : "Currently unavailable"}
        </div>

        <div className="mt-4 flex items-center gap-2">
          <button
            type="button"
            onClick={handleAdd}
            disabled={busy || !inStock || isOtherRole}
            className="btn-primary flex-1 py-2 text-xs"
          >
            <ShoppingCart className="h-4 w-4" aria-hidden="true" /> {isOtherRole ? "Customers only" : inStock ? "Add to cart" : "Unavailable"}
          </button>
          <Link to={`/products/${product.id}`} className="btn-secondary px-3 py-2 text-xs" aria-label={`View ${product.name}`}>
            <Plus className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
        {notice && <p className="mt-2 text-xs font-medium text-brand-700" role="status">{notice}</p>}
      </div>
    </article>
  );
}
