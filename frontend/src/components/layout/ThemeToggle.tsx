"use client";

import * as React from "react";
import { Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppDispatch, useAppSelector } from "@/store";
import { toggleTheme } from "@/store/slices/uiSlice";

export function ThemeToggle() {
  const dispatch = useAppDispatch();
  const theme = useAppSelector((state) => state.ui.theme);

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={() => dispatch(toggleTheme())}
      aria-label={
        theme === "light" ? "Switch to dark mode" : "Switch to light mode"
      }
      title={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
      className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] lg:h-9 lg:w-9"
    >
      {theme === "light" ? (
        <Moon className="size-4" strokeWidth={1.75} aria-hidden="true" />
      ) : (
        <Sun className="size-4" strokeWidth={1.75} aria-hidden="true" />
      )}
    </Button>
  );
}
