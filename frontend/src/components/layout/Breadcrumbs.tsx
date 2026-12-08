"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight, Home } from "lucide-react";

const ROUTE_LABELS: Record<string, string> = {
  "": "Dashboard",
  dashboard: "Dashboard",
  inspections: "Inspections",
  potholes: "Potholes",
  measurements: "Measurements",
  estimates: "Material Estimation",
  reports: "Reports",
  "road-map": "Road Map",
  "ai-assistant": "AI Assistant",
  projects: "Projects & Roads",
  settings: "Settings",
  "sign-in": "Sign In",
  "sign-up": "Sign Up",
};

export function Breadcrumbs() {
  const pathname = usePathname() || "/";
  const segments = pathname.split("/").filter(Boolean);

  const items =
    segments.length === 0
      ? [{ label: "Dashboard", href: "/dashboard", current: true }]
      : segments.map((seg, idx) => {
          const href = `/${segments.slice(0, idx + 1).join("/")}`;
          const label =
            ROUTE_LABELS[seg] ??
            seg.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
          return {
            label,
            href,
            current: idx === segments.length - 1,
          };
        });

  return (
    <nav aria-label="Breadcrumb" className="min-w-0">
      <ol className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <li className="hidden sm:inline-flex items-center">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 rounded px-1 py-0.5 transition-colors duration-150 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Home className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
            <span className="font-heading font-medium">RoadSight</span>
          </Link>
        </li>
        {items.map((item) => (
          <React.Fragment key={item.href}>
            <li className="hidden sm:inline-flex" aria-hidden="true">
              <ChevronRight className="size-3.5 text-muted-foreground/70" />
            </li>
            <li className="min-w-0">
              {item.current ? (
                <span
                  aria-current="page"
                  className="block truncate font-heading font-semibold text-foreground"
                >
                  {item.label}
                </span>
              ) : (
                <Link
                  href={item.href}
                  className="block truncate rounded px-1 py-0.5 transition-colors duration-150 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {item.label}
                </Link>
              )}
            </li>
          </React.Fragment>
        ))}
      </ol>
    </nav>
  );
}
