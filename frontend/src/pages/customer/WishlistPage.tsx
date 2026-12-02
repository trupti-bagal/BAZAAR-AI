import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Heart, ShoppingCart, Trash2 } from "lucide-react";
import {
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  InlineNotice,
  LoadingState,
  PageHeader,
} from "../../components/ui";
import { LocalImage } from "../../components/LocalImage";
import { useWishlist } from "../../lib/wishlist";
import { useAllResource } from "../../hooks/useAllResource";
import { errorMessage, formatCurrency } from "../../lib/format";
import type { Store, WishlistItem } from "../../types/api";

export function WishlistPage() {
  const wishlist = useWishlist();
  const stores = useAllResource<Store>("/stores");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [pendingRemoval, setPendingRemoval] = useState<WishlistItem | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  async function confirmRemove() {
    if (!pendingRemoval) return;
    const entry = pendingRemoval;
    setBusyId(entry.id);
    setNotice(null);
    try {
      await wishlist.removeEntry(entry.id);
      setNotice({ tone: "success", text: "Removed from your wishlist." });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setPendingRemoval(null);
      setBusyId(null);
    }
  }

  async function addToCart(entry: WishlistItem) {
    setBusyId(entry.id);
    setNotice(null);
    try {
      await wishlist.addToCart(entry.id);
      setNotice({ tone: "success", text: `${entry.product.name} added to your cart. It is still saved here.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader eyebrow="Wishlist" title="Saved products" description="Products you want to come back to, with one-tap add-to-cart when they are in stock." />
      {notice && <div className="mb-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}
      {wishlist.loading && <LoadingState label="Loading wishlist" />}
      {wishlist.error && <ErrorState message={wishlist.error} onRetry={wishlist.refresh} />}
      {!wishlist.loading && !wishlist.error && !wishlist.entries.length && (
        <EmptyState title="Your wishlist is empty" description="Tap the heart on any product to save it here." icon={<Heart className="h-6 w-6" />} action={<Link to="/products" className="btn-primary mt-2">Browse products</Link>} />
      )}
      {wishlist.entries.length > 0 && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {wishlist.entries.map((entry) => {
            const product = entry.product;
            const inStock = product.is_available && product.stock_quantity > 0;
            const shopName = stores.data?.find((store) => store.id === product.store_id)?.name;
            return (
              <article key={entry.id} className="card flex h-full flex-col overflow-hidden">
                <Link to={`/products/${product.id}`} className="aspect-[4/3] overflow-hidden bg-slate-100">
                  <LocalImage src={product.image_url} alt={product.name} className="h-full w-full object-cover transition hover:scale-105" />
                </Link>
                <div className="flex flex-1 flex-col p-5">
                  <Link to={`/products/${product.id}`} className="font-bold text-ink hover:text-brand-700">{product.name}</Link>
                  <p className="mt-1 text-xs text-slate-500">{product.category_name || "Product"} · {shopName || "Local shop"}</p>
                  <p className="mt-3 text-lg font-extrabold text-ink">{formatCurrency(product.price)}</p>
                  <p className="mt-1 text-xs text-slate-500">{inStock ? `${product.stock_quantity} ${product.unit} in stock` : "Out of stock"}</p>
                  <div className="mt-5 flex flex-wrap gap-2">
                    <Button variant="secondary" className="flex-1 px-3 py-2 text-xs" onClick={() => void addToCart(entry)} loading={busyId === entry.id} disabled={!inStock}>
                      <ShoppingCart className="h-3.5 w-3.5" /> Add to cart
                    </Button>
                    <Button variant="ghost" className="px-3 py-2 text-xs text-rose-600" onClick={() => setPendingRemoval(entry)} disabled={busyId === entry.id} aria-label={`Remove ${product.name} from wishlist`}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
      {wishlist.entries.length > 0 && <p className="mt-8 text-center text-xs text-slate-400"><ArrowRight className="mr-1 inline h-3 w-3" /> Adding to cart keeps the product saved in your wishlist.</p>}

      <ConfirmDialog
        open={Boolean(pendingRemoval)}
        title="Remove from wishlist?"
        message={`Remove “${pendingRemoval?.product.name ?? "this product"}” from your saved products?`}
        confirmLabel="Remove"
        busy={busyId !== null}
        onConfirm={() => void confirmRemove()}
        onCancel={() => setPendingRemoval(null)}
      />
    </div>
  );
}
