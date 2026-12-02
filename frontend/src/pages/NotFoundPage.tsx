import { Link } from "react-router-dom";
import { Compass } from "lucide-react";
import { EmptyState } from "../components/ui";

export function NotFoundPage() {
  return (
    <div className="container-page py-20">
      <EmptyState
        title="Page not found"
        description="The page you requested does not exist or has moved."
        icon={<Compass className="h-6 w-6" aria-hidden="true" />}
        action={<Link to="/" className="btn-primary mt-2">Return home</Link>}
      />
    </div>
  );
}
