import {
  AlertTriangle,
  Calculator,
  Camera,
  FileText,
  LayoutDashboard,
  Settings,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  shortLabel?: string;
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
    title: "Inspection Workflow",
    items: [
      {
        label: "Dashboard",
        href: "/dashboard",
        icon: LayoutDashboard,
        matchPaths: ["/", "/dashboard"],
      },
      {
        label: "Upload & Analyze",
        shortLabel: "Inspections",
        href: "/inspections",
        icon: Camera,
      },
      {
        label: "Potholes",
        href: "/potholes",
        icon: AlertTriangle,
      },
      {
        label: "Material Calculator",
        shortLabel: "Estimates",
        href: "/estimates",
        icon: Calculator,
      },
      {
        label: "Reports",
        href: "/reports",
        icon: FileText,
      },
    ],
  },
  {
    title: "Preferences",
    items: [
      {
        label: "Settings",
        href: "/settings",
        icon: Settings,
      },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export function isNavItemActive(pathname: string, item: NavItem): boolean {
  if (item.matchPaths && item.matchPaths.includes(pathname)) {
    return true;
  }
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}
