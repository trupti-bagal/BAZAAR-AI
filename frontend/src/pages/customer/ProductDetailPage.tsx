import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Heart, Minus, Plus, ShoppingCart, Store as StoreIcon } from "lucide-react";
import { Button, EmptyState, ErrorState, InlineNotice, LoadingState, StatusBadge } from "../../components/ui";
import { LocalImage } from "../../components/LocalImage";
import { useAuth } from "../../lib/auth";
import { useCart } from "../../lib/cart";
import { useWishlist } from "../../lib/wishlist";
import { galleryUrls, selectedGalleryUrl } from "../../lib/customerExperience";
import { useResource } from "../../hooks/useResource";
import { errorMessage, formatCurrency, formatDate } from "../../lib/format";
import type { Inventory, Product, ProductImage } from "../../types/api";

export function ProductDetailPage() {
  const { id } = useParams();
  const productId = Number(id);
  const product = useResource<Product>(productId ? `/products/${productId}` : null);
  const images = useResource<ProductImage[]>(productId ? `/products/${productId}/images` : null);
  const inventory = useResource<Inventory>(productId ? `/products/${productId}/inventory` : null);
  const { token, user } = useAuth();
  const isOtherRole = Boolean(user && user.role !== "customer");
  const { addItem } = useCart();
  const { isSaved, addProduct } = useWishlist();
  const [quantity, setQuantity] = useState(1);
  const [selectedImage, setSelectedImage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  useEffect(() => setSelectedImage(0), [productId, images.data]);

  if (!productId) return <div className="container-page py-12"><ErrorState message="Invalid product link." /></div>;
  if (product.loading) return <div className="container-page py-12"><LoadingState label="Loading product" /></div>;
  if (product.error) return <div className="container-page py-12"><ErrorState message={product.error} onRetry={product.reload} /></div>;
  if (!product.data) return <div className="container-page py-12"><EmptyState title="Product not found" /></div>;

  const detail = product.data;
  const gallery = galleryUrls(detail, images.data);
  const mainImage = selectedGalleryUrl(gallery, selectedImage);
  const saved = isSaved(detail.id);
  const maxQuantity = Math.max(detail.stock_quantity, 1);
  const inStock = detail.is_available && detail.stock_quantity > 0;

  async function handleAdd() {
    if (!token) {
      setNotice({ tone: "error", text: "Please sign in before adding products to your cart." });
      return;
    }
    if (isOtherRole) {
      setNotice({ tone: "error", text: "A customer account is required to shop." });
      return;
    }
    setBusy(true);
    try {
      await addItem(productId, quantity);
      setNotice({ tone: "success", text: `${quantity} item${quantity > 1 ? "s" : ""} added to your cart.` });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function handleWishlist() {
    if (!token) {
      setNotice({ tone: "error", text: "Please sign in to save products." });
      return;
    }
    if (isOtherRole) {
      setNotice({ tone: "error", text: "A customer account is required to save products." });
      return;
    }
    if (saved) {
      setNotice({ tone: "success", text: "Already saved to your wishlist." });
      return;
    }
    setBusy(true);
    try {
      await addProduct(detail.id, detail.store_id);
      setNotice({ tone: "success", text: "Saved to your wishlist." });
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <nav className="mb-6 text-sm text-slate-500" aria-label="Breadcrumb">
        <Link to="/products" className="hover:text-brand-700">Products</Link>
        <span className="mx-2">/</span>
        <span className="text-ink">{detail.name}</span>
      </nav>

      <div className="grid gap-10 lg:grid-cols-2">
        <div>
          <div className="card aspect-square overflow-hidden bg-slate-100">
            <LocalImage
              key={mainImage ?? "missing"}
              src={mainImage}
              alt={detail.name}
              className="h-full w-full object-cover"
            />
          </div>
          {gallery.length > 1 && (
            <div className="mt-4 flex gap-3 overflow-x-auto scrollbar-thin" role="group" aria-label="Product images">
              {gallery.map((url, index) => (
                <button
                  key={`${url}-${index}`}
                  type="button"
                  onClick={() => setSelectedImage(index)}
                  className={`h-20 w-20 shrink-0 overflow-hidden rounded-xl border-2 bg-white transition ${
                    selectedImage === index ? "border-brand-600 ring-2 ring-brand-100" : "border-line hover:border-brand-300"
                  }`}
                  aria-label={`Show ${detail.name} image ${index + 1}`}
                  aria-pressed={selectedImage === index}
                >
                  <LocalImage src={url} alt={`${detail.name} view ${index + 1}`} compact className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge value={inStock ? "available" : "out of stock"} />
            {detail.category_name && <span className="chip bg-slate-100 text-slate-600">{detail.category_name}</span>}
          </div>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">{detail.name}</h1>
          <p className="mt-3 text-sm text-slate-500">
            {detail.brand ? `${detail.brand} · ` : ""}SKU {detail.sku || "—"} · Added {formatDate(detail.created_at)}
          </p>
          <div className="mt-6 flex items-end gap-3">
            <span className="text-3xl font-extrabold text-ink">{formatCurrency(detail.price)}</span>
            {detail.compare_at_price && detail.compare_at_price > detail.price && (
              <span className="pb-1 text-lg text-slate-400 line-through">{formatCurrency(detail.compare_at_price)}</span>
            )}
          </div>
          <p className="mt-2 text-sm text-slate-500">Price per {detail.unit}</p>

          {detail.description && <p className="mt-6 leading-relaxed text-slate-600">{detail.description}</p>}

          <div className="mt-6 rounded-2xl border border-line bg-slate-50 p-4">
            <div className="flex items-center justify-between text-sm">
              <span className="font-semibold text-ink">Available stock</span>
              <span className={detail.stock_quantity > 0 ? "font-bold text-brand-700" : "font-bold text-rose-600"}>
                {inventory.data?.available_quantity ?? detail.stock_quantity} {detail.unit}
              </span>
            </div>
            {inventory.data && (
              <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-500">
                <span>Reserved: {inventory.data.reserved_quantity}</span>
                <span>Reorder level: {inventory.data.reorder_level}</span>
                <span>Updated: {formatDate(inventory.data.updated_at)}</span>
              </div>
            )}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <div className="inline-flex items-center rounded-xl border border-line bg-white">
              <button type="button" className="p-3 text-slate-500 disabled:opacity-40" onClick={() => setQuantity((value) => Math.max(1, value - 1))} disabled={quantity <= 1} aria-label="Decrease quantity"><Minus className="h-4 w-4" /></button>
              <span className="w-10 text-center text-sm font-bold" aria-live="polite">{quantity}</span>
              <button type="button" className="p-3 text-slate-500 disabled:opacity-40" onClick={() => setQuantity((value) => Math.min(maxQuantity, value + 1))} disabled={quantity >= maxQuantity} aria-label="Increase quantity"><Plus className="h-4 w-4" /></button>
            </div>
            <Button onClick={handleAdd} loading={busy} disabled={!inStock || isOtherRole} className="min-w-44">
              <ShoppingCart className="h-4 w-4" /> {isOtherRole ? "Customers only" : "Add to cart"}
            </Button>
            {!isOtherRole && (
              <Button variant="secondary" onClick={handleWishlist} loading={busy} aria-pressed={saved} aria-label={saved ? "Already saved to wishlist" : "Save to wishlist"}>
                <Heart className={`h-4 w-4 ${saved ? "fill-rose-500 text-rose-500" : ""}`} /> {saved ? "Saved" : "Save"}
              </Button>
            )}
          </div>

          {notice && <div className="mt-4"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div>}

          <div className="mt-8 flex items-center gap-3 rounded-2xl border border-line p-4">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-50 text-brand-700"><StoreIcon className="h-5 w-5" /></span>
            <div className="flex-1">
              <p className="text-sm font-bold text-ink">Sold by a verified marketplace shop</p>
              <p className="text-xs text-slate-500">Shop ID #{detail.store_id}</p>
            </div>
            <Link to={`/stores/${detail.store_id}`} className="btn-secondary px-3 py-2 text-xs">View shop</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
