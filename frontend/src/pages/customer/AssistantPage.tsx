import { useMemo, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  Bot,
  CircleAlert,
  Compass,
  ListChecks,
  MapPin,
  Send,
  ShoppingCart,
  Sparkles,
  Store as StoreIcon,
  Wallet,
} from "lucide-react";
import {
  Button,
  EmptyState,
  ErrorState,
  Field,
  InlineNotice,
  LoadingState,
  PageHeader,
  Select,
  TextInput,
} from "../../components/ui";
import { LocalImage } from "../../components/LocalImage";
import { useAllResource } from "../../hooks/useAllResource";
import { useResource } from "../../hooks/useResource";
import { useAuth } from "../../lib/auth";
import { useCart } from "../../lib/cart";
import {
  assistantChat,
  generateShoppingList,
  getAssistantRecommendations,
  getBudgetBasket,
  getPriceComparison,
} from "../../lib/api";
import {
  assistantStatusView,
  bestComparisonRow,
  cartAvailability,
  comparisonQueryFromPrompt,
  isComparisonPrompt,
  shoppingListMatches,
  type CartCandidate,
} from "../../lib/customerExperience";
import { MANUAL_LOCATION_PRESETS } from "../../lib/location";
import { errorMessage, formatCurrency } from "../../lib/format";
import type {
  AIChatItem,
  AIChatResponse,
  AIStatusResponse,
  AIRecommendationsResponse,
  BudgetBasketResponse,
  Category,
  GenerateShoppingListResponse,
  NearbyStoresResponse,
  PriceComparisonResponse,
  Product,
  Store,
} from "../../types/api";

interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text?: string;
  response?: AIChatResponse;
  error?: string;
}

const PROMPTS = [
  "Find Amul Taaza milk under ₹100",
  "Recommend a budget breakfast",
  "Compare milk across shops",
  "What can I buy under ₹300?",
];

function statusLabel(response: AIChatResponse): { label: string; tone: string } {
  if (response.ai_status === "ai") return { label: "AI answer · verified products", tone: "bg-brand-50 text-brand-700" };
  if (response.ai_status === "ai_unavailable") return { label: "AI unavailable · catalogue answer", tone: "bg-amber-50 text-amber-700" };
  return { label: "Catalogue answer", tone: "bg-slate-100 text-slate-600" };
}

function VerifiedAddButton({
  candidate,
  catalogue,
  canAdd,
  busy,
  onAdd,
}: {
  candidate: CartCandidate;
  catalogue: Product[] | null | undefined;
  canAdd: boolean;
  busy?: boolean;
  onAdd: () => void;
}) {
  const availability = cartAvailability(candidate, catalogue);
  const disabled = !canAdd || !availability.canAdd || Boolean(busy);
  const reason = !canAdd
    ? "Sign in as a customer to add products to your cart"
    : availability.canAdd
      ? `Add ${availability.product?.name ?? "product"} to cart`
      : availability.reason;

  return (
    <Button
      type="button"
      variant="secondary"
      className="px-3 py-2 text-xs"
      onClick={onAdd}
      disabled={disabled}
      loading={busy}
      title={reason}
      aria-label={reason}
    >
      <ShoppingCart className="h-3.5 w-3.5" /> Add
    </Button>
  );
}

function ItemStrip({
  item,
  catalogue,
  canAdd,
  busy,
  onAdd,
}: {
  item: AIChatItem;
  catalogue: Product[] | null | undefined;
  canAdd: boolean;
  busy?: boolean;
  onAdd: () => void;
}) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-line bg-white p-2.5 transition hover:border-brand-200 hover:bg-brand-50/40">
      <Link to={`/products/${item.product_id}`} className="flex min-w-0 flex-1 items-center gap-3">
        <span className="h-12 w-12 shrink-0 overflow-hidden rounded-lg bg-slate-100">
          <LocalImage src={item.image_url} alt={item.product_name} compact className="h-full w-full object-cover" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-bold text-ink">{item.product_name}</span>
          <span className="mt-0.5 block truncate text-xs text-slate-500">
            {item.brand ? `${item.brand} · ` : ""}{item.store_name || "Marketplace"} · {item.quantity} {item.unit}
          </span>
        </span>
      </Link>
      <span className="shrink-0 text-right">
        <span className="block text-sm font-extrabold text-ink">{formatCurrency(item.price * item.quantity)}</span>
        <span className={`block text-[10px] font-bold ${item.is_available ? "text-brand-700" : "text-rose-600"}`}>
          {item.is_available ? "In stock" : "Out of stock"}
        </span>
      </span>
      <VerifiedAddButton
        candidate={item}
        catalogue={catalogue}
        canAdd={canAdd}
        busy={busy}
        onAdd={onAdd}
      />
    </div>
  );
}

export function AssistantPage() {
  const { token, user } = useAuth();
  const { addItem } = useCart();
  const canAddToCart = Boolean(token && user?.role === "customer");
  const messageId = useRef(2);
  const nextMessageId = () => messageId.current++;

  const [message, setMessage] = useState("");
  const [budget, setBudget] = useState("");
  const [storeId, setStoreId] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 1,
      role: "assistant",
      text: "Ask for a product, a budget, a comparison or a recommendation. I only suggest items that exist in the live marketplace catalogue.",
    },
  ]);

  const status = useResource<AIStatusResponse>("/ai/status");
  const stores = useAllResource<Store>("/stores");
  const products = useAllResource<Product>("/products");
  const categories = useResource<Category[]>("/categories");

  const [recommendations, setRecommendations] = useState<AIRecommendationsResponse | null>(null);
  const [basket, setBasket] = useState<BudgetBasketResponse | null>(null);
  const [comparison, setComparison] = useState<PriceComparisonResponse | null>(null);
  const [toolNotice, setToolNotice] = useState<string | null>(null);
  const [toolBusy, setToolBusy] = useState<string | null>(null);
  const [addingId, setAddingId] = useState<string | null>(null);
  const [compareName, setCompareName] = useState("Amul Taaza");
  const [shoppingQuery, setShoppingQuery] = useState("milk and atta");
  const [shoppingList, setShoppingList] = useState<GenerateShoppingListResponse | null>(null);
  const [nearbyPresetId, setNearbyPresetId] = useState(MANUAL_LOCATION_PRESETS[0].id);

  const nearbyOrigin =
    MANUAL_LOCATION_PRESETS.find((preset) => preset.id === nearbyPresetId) ?? MANUAL_LOCATION_PRESETS[0];
  const nearbyStores = useResource<NearbyStoresResponse>(
    `/ai/nearby-stores?latitude=${nearbyOrigin.latitude}&longitude=${nearbyOrigin.longitude}&radius_km=50`,
  );

  const categoryCounts = useMemo(() => {
    const storeCategories = new Map((stores.data ?? []).map((store) => [store.id, store.category_id]));
    const counts = new Map<number, number>();
    (products.data ?? []).forEach((product) => {
      const categoryId = storeCategories.get(product.store_id);
      if (categoryId) counts.set(categoryId, (counts.get(categoryId) ?? 0) + 1);
    });
    return counts;
  }, [products.data, stores.data]);

  const statusView = assistantStatusView(status.data, status.loading, status.error);
  const bestComparison = bestComparisonRow(comparison);
  const listMatches = shoppingListMatches(shoppingList?.items, products.data);

  async function loadShoppingList() {
    if (!shoppingQuery.trim()) {
      setToolNotice("Describe the shopping list you want first.");
      return;
    }
    setToolBusy("shopping-list");
    setToolNotice(null);
    try {
      setShoppingList(await generateShoppingList(shoppingQuery.trim()));
    } catch (cause) {
      setShoppingList(null);
      setToolNotice(`Could not plan a shopping list: ${errorMessage(cause)}`);
    } finally {
      setToolBusy(null);
    }
  }

  async function addVerifiedProduct(candidate: CartCandidate, key: string) {
    if (!canAddToCart) {
      setToolNotice("Sign in as a customer before adding suggested products to your cart.");
      return;
    }
    const availability = cartAvailability(candidate, products.data);
    if (!availability.canAdd || !availability.product) {
      setToolNotice(`Not added to cart: ${availability.reason}.`);
      return;
    }
    setAddingId(key);
    setToolNotice(null);
    try {
      await addItem(availability.product.id, 1);
      setToolNotice(`${availability.product.name} was verified in the catalogue and added to your cart.`);
    } catch (cause) {
      setToolNotice(`Could not add ${availability.product.name}: ${errorMessage(cause)}`);
    } finally {
      setAddingId(null);
    }
  }

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    const history = messages
      .filter((entry) => entry.text)
      .slice(-6)
      .map((entry) => ({ role: entry.role, text: entry.text as string }));
    setMessages((current) => [...current, { id: nextMessageId(), role: "user", text: trimmed }]);
    setMessage("");

    // Quick comparison prompts use the price-comparison endpoint, not a chat answer.
    if (isComparisonPrompt(trimmed)) {
      const query = comparisonQueryFromPrompt(trimmed);
      setCompareName(query);
      setMessages((current) => [
        ...current,
        {
          id: nextMessageId(),
          role: "assistant",
          text: `Showing a live price comparison for “${query}” in the comparison panel.`,
        },
      ]);
      await loadComparison(query);
      return;
    }

    setBusy(true);
    try {
      const response = await assistantChat(
        {
          message: trimmed,
          store_id: storeId ? Number(storeId) : null,
          budget_limit: budget ? Number(budget) : null,
          conversation_history: history,
        },
        token,
      );
      setMessages((current) => [
        ...current,
        { id: nextMessageId(), role: "assistant", response },
      ]);
    } catch (cause) {
      setMessages((current) => [
        ...current,
        {
          id: nextMessageId(),
          role: "assistant",
          error: `The assistant service is unavailable: ${errorMessage(cause)} No AI-generated answer was shown.`,
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void sendMessage(message);
  }

  async function loadRecommendations(store?: number | null) {
    if (!token) {
      setToolNotice("Sign in as a customer to get recommendations based on your real order history.");
      return;
    }
    setToolBusy("recommendations");
    setToolNotice(null);
    try {
      setRecommendations(await getAssistantRecommendations(token, store ?? null));
    } catch (cause) {
      setRecommendations(null);
      setToolNotice(`Could not load recommendations: ${errorMessage(cause)}`);
    } finally {
      setToolBusy(null);
    }
  }

  async function loadBasket() {
    if (!storeId) {
      setToolNotice("Choose a shop first.");
      return;
    }
    const amount = Number(budget || 500);
    if (!Number.isFinite(amount) || amount <= 0) {
      setToolNotice("Enter a positive budget amount.");
      return;
    }
    setToolBusy("basket");
    setToolNotice(null);
    try {
      setBasket(await getBudgetBasket(Number(storeId), amount));
    } catch (cause) {
      setBasket(null);
      setToolNotice(`Could not build a budget basket: ${errorMessage(cause)}`);
    } finally {
      setToolBusy(null);
    }
  }

  async function loadComparison(productName: string) {
    if (!productName.trim()) return;
    setToolBusy("comparison");
    setToolNotice(null);
    try {
      setComparison(await getPriceComparison(productName.trim()));
    } catch (cause) {
      setComparison(null);
      setToolNotice(`Could not compare prices: ${errorMessage(cause)}`);
    } finally {
      setToolBusy(null);
    }
  }

  return (
    <div className="container-page py-10 sm:py-14">
      <PageHeader
        eyebrow="AI shopping assistant"
        title="Ask BAZAAR AI"
        description="Natural-language search, real product recommendations, budget baskets and price comparisons from live shop data."
      />

      <div className="mb-7 flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-white p-4">
        <span className={`grid h-10 w-10 place-items-center rounded-xl ${statusView.showModel ? "bg-brand-50 text-brand-700" : "bg-amber-50 text-amber-700"}`}>
          <Bot className="h-5 w-5" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-bold text-ink">{statusView.label}</p>
          <p className="mt-0.5 text-xs text-slate-500">{statusView.detail}</p>
        </div>
        {statusView.showModel && status.data && (
          <span className="chip bg-brand-50 text-brand-700">
            {status.data.provider} · {status.data.model}
          </span>
        )}
        {!statusView.showModel && status.data && (
          <span className="chip bg-amber-50 text-amber-700">No LLM model in use</span>
        )}
      </div>

      {toolNotice && (
        <div className="mb-5">
          <InlineNotice tone="info">{toolNotice}</InlineNotice>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)]">
        <section className="card flex min-h-[620px] flex-col overflow-hidden">
          <header className="flex items-center justify-between gap-3 border-b border-line bg-slate-50 px-5 py-4">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Shopping conversation</h2>
            </div>
            <span className="text-[11px] font-semibold text-slate-500">Verified catalogue context</span>
          </header>

          <div className="flex-1 space-y-4 overflow-y-auto bg-canvas p-5" aria-live="polite">
            {messages.map((entry) => (
              <div key={entry.id} className={`flex ${entry.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[92%] rounded-2xl px-4 py-3 text-sm shadow-sm ${
                  entry.role === "user"
                    ? "bg-brand-700 text-white"
                    : "border border-line bg-white text-slate-700"
                }`}>
                  {entry.text && <p className="whitespace-pre-line">{entry.text}</p>}
                  {entry.error && (
                    <p className="flex gap-2 text-rose-700">
                      <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" /> {entry.error}
                    </p>
                  )}
                  {entry.response && (
                    <>
                      <span className={`mb-2 inline-block rounded-full px-2.5 py-1 text-[10px] font-bold ${statusLabel(entry.response).tone}`}>
                        {statusLabel(entry.response).label}
                      </span>
                      {entry.response.notice && (
                        <p className="mb-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{entry.response.notice}</p>
                      )}
                      <p className="whitespace-pre-line leading-relaxed">{entry.response.response_text}</p>
                      {entry.response.items.length > 0 && (
                        <div className="mt-3 space-y-2">
                          {entry.response.items.slice(0, 5).map((item) => (
                            <ItemStrip
                              key={`${item.product_id}-${item.alternative_product_id ?? "primary"}`}
                              item={item}
                              catalogue={products.data}
                              canAdd={canAddToCart}
                              busy={addingId === `chat-${item.product_id}`}
                              onAdd={() => void addVerifiedProduct(item, `chat-${item.product_id}`)}
                            />
                          ))}
                        </div>
                      )}
                      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                        <span className="font-bold text-ink">Subtotal {formatCurrency(entry.response.total_subtotal)}</span>
                        {entry.response.budget_feedback && <span className="text-slate-500">{entry.response.budget_feedback}</span>}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        {entry.response.suggested_replies.slice(0, 3).map((reply) => (
                          <button
                            key={reply}
                            type="button"
                            onClick={() => void sendMessage(reply)}
                            className="rounded-full border border-line px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:border-brand-200 hover:text-brand-700"
                          >
                            {reply}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                </div>
              </div>
            ))}
            {busy && <LoadingState label="Checking live catalogue" />}
          </div>

          <div className="border-t border-line bg-white p-4">
            <div className="mb-3 flex flex-wrap gap-2">
              {PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => void sendMessage(prompt)}
                  className="rounded-full bg-slate-100 px-3 py-1.5 text-[11px] font-semibold text-slate-600 hover:bg-brand-50 hover:text-brand-700"
                >
                  {prompt}
                </button>
              ))}
            </div>
            <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
              <TextInput
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Ask for a product, budget or comparison…"
                aria-label="Assistant message"
                className="flex-1"
              />
              <Button type="submit" loading={busy} disabled={!message.trim()}>
                <Send className="h-4 w-4" /> Ask
              </Button>
            </form>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Field label="Budget limit (₹)" htmlFor="assistant-budget">
                <TextInput
                  id="assistant-budget"
                  type="number"
                  min="0"
                  step="1"
                  value={budget}
                  onChange={(event) => setBudget(event.target.value)}
                  placeholder="Optional"
                />
              </Field>
              <Field label="Limit to shop" htmlFor="assistant-store">
                <Select
                  id="assistant-store"
                  value={storeId}
                  onChange={(event) => setStoreId(event.target.value)}
                >
                  <option value="">All approved shops</option>
                  {(stores.data ?? []).map((store) => (
                    <option key={store.id} value={store.id}>{store.name}</option>
                  ))}
                </Select>
              </Field>
            </div>
          </div>
        </section>

        <aside className="space-y-6">
          <section className="card p-5">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Category ideas</h2>
            </div>
            {categories.loading && <LoadingState label="Loading categories" />}
            {categories.error && <ErrorState message={categories.error} />}
            {categories.data && categories.data.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {categories.data.map((category) => (
                  <button
                    key={category.id}
                    type="button"
                    onClick={() => void sendMessage(`Show me ${category.name} products`)}
                    className="rounded-xl border border-line px-3 py-2 text-left text-xs font-semibold text-slate-600 hover:border-brand-200 hover:text-brand-700"
                  >
                    {category.name}
                    <span className="ml-1.5 text-slate-400">{categoryCounts.get(category.id) ?? 0}</span>
                  </button>
                ))}
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center gap-2">
              <ListChecks className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Shopping list</h2>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Turn a request into items, then add only products matched to real in-stock catalogue entries.
            </p>
            <div className="mt-4">
              <Field label="List request" htmlFor="shopping-list-query">
                <TextInput
                  id="shopping-list-query"
                  value={shoppingQuery}
                  onChange={(event) => setShoppingQuery(event.target.value)}
                  placeholder="e.g. milk and atta"
                />
              </Field>
            </div>
            <Button className="mt-4 w-full" variant="secondary" loading={toolBusy === "shopping-list"} onClick={() => void loadShoppingList()}>
              Plan shopping list
            </Button>
            {shoppingList && (
              <div className="mt-4 space-y-2">
                <p className="text-[11px] text-slate-400">
                  {shoppingList.source === "ai" ? "LLM-generated suggestions" : "Catalogue-grounded suggestions"} · verified against current stock
                </p>
                {listMatches.length === 0 && (
                  <EmptyState title="No in-stock matches" description="Try naming common catalogue products such as milk, atta or notebooks." />
                )}
                {listMatches.map((match, index) => (
                  <div key={`${match.item.name}-${index}`} className="flex items-center gap-2 rounded-xl border border-line p-3">
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-bold text-ink">{match.item.name}</span>
                      <span className="mt-0.5 block truncate text-xs text-slate-500">
                        {match.product
                          ? `${match.product.name} · ${formatCurrency(match.product.price)}`
                          : "No in-stock catalogue match"}
                      </span>
                    </span>
                    {match.product && (
                      <VerifiedAddButton
                        candidate={match.product}
                        catalogue={products.data}
                        canAdd={canAddToCart}
                        busy={addingId === `list-${match.product.id}`}
                        onAdd={() => void addVerifiedProduct(match.product!, `list-${match.product!.id}`)}
                      />
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center gap-2">
              <MapPin className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Nearby shops</h2>
            </div>
            <p className="mt-1 text-xs text-slate-500">Approximate demo localities; distances use saved shop coordinates.</p>
            <div className="mt-4">
              <Field label="Starting point" htmlFor="nearby-origin">
                <Select id="nearby-origin" value={nearbyPresetId} onChange={(event) => setNearbyPresetId(event.target.value)}>
                  {MANUAL_LOCATION_PRESETS.map((preset) => (
                    <option key={preset.id} value={preset.id}>{preset.label}</option>
                  ))}
                </Select>
              </Field>
            </div>
            {nearbyStores.loading && <LoadingState label="Finding nearby shops" />}
            {nearbyStores.error && <ErrorState message={nearbyStores.error} onRetry={nearbyStores.reload} />}
            {nearbyStores.data && nearbyStores.data.stores.length === 0 && (
              <EmptyState title="No approved shops nearby" description="Try a larger locality or browse the full shop directory." />
            )}
            {nearbyStores.data && nearbyStores.data.stores.length > 0 && (
              <div className="mt-4 space-y-2">
                {nearbyStores.data.stores.slice(0, 5).map((store) => (
                  <div key={store.store_id} className="flex items-center gap-2 rounded-xl border border-line p-3">
                    <span className="min-w-0 flex-1">
                      <Link to={`/stores/${store.store_id}`} className="block truncate text-sm font-bold text-ink hover:text-brand-700">{store.name}</Link>
                      <span className="mt-0.5 block truncate text-xs text-slate-500">
                        {store.distance_km.toFixed(1)} km · {store.is_open ? "Open now" : "Currently closed"}
                      </span>
                    </span>
                    <span className="shrink-0 text-right text-xs text-slate-500">
                      <span className="block font-bold text-ink">{formatCurrency(store.delivery_fee)}</span>
                      delivery
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">For you</h2>
            </div>
            <p className="mt-1 text-xs text-slate-500">Based on real order history, not invented preferences. Adds use live catalogue stock.</p>
            <Button
              className="mt-4 w-full"
              variant="secondary"
              loading={toolBusy === "recommendations"}
              onClick={() => void loadRecommendations(storeId ? Number(storeId) : null)}
            >
              Get recommendations
            </Button>
            {recommendations && (
              <div className="mt-4 space-y-2">
                {(recommendations.recommendations.length ? recommendations.recommendations : recommendations.complementary_products).slice(0, 4).map((item) => (
                  <div key={item.id} className="flex items-center gap-2 rounded-xl border border-line p-3 hover:border-brand-200">
                    <Link to={`/products/${item.id}`} className="min-w-0 flex-1">
                      <p className="truncate text-sm font-bold text-ink">{item.name}</p>
                      <p className="mt-0.5 truncate text-xs text-slate-500">{formatCurrency(item.price)} · {item.reason}</p>
                    </Link>
                    <VerifiedAddButton
                      candidate={item}
                      catalogue={products.data}
                      canAdd={canAddToCart}
                      busy={addingId === `rec-${item.id}`}
                      onAdd={() => void addVerifiedProduct(item, `rec-${item.id}`)}
                    />
                  </div>
                ))}
                {!recommendations.recommendations.length && !recommendations.complementary_products.length && (
                  <EmptyState title="No personal history yet" description="Place an order to unlock personalised suggestions." />
                )}
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center gap-2">
              <Wallet className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Budget basket</h2>
            </div>
            <p className="mt-1 text-xs text-slate-500">Build a basket from one shop’s actual stock and prices.</p>
            <Field label="Shop" htmlFor="basket-store">
              <Select id="basket-store" value={storeId} onChange={(event) => setStoreId(event.target.value)}>
                <option value="">Choose a shop</option>
                {(stores.data ?? []).map((store) => (
                  <option key={store.id} value={store.id}>{store.name}</option>
                ))}
              </Select>
            </Field>
            <div className="mt-3">
              <Field label="Target budget (₹)" htmlFor="basket-budget">
                <TextInput
                  id="basket-budget"
                  type="number"
                  min="1"
                  value={budget}
                  onChange={(event) => setBudget(event.target.value)}
                  placeholder="500"
                />
              </Field>
            </div>
            <Button className="mt-4 w-full" variant="secondary" loading={toolBusy === "basket"} onClick={() => void loadBasket()}>
              Build basket
            </Button>
            {basket && basket.basket_items.length === 0 && (
              <div className="mt-4">
                <EmptyState
                  title="No products fit this basket"
                  description="Raise the budget or choose a shop with more in-stock products."
                />
              </div>
            )}
            {basket && basket.basket_items.length > 0 && (
              <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs">
                <p className="font-bold text-ink">
                  {formatCurrency(basket.total_spent)} of {formatCurrency(basket.target_budget)} · {formatCurrency(basket.remaining_balance)} left
                </p>
                <ul className="mt-2 space-y-2 text-slate-600">
                  {basket.basket_items.slice(0, 5).map((item) => (
                    <li key={item.product_id} className="flex items-center gap-2">
                      <Link to={`/products/${item.product_id}`} className="min-w-0 flex-1 truncate">{item.name} · {formatCurrency(item.price)}</Link>
                      <VerifiedAddButton
                        candidate={item}
                        catalogue={products.data}
                        canAdd={canAddToCart}
                        busy={addingId === `basket-${item.product_id}`}
                        onAdd={() => void addVerifiedProduct(item, `basket-${item.product_id}`)}
                      />
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <section className="card p-5">
            <div className="flex items-center gap-2">
              <StoreIcon className="h-4 w-4 text-brand-700" aria-hidden="true" />
              <h2 className="font-extrabold text-ink">Compare prices</h2>
            </div>
            <div className="mt-4">
              <Field label="Product name" htmlFor="compare-product">
                <TextInput id="compare-product" value={compareName} onChange={(event) => setCompareName(event.target.value)} />
              </Field>
            </div>
            <Button className="mt-4 w-full" variant="secondary" loading={toolBusy === "comparison"} onClick={() => void loadComparison(compareName)}>
              Compare across shops
            </Button>
            {comparison && (
              <div className="mt-4 space-y-2">
                {bestComparison && (
                  <div className="rounded-xl border border-brand-200 bg-brand-50 p-3 text-xs" aria-label="Best price option">
                    <p className="font-bold text-brand-800">Best option: {formatCurrency(bestComparison.total)}</p>
                    <p className="mt-1 text-brand-700">
                      <Link to={`/products/${bestComparison.product_id}`} className="underline">{bestComparison.product_name}</Link>
                      {" at "}
                      <Link to={`/stores/${bestComparison.store_id}`} className="underline">{bestComparison.store_name}</Link>
                    </p>
                  </div>
                )}
                {comparison.note && <p className="text-[11px] text-slate-400">{comparison.note}</p>}
                {comparison.stores.length === 0 && <p className="text-xs text-slate-500">No approved shop is offering that exact item right now.</p>}
                {comparison.stores.slice(0, 5).map((result, index) => {
                  const isBest = Boolean(
                    bestComparison &&
                    bestComparison.product_id === result.product_id &&
                    bestComparison.store_id === result.store_id,
                  );
                  return (
                    <div key={`${result.store_id}-${result.product_id}-${index}`} className={`flex items-center justify-between gap-2 rounded-xl border p-3 text-xs ${isBest ? "border-brand-300 bg-brand-50/40" : "border-line"}`}>
                      <span className="min-w-0">
                        <Link to={`/stores/${result.store_id}`} className="block truncate font-bold text-ink hover:text-brand-700">{result.store_name}</Link>
                        <Link to={`/products/${result.product_id}`} className="block truncate text-slate-500 hover:text-brand-700">{result.product_name}</Link>
                        <span className="block text-slate-500">{result.city || "Marketplace"}</span>
                      </span>
                      <span className="shrink-0 text-right">
                        <span className="block font-extrabold text-ink">{formatCurrency(result.total)}</span>
                        {isBest && <span className="mt-0.5 block text-[10px] font-bold text-brand-700">Best price</span>}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
