import "./setup";
import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GeospatialDashboardSection } from "@/components/features/dashboard/GeospatialDashboardSection";
import { TooltipProvider } from "@/components/ui/tooltip";
import type {
  GeoHeatmapResponse,
  GeoInspectionHistoryResponse,
  GeoPotholeListResponse,
  GeoRoadListResponse,
  GeoStatisticsResponse,
  GenericListResponse,
  ProjectRecord,
} from "@/lib/api/types";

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

const getMock = vi.fn();

vi.mock("@/lib/api/client", () => ({
  apiClient: {
    get: (...args: unknown[]) => getMock(...args),
  },
  resolveBackendMediaUrl: (p: string | null | undefined) => p ?? null,
}));

// Stub dynamic Leaflet canvas cleanly in jsdom while forwarding marker click hooks
vi.mock("@/components/features/dashboard/GeospatialMapCanvas", () => ({
  default: ({
    potholes,
    showHeatmap,
    onSelectPothole,
  }: {
    potholes: GeoPotholeListResponse["items"];
    showHeatmap: boolean;
    onSelectPothole: (item: GeoPotholeListResponse["items"][number]) => void;
  }) => (
    <div data-testid="mock-leaflet-map" data-heatmap={String(showHeatmap)}>
      {potholes.map((p) => (
        <button
          key={p.pothole_id}
          type="button"
          data-testid={`map-marker-${p.pothole_id}`}
          onClick={() => onSelectPothole(p)}
        >
          Marker {p.road_name}
        </button>
      ))}
    </div>
  ),
}));

function renderGeoSection() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <GeospatialDashboardSection />
      </TooltipProvider>
    </QueryClientProvider>
  );
}

const SAMPLE_POTHOLES: GeoPotholeListResponse = {
  items: [
    {
      pothole_id: "11111111-1111-1111-1111-111111111111",
      inspection_id: "22222222-2222-2222-2222-222222222222",
      project_id: null,
      road_id: null,
      project_name: null,
      road_name: "Market Street",
      inspection_title: "Market Survey",
      label: "pothole",
      severity: "critical",
      repair_status: "open",
      confidence_score: 0.92,
      latitude: 37.7749,
      longitude: -122.4194,
      gps_source: "inherited_from_inspection",
      gps_accuracy_m: 4.5,
      gps_is_approximate: true,
      distance_m: null,
      length_m: 0.85,
      width_m: 0.62,
      depth_m: 0.08,
      surface_area_m2: 0.414,
      volume_m3: 0.022,
      recommended_material_name: "Hot Mix Asphalt (HMA)",
      total_mass_kg: 56.7,
      estimated_cost: 7.94,
      currency: "USD",
      inspection_date: "2026-12-11T10:00:00Z",
      image_url: null,
      annotated_image_url: null,
      geometry_geojson: { type: "Point", coordinates: [-122.4194, 37.7749] },
    },
  ],
  total: 1,
  page: 1,
  page_size: 200,
  total_pages: 1,
  spatial_engine: "postgis",
};

const EMPTY_ROADS: GeoRoadListResponse = {
  items: [],
  total: 0,
  page: 1,
  page_size: 100,
  spatial_engine: "postgis",
};

const EMPTY_PROJECTS: GenericListResponse<ProjectRecord> = {
  items: [],
  total: 0,
  page: 1,
  page_size: 50,
};

const SAMPLE_STATS: GeoStatisticsResponse = {
  total_inspections: 4,
  mapped_inspections: 2,
  total_potholes: 5,
  mapped_potholes: 1,
  unmapped_potholes: 4,
  inspection_coverage_pct: 50.0,
  severity_distribution: { critical: 1, high: 0, medium: 0, low: 0 },
  most_damaged_roads: [
    {
      road_id: null,
      road_name: "Market Street",
      pothole_count: 1,
      critical_high_count: 1,
      total_mass_kg: 56.7,
      length_km: 1.5,
      potholes_per_km: 0.67,
    },
  ],
  area_density: [
    {
      zone_label: "37.77, -122.42",
      center_lat: 37.77,
      center_lng: -122.42,
      pothole_count: 1,
      critical_high_count: 1,
    },
  ],
  mapped_total_mass_kg: 56.7,
  mapped_total_cost: 7.94,
  inspection_markers: [],
  spatial_engine: "postgis",
};

const SAMPLE_HISTORY: GeoInspectionHistoryResponse = {
  center_lat: 37.7749,
  center_lng: -122.4194,
  radius_m: 250,
  total_inspections: 2,
  entries: [
    {
      inspection_id: "22222222-2222-2222-2222-222222222222",
      title: "Market Survey",
      road_name: "Market Street",
      status: "completed",
      captured_at: null,
      created_at: "2026-12-11T10:00:00Z",
      distance_m: 12.0,
      latitude: 37.7749,
      longitude: -122.4194,
      pothole_count: 1,
      open_potholes: 1,
      repaired_potholes: 0,
      critical_high_count: 1,
      total_volume_m3: 0.022,
      total_mass_kg: 56.7,
    },
  ],
  condition_trend: "stable",
  pothole_delta: 0,
  spatial_engine: "postgis",
};

const SAMPLE_HEATMAP: GeoHeatmapResponse = {
  points: [
    {
      latitude: 37.7749,
      longitude: -122.4194,
      weight: 4.0,
      count: 1,
      max_severity: "critical",
    },
  ],
  total_mapped_potholes: 1,
  spatial_engine: "postgis",
};

describe("GeospatialDashboardSection", () => {
  beforeEach(() => {
    getMock.mockReset();
    getMock.mockImplementation(async (url: string) => {
      if (url === "/projects") return { data: EMPTY_PROJECTS };
      if (url === "/geospatial/roads") return { data: EMPTY_ROADS };
      if (url === "/geospatial/potholes") return { data: SAMPLE_POTHOLES };
      if (url === "/geospatial/statistics") return { data: SAMPLE_STATS };
      if (url === "/geospatial/inspection-history") return { data: SAMPLE_HISTORY };
      if (url === "/geospatial/heatmap") return { data: SAMPLE_HEATMAP };
      throw new Error(`Unexpected URL: ${url}`);
    });
  });

  it("renders PostGIS badge, mapped pothole inspector details, and toggles heatmap layer", async () => {
    renderGeoSection();

    await waitFor(() => {
      expect(screen.getByText("PostGIS SRID 4326")).toBeInTheDocument();
    });

    expect(screen.getByText("Hot Mix Asphalt (HMA) (56.7 kg)")).toBeInTheDocument();
    expect(screen.getByText(/0\.85 × 0\.62 m/)).toBeInTheDocument();
    expect(screen.getByText("50.0%")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open Inspection Details/i })).toHaveAttribute(
      "href",
      "/inspections?inspectionId=22222222-2222-2222-2222-222222222222"
    );

    const heatBtn = screen.getByRole("button", { name: /Heatmap/i });
    fireEvent.click(heatBtn);
    await waitFor(() => {
      expect(getMock).toHaveBeenCalledWith(
        "/geospatial/heatmap",
        expect.any(Object)
      );
    });
  });

  it("renders honest empty state when zero mapped potholes exist", async () => {
    getMock.mockImplementation(async (url: string) => {
      if (url === "/projects") return { data: EMPTY_PROJECTS };
      if (url === "/geospatial/roads") return { data: EMPTY_ROADS };
      if (url === "/geospatial/potholes") {
        return {
          data: {
            items: [],
            total: 0,
            page: 1,
            page_size: 200,
            total_pages: 0,
            spatial_engine: "postgis",
          },
        };
      }
      if (url === "/geospatial/statistics") {
        return {
          data: {
            ...SAMPLE_STATS,
            mapped_inspections: 0,
            mapped_potholes: 0,
            inspection_coverage_pct: 0,
            most_damaged_roads: [],
            area_density: [],
          },
        };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    renderGeoSection();

    await waitFor(() => {
      expect(screen.getByText("No GPS-mapped inspections yet")).toBeInTheDocument();
    });
  });
});
