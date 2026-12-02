import { useEffect, useState } from "react";
import { ImageOff } from "lucide-react";

interface LocalImageProps {
  src?: string | null;
  alt: string;
  className?: string;
  compact?: boolean;
}

/**
 * Renders only local library assets. Remote URLs and broken files show an
 * explicit "Image unavailable" state instead of pretending an image is valid.
 */
export function LocalImage({ src, alt, className = "", compact = false }: LocalImageProps) {
  const [failed, setFailed] = useState(false);
  const isLocal = Boolean(src) && !/^https?:\/\//i.test(src ?? "");

  useEffect(() => setFailed(false), [src]);

  if (!isLocal || failed) {
    return (
      <span
        className={`flex h-full w-full flex-col items-center justify-center gap-1 bg-slate-100 text-slate-400 ${className}`}
        role="img"
        aria-label={`${alt}: image unavailable`}
      >
        <ImageOff className={compact ? "h-4 w-4" : "h-7 w-7"} aria-hidden="true" />
        {!compact && <span className="text-xs font-medium">Image unavailable</span>}
      </span>
    );
  }

  return (
    <img
      src={src as string}
      alt={alt}
      loading="lazy"
      className={className}
      onError={() => setFailed(true)}
    />
  );
}
