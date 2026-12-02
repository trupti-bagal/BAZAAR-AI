export interface HealthResponse {
  status: string;
  platform: string;
  tagline: string;
  version: string;
}

export type Role = "customer" | "shopkeeper" | "admin";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  phone?: string | null;
  is_active: boolean;
  created_at?: string;
  role_id?: number | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  password: string;
  role: Extract<Role, "customer" | "shopkeeper">;
  phone?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface Paginated<T> {
  success: boolean;
  data: T[];
  meta: PaginationMeta;
  message?: string | null;
}

export interface MessageResponse {
  success: boolean;
  message: string;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  icon: string;
  description?: string | null;
  is_active: boolean;
  store_count?: number;
  product_count?: number;
}

export interface CategoryPayload {
  name: string;
  slug: string;
  icon?: string;
  description?: string | null;
  is_active?: boolean;
}

export interface Store {
  id: number;
  shopkeeper_id: number;
  category_id: number;
  name: string;
  description?: string | null;
  address: string;
  city: string;
  state: string;
  pincode: string;
  phone: string;
  email?: string | null;
  banner_url?: string | null;
  logo_url?: string | null;
  opens_at?: string | null;
  closes_at?: string | null;
  delivery_enabled: boolean;
  pickup_enabled: boolean;
  min_order_amount: number;
  delivery_fee: number;
  latitude?: number | null;
  longitude?: number | null;
  rating?: number | null;
  average_rating?: number | null;
  review_count?: number;
  is_verified: boolean;
  verification_status: string;
  rejection_reason?: string | null;
  created_at: string;
  updated_at?: string | null;
  category_name?: string | null;
  category_icon?: string | null;
  distance_km?: number | null;
  owner_full_name?: string | null;
  owner_email?: string | null;
  owner_phone?: string | null;
  owner_joined_at?: string | null;
}

export type StorePayload = Partial<
  Pick<
    Store,
    | "name"
    | "category_id"
    | "description"
    | "address"
    | "city"
    | "state"
    | "pincode"
    | "phone"
    | "email"
    | "banner_url"
    | "logo_url"
    | "opens_at"
    | "closes_at"
    | "delivery_enabled"
    | "pickup_enabled"
    | "min_order_amount"
    | "delivery_fee"
    | "latitude"
    | "longitude"
  >
>;

export interface Product {
  id: number;
  store_id: number;
  name: string;
  description?: string | null;
  sku?: string | null;
  brand?: string | null;
  category_name?: string | null;
  price: number;
  compare_at_price?: number | null;
  cost_price?: number | null;
  stock_quantity: number;
  low_stock_threshold: number;
  is_available: boolean;
  approval_status?: string;
  approval_rejected_reason?: string | null;
  image_url?: string | null;
  unit: string;
  created_at: string;
  updated_at?: string | null;
  store_name?: string;
}

export interface ProductPayload {
  name?: string;
  description?: string | null;
  sku?: string | null;
  brand?: string | null;
  category_name?: string | null;
  price?: number;
  compare_at_price?: number | null;
  cost_price?: number | null;
  stock_quantity?: number;
  low_stock_threshold?: number;
  is_available?: boolean;
  image_url?: string | null;
  unit?: string;
}

export interface ProductImage {
  id: number;
  product_id: number;
  image_url: string;
  alt_text?: string | null;
  sort_order: number;
  is_primary: boolean;
  created_at: string;
}

export interface Inventory {
  id: number;
  product_id: number;
  quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  low_stock_threshold: number;
  reorder_level: number;
  unit_cost: number | null;
  updated_at: string;
}

export interface CartItem {
  id: number;
  product_id: number;
  product_name: string;
  shop_id: number;
  shop_name: string;
  image_url?: string | null;
  unit: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  available_stock: number;
  is_available: boolean;
}

export interface Cart {
  id: number;
  items: CartItem[];
  item_count: number;
  shop_count: number;
  subtotal: number;
  created_at: string;
  updated_at: string;
}

export interface CartEnvelope {
  success: boolean;
  message: string;
  data: Cart;
}

export interface OrderItem {
  id: number;
  product_id?: number | null;
  product_name: string;
  unit_price: number;
  quantity: number;
  total_price: number;
  unit: string;
}

export interface Order {
  id: number;
  order_number: string;
  customer_id: number;
  customer_name?: string | null;
  customer_phone?: string | null;
  store_id: number;
  store_name?: string | null;
  store_phone?: string | null;
  store_address?: string | null;
  subtotal: number;
  delivery_fee: number;
  discount: number;
  total_amount: number;
  status: string;
  order_type: string;
  payment_method: string;
  payment_status: string;
  payment_ref?: string | null;
  delivery_address?: string | null;
  customer_notes?: string | null;
  shopkeeper_notes?: string | null;
  customer_email?: string | null;
  store_email?: string | null;
  created_at: string;
  updated_at?: string | null;
  items: OrderItem[];
}

export interface OrderTrack {
  order_id: number;
  order_number: string;
  order_status: string;
  tracker_status: string | null;
  eta_label: string | null;
  estimated_arrival_at: string | null;
  events: Array<{
    id: number;
    event_type: string;
    note: string | null;
    latitude: number | null;
    longitude: number | null;
    created_at: string;
  }>;
}

export interface WishlistItem {
  id: number;
  store_id: number;
  product_id: number;
  added_at: string;
  product: Product;
}

export interface Address {
  id: number;
  user_id: number;
  label: "home" | "work" | "other";
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  pincode: string;
  country: string;
  phone?: string | null;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export type AddressPayload = {
  label?: "home" | "work" | "other";
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  pincode: string;
  country?: string;
  phone?: string | null;
  is_default?: boolean;
};

export interface Review {
  id: number;
  store_id?: number | null;
  product_id?: number | null;
  customer_id?: number | null;
  rating: number;
  comment?: string | null;
  customer_name?: string | null;
  is_approved: boolean;
  review_type?: string;
  created_at: string;
}

export interface StoreReviewSummary {
  store_id: number;
  average_rating: number | null;
  review_count: number;
  reviews: Array<{
    id: number;
    store_id: number;
    customer_id: number | null;
    rating: number;
    comment: string | null;
    customer_name: string | null;
    created_at: string;
  }>;
}

export interface NotificationItem {
  id: number;
  user_id: number;
  title: string;
  message: string;
  type: string;
  is_read: boolean;
  related_entity: string | null;
  related_id: number | null;
  created_at: string;
}

export interface AdminOverview {
  total_users: number;
  total_shops: number;
  total_products: number;
  total_orders: number;
  total_reviews: number;
  pending_shops: number;
  unread_notifications: number;
}

export interface AdminAnalytics {
  total_stores: number;
  approved_stores: number;
  pending_stores: number;
  rejected_stores: number;
  suspended_stores?: number;
  total_customers: number;
  total_shopkeepers: number;
  total_products: number;
  active_products: number;
  inactive_products: number;
  low_stock_products: number;
  total_orders: number;
  total_gmv: number;
  cod_order_value: number;
  orders_by_status: Array<{
    status: string;
    order_count: number;
    revenue: number;
  }>;
  most_popular_categories: Array<{
    category_name: string;
    units_sold: number;
    revenue: number;
  }>;
  top_performing_shops: Array<{
    store_id: number;
    store_name: string;
    total_sales: number;
    order_count: number;
  }>;
  open_complaints: number;
  category_distribution: Array<{
    category_id: number;
    name: string;
    icon: string;
    store_count: number;
  }>;
  recent_orders: Array<{
    id: number;
    order_number: string;
    customer_name: string;
    store_name: string;
    total_amount: number;
    status: string;
    created_at: string;
  }>;
  recent_registrations: Array<{
    id: number;
    full_name: string;
    email: string;
    role: string;
    is_active: boolean;
    created_at: string | null;
  }>;
}

export interface RoleRecord {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
}

export interface ShopkeeperAnalytics {
  has_store: boolean;
  store_name?: string;
  store_verified?: boolean;
  verification_status?: string;
  total_sales: number;
  today_sales: number;
  total_orders: number;
  active_orders: number;
  total_products: number;
  low_stock_count: number;
  customers_count: number;
  recent_orders: Array<{
    id: number;
    order_number: string;
    customer_name: string;
    total_amount: number;
    status: string;
    order_type: string;
    payment_status: string;
    created_at: string;
  }>;
}

export interface ShopkeeperCustomerStat {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  orders_count: number;
  total_spent: number;
  last_order_date: string;
}

export interface PredictiveBI {
  store_id: number;
  store_name: string;
  sales_velocity_score: string;
  sales_trend: string;
  total_active_orders: number;
  daily_sales_series: Array<{ date: string; amount: number }>;
  category_breakdown: Array<{ category: string; units_sold: number; share_pct: number }>;
  fast_moving_products: Array<{
    id: number;
    name: string;
    units_sold: number;
    revenue_generated: number;
    current_stock: number;
  }>;
  slow_moving_products: Array<{
    id: number;
    name: string;
    units_sold: number;
    current_stock: number;
    recommendation: string;
  }>;
  demand_forecast_7d: Array<{
    product_id: number;
    product_name: string;
    current_stock: number;
    historical_sold: number;
    forecast_demand_7d: number;
    unit: string;
    days_until_stockout: number | null;
  }>;
  restock_recommendations: Array<{
    product_id: number;
    product_name: string;
    current_stock: number;
    recommended_reorder_qty: number;
    urgency: "High" | "Medium";
    estimated_procurement_cost: number;
  }>;
  strategic_insights: string[];
  forecast_note: string | null;
}

export interface StockAlerts {
  store_id: number;
  store_name: string;
  total_low_stock: number;
  total_predicted_stockouts: number;
  notifications: Array<{
    notification_type: string;
    severity: string;
    product_id: number;
    product_name: string;
    current_stock: number;
    low_stock_threshold: number;
    predicted_days_out: number | null;
    forecast_demand_7d: number | null;
    message: string;
  }>;
}

export interface NearbyStore {
  store_id: number;
  name: string;
  description: string | null;
  address: string;
  city: string;
  state: string;
  pincode: string;
  category_name: string | null;
  category_icon: string | null;
  logo_url: string | null;
  banner_url: string | null;
  latitude: number;
  longitude: number;
  rating: number | null;
  average_rating: number | null;
  review_count: number;
  delivery_fee: number;
  min_order_amount: number;
  opens_at: string | null;
  closes_at: string | null;
  delivery_enabled: boolean;
  pickup_enabled: boolean;
  is_verified: boolean;
  verification_status: string;
  distance_km: number;
  is_open: boolean;
}

export interface NearbyStoresResponse {
  latitude: number;
  longitude: number;
  radius_km: number;
  sort_by: string;
  total: number;
  stores: NearbyStore[];
}

export type AssistantMode = "ai" | "catalogue_assistant" | "ai_unavailable";

export interface AIChatItem {
  product_id: number;
  product_name: string;
  price: number;
  quantity: number;
  stock_quantity: number;
  unit: string;
  is_available: boolean;
  alternative_product_id?: number | null;
  alternative_name?: string | null;
  alternative_price?: number | null;
  brand?: string | null;
  image_url?: string | null;
  store_name?: string | null;
  score?: number;
}

export interface AIChatResponse {
  response_text: string;
  language: string;
  items: AIChatItem[];
  total_subtotal: number;
  budget_limit?: number | null;
  is_within_budget: boolean;
  budget_feedback?: string | null;
  suggested_replies: string[];
  personalization_context?: string | null;
  source: "ai" | "heuristic";
  ai_status: AssistantMode;
  notice?: string | null;
}

export interface AIStatusResponse {
  configured: boolean;
  provider: string;
  model: string;
  mode: "llm" | "catalogue_fallback";
  notice: string;
  /** True when a provider is configured but its last call failed. */
  degraded?: boolean;
}

export interface GenerateShoppingListItem {
  name: string;
  quantity?: number;
  unit?: string | null;
  category?: string | null;
}

export interface GenerateShoppingListResponse {
  items: GenerateShoppingListItem[];
  source: "ai" | "heuristic";
  note?: string | null;
}

export interface AIRecommendationItem {
  id: number;
  name: string;
  price: number;
  unit: string;
  category?: string | null;
  reason: string;
  stock_quantity: number;
  image_url?: string | null;
}

export interface AIRecommendationsResponse {
  store_id?: number | null;
  store_name?: string | null;
  customer_id?: number | null;
  source: string;
  avg_order_value?: number | null;
  recommendations: AIRecommendationItem[];
  complementary_products: AIRecommendationItem[];
  past_orders_summary: Array<Record<string, unknown>>;
}

export interface BudgetBasketItem {
  product_id: number;
  name: string;
  price: number;
  unit: string;
  category?: string | null;
  image_url?: string | null;
  stock_quantity: number;
}

export interface BudgetBasketResponse {
  target_budget: number;
  total_spent: number;
  remaining_balance: number;
  basket_items: BudgetBasketItem[];
}

export interface PriceComparisonResult {
  product_id: number;
  product_name: string;
  unit: string;
  store_id: number;
  store_name: string;
  city?: string | null;
  price: number;
  total: number;
  stock_quantity: number;
  is_available: boolean;
}

export interface PriceComparisonResponse {
  product: string;
  quantity: number;
  stores: PriceComparisonResult[];
  best_option?: Record<string, unknown> | null;
  note?: string | null;
}
