import { useState, type FormEvent } from "react";
import { Star } from "lucide-react";
import { Button, Field, InlineNotice, Textarea } from "./ui";
import { useAuth } from "../lib/auth";
import { apiRequest } from "../lib/api";
import { reviewPayload, validateReviewInput } from "../lib/customerExperience";
import { errorMessage } from "../lib/format";
import type { Review } from "../types/api";

export function ReviewForm({
  storeId,
  onSubmitted,
}: {
  storeId: number;
  onSubmitted: () => void;
}) {
  const { token, user } = useAuth();
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validation = validateReviewInput(rating, comment);
    if (validation) {
      setNotice({ tone: "error", text: validation });
      return;
    }
    if (!token || user?.role !== "customer") {
      setNotice({ tone: "error", text: "Sign in as a customer to leave a review." });
      return;
    }
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest<Review>("/reviews", {
        method: "POST",
        token,
        body: reviewPayload("store", storeId, rating, comment),
      });
      setComment("");
      setRating(5);
      setNotice({ tone: "success", text: "Review submitted. Thank you for the feedback." });
      onSubmitted();
    } catch (error) {
      setNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  if (!token || user?.role !== "customer") {
    return <p className="mt-4 text-xs text-slate-500">Sign in as a customer to leave a shop review.</p>;
  }

  return (
    <form onSubmit={submit} className="mt-5 space-y-4 border-t border-line pt-5" aria-label="Submit a shop review">
      <div>
        <p className="label-base" id={`review-rating-${storeId}`}>Your rating</p>
        <div className="mt-1 flex gap-1" role="group" aria-labelledby={`review-rating-${storeId}`}>
          {[1, 2, 3, 4, 5].map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setRating(value)}
              aria-label={`${value} star${value > 1 ? "s" : ""}`}
              aria-pressed={rating === value}
              className="rounded p-1 text-amber-500 hover:bg-amber-50"
            >
              <Star className={`h-5 w-5 ${value <= rating ? "fill-amber-400" : ""}`} aria-hidden="true" />
            </button>
          ))}
        </div>
      </div>
      <Field label="Review" htmlFor={`review-comment-${storeId}`} required>
        <Textarea
          id={`review-comment-${storeId}`}
          required
          minLength={3}
          maxLength={500}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          placeholder="What was good? What could improve?"
        />
      </Field>
      <Button type="submit" loading={busy} className="w-full">Submit review</Button>
      {notice && <InlineNotice tone={notice.tone}>{notice.text}</InlineNotice>}
    </form>
  );
}
