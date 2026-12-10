"use client";

import * as React from "react";
import { Check, Monitor, Moon, Sun } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
} from "@/components/ui/select";
import { useAppDispatch, useAppSelector } from "@/store";
import { setTheme, type ThemeMode } from "@/store/slices/uiSlice";

const THEME_LABELS: Record<ThemeMode, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

export function ThemeToggle() {
  const dispatch = useAppDispatch();
  const theme = useAppSelector((state) => state.ui.theme);

  const ActiveIcon =
    theme === "light" ? Sun : theme === "dark" ? Moon : Monitor;

  return (
    <Select
      value={theme}
      onValueChange={(value) => dispatch(setTheme(value as ThemeMode))}
    >
      <SelectTrigger
        aria-label="Theme mode"
        title={`Theme: ${THEME_LABELS[theme]}`}
        className="h-9 w-auto gap-2 border-border bg-transparent px-2.5 text-xs font-medium text-foreground shadow-none hover:bg-muted focus:ring-ring"
      >
        <ActiveIcon className="size-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <span className="hidden sm:inline">{THEME_LABELS[theme]}</span>
      </SelectTrigger>
      <SelectContent align="end">
        <SelectItem value="light">
          <span className="flex items-center gap-2">
            <Sun className="size-3.5 text-muted-foreground" aria-hidden="true" />
            <span>Light</span>
            {theme === "light" && <Check className="ml-auto size-3.5 text-primary" />}
          </span>
        </SelectItem>
        <SelectItem value="dark">
          <span className="flex items-center gap-2">
            <Moon className="size-3.5 text-muted-foreground" aria-hidden="true" />
            <span>Dark</span>
            {theme === "dark" && <Check className="ml-auto size-3.5 text-primary" />}
          </span>
        </SelectItem>
        <SelectItem value="system">
          <span className="flex items-center gap-2">
            <Monitor className="size-3.5 text-muted-foreground" aria-hidden="true" />
            <span>System</span>
            {theme === "system" && <Check className="ml-auto size-3.5 text-primary" />}
          </span>
        </SelectItem>
      </SelectContent>
    </Select>
  );
}
