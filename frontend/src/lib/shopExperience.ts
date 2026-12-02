/** Pure helpers for Stage 3 shop-owner workflows, shared by pages and tests. */

import { titleCase } from "./format";
import { TERMINAL_ORDER_STATUSES, availableTransitions } from "./orderStatus";

export interface ShopProductFormValues {
  name: string;
  category_name: string;
  price: string;
  compare_at_price: string;
  cost_price: string;
  stock_quantity: string;
  low_stock_threshold: string;
  image_url: string;
  unit?: string;
}

export type ShopProductFormErrors = Partial<Record<keyof ShopProductFormValues, string>>;

function nonNegativeNumber(raw: string): number | null {
  if (!String(raw).trim()) return null;
  const value = Number(raw);
  return Number.isFinite(value) && value >= 0 ? value : null;
}

function nonNegativeInteger(raw: string): number | null {
  const value = nonNegativeNumber(raw);
  return value !== null && Number.isInteger(value) ? value : null;
}

function positiveNumber(raw: string): number | null {
  const value = nonNegativeNumber(raw);
  return value !== null && value > 0 ? value : null;
}

/** Match the backend local-asset rule: a single leading slash, never a remote URL. */
export function isLocalAssetPath(raw: string): boolean {
  const value = raw.trim();
  return !value || (value.startsWith("/") && !value.startsWith("//"));
}

/**
 * Validate a shop product form without mutating it. Categories must load before
 * a product can be submitted, so a failed dropdown never yields a blank category.
 */
export function validateProductForm(
  form: ShopProductFormValues,
  categoryReady: boolean,
): ShopProductFormErrors {
  const errors: ShopProductFormErrors = {};

  if (!form.name.trim()) errors.name = "Enter a product name.";

  if (!categoryReady) {
    errors.category_name = "Load the category list before publishing a product.";
  } else if (!form.category_name.trim()) {
    errors.category_name = "Choose a category from the list.";
  }

  const price = nonNegativeNumber(form.price);
  if (price === null) errors.price = "Enter a price of ₹0 or more.";

  const compareAt = form.compare_at_price.trim()
    ? nonNegativeNumber(form.compare_at_price)
    : null;
  if (form.compare_at_price.trim() && compareAt === null) {
    errors.compare_at_price = "Compare-at price cannot be negative.";
  } else if (compareAt !== null && price !== null && compareAt < price) {
    errors.compare_at_price = "Compare-at price must be at least the selling price.";
  }
  if (form.cost_price.trim() && nonNegativeNumber(form.cost_price) === null) {
    errors.cost_price = "Cost price cannot be negative.";
  }
  if (nonNegativeInteger(form.stock_quantity) === null) {
    errors.stock_quantity = "Enter a whole number of units (0 or more).";
  }
  if (nonNegativeInteger(form.low_stock_threshold) === null) {
    errors.low_stock_threshold = "Enter a whole-number threshold (0 or more).";
  }
  if (!isLocalAssetPath(form.image_url)) {
    errors.image_url = "Use a local image path beginning with '/'.";
  }

  return errors;
}

export interface PriceFormValues {
  price: string;
  compare_at_price: string;
  cost_price: string;
}

export type PriceFormErrors = Partial<Record<keyof PriceFormValues, string>>;

/** Validate the dedicated price editor against the backend price endpoint rules. */
export function validatePriceForm(form: PriceFormValues): PriceFormErrors {
  const errors: PriceFormErrors = {};
  const price = positiveNumber(form.price);
  if (price === null) errors.price = "Enter a selling price greater than ₹0.";

  if (form.compare_at_price.trim()) {
    const compareAt = nonNegativeNumber(form.compare_at_price);
    if (compareAt === null) {
      errors.compare_at_price = "Compare-at price cannot be negative.";
    } else if (price !== null && compareAt < price) {
      errors.compare_at_price = "Compare-at price must be at least the selling price.";
    }
  }

  if (form.cost_price.trim() && nonNegativeNumber(form.cost_price) === null) {
    errors.cost_price = "Cost price cannot be negative.";
  }

  return errors;
}

export interface InventoryFormValues {
  quantity: string;
  low_stock_threshold: string;
  reorder_level: string;
  unit_cost: string;
}

export type InventoryFormErrors = Partial<Record<keyof InventoryFormValues, string>>;

/** Validate the inventory editor with the same non-negative rules as the API. */
export function validateInventoryForm(form: InventoryFormValues): InventoryFormErrors {
  const errors: InventoryFormErrors = {};
  if (nonNegativeInteger(form.quantity) === null) {
    errors.quantity = "Enter a whole number of units (0 or more).";
  }
  if (nonNegativeInteger(form.low_stock_threshold) === null) {
    errors.low_stock_threshold = "Enter a whole-number threshold (0 or more).";
  }
  if (nonNegativeInteger(form.reorder_level) === null) {
    errors.reorder_level = "Enter a whole-number reorder level (0 or more).";
  }
  if (form.unit_cost.trim() && nonNegativeNumber(form.unit_cost) === null) {
    errors.unit_cost = "Unit cost cannot be negative.";
  }
  return errors;
}

export interface OrderUpdateInput {
  currentStatus: string;
  selectedStatus: string;
  currentNotes?: string | null;
  notes: string;
}

export interface OrderUpdateState {
  transitions: readonly string[];
  terminal: boolean;
  statusChanged: boolean;
  notesChanged: boolean;
  canUpdateStatus: boolean;
  canSaveNote: boolean;
  explanation: string | null;
}

function normaliseNotes(value: string | null | undefined): string {
  return (value ?? "").trim();
}

/**
 * Status changes and note edits share one backend endpoint. A status update
 * requires an explicitly selected, valid new status; a note-only edit reuses
 * the current status without pretending to change it.
 */
export function orderUpdateState(input: OrderUpdateInput): OrderUpdateState {
  const transitions = availableTransitions(input.currentStatus);
  const terminal = TERMINAL_ORDER_STATUSES.has(input.currentStatus);
  const statusChanged = Boolean(input.selectedStatus) && input.selectedStatus !== input.currentStatus;
  const notesChanged =
    normaliseNotes(input.notes) !== normaliseNotes(input.currentNotes);
  const validTransition = transitions.includes(input.selectedStatus);

  const state: OrderUpdateState = {
    transitions,
    terminal,
    statusChanged,
    notesChanged,
    canUpdateStatus: !terminal && statusChanged && validTransition,
    canSaveNote: notesChanged,
    explanation: null,
  };

  if (terminal) {
    state.explanation = `This order is ${titleCase(input.currentStatus)} and its status cannot be changed. You can still save a shopkeeper note.`;
  } else if (!input.selectedStatus && !notesChanged) {
    state.explanation = "Choose a new status or edit the shopkeeper note before saving.";
  } else if (!input.selectedStatus && notesChanged) {
    state.explanation = "Select a new status to update this order, or use Save note for the note only.";
  } else if (input.selectedStatus === input.currentStatus) {
    state.explanation = "Select a different status before updating this order.";
  } else if (!validTransition) {
    state.explanation = `Cannot change status from ${titleCase(input.currentStatus)} to ${titleCase(input.selectedStatus)}.`;
  }

  return state;
}

/** Describe the real dates returned by the backend series, not a fixed window. */
export function salesTrendCaption(pointCount: number): string {
  if (pointCount === 0) return "No recorded sales dates yet.";
  return `Daily revenue on the ${pointCount} most recent day${pointCount === 1 ? "" : "s"} with recorded sales.`;
}
