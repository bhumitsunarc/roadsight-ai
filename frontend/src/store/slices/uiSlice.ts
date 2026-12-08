import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

export type ThemeMode = "light" | "dark";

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
  theme: "light",
  notifications: [
    {
      id: "notif-estimator-ready",
      title: "Deterministic Estimator Operational",
      description:
        "Material tonnage and cost calculator is synced with FastAPI v1.",
      severity: "success",
      timestamp: "2026-12-07T12:00:00Z",
      read: false,
      href: "/estimates",
    },
    {
      id: "notif-cv-stubs",
      title: "CV Pipeline in Stub Mode",
      description:
        "YOLO detection & Depth Anything V2 interfaces await Phase 2 weights.",
      severity: "info",
      timestamp: "2026-12-07T11:30:00Z",
      read: false,
      href: "/settings",
    },
    {
      id: "notif-demo-data",
      title: "Sample Telemetry Active",
      description:
        "Potholes, Measurements, Reports, and Road Map display labeled demo fixtures.",
      severity: "warning",
      timestamp: "2026-12-07T11:00:00Z",
      read: true,
      href: "/potholes",
    },
  ],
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
      state.theme = state.theme === "light" ? "dark" : "light";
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
