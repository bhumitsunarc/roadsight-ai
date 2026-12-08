import {
  AlertTriangle,
  Bot,
  Calculator,
  Camera,
  FileText,
  FolderKanban,
  LayoutDashboard,
  MapPin,
  Ruler,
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
        shortLabel: "Estimates",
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
        shortLabel: "Projects",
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

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export function isNavItemActive(pathname: string, item: NavItem): boolean {
  if (item.matchPaths?.includes(pathname)) return true;
  if (item.href === "/dashboard" && pathname === "/") return true;
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}
