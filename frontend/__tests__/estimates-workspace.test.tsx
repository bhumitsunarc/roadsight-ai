import "./setup";
import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Provider as ReduxProvider } from "react-redux";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EstimatesWorkspace } from "@/components/features/estimates/EstimatesWorkspace";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { EstimateCalculateResponse } from "@/lib/api/types";
import { makeStore } from "@/store";

if (typeof Element !== "undefined") {
  if (!Element.prototype.hasPointerCapture) {
    Element.prototype.hasPointerCapture = () => false;
  }
  if (!Element.prototype.setPointerCapture) {
    Element.prototype.setPointerCapture = () => {};
  }
  if (!Element.prototype.releasePointerCapture) {
    Element.prototype.releasePointerCapture = () => {};
  }
  if (!Element.prototype.scrollIntoView) {
    Element.prototype.scrollIntoView = () => {};
  }
}
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

const mutateAsyncMock = vi.fn();

vi.mock("@/lib/api/endpoints", () => ({
  useCalculateEstimateMutation: () => ({
    mutateAsync: mutateAsyncMock,
    isPending: false,
    isError: false,
    error: null,
  }),
}));

vi.mock("sonner", () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
  },
}));

function renderEstimator() {
  const store = makeStore();
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <ReduxProvider store={store}>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <EstimatesWorkspace />
        </TooltipProvider>
      </QueryClientProvider>
    </ReduxProvider>
  );
}

describe("EstimatesWorkspace Zod validation and calculation payload", () => {
  beforeEach(() => {
    mutateAsyncMock.mockReset();
  });

  it("rejects non-positive dimensions via Zod validation without calling the API", async () => {
    renderEstimator();

    const lengthInput = screen.getByLabelText("Length");
    fireEvent.change(lengthInput, { target: { value: "-2" } });

    const submitBtn = screen.getByRole("button", {
      name: /Calculate Material & Cost/i,
    });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(
        screen.getByText("Length must be greater than 0")
      ).toBeInTheDocument();
    });
    expect(mutateAsyncMock).not.toHaveBeenCalled();
  });

  it("submits normalized calculation payload and renders deterministic breakdown", async () => {
    const mockResponse: EstimateCalculateResponse = {
      material_code: "hot_mix_asphalt",
      material_name: "Hot Mix Asphalt (HMA)",
      normalized_dimensions_m: {
        length_m: 1.15,
        width_m: 0.84,
        depth_m: 0.095,
      },
      volume_m3: 0.09177,
      compacted_density_kg_m3: 2350,
      applicable_allowance_factor: 1.155,
      base_mass_kg: 215.6595,
      mass_kg: 249.0867,
      mass_tonnes: 0.249087,
      price_per_kg: 0.14,
      estimated_cost: 34.87,
      currency: "USD",
      measurement_verification_status: "estimated",
      breakdown: {
        compaction_extra_kg: 21.566,
        wastage_extra_kg: 11.8612,
      },
      assumptions: [
        "Dimensions marked estimated (not physically field-verified).",
      ],
      formula_summary: {
        volume: "Volume = Length_m * Width_m * Depth_m",
        mass: "Mass_kg = BaseMass_kg * AllowanceFactor",
      },
      estimate_id: null,
    };
    mutateAsyncMock.mockResolvedValueOnce(mockResponse);

    renderEstimator();

    const submitBtn = screen.getByRole("button", {
      name: /Calculate Material & Cost/i,
    });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(mutateAsyncMock).toHaveBeenCalledTimes(1);
    });

    expect(mutateAsyncMock).toHaveBeenCalledWith(
      expect.objectContaining({
        shape_mode: "rectangular",
        length: 1.15,
        width: 0.84,
        depth: 95,
        length_unit: "m",
        width_unit: "m",
        depth_unit: "mm",
        material_code: "hot_mix_asphalt",
        compacted_density: 2350,
        material_price: 0.14,
        compaction_allowance_pct: 10,
        wastage_allowance_pct: 5,
        measurement_verification_status: "estimated",
        persist: false,
      })
    );

    await waitFor(() => {
      expect(screen.getByText(/\$34\.87/)).toBeInTheDocument();
      expect(
        screen.getByText(/Dimensions marked estimated/i)
      ).toBeInTheDocument();
    });
  });

  it("renders inline role=alert and aria-invalid=true for invalid compaction_allowance_pct and currency, and Reset restores preset mode", async () => {
    renderEstimator();

    const compactionInput = screen.getByLabelText("Compaction Allowance (%)");
    const currencyInput = screen.getByLabelText("Curr.");

    fireEvent.change(compactionInput, { target: { value: "-5" } });
    fireEvent.change(currencyInput, { target: { value: "US" } });

    const submitBtn = screen.getByRole("button", {
      name: /Calculate Material & Cost/i,
    });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(compactionInput).toHaveAttribute("aria-invalid", "true");
      expect(currencyInput).toHaveAttribute("aria-invalid", "true");
      const alerts = screen.getAllByRole("alert");
      expect(alerts.some((el) => el.id === "est-compaction-error")).toBe(true);
      expect(alerts.some((el) => el.id === "est-currency-error")).toBe(true);
      expect(screen.getByText("Min 0%")).toBeInTheDocument();
    });
    expect(mutateAsyncMock).not.toHaveBeenCalled();

    // Switch material preset to Custom Material Override
    const presetTrigger = screen.getByRole("combobox", {
      name: "Material Preset",
    });
    fireEvent.click(presetTrigger);
    const customOption = await screen.findByRole("option", {
      name: "Custom Material Override",
    });
    fireEvent.click(customOption);

    expect(screen.getByLabelText("Custom Material Code")).toBeInTheDocument();

    // Click Reset button and verify preset mode is restored
    const resetBtn = screen.getByRole("button", { name: /Reset/i });
    fireEvent.click(resetBtn);

    await waitFor(() => {
      expect(
        screen.queryByLabelText("Custom Material Code")
      ).not.toBeInTheDocument();
      expect(presetTrigger).toHaveTextContent("Hot Mix Asphalt");
    });
  });
});
