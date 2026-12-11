"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  Activity,
  ExternalLink,
  Flame,
  History,
  Layers,
  MapPin,
  Navigation,
  RefreshCw,
  Route,
} from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  useGeoInspectionHistoryQuery,
  useGeospatialHeatmapQuery,
  useGeospatialPotholesQuery,
  useGeospatialRoadsQuery,
  useGeospatialStatisticsQuery,
  useProjectsQuery,
} from "@/lib/api/endpoints";
import type { GeoPotholeItem } from "@/lib/api/types";
import { cn, formatDateTime, formatNumber } from "@/lib/utils";

const GeospatialMapCanvas = dynamic(
  () => import("@/components/features/dashboard/GeospatialMapCanvas"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-md border border-border bg-muted/20 text-xs text-muted-foreground md:h-[520px]">
        Initializing interactive PostGIS map...
      </div>
    ),
  }
);

export function GeospatialDashboardSection() {
  const [projectFilter, setProjectFilter] = React.useState<string>("all");
  const [roadFilter, setRoadFilter] = React.useState<string>("all");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");
  const [dateFrom, setDateFrom] = React.useState<string>("");
  const [dateTo, setDateTo] = React.useState<string>("");
  const [viewportSync, setViewportSync] = React.useState<boolean>(false);
  const [bboxFilter, setBboxFilter] = React.useState<string | undefined>(undefined);

  const [showClusters, setShowClusters] = React.useState<boolean>(true);
  const [showHeatmap, setShowHeatmap] = React.useState<boolean>(false);
  const [showRoads, setShowRoads] = React.useState<boolean>(true);
  const [showInspections, setShowInspections] = React.useState<boolean>(true);

  const [selectedPothole, setSelectedPothole] = React.useState<GeoPotholeItem | null>(
    null
  );
  const [historyRadiusM, setHistoryRadiusM] = React.useState<number>(250);

  const activeProjectId = projectFilter === "all" ? undefined : projectFilter;
  const activeRoadId = roadFilter === "all" ? undefined : roadFilter;
  const activeSeverity = severityFilter === "all" ? undefined : severityFilter;
  const isoFrom = dateFrom ? new Date(`${dateFrom}T00:00:00Z`).toISOString() : undefined;
  const isoTo = dateTo ? new Date(`${dateTo}T23:59:59Z`).toISOString() : undefined;

  const projectsQuery = useProjectsQuery(1, 50);
  const roadsQuery = useGeospatialRoadsQuery(activeProjectId);
  const potholesQuery = useGeospatialPotholesQuery({
    page: 1,
    page_size: 200,
    project_id: activeProjectId,
    road_id: activeRoadId,
    severity: activeSeverity,
    date_from: isoFrom,
    date_to: isoTo,
    bbox: viewportSync ? bboxFilter : undefined,
  });
  const heatmapQuery = useGeospatialHeatmapQuery(
    {
      project_id: activeProjectId,
      road_id: activeRoadId,
      severity: activeSeverity,
      date_from: isoFrom,
      date_to: isoTo,
      bbox: viewportSync ? bboxFilter : undefined,
    },
    showHeatmap
  );
  const statsQuery = useGeospatialStatisticsQuery({
    project_id: activeProjectId,
    road_id: activeRoadId,
    date_from: isoFrom,
    date_to: isoTo,
  });

  const historyQuery = useGeoInspectionHistoryQuery(
    selectedPothole
      ? {
          lat: selectedPothole.latitude,
          lng: selectedPothole.longitude,
          radius_m: historyRadiusM,
        }
      : null
  );

  const potholes = React.useMemo(
    () => potholesQuery.data?.items ?? [],
    [potholesQuery.data?.items]
  );
  const roads = React.useMemo(
    () => roadsQuery.data?.items ?? [],
    [roadsQuery.data?.items]
  );
  const stats = statsQuery.data;

  React.useEffect(() => {
    if (potholes.length === 0) {
      setSelectedPothole(null);
      return;
    }
    if (
      !selectedPothole ||
      !potholes.some((item) => item.pothole_id === selectedPothole.pothole_id)
    ) {
      setSelectedPothole(potholes[0] ?? null);
    }
  }, [potholes, selectedPothole]);

  const refreshGeo = () => {
    void Promise.all([
      potholesQuery.refetch(),
      roadsQuery.refetch(),
      statsQuery.refetch(),
      showHeatmap ? heatmapQuery.refetch() : Promise.resolve(),
    ]);
  };

  return (
    <section aria-label="Geospatial Intelligence Map and Analytics" className="space-y-4">
      <Card>
        <CardHeader className="border-b border-border pb-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="flex items-center gap-2">
                  <MapPin className="size-4 text-accent" aria-hidden="true" />
                  <span>Geospatial Road Intelligence Map</span>
                </CardTitle>
                {potholesQuery.data?.spatial_engine && (
                  <Badge variant="outline" className="font-mono text-[11px] uppercase">
                    {potholesQuery.data.spatial_engine === "postgis"
                      ? "PostGIS SRID 4326"
                      : "Spatial Preview"}
                  </Badge>
                )}
              </div>
              <CardDescription className="mt-1">
                Mapped potholes, road corridors, marker clusters, severity heatmaps, and
                historical condition comparisons at each GPS location.
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <Button
                type="button"
                variant={showClusters ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowClusters((v) => !v)}
              >
                <Layers className="size-3.5" aria-hidden="true" />
                <span>Cluster</span>
              </Button>
              <Button
                type="button"
                variant={showHeatmap ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowHeatmap((v) => !v)}
              >
                <Flame className="size-3.5" aria-hidden="true" />
                <span>Heatmap</span>
              </Button>
              <Button
                type="button"
                variant={showRoads ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowRoads((v) => !v)}
              >
                <Route className="size-3.5" aria-hidden="true" />
                <span>Roads</span>
              </Button>
              <Button
                type="button"
                variant={showInspections ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowInspections((v) => !v)}
              >
                <Navigation className="size-3.5" aria-hidden="true" />
                <span>Inspections</span>
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={refreshGeo}
                disabled={potholesQuery.isFetching || statsQuery.isFetching}
              >
                <RefreshCw
                  className={cn(
                    "size-3.5",
                    (potholesQuery.isFetching || statsQuery.isFetching) && "animate-spin"
                  )}
                  aria-hidden="true"
                />
                <span>Refresh</span>
              </Button>
            </div>
          </div>

          {/* Spatial & Metadata Filters */}
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div className="space-y-1">
              <Label htmlFor="geo-project-filter" className="text-xs">
                Project
              </Label>
              <Select
                value={projectFilter}
                onValueChange={(val) => {
                  setProjectFilter(val);
                  setRoadFilter("all");
                }}
              >
                <SelectTrigger id="geo-project-filter" className="h-8 text-xs">
                  <SelectValue placeholder="All projects" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All projects</SelectItem>
                  {(projectsQuery.data?.items ?? []).map((proj) => (
                    <SelectItem key={proj.id} value={proj.id}>
                      {proj.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="geo-road-filter" className="text-xs">
                Road Corridor
              </Label>
              <Select value={roadFilter} onValueChange={setRoadFilter}>
                <SelectTrigger id="geo-road-filter" className="h-8 text-xs">
                  <SelectValue placeholder="All roads" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All roads</SelectItem>
                  {roads.map((r) => (
                    <SelectItem key={r.road_id} value={r.road_id}>
                      {r.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="geo-severity-filter" className="text-xs">
                Severity
              </Label>
              <Select value={severityFilter} onValueChange={setSeverityFilter}>
                <SelectTrigger id="geo-severity-filter" className="h-8 text-xs">
                  <SelectValue placeholder="All severities" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All severities</SelectItem>
                  <SelectItem value="critical">Critical</SelectItem>
                  <SelectItem value="high">High</SelectItem>
                  <SelectItem value="medium">Medium</SelectItem>
                  <SelectItem value="low">Low</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="geo-date-from" className="text-xs">
                From Date
              </Label>
              <Input
                id="geo-date-from"
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="h-8 text-xs"
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="geo-date-to" className="text-xs">
                To Date
              </Label>
              <Input
                id="geo-date-to"
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="h-8 text-xs"
              />
            </div>

            <div className="flex items-end gap-2">
              <label className="flex h-8 w-full cursor-pointer items-center justify-between rounded-md border border-border bg-raised/20 px-2.5 text-xs">
                <span className="truncate">Viewport Filter</span>
                <input
                  type="checkbox"
                  checked={viewportSync}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setViewportSync(checked);
                    if (!checked) setBboxFilter(undefined);
                  }}
                  className="rounded border-border"
                />
              </label>
            </div>
          </div>
        </CardHeader>

        <CardContent className="pt-5">
          {potholesQuery.isLoading ? (
            <LoadingState rows={6} />
          ) : potholesQuery.isError ? (
            <ErrorState
              title="Unable to load geospatial map data"
              error={potholesQuery.error}
              onRetry={refreshGeo}
            />
          ) : (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              {/* Left 8-col Leaflet Map */}
              <div className="space-y-2 lg:col-span-8">
                <div className="relative">
                  <GeospatialMapCanvas
                    potholes={potholes}
                    roads={roads}
                    inspectionMarkers={stats?.inspection_markers ?? []}
                    heatmapPoints={heatmapQuery.data?.points ?? []}
                    selectedPotholeId={selectedPothole?.pothole_id ?? null}
                    showClusters={showClusters}
                    showHeatmap={showHeatmap}
                    showRoads={showRoads}
                    showInspections={showInspections}
                    viewportSync={viewportSync}
                    onSelectPothole={setSelectedPothole}
                    onViewportBboxChange={(b) => setBboxFilter(b)}
                  />
                  {potholes.length === 0 &&
                    roads.length === 0 &&
                    (stats?.inspection_markers.length ?? 0) === 0 && (
                      <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-6">
                        <div className="pointer-events-auto max-w-md rounded-lg border border-border bg-card/95 p-5 text-center shadow-sm backdrop-blur-sm">
                          <EmptyState
                            icon={MapPin}
                            title="No GPS-mapped inspections yet"
                            description="Upload a geotagged photograph (EXIF GPS) or capture your device GPS coordinates on the Inspections page to plot potholes on the map."
                            actionLabel="Upload Geotagged Photo"
                            onAction={() => {
                              window.location.href = "/inspections";
                            }}
                          />
                        </div>
                      </div>
                    )}
                </div>

                {/* Legend */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-full bg-red-600" />
                      Critical
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-full bg-orange-600" />
                      High
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-full bg-amber-600" />
                      Medium
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-full bg-green-600" />
                      Low
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-sm bg-blue-700" />
                      Inspection Pin
                    </span>
                  </div>
                  <span className="font-mono tabular-nums">
                    Showing {potholes.length} of {potholesQuery.data?.total ?? 0} mapped
                    potholes
                  </span>
                </div>
              </div>

              {/* Right 4-col Inspector Card + Keyboard Marker Fallback List */}
              <div className="space-y-4 lg:col-span-4">
                {selectedPothole ? (
                  <div className="rounded-md border border-border bg-card p-4 text-xs space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-mono text-[11px] text-muted-foreground">
                          ID: {selectedPothole.pothole_id.slice(0, 8)}…
                        </span>
                        <h3 className="text-sm font-semibold text-foreground">
                          {selectedPothole.road_name || selectedPothole.label}
                        </h3>
                      </div>
                      <StatusBadge status={selectedPothole.severity} />
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      {selectedPothole.confidence_score != null && (
                        <Badge variant="outline" className="font-mono text-[11px] tabular-nums">
                          Conf: {Math.round(selectedPothole.confidence_score * 100)}%
                        </Badge>
                      )}
                      <Badge variant="outline" className="font-mono text-[11px]">
                        {selectedPothole.gps_is_approximate
                          ? `Approx. (${selectedPothole.gps_source.replace(/_/g, " ")})`
                          : selectedPothole.gps_source}
                      </Badge>
                    </div>

                    <div className="grid grid-cols-2 gap-2 rounded-md border border-border bg-raised/20 p-2.5">
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Length × Width
                        </span>
                        <span className="font-mono font-semibold text-foreground tabular-nums">
                          {selectedPothole.length_m != null &&
                          selectedPothole.width_m != null
                            ? `${selectedPothole.length_m.toFixed(2)} × ${selectedPothole.width_m.toFixed(2)} m`
                            : "—"}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Depth / Volume
                        </span>
                        <span className="font-mono font-semibold text-foreground tabular-nums">
                          {selectedPothole.depth_m != null
                            ? `${Math.round(selectedPothole.depth_m * 1000)} mm`
                            : "—"}
                          {selectedPothole.volume_m3 != null
                            ? ` · ${selectedPothole.volume_m3.toFixed(4)} m³`
                            : ""}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Material Rec.
                        </span>
                        <span className="font-medium text-foreground">
                          {selectedPothole.recommended_material_name || "Pending"}
                          {selectedPothole.total_mass_kg != null
                            ? ` (${selectedPothole.total_mass_kg.toFixed(1)} kg)`
                            : ""}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Inspection Date
                        </span>
                        <span className="font-mono text-foreground tabular-nums">
                          {formatDateTime(selectedPothole.inspection_date)}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 font-mono text-[11px] text-muted-foreground tabular-nums">
                      <span>
                        GPS: {selectedPothole.latitude.toFixed(6)},{" "}
                        {selectedPothole.longitude.toFixed(6)}
                      </span>
                      {selectedPothole.gps_accuracy_m != null && (
                        <span>±{selectedPothole.gps_accuracy_m.toFixed(1)} m</span>
                      )}
                    </div>

                    <div className="flex items-center justify-between gap-2 pt-1">
                      <Button asChild variant="primary" size="sm" className="w-full">
                        <Link
                          href={`/inspections?inspectionId=${selectedPothole.inspection_id}`}
                        >
                          <span>Open Inspection Details</span>
                          <ExternalLink className="size-3.5" aria-hidden="true" />
                        </Link>
                      </Button>
                    </div>

                    {/* Location Historical Comparison */}
                    <div className="border-t border-border pt-3 space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-1 font-semibold text-foreground">
                          <History className="size-3.5 text-muted-foreground" aria-hidden="true" />
                          <span>Historical Condition (250 m)</span>
                        </span>
                        {historyQuery.data && (
                          <Badge variant="outline" className="capitalize text-[10px]">
                            {historyQuery.data.condition_trend.replace(/_/g, " ")}
                          </Badge>
                        )}
                      </div>
                      {historyQuery.isLoading ? (
                        <p className="text-[11px] text-muted-foreground">
                          Checking historical surveys nearby...
                        </p>
                      ) : historyQuery.data && historyQuery.data.entries.length > 0 ? (
                        <ul className="max-h-24 space-y-1 overflow-y-auto text-[11px]">
                          {historyQuery.data.entries.map((entry) => (
                            <li
                              key={entry.inspection_id}
                              className="flex items-center justify-between rounded bg-raised/30 px-2 py-1"
                            >
                              <span className="truncate pr-2 font-medium text-foreground">
                                {entry.title}
                              </span>
                              <span className="shrink-0 font-mono text-muted-foreground tabular-nums">
                                {entry.pothole_count} defects ·{" "}
                                {Math.round(entry.distance_m)}m
                              </span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-[11px] text-muted-foreground">
                          Only 1 survey recorded at these coordinates so far.
                        </p>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="rounded-md border border-border bg-raised/10 p-4 text-xs text-muted-foreground">
                    Click any marker on the map or select a coordinate below to inspect
                    measurements, materials, and location history.
                  </div>
                )}

                {/* Keyboard-accessible marker fallback list */}
                <div className="rounded-md border border-border">
                  <div className="border-b border-border bg-raised/20 px-3 py-2 text-xs font-semibold text-foreground">
                    Mapped Coordinates ({potholes.length})
                  </div>
                  <div className="max-h-[200px] divide-y divide-border overflow-y-auto">
                    {potholes.length === 0 ? (
                      <p className="p-3 text-xs text-muted-foreground">
                        No mapped coordinates match the current filters.
                      </p>
                    ) : (
                      potholes.map((item) => {
                        const isSelected =
                          selectedPothole?.pothole_id === item.pothole_id;
                        return (
                          <button
                            key={item.pothole_id}
                            type="button"
                            onClick={() => {
                              setSelectedPothole(item);
                              setHistoryRadiusM(250);
                            }}
                            className={cn(
                              "flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                              isSelected && "bg-primary/5"
                            )}
                          >
                            <div className="min-w-0">
                              <div className="truncate font-medium text-foreground">
                                {item.road_name || item.label}
                              </div>
                              <div className="font-mono text-[11px] text-muted-foreground tabular-nums">
                                {item.latitude.toFixed(5)}, {item.longitude.toFixed(5)}
                              </div>
                            </div>
                            <StatusBadge status={item.severity} />
                          </button>
                        );
                      })
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Geospatial Analytics Strip (Real DB records only) */}
      {stats && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <Activity className="size-4 text-primary" aria-hidden="true" />
                <span>Geospatial Coverage &amp; Density</span>
              </CardTitle>
              <CardDescription>
                Live PostGIS inspection coverage and coordinate clusters
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="rounded-md border border-border bg-raised/20 p-3">
                  <span className="block text-muted-foreground">Mapped Potholes</span>
                  <span className="mt-1 block font-mono text-lg font-semibold text-foreground tabular-nums">
                    {stats.mapped_potholes}{" "}
                    <span className="text-xs font-normal text-muted-foreground">
                      / {stats.total_potholes}
                    </span>
                  </span>
                </div>
                <div className="rounded-md border border-border bg-raised/20 p-3">
                  <span className="block text-muted-foreground">GPS Coverage</span>
                  <span className="mt-1 block font-mono text-lg font-semibold text-foreground tabular-nums">
                    {stats.inspection_coverage_pct.toFixed(1)}%
                  </span>
                </div>
                <div className="rounded-md border border-border bg-raised/20 p-3">
                  <span className="block text-muted-foreground">Mapped Material</span>
                  <span className="mt-1 block font-mono text-lg font-semibold text-foreground tabular-nums">
                    {formatNumber(stats.mapped_total_mass_kg, 1)} kg
                  </span>
                </div>
              </div>

              {stats.area_density.length > 0 && (
                <div>
                  <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-muted-foreground">
                    Top Density GPS Zones
                  </h4>
                  <div className="space-y-1">
                    {stats.area_density.slice(0, 4).map((zone) => (
                      <div
                        key={zone.zone_label}
                        className="flex items-center justify-between rounded border border-border px-2.5 py-1.5"
                      >
                        <span className="font-mono text-foreground">{zone.zone_label}</span>
                        <span className="font-mono text-muted-foreground tabular-nums">
                          {zone.pothole_count} potholes ({zone.critical_high_count}{" "}
                          crit/high)
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <Route className="size-4 text-accent" aria-hidden="true" />
                <span>Most Damaged Roads</span>
              </CardTitle>
              <CardDescription>
                Ranked by critical/high defects, total potholes, and corridor density
              </CardDescription>
            </CardHeader>
            <CardContent>
              {stats.most_damaged_roads.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No road damage records yet.
                </p>
              ) : (
                <div className="divide-y divide-border text-xs">
                  {stats.most_damaged_roads.slice(0, 5).map((r, idx) => (
                    <div
                      key={`${r.road_name}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 py-2.5"
                    >
                      <div className="min-w-0">
                        <span className="font-medium text-foreground">{r.road_name}</span>
                        {r.potholes_per_km != null && (
                          <span className="ml-2 font-mono text-[11px] text-muted-foreground">
                            {r.potholes_per_km.toFixed(1)} defects/km
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-3 font-mono tabular-nums">
                        <span className="text-muted-foreground">
                          {r.critical_high_count} crit/high
                        </span>
                        <Badge variant="outline" className="font-mono text-[11px]">
                          {r.pothole_count} total
                        </Badge>
                        <span className="font-semibold text-foreground">
                          {r.total_mass_kg.toFixed(1)} kg
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </section>
  );
}
