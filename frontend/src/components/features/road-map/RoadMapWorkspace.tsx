"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { MapPin, Navigation, RefreshCw, Search } from "lucide-react";
import type { MapPointItem } from "@/components/features/road-map/LeafletMapCanvas";
import { DemoDataBanner } from "@/components/shared/DemoDataBanner";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState, ErrorState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useInspectionsQuery } from "@/lib/api/endpoints";
import { DEMO_ROAD_MAP_POINTS } from "@/lib/demo-data";
import { cn, formatDateTime } from "@/lib/utils";

const DynamicLeafletMap = dynamic(
  () =>
    import("@/components/features/road-map/LeafletMapCanvas").then(
      (mod) => mod.LeafletMapCanvas
    ),
  {
    ssr: false,
    loading: () => (
      <Skeleton className="h-[420px] md:h-[540px] w-full rounded-lg" />
    ),
  }
);

export function RoadMapWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 50 });

  const [search, setSearch] = React.useState("");
  const [severityFilter, setSeverityFilter] = React.useState("all");
  const [sourceFilter, setSourceFilter] = React.useState("all");
  const [selectedId, setSelectedId] = React.useState<string | null>(
    DEMO_ROAD_MAP_POINTS[0]?.id ?? null
  );

  const mergedPoints = React.useMemo<MapPointItem[]>(() => {
    const demoPoints: MapPointItem[] = DEMO_ROAD_MAP_POINTS.map((p) => ({
      id: p.id,
      label: p.label,
      roadName: p.roadName,
      roadCode: p.roadCode,
      severity: p.severity,
      verificationStatus: p.verificationStatus,
      latitude: p.latitude,
      longitude: p.longitude,
      subtitle: `Est. volume ${p.estimatedVolumeM3.toFixed(4)} m³`,
      capturedAt: p.capturedAt,
      source: "demo",
    }));

    const liveItems = inspectionsQuery.data?.items ?? [];
    const livePoints: MapPointItem[] = liveItems
      .filter(
        (item) =>
          typeof item.latitude === "number" &&
          typeof item.longitude === "number"
      )
      .map((item) => ({
        id: item.id,
        label: item.title,
        roadName: item.road_name_snapshot || item.title,
        roadCode: item.capture_source.toUpperCase(),
        severity: "live",
        verificationStatus: item.status,
        latitude: item.latitude as number,
        longitude: item.longitude as number,
        subtitle: `Live inspection (${item.image_count} media)`,
        capturedAt: item.captured_at || item.created_at,
        source: "live",
      }));

    return [...livePoints, ...demoPoints];
  }, [inspectionsQuery.data]);

  const filteredPoints = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return mergedPoints.filter((pt) => {
      if (severityFilter !== "all" && pt.severity !== severityFilter) {
        return false;
      }
      if (sourceFilter !== "all" && pt.source !== sourceFilter) {
        return false;
      }
      if (
        q &&
        !pt.id.toLowerCase().includes(q) &&
        !pt.roadName.toLowerCase().includes(q) &&
        !pt.roadCode.toLowerCase().includes(q) &&
        !pt.label.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [mergedPoints, search, severityFilter, sourceFilter]);

  const selectedPoint = React.useMemo(() => {
    return (
      filteredPoints.find((p) => p.id === selectedId) ??
      filteredPoints[0] ??
      null
    );
  }, [filteredPoints, selectedId]);

  const resetFilters = () => {
    setSearch("");
    setSeverityFilter("all");
    setSourceFilter("all");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Road Defect & Corridor Map"
        description="Geospatial explorer combining labeled sample pothole coordinates with any live GPS-tagged inspections."
        badge={<StatusBadge status="demo" label="Demo + Live GPS Overlay" />}
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void inspectionsQuery.refetch()}
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            <span>Sync Live Coordinates</span>
          </Button>
        }
      />

      <DemoDataBanner
        title="Demo / Sample Data + Live Inspection Coordinates"
        description="Sample markers illustrate severity color-coding across Chicago arterial corridors. Any live inspection created with latitude/longitude in Inspections automatically overlays in blue."
        actionHref="/inspections"
        actionLabel="Add GPS Inspection"
      />

      {inspectionsQuery.isError && (
        <ErrorState
          title="Live GPS inspections unavailable (showing sample markers)"
          error={inspectionsQuery.error}
          onRetry={() => void inspectionsQuery.refetch()}
        />
      )}

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Filter map markers by road or ID"
              placeholder="Filter by corridor, road code, or ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          <div className="md:col-span-3">
            <Select value={severityFilter} onValueChange={setSeverityFilter}>
              <SelectTrigger aria-label="Filter map by severity">
                <SelectValue placeholder="All Severities" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Severities</SelectItem>
                <SelectItem value="critical">Critical</SelectItem>
                <SelectItem value="high">High</SelectItem>
                <SelectItem value="medium">Medium</SelectItem>
                <SelectItem value="low">Low</SelectItem>
                <SelectItem value="live">Live Inspections</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="md:col-span-3">
            <Select value={sourceFilter} onValueChange={setSourceFilter}>
              <SelectTrigger aria-label="Filter map by source">
                <SelectValue placeholder="All Sources" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Sources (Demo + Live)</SelectItem>
                <SelectItem value="demo">Demo / Sample Only</SelectItem>
                <SelectItem value="live">Live DB Only</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="md:col-span-1">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="w-full"
              onClick={resetFilters}
            >
              Reset
            </Button>
          </div>
        </div>
      </Card>

      {/* 8/4 Split: Leaflet Map + Keyboard Coordinate List */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-8 space-y-2">
          {filteredPoints.length === 0 ? (
            <EmptyState
              icon={MapPin}
              title="No coordinates match filters"
              description="Reset your map filters or create a GPS-tagged inspection to plot pins."
              actionLabel="Reset Map Filters"
              onAction={resetFilters}
            />
          ) : (
            <DynamicLeafletMap
              points={filteredPoints}
              selectedId={selectedPoint?.id ?? null}
              onSelectPoint={(id) => setSelectedId(id)}
            />
          )}

          {/* Legend */}
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-border bg-card px-3 py-2 text-xs text-muted-foreground">
            <span className="font-heading font-semibold text-foreground">
              Pin Legend:
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-[#DC2626]" />
              Critical
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-[#EA580C]" />
              High
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-[#D97706]" />
              Medium
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-[#16A34A]" />
              Low
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-[#1E40AF]" />
              Live DB Inspection
            </span>
          </div>
        </div>

        {/* Right 4-col: Selected Marker & Keyboard Coordinate List */}
        <div className="lg:col-span-4 space-y-4">
          {selectedPoint && (
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-sm">{selectedPoint.roadName}</CardTitle>
                  <StatusBadge
                    status={
                      selectedPoint.source === "live"
                        ? "ready"
                        : selectedPoint.severity
                    }
                    label={
                      selectedPoint.source === "live"
                        ? "Live DB"
                        : selectedPoint.severity
                    }
                  />
                </div>
                <CardDescription className="font-mono text-[11px]">
                  {selectedPoint.id} · {selectedPoint.roadCode}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between rounded border border-border bg-muted/40 px-2.5 py-2">
                  <span className="text-muted-foreground">Coordinates</span>
                  <span className="font-mono tabular-nums font-medium text-foreground">
                    {selectedPoint.latitude.toFixed(4)},{" "}
                    {selectedPoint.longitude.toFixed(4)}
                  </span>
                </div>
                <div className="flex items-center justify-between rounded border border-border bg-muted/40 px-2.5 py-2">
                  <span className="text-muted-foreground">Telemetry</span>
                  <span className="font-mono text-foreground">
                    {selectedPoint.subtitle}
                  </span>
                </div>
                <div className="flex items-center justify-between rounded border border-border bg-muted/40 px-2.5 py-2">
                  <span className="text-muted-foreground">Timestamp</span>
                  <span className="font-mono tabular-nums text-foreground">
                    {formatDateTime(selectedPoint.capturedAt)}
                  </span>
                </div>
                <div className="pt-1">
                  <Button variant="outline" size="sm" className="w-full" asChild>
                    <Link
                      href={
                        selectedPoint.source === "live"
                          ? `/inspections?id=${selectedPoint.id}`
                          : "/potholes"
                      }
                    >
                      <Navigation className="size-3.5" aria-hidden="true" />
                      <span>
                        {selectedPoint.source === "live"
                          ? "Open Inspection Details"
                          : "Open Pothole Inspector"}
                      </span>
                    </Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Coordinate Index ({filteredPoints.length})</CardTitle>
              <CardDescription>
                Keyboard-accessible marker list. Select any point to center map.
              </CardDescription>
            </CardHeader>
            <CardContent className="max-h-[320px] space-y-2 overflow-y-auto pr-2">
              {filteredPoints.map((pt) => {
                const active = selectedPoint?.id === pt.id;
                return (
                  <button
                    key={pt.id}
                    type="button"
                    onClick={() => setSelectedId(pt.id)}
                    className={cn(
                      "w-full rounded-md border px-3 py-2 text-left text-xs transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active
                        ? "border-primary bg-primary/5"
                        : "border-border bg-card hover:bg-muted/50"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-medium text-foreground">
                        {pt.roadName}
                      </span>
                      <StatusBadge
                        status={pt.source === "live" ? "ready" : pt.severity}
                        label={pt.source === "live" ? "Live" : pt.severity}
                        showIcon={false}
                      />
                    </div>
                    <div className="mt-1 flex items-center justify-between font-mono text-[11px] tabular-nums text-muted-foreground">
                      <span>{pt.id}</span>
                      <span>
                        {pt.latitude.toFixed(4)}, {pt.longitude.toFixed(4)}
                      </span>
                    </div>
                  </button>
                );
              })}
            </CardContent>
          </Card>
        </div>
      </div>
    </motion.div>
  );
}
