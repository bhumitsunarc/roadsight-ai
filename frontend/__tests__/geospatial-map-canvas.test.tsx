import "./setup";
import React from "react";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import GeospatialMapCanvas from "@/components/features/dashboard/GeospatialMapCanvas";
import type { GeoPotholeItem, GeoRoadCorridorItem } from "@/lib/api/types";

describe("GeospatialMapCanvas Leaflet 1.9 ESM compatibility", () => {
  it("mounts MarkerClusterGroup, HeatLayer, Road LineStrings, and markers without throwing", () => {
    const originalGetContext = HTMLCanvasElement.prototype.getContext;
    const originalGetAnimations = Element.prototype.getAnimations;
    if (!Element.prototype.getAnimations) {
      Element.prototype.getAnimations = () => [];
    }
    const mockCtx = {
      clearRect: vi.fn(),
      drawImage: vi.fn(),
      fillRect: vi.fn(),
      beginPath: vi.fn(),
      arc: vi.fn(),
      fill: vi.fn(),
      createLinearGradient: () => ({ addColorStop: vi.fn() }),
      getImageData: () => ({ data: new Uint8ClampedArray(256 * 4) }),
      putImageData: vi.fn(),
    } as unknown as CanvasRenderingContext2D;
    HTMLCanvasElement.prototype.getContext = vi.fn(() => mockCtx) as unknown as typeof HTMLCanvasElement.prototype.getContext;

    try {
      const samplePothole: GeoPotholeItem = {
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
        gps_source: "exif",
        gps_accuracy_m: 4.0,
        gps_is_approximate: true,
        distance_m: null,
        length_m: 0.8,
        width_m: 0.6,
        depth_m: 0.08,
        surface_area_m2: 0.37,
        volume_m3: 0.02,
        recommended_material_name: "Hot Mix Asphalt",
        total_mass_kg: 52.0,
        estimated_cost: 7.2,
        currency: "USD",
        inspection_date: "2026-12-11T10:00:00Z",
        image_url: null,
        annotated_image_url: null,
        geometry_geojson: { type: "Point", coordinates: [-122.4194, 37.7749] },
      };
      const sampleRoad: GeoRoadCorridorItem = {
        road_id: "33333333-3333-3333-3333-333333333333",
        project_id: null,
        project_name: null,
        name: "Market Street",
        road_code: "MKT-1",
        surface_type: "asphalt",
        length_km: 1.2,
        lanes: 2,
        start_lat: 37.774,
        start_lng: -122.42,
        end_lat: 37.78,
        end_lng: -122.41,
        route_geojson: {
          type: "LineString",
          coordinates: [
            [-122.42, 37.774],
            [-122.41, 37.78],
          ],
        },
        pothole_count: 1,
        critical_count: 1,
        high_count: 0,
        medium_count: 0,
        low_count: 0,
        potholes_per_km: 0.83,
      };

      const { unmount } = render(
        <GeospatialMapCanvas
          potholes={[samplePothole]}
          roads={[sampleRoad]}
          inspectionMarkers={[]}
          heatmapPoints={[
            {
              latitude: 37.7749,
              longitude: -122.4194,
              weight: 4,
              count: 1,
              max_severity: "critical",
            },
          ]}
          selectedPotholeId={samplePothole.pothole_id}
          showClusters
          showHeatmap
          showRoads
          showInspections
          viewportSync={false}
          onSelectPothole={vi.fn()}
        />
      );
      expect(document.querySelector('[aria-label="Interactive Geospatial Pothole Map"]')).toBeInTheDocument();
      unmount();
    } finally {
      HTMLCanvasElement.prototype.getContext = originalGetContext;
      Element.prototype.getAnimations = originalGetAnimations;
    }
  });
});
