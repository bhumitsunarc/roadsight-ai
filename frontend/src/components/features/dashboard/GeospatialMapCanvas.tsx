"use client";

import * as React from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { MarkerClusterGroup } from "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import { HeatLayer } from "leaflet.heat";
import type {
  GeoHeatmapPoint,
  GeoInspectionMarkerItem,
  GeoPotholeItem,
  GeoRoadCorridorItem,
} from "@/lib/api/types";

export interface GeospatialMapCanvasProps {
  potholes: GeoPotholeItem[];
  roads: GeoRoadCorridorItem[];
  inspectionMarkers: GeoInspectionMarkerItem[];
  heatmapPoints: GeoHeatmapPoint[];
  selectedPotholeId: string | null;
  showClusters: boolean;
  showHeatmap: boolean;
  showRoads: boolean;
  showInspections: boolean;
  viewportSync: boolean;
  onSelectPothole: (item: GeoPotholeItem) => void;
  onViewportBboxChange?: (bbox: string) => void;
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#dc2626",
  high: "#ea580c",
  medium: "#d97706",
  low: "#16a34a",
};

function createPotholeIcon(severity: string, selected: boolean): L.DivIcon {
  const color = SEVERITY_COLORS[severity.toLowerCase()] ?? "#64748b";
  const ring = selected ? "box-shadow:0 0 0 3px #ffffff, 0 0 0 5px #0f172a;" : "";
  const size = selected ? 18 : 14;
  return L.divIcon({
    className: "roadsight-pothole-pin",
    html: `<span style="display:block;width:${size}px;height:${size}px;border-radius:9999px;background:${color};border:2px solid #ffffff;${ring}"></span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function createInspectionIcon(): L.DivIcon {
  return L.divIcon({
    className: "roadsight-inspection-pin",
    html: `<span style="display:block;width:12px;height:12px;border-radius:2px;background:#1d4ed8;border:2px solid #ffffff;"></span>`,
    iconSize: [12, 12],
    iconAnchor: [6, 6],
  });
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export default function GeospatialMapCanvas({
  potholes,
  roads,
  inspectionMarkers,
  heatmapPoints,
  selectedPotholeId,
  showClusters,
  showHeatmap,
  showRoads,
  showInspections,
  viewportSync,
  onSelectPothole,
  onViewportBboxChange,
}: GeospatialMapCanvasProps) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const mapRef = React.useRef<L.Map | null>(null);
  const clusterLayerRef = React.useRef<L.LayerGroup | null>(null);
  const plainMarkerLayerRef = React.useRef<L.LayerGroup | null>(null);
  const roadsLayerRef = React.useRef<L.LayerGroup | null>(null);
  const inspectionLayerRef = React.useRef<L.LayerGroup | null>(null);
  const heatLayerRef = React.useRef<L.Layer | null>(null);
  const hasFittedBoundsRef = React.useRef(false);

  const onSelectRef = React.useRef(onSelectPothole);
  onSelectRef.current = onSelectPothole;
  const onBboxRef = React.useRef(onViewportBboxChange);
  onBboxRef.current = onViewportBboxChange;
  const viewportSyncRef = React.useRef(viewportSync);
  viewportSyncRef.current = viewportSync;

  React.useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    const map = L.map(el, {
      center: [37.7749, -122.4194],
      zoom: 12,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    const clusterGroup = new MarkerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 48,
      spiderfyOnMaxZoom: true,
    }) as unknown as L.LayerGroup;
    const plainGroup = L.layerGroup();
    const roadsGroup = L.layerGroup().addTo(map);
    const inspGroup = L.layerGroup().addTo(map);

    mapRef.current = map;
    clusterLayerRef.current = clusterGroup;
    plainMarkerLayerRef.current = plainGroup;
    roadsLayerRef.current = roadsGroup;
    inspectionLayerRef.current = inspGroup;

    let moveTimer: ReturnType<typeof setTimeout> | null = null;
    map.on("moveend", () => {
      if (!viewportSyncRef.current || !onBboxRef.current) return;
      if (moveTimer) clearTimeout(moveTimer);
      moveTimer = setTimeout(() => {
        const b = map.getBounds();
        const bboxStr = [
          b.getWest().toFixed(5),
          b.getSouth().toFixed(5),
          b.getEast().toFixed(5),
          b.getNorth().toFixed(5),
        ].join(",");
        onBboxRef.current?.(bboxStr);
      }, 300);
    });

    return () => {
      if (moveTimer) clearTimeout(moveTimer);
      if (heatLayerRef.current) {
        map.removeLayer(heatLayerRef.current);
        heatLayerRef.current = null;
      }
      map.remove();
      mapRef.current = null;
      clusterLayerRef.current = null;
      plainMarkerLayerRef.current = null;
      roadsLayerRef.current = null;
      inspectionLayerRef.current = null;
      hasFittedBoundsRef.current = false;
    };
  }, []);

  React.useEffect(() => {
    const map = mapRef.current;
    const clusterGroup = clusterLayerRef.current;
    const plainGroup = plainMarkerLayerRef.current;
    const roadsGroup = roadsLayerRef.current;
    const inspGroup = inspectionLayerRef.current;
    if (!map || !clusterGroup || !plainGroup || !roadsGroup || !inspGroup) return;

    clusterGroup.clearLayers();
    plainGroup.clearLayers();
    roadsGroup.clearLayers();
    inspGroup.clearLayers();

    if (heatLayerRef.current) {
      map.removeLayer(heatLayerRef.current);
      heatLayerRef.current = null;
    }

    if (map.hasLayer(clusterGroup)) map.removeLayer(clusterGroup);
    if (map.hasLayer(plainGroup)) map.removeLayer(plainGroup);

    const bounds = L.latLngBounds([]);

    // 1. Road LineString geometries
    if (showRoads) {
      for (const road of roads) {
        const coords = road.route_geojson?.coordinates;
        if (!coords || coords.length < 2) continue;
        const latLngs = coords.map((c) => [c[1], c[0]] as L.LatLngExpression);
        const lineColor = road.critical_count > 0 ? "#dc2626" : "#2563eb";
        const polyline = L.polyline(latLngs, {
          color: lineColor,
          weight: 4,
          opacity: 0.78,
        });
        polyline.bindTooltip(
          `<strong>${escapeHtml(road.name)}</strong><br/>${road.pothole_count} defects${
            road.length_km ? ` · ${road.length_km.toFixed(2)} km` : ""
          }`,
          { sticky: true }
        );
        polyline.addTo(roadsGroup);
        latLngs.forEach((pt) => bounds.extend(pt));
      }
    }

    // 2. Current Inspection Location Pins
    if (showInspections) {
      for (const insp of inspectionMarkers) {
        const marker = L.marker([insp.latitude, insp.longitude], {
          icon: createInspectionIcon(),
        });
        marker.bindPopup(
          `<div style="font-size:12px;line-height:1.4">
            <strong>Inspection:</strong> ${escapeHtml(insp.title)}<br/>
            <span>Road: ${escapeHtml(insp.road_name || "Unspecified")}</span><br/>
            <span>Source: ${escapeHtml(insp.gps_source)}</span><br/>
            <span style="font-family:monospace">${insp.latitude.toFixed(5)}, ${insp.longitude.toFixed(5)}</span>
          </div>`
        );
        marker.addTo(inspGroup);
        bounds.extend([insp.latitude, insp.longitude]);
      }
    }

    // 3. Pothole Markers (Clustered or Unclustered)
    const activeTargetGroup: L.LayerGroup = showClusters ? clusterGroup : plainGroup;
    for (const p of potholes) {
      const marker = L.marker([p.latitude, p.longitude], {
        icon: createPotholeIcon(p.severity, p.pothole_id === selectedPotholeId),
      });
      const approxBadge = p.gps_is_approximate
        ? `<span style="color:#b45309">Approx. (${escapeHtml(p.gps_source)})</span>`
        : escapeHtml(p.gps_source);
      const dimsText =
        p.length_m != null && p.width_m != null
          ? `${p.length_m.toFixed(2)} × ${p.width_m.toFixed(2)} m`
          : "Pending measurement";
      marker.bindPopup(
        `<div style="font-size:12px;line-height:1.45;min-width:190px">
          <div style="font-weight:600">${escapeHtml(p.road_name || p.label)}</div>
          <div>Severity: <strong style="text-transform:capitalize">${escapeHtml(p.severity)}</strong> · ${dimsText}</div>
          <div>Material: ${escapeHtml(p.recommended_material_name || "Pending")}${
            p.total_mass_kg != null ? ` (${p.total_mass_kg.toFixed(1)} kg)` : ""
          }</div>
          <div style="font-family:monospace;font-size:11px;margin-top:2px">${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}</div>
          <div style="font-size:11px;margin-top:2px">${approxBadge}</div>
        </div>`
      );
      marker.on("click", () => {
        onSelectRef.current(p);
      });
      activeTargetGroup.addLayer(marker);
      bounds.extend([p.latitude, p.longitude]);
    }
    activeTargetGroup.addTo(map);

    // 4. Heatmap Layer (leaflet.heat)
    if (showHeatmap && heatmapPoints.length > 0) {
      const heatTuples: [number, number, number][] = heatmapPoints.map((pt) => [
        pt.latitude,
        pt.longitude,
        Math.min(1.0, pt.weight / 6.0),
      ]);
      const heatLayer = new HeatLayer(heatTuples, {
        radius: 26,
        blur: 18,
        maxZoom: 17,
      }) as unknown as L.Layer;
      heatLayer.addTo(map);
      heatLayerRef.current = heatLayer;
    }

    if (!viewportSyncRef.current && !hasFittedBoundsRef.current && bounds.isValid()) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 15 });
      hasFittedBoundsRef.current = true;
    }
  }, [
    potholes,
    roads,
    inspectionMarkers,
    heatmapPoints,
    selectedPotholeId,
    showClusters,
    showHeatmap,
    showRoads,
    showInspections,
  ]);

  React.useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedPotholeId) return;
    const match = potholes.find((p) => p.pothole_id === selectedPotholeId);
    if (match) {
      map.panTo([match.latitude, match.longitude], { animate: true });
    }
  }, [selectedPotholeId, potholes]);

  return (
    <div
      ref={containerRef}
      aria-label="Interactive Geospatial Pothole Map"
      className="h-[460px] w-full rounded-md border border-border bg-muted/20 md:h-[520px]"
    />
  );
}
