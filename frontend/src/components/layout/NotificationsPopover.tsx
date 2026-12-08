"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Bell,
  Check,
  CheckCircle2,
  Info,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn, formatDateTime } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import {
  markAllNotificationsRead,
  markNotificationRead,
} from "@/store/slices/uiSlice";

export function NotificationsPopover() {
  const dispatch = useAppDispatch();
  const notifications = useAppSelector((state) => state.ui.notifications);
  const unreadCount = notifications.filter((n) => !n.read).length;
  const [open, setOpen] = React.useState(false);
  const containerRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    const onPointerDown = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((prev) => !prev)}
        className="relative min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] lg:h-9 lg:w-9"
      >
        <Bell className="size-4" strokeWidth={1.75} aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute right-1.5 top-1.5 inline-flex size-4 items-center justify-center rounded-full bg-accent font-mono text-[10px] font-bold text-on-accent">
            {unreadCount}
          </span>
        )}
      </Button>

      {open && (
        <div
          role="dialog"
          aria-label="System Notifications"
          className="absolute right-0 top-full z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-lg border border-border bg-card text-card-foreground shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
            <span className="font-heading text-xs font-semibold text-foreground">
              Notifications
            </span>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => dispatch(markAllNotificationsRead())}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium text-primary transition-colors duration-150 hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Check className="size-3" aria-hidden="true" />
                <span>Mark all read</span>
              </button>
            )}
          </div>

          <div className="max-h-80 divide-y divide-border overflow-y-auto">
            {notifications.length === 0 ? (
              <div className="px-4 py-6 text-center text-xs text-muted-foreground">
                No notifications at this time
              </div>
            ) : (
              notifications.map((item) => {
                const SeverityIcon =
                  item.severity === "success"
                    ? CheckCircle2
                    : item.severity === "warning"
                    ? AlertTriangle
                    : Info;
                const iconColor =
                  item.severity === "success"
                    ? "text-emerald-600 dark:text-emerald-400"
                    : item.severity === "warning"
                    ? "text-amber-600 dark:text-amber-400"
                    : "text-primary";

                const inner = (
                  <div
                    className={cn(
                      "flex items-start gap-2.5 px-4 py-3 text-left transition-colors duration-150 hover:bg-raised/60",
                      !item.read && "bg-raised/40"
                    )}
                  >
                    <SeverityIcon
                      className={cn("mt-0.5 size-4 shrink-0", iconColor)}
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-medium text-foreground">
                          {item.title}
                        </span>
                        {!item.read && (
                          <span className="size-2 shrink-0 rounded-full bg-accent" />
                        )}
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">
                        {item.description}
                      </p>
                      <span className="block font-mono text-xs tabular-nums text-muted-foreground">
                        {formatDateTime(item.timestamp)}
                      </span>
                    </div>
                  </div>
                );

                return item.href ? (
                  <Link
                    key={item.id}
                    href={item.href}
                    onClick={() => {
                      dispatch(markNotificationRead(item.id));
                      setOpen(false);
                    }}
                    className="block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {inner}
                  </Link>
                ) : (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => dispatch(markNotificationRead(item.id))}
                    className="block w-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {inner}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
