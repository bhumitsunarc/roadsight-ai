"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ScanLine } from "lucide-react";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { isNavItemActive, NAV_GROUPS } from "@/components/layout/nav-items";
import { cn } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { setMobileNavOpen } from "@/store/slices/uiSlice";

export function MobileNav() {
  const pathname = usePathname() || "/";
  const dispatch = useAppDispatch();
  const open = useAppSelector((state) => state.ui.mobileNavOpen);

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => dispatch(setMobileNavOpen(next))}
    >
      <SheetContent side="left" className="flex flex-col bg-sidebar p-0">
        <SheetHeader className="border-b border-border px-4 py-3.5">
          <div className="flex items-center gap-2.5 pr-8">
            <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-card text-foreground">
              <ScanLine className="size-4 text-accent" strokeWidth={1.75} aria-hidden="true" />
            </span>
            <div className="min-w-0 text-left">
              <SheetTitle className="text-sm font-semibold">RoadSight AI</SheetTitle>
              <SheetDescription className="font-mono text-xs">
                Survey &amp; Repair
              </SheetDescription>
            </div>
          </div>
        </SheetHeader>

        <nav
          aria-label="Mobile Navigation"
          className="flex-1 overflow-y-auto px-3 py-4"
        >
          {NAV_GROUPS.map((group, groupIdx) => (
            <div key={group.title} className={cn(groupIdx > 0 && "mt-6")}>
              <div className="px-2.5 pb-2 text-xs font-medium text-muted-foreground">
                {group.title}
              </div>
              <ul className="space-y-1">
                {group.items.map((item) => {
                  const active = isNavItemActive(pathname, item);
                  const Icon = item.icon;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        onClick={() => dispatch(setMobileNavOpen(false))}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex min-h-[44px] items-center gap-3 rounded-md px-3 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          active
                            ? "border-l-2 border-accent bg-card font-medium text-foreground shadow-sm dark:shadow-none"
                            : "text-muted-foreground hover:bg-raised/70 hover:text-foreground"
                        )}
                      >
                        <Icon
                          className={cn(
                            "size-4 shrink-0",
                            active ? "text-foreground" : "text-muted-foreground"
                          )}
                          strokeWidth={1.75}
                          aria-hidden="true"
                        />
                        <span>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </SheetContent>
    </Sheet>
  );
}
