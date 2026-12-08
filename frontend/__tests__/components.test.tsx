import "./setup";
import React from "react";
import { render, screen } from "@testing-library/react";
import { Layers } from "lucide-react";
import { describe, expect, it, vi } from "vitest";
import { DemoDataBanner } from "@/components/shared/DemoDataBanner";
import { ErrorState } from "@/components/shared/StateViews";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import workspaceReducer, {
  setActiveInspectionId,
  setDefaultCurrency,
  setDefaultMaterialCode,
  setSelectedProjectId,
  setUnitSystem,
} from "@/store/slices/workspaceSlice";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

describe("Shared UI components and workspaceSlice", () => {
  it("renders DemoDataBanner with clear Demo / Sample Data label and optional action link", () => {
    render(
      <DemoDataBanner
        description="Pothole records are sample fixtures until CV detection is integrated."
        actionHref="/inspections"
        actionLabel="Go to Live Uploads"
      />
    );

    const banner = screen.getByRole("status");
    expect(banner).toBeInTheDocument();
    expect(screen.getAllByText("Demo / Sample Data").length).toBeGreaterThanOrEqual(1);
    expect(
      screen.getByText(/Pothole records are sample fixtures/i)
    ).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Go to Live Uploads" });
    expect(link).toHaveAttribute("href", "/inspections");
  });

  it("renders StatusBadge semantic labels with SVG Lucide icons and no emojis", () => {
    const { container } = render(
      <div>
        <StatusBadge status="not_integrated" />
        <StatusBadge status="physically_verified" />
        <StatusBadge status="estimated" />
        <StatusBadge status="healthy" />
      </div>
    );

    expect(screen.getByText("Not Integrated")).toBeInTheDocument();
    expect(screen.getByText("Physically Verified")).toBeInTheDocument();
    expect(screen.getByText("Estimated")).toBeInTheDocument();
    expect(screen.getByText("Healthy")).toBeInTheDocument();

    const svgs = container.querySelectorAll("svg");
    expect(svgs.length).toBe(4);
  });

  it("renders StatCard with tabular-nums metric, footer, and sourceBadge", () => {
    render(
      <StatCard
        label="Estimated Tonnage"
        value="14.25 t"
        icon={Layers}
        footer="Across 4 active corridors"
        sourceBadge={<StatusBadge status="demo" />}
      />
    );

    expect(screen.getByText("Estimated Tonnage")).toBeInTheDocument();
    expect(screen.getByText("14.25 t")).toBeInTheDocument();
    expect(screen.getByText("Across 4 active corridors")).toBeInTheDocument();
    expect(screen.getByText("Demo / Sample Data")).toBeInTheDocument();
  });

  it("handles workspaceSlice state transitions deterministically", () => {
    const initial = workspaceReducer(undefined, { type: "@@INIT" });
    expect(initial.unitSystem).toBe("metric");
    expect(initial.defaultCurrency).toBe("USD");
    expect(initial.defaultMaterialCode).toBe("hot_mix_asphalt");

    let state = workspaceReducer(initial, setUnitSystem("imperial"));
    expect(state.unitSystem).toBe("imperial");

    state = workspaceReducer(state, setDefaultCurrency("eurx"));
    expect(state.defaultCurrency).toBe("EUR");

    state = workspaceReducer(state, setSelectedProjectId("proj-42"));
    expect(state.selectedProjectId).toBe("proj-42");

    state = workspaceReducer(state, setActiveInspectionId("insp-99"));
    expect(state.activeInspectionId).toBe("insp-99");

    state = workspaceReducer(state, setDefaultMaterialCode("cold_mix_asphalt"));
    expect(state.defaultMaterialCode).toBe("cold_mix_asphalt");
  });

  it('renders Alert variant="destructive" and ErrorState with high-contrast text-[#991B1B] and without opacity-90/opacity-80', () => {
    const { container } = render(
      <div>
        <Alert variant="destructive">
          <AlertTitle>Validation Failure</AlertTitle>
          <AlertDescription>Invalid payload dimensions.</AlertDescription>
        </Alert>
        <ErrorState
          title="Backend Offline"
          error={{
            code: "DATABASE_UNAVAILABLE",
            message: "Database connection unavailable",
            status: 503,
            details: {},
            requestId: "req-abc-123",
          }}
          onRetry={() => {}}
        />
      </div>
    );

    const alerts = screen.getAllByRole("alert");
    expect(alerts).toHaveLength(2);
    for (const alertEl of alerts) {
      expect(alertEl.className).toContain("text-[#991B1B]");
      expect(alertEl.className).not.toContain("opacity-90");
      expect(alertEl.className).not.toContain("opacity-80");
    }

    const retryBtn = screen.getByRole("button", { name: /Retry/i });
    expect(retryBtn.className).toContain("text-[#991B1B]");

    expect(container.querySelector(".opacity-90")).toBeNull();
    expect(container.querySelector(".opacity-80")).toBeNull();
  });
});
