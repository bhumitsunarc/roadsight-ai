"use client";

import * as React from "react";
import L from "leaflet";

export interface MapPointItem {
  id: string;
  label: string;
  roadName: string;
  roadCode: string;
  severity: "critical" | "high" | "medium" | "low" | "live";
  verificationStatus: string;
  latitude: number;
  longitude: number;
  subtitle: string;
  capturedAt: string;
  source: "inspection" | "pothole" | "road";
}

interface LeafletMapCanvasProps {
  points: MapPointItem[];
  selectedId: string | null;
  onSelectPoint: (id: string) => void;
}

const SEVERITY_COLORS: Record<MapPointItem["severity"], string> = {
  critical: "#B91C1C",
  high: "#C2410C",
  medium: "#B45309",
  low: "#15803D",
  live: "#1B3B6F",
};

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function createPinIcon(severity: MapPointItem["severity"], active: boolean): L.DivIcon {
  const fill = SEVERITY_COLORS[severity] ?? "#1E40AF";
  const size = active ? 28 : 22;
  const ring = active ? "#0F172A" : "#FFFFFF";
  const strokeWidth = active ? 3 : 2.5;

  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 28 28" aria-hidden="true">
      <circle cx="14" cy="14" r="10" fill="${fill}" stroke="${ring}" stroke-width="${strokeWidth}" />
      <circle cx="14" cy="14" r="3.5" fill="#FFFFFF" />
    </svg>
  `;

  return L.divIcon({
    html: svg,
    className: "roadsight-leaflet-pin",
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -(size / 2)],
  });
}

export function LeafletMapCanvas({
  points,
  selectedId,
  onSelectPoint,
}: LeafletMapCanvasProps) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const mapRef = React.useRef<L.Map | null>(null);
  const layerGroupRef = React.useRef<L.LayerGroup | null>(null);
  const markersRef = React.useRef<Map<string, L.Marker>>(new Map());

  // Initialize map once
  React.useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    const map = L.map(el, {
      center: [41.8781, -87.6298],
      zoom: 12,
      scrollWheelZoom: false,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = layerGroup;

    const markersMap = markersRef.current;

    return () => {
      markersMap.clear();
      layerGroupRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Update markers whenever points or selectedId change
  React.useEffect(() => {
    const map = mapRef.current;
    const layerGroup = layerGroupRef.current;
    if (!map || !layerGroup) return;

    layerGroup.clearLayers();
    markersRef.current.clear();

    if (points.length === 0) return;

    const bounds: L.LatLngExpression[] = [];

    for (const point of points) {
      const isSelected = point.id === selectedId;
      const marker = L.marker([point.latitude, point.longitude], {
        icon: createPinIcon(point.severity, isSelected),
        title: point.label,
      });

      const sourceLabel =
        point.source === "inspection"
          ? "Field Inspection"
          : point.source === "pothole"
            ? "Detected Defect"
            : "Road Corridor Start";

      marker.bindPopup(
        `<div style="min-width:190px;font-family:sans-serif;font-size:12px;line-height:1.45;">
          <div style="font-weight:700;margin-bottom:2px;">${escapeHtml(point.roadName)}</div>
          <div style="font-family:monospace;font-size:11px;color:#475569;">${escapeHtml(point.id)} · ${escapeHtml(point.severity.toUpperCase())}</div>
          <div style="font-family:monospace;font-size:11px;margin-top:4px;">${point.latitude.toFixed(4)}, ${point.longitude.toFixed(4)}</div>
          <div style="margin-top:4px;font-size:11px;">${escapeHtml(point.subtitle)}</div>
          <div style="margin-top:4px;font-size:10px;font-weight:600;color:#1E40AF;">${escapeHtml(sourceLabel)}</div>
        </div>`
      );

      marker.on("click", () => {
        onSelectPoint(point.id);
      });

      marker.addTo(layerGroup);
      markersRef.current.set(point.id, marker);
      bounds.push([point.latitude, point.longitude]);
    }

    const firstBound = bounds[0];
    if (bounds.length === 1 && firstBound) {
      map.setView(firstBound, 14, { animate: false });
    } else if (bounds.length > 1 && !selectedId) {
      map.fitBounds(L.latLngBounds(bounds), { padding: [36, 36], maxZoom: 14 });
    }
  }, [points, selectedId, onSelectPoint]);

  // Pan to selected marker when selected from keyboard list
  React.useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedId) return;
    const target = points.find((p) => p.id === selectedId);
    if (!target) return;

    map.panTo([target.latitude, target.longitude], { animate: true });
    const marker = markersRef.current.get(selectedId);
    if (marker && !marker.isPopupOpen()) {
      marker.openPopup();
    }
  }, [selectedId, points]);

  return (
    <div
      ref={containerRef}
      className="h-[420px] md:h-[540px] w-full rounded-lg border border-border bg-muted z-0"
      aria-label="Interactive road inspection geospatial map"
    />
  );
}
