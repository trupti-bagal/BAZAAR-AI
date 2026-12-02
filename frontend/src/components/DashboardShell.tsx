import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import type { LucideIcon } from "lucide-react";

interface DashboardItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

export function DashboardShell({
  area,
  title,
  description,
  items,
  children,
}: {
  area: string;
  title: string;
  description?: string;
  items: DashboardItem[];
  children: ReactNode;
}) {
  return (
    <div className="container-page py-8 sm:py-10">
      <div className="mb-7">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-600">{area}</p>
        <h1 className="mt-1.5 text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">{title}</h1>
        {description && <p className="mt-2 max-w-3xl text-sm text-slate-500">{description}</p>}
      </div>
      <div className="grid gap-6 lg:grid-cols-[230px_1fr]">
        <nav className="scrollbar-thin -mx-4 flex gap-2 overflow-x-auto px-4 pb-2 lg:mx-0 lg:sticky lg:top-24 lg:h-fit lg:flex-col lg:overflow-visible lg:px-0 lg:pb-0" aria-label={`${area} navigation`}>
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to.endsWith("dashboard")}
              className={({ isActive }) =>
                `flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                  isActive ? "bg-brand-700 text-white shadow-sm" : "border border-line bg-white text-slate-600 hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700"
                }`
              }
            >
              <Icon className="h-4 w-4" aria-hidden="true" /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="min-w-0">{children}</div>
      </div>
    </div>
  );
}
