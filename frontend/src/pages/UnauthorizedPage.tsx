import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { EmptyState } from "../components/ui";
import { homeForRole, useAuth } from "../lib/auth";

export function UnauthorizedPage() {
  const { user } = useAuth();
  return (
    <div className="container-page py-20">
      <EmptyState
        title="You do not have access to this page"
        description={user ? `Your current role is ${user.role}. Switch to an account with the required role.` : "Sign in with an account that has access to this area."}
        icon={<ShieldAlert className="h-6 w-6" aria-hidden="true" />}
        action={<Link to={user ? homeForRole(user.role) : "/login"} className="btn-primary mt-2">Go to your dashboard</Link>}
      />
    </div>
  );
}
