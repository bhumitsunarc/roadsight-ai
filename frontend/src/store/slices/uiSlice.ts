import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

export type ThemeMode = "light" | "dark" | "system";

export interface NotificationItem {
  id: string;
  title: string;
  description: string;
  severity: "info" | "warning" | "success";
  timestamp: string;
  read: boolean;
  href?: string;
}

export interface UiState {
  sidebarCollapsed: boolean;
  mobileNavOpen: boolean;
  theme: ThemeMode;
  notifications: NotificationItem[];
}

const initialState: UiState = {
  sidebarCollapsed: false,
  mobileNavOpen: false,
  theme: "system",
  notifications: [],
};

const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    toggleSidebar(state) {
      state.sidebarCollapsed = !state.sidebarCollapsed;
    },
    setSidebarCollapsed(state, action: PayloadAction<boolean>) {
      state.sidebarCollapsed = action.payload;
    },
    setMobileNavOpen(state, action: PayloadAction<boolean>) {
      state.mobileNavOpen = action.payload;
    },
    setTheme(state, action: PayloadAction<ThemeMode>) {
      state.theme = action.payload;
    },
    toggleTheme(state) {
      state.theme =
        state.theme === "light"
          ? "dark"
          : state.theme === "dark"
            ? "system"
            : "light";
    },
    markNotificationRead(state, action: PayloadAction<string>) {
      const target = state.notifications.find((n) => n.id === action.payload);
      if (target) {
        target.read = true;
      }
    },
    markAllNotificationsRead(state) {
      for (const notif of state.notifications) {
        notif.read = true;
      }
    },
    addNotification(state, action: PayloadAction<NotificationItem>) {
      state.notifications.unshift(action.payload);
      if (state.notifications.length > 20) {
        state.notifications.pop();
      }
    },
  },
});

export const {
  toggleSidebar,
  setSidebarCollapsed,
  setMobileNavOpen,
  setTheme,
  toggleTheme,
  markNotificationRead,
  markAllNotificationsRead,
  addNotification,
} = uiSlice.actions;

export default uiSlice.reducer;
