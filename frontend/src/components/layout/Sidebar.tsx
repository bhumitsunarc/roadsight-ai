"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  Bot,
  Calculator,
  Camera,
  FileText,
  FolderKanban,
  LayoutDashboard,
  MapPin,
  PanelLeftClose,
  PanelLeftOpen,
  Ruler,
  ScanLine,
  Settings,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { toggleSidebar } from "@/store/slices/uiSlice";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  matchPaths?: string[];
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    title: "Operations",
    items: [
      {
        label: "Dashboard",
        href: "/dashboard",
        icon: LayoutDashboard,
        matchPaths: ["/", "/dashboard"],
      },
      {
        label: "Inspections",
        href: "/inspections",
        icon: Camera,
      },
      {
        label: "Potholes",
        href: "/potholes",
        icon: AlertTriangle,
      },
      {
        label: "Road Map",
        href: "/road-map",
        icon: MapPin,
      },
    ],
  },
  {
    title: "Engineering",
    items: [
      {
        label: "Measurements",
        href: "/measurements",
        icon: Ruler,
      },
      {
        label: "Material Estimation",
        href: "/estimates",
        icon: Calculator,
      },
      {
        label: "Reports",
        href: "/reports",
        icon: FileText,
      },
      {
        label: "Projects & Roads",
        href: "/projects",
        icon: FolderKanban,
      },
    ],
  },
  {
    title: "Intelligence & System",
    items: [
      {
        label: "AI Assistant",
        href: "/ai-assistant",
        icon: Bot,
      },
      {
        label: "Settings",
        href: "/settings",
        icon: Settings,
      },
    ],
  },
];

export function isNavItemActive(pathname: string, item: NavItem): boolean {
  if (item.matchPaths?.includes(pathname)) return true;
  if (item.href === "/dashboard" && pathname === "/") return true;
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

export function Sidebar() {
  const pathname = usePathname() || "/";
  const dispatch = useAppDispatch();
  const collapsed = useAppSelector((state) => state.ui.sidebarCollapsed);

  return (
    <aside
      aria-label="Primary Workspace Navigation"
      className={cn(
        "print:hidden hidden lg:flex shrink-0 flex-col border-r border-border bg-card transition-[width] duration-150",
        collapsed ? "w-16" : "w-64"
      )}
    >
      <div className="flex h-16 items-center justify-between border-b border-border px-3">
        <Link
          href="/dashboard"
          className={cn(
            "flex items-center gap-2.5 overflow-hidden rounded-md px-1 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            collapsed && "justify-center"
          )}
        >
          <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-md bg-primary text-on-primary shadow-sm">
            <ScanLine className="size-4" strokeWidth={2} aria-hidden="true" />
          </span>
          {!collapsed && (
            <div className="min-w-0">
              <span className="block truncate font-heading text-sm font-bold tracking-tight text-foreground">
                RoadSight AI
              </span>
              <span className="block truncate text-[10px] text-muted-foreground">
                Pavement Intelligence
              </span>
            </div>
          )}
        </Link>

        {!collapsed && (
          <button
            type="button"
            onClick={() => dispatch(toggleSidebar())}
            aria-label="Collapse sidebar"
            aria-expanded={!collapsed}
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <PanelLeftClose className="size-4" aria-hidden="true" />
          </button>
        )}
      </div>

      {collapsed && (
        <div className="flex justify-center border-b border-border py-2">
          <button
            type="button"
            onClick={() => dispatch(toggleSidebar())}
            aria-label="Expand sidebar"
            aria-expanded={!collapsed}
            className="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <PanelLeftOpen className="size-4" aria-hidden="true" />
          </button>
        </div>
      )}

      <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.title} className="space-y-1">
            {!collapsed && (
              <div className="px-2.5 pb-1 font-heading text-[11px] font-semibold tracking-tight text-muted-foreground">
                {group.title}
              </div>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active = isNavItemActive(pathname, item);
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      title={collapsed ? item.label : undefined}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "flex h-9 items-center gap-2.5 rounded-md px-2.5 text-[13px] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        collapsed && "justify-center px-0",
                        active
                          ? "border-l-2 border-primary bg-primary/10 font-medium text-primary dark:bg-primary/15 dark:text-blue-300"
                          : "text-muted-foreground hover:bg-muted/70 hover:text-foreground"
                      )}
                    >
                      <Icon
                        className="size-4 shrink-0"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      {!collapsed && (
                        <span className="truncate">{item.label}</span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {!collapsed && (
        <div className="border-t border-border p-3">
          <div className="rounded-md border border-border bg-muted/50 px-2.5 py-2 text-[11px] text-muted-foreground">
            <span className="block font-heading font-semibold text-foreground">
              RoadSight Foundation
            </span>
            <span className="block mt-0.5 leading-snug">
              Deterministic estimator active. CV &amp; RAG in modular prep.
            </span>
          </div>
        </div>
      )}
    </aside>
  );
}
