"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  MapPin,
  Navigation,
  RefreshCw,
  Search,
} from "lucide-react";
import type { MapPointItem } from "@/components/features/road-map/LeafletMapCanvas";
import { PageHeader } from "@/components/shared/PageHeader";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  useInspectionsQuery,
  usePotholesQuery,
  useRoadsQuery,
} from "@/lib/api/endpoints";
import { cn, formatDateTime } from "@/lib/utils";

const DynamicLeafletMap = dynamic(
  () =>
    import("@/components/features/road-map/LeafletMapCanvas").then(
      (mod) => mod.LeafletMapCanvas
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-lg border border-border bg-muted/20 text-sm text-muted-foreground">
        Loading geospatial map tiles...
      </div>
    ),
  }
);

function toSeverityValue(
  raw: string | null | undefined,
  fallback: MapPointItem["severity"]
): MapPointItem["severity"] {
  if (raw === "critical" || raw === "high" || raw === "medium" || raw === "low") {
    return raw;
  }
  return fallback;
}

export function RoadMapWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [search, setSearch] = React.useState("");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");
  const [sourceFilter, setSourceFilter] = React.useState<string>("all");
  const [roadFilter, setRoadFilter] = React.useState<string>("all");
  const [dateFrom, setDateFrom] = React.useState<string>("");
  const [selectedId, setSelectedId] = React.useState<string>("");

  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 100 });
  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const roadsQuery = useRoadsQuery(1, 100);

  const roadsById = React.useMemo(() => {
    const map = new Map<string, { name: string; code: string }>();
    for (const r of roadsQuery.data?.items ?? []) {
      map.set(r.id, { name: r.name, code: r.road_code ?? r.id.slice(0, 8) });
    }
    return map;
  }, [roadsQuery.data]);

  const inspectionsById = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const insp of inspectionsQuery.data?.items ?? []) {
      map.set(insp.id, insp.road_name_snapshot || insp.title);
    }
    return map;
  }, [inspectionsQuery.data]);

  const allPoints: MapPointItem[] = React.useMemo(() => {
    const pts: MapPointItem[] = [];

    for (const insp of inspectionsQuery.data?.items ?? []) {
      if (insp.latitude == null || insp.longitude == null) continue;
      const roadInfo = insp.road_id ? roadsById.get(insp.road_id) : undefined;
      pts.push({
        id: `insp-${insp.id}`,
        label: insp.title,
        roadName: insp.road_name_snapshot || roadInfo?.name || insp.title,
        roadCode: roadInfo?.code ?? insp.id.slice(0, 8),
        severity: "live",
        verificationStatus: insp.status,
        latitude: insp.latitude,
        longitude: insp.longitude,
        subtitle: `${insp.inspection_type.replace(/_/g, " ")} inspection (${insp.status})`,
        capturedAt: insp.inspected_at ?? insp.created_at,
        source: "inspection",
      });
    }

    for (const ph of potholesQuery.data?.items ?? []) {
      if (ph.latitude == null || ph.longitude == null) continue;
      const roadInfo = ph.road_id ? roadsById.get(ph.road_id) : undefined;
      const inspRoadName = inspectionsById.get(ph.inspection_id);
      pts.push({
        id: `ph-${ph.id}`,
        label: ph.label,
        roadName: roadInfo?.name || inspRoadName || ph.label,
        roadCode: roadInfo?.code ?? ph.id.slice(0, 8),
        severity: toSeverityValue(ph.severity, "medium"),
        verificationStatus: ph.repair_status,
        latitude: ph.latitude,
        longitude: ph.longitude,
        subtitle: `Defect: ${ph.label} · Repair: ${ph.repair_status}`,
        capturedAt: ph.created_at,
        source: "pothole",
      });
    }

    for (const road of roadsQuery.data?.items ?? []) {
      if (road.start_lat == null || road.start_lng == null) continue;
      pts.push({
        id: `road-${road.id}`,
        label: road.name,
        roadName: road.name,
        roadCode: road.road_code ?? road.id.slice(0, 8),
        severity: "low",
        verificationStatus: road.surface_type,
        latitude: road.start_lat,
        longitude: road.start_lng,
        subtitle: `Corridor start · ${road.surface_type}${
          road.length_km != null ? ` (${road.length_km} km)` : ""
        }`,
        capturedAt: road.created_at,
        source: "road",
      });
    }

    return pts;
  }, [inspectionsQuery.data, potholesQuery.data, roadsQuery.data, roadsById, inspectionsById]);

  const uniqueRoadNames = React.useMemo(() => {
    const set = new Set<string>();
    for (const pt of allPoints) {
      if (pt.roadName) set.add(pt.roadName);
    }
    return Array.from(set).sort();
  }, [allPoints]);

  const filteredPoints = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return allPoints.filter((pt) => {
      if (severityFilter !== "all" && pt.severity !== severityFilter) {
        return false;
      }
      if (sourceFilter !== "all" && pt.source !== sourceFilter) {
        return false;
      }
      if (roadFilter !== "all" && pt.roadName !== roadFilter) {
        return false;
      }
      if (dateFrom) {
        const ptDate = pt.capturedAt.slice(0, 10);
        if (ptDate < dateFrom) return false;
      }
      if (
        q &&
        !pt.roadName.toLowerCase().includes(q) &&
        !pt.roadCode.toLowerCase().includes(q) &&
        !pt.subtitle.toLowerCase().includes(q) &&
        !pt.id.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [allPoints, severityFilter, sourceFilter, roadFilter, dateFrom, search]);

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
    setRoadFilter("all");
    setDateFrom("");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const isLoading =
    inspectionsQuery.isLoading || potholesQuery.isLoading || roadsQuery.isLoading;
  const hasError =
    inspectionsQuery.isError || potholesQuery.isError || roadsQuery.isError;

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        eyebrow="Geospatial Corridor Intelligence"
        title="Road Damage GIS Map"
        description="Interactive map plotting geotagged field inspections, detected potholes, and road corridor coordinates stored in PostgreSQL."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                void inspectionsQuery.refetch();
                void potholesQuery.refetch();
                void roadsQuery.refetch();
              }}
              disabled={
                inspectionsQuery.isFetching ||
                potholesQuery.isFetching ||
                roadsQuery.isFetching
              }
            >
              <RefreshCw
                className={cn(
                  "size-4",
                  (inspectionsQuery.isFetching ||
                    potholesQuery.isFetching ||
                    roadsQuery.isFetching) &&
                    "animate-spin"
                )}
              />
              Refresh GPS Data
            </Button>
            <Button asChild variant="primary" size="sm">
              <Link href="/inspections">
                <MapPin className="size-4" />
                Log Geotagged Inspection
              </Link>
            </Button>
          </div>
        }
      />

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-card p-3 md:grid-cols-12">
        <div className="relative md:col-span-3">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            aria-label="Search corridor, road code, or coordinates"
            placeholder="Search corridor or defect..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>

        <div className="md:col-span-2">
          <Select value={sourceFilter} onValueChange={setSourceFilter}>
            <SelectTrigger aria-label="Filter by record type">
              <SelectValue placeholder="All Records" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Records</SelectItem>
              <SelectItem value="inspection">Inspections</SelectItem>
              <SelectItem value="pothole">Potholes</SelectItem>
              <SelectItem value="road">Road Corridors</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-2">
          <Select value={severityFilter} onValueChange={setSeverityFilter}>
            <SelectTrigger aria-label="Filter by severity">
              <SelectValue placeholder="All Severities" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Severities</SelectItem>
              <SelectItem value="critical">Critical</SelectItem>
              <SelectItem value="high">High</SelectItem>
              <SelectItem value="medium">Medium</SelectItem>
              <SelectItem value="low">Low</SelectItem>
              <SelectItem value="live">Inspection Pin</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-2">
          <Select value={roadFilter} onValueChange={setRoadFilter}>
            <SelectTrigger aria-label="Filter by road">
              <SelectValue placeholder="All Corridors" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Corridors</SelectItem>
              {uniqueRoadNames.map((name) => (
                <SelectItem key={name} value={name}>
                  {name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-2">
          <Input
            type="date"
            aria-label="Captured after date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
          />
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

      {isLoading ? (
        <LoadingState rows={5} />
      ) : hasError ? (
        <ErrorState
          title="Unable to load geospatial coordinates"
          error={inspectionsQuery.error ?? potholesQuery.error ?? roadsQuery.error}
          onRetry={() => {
            void inspectionsQuery.refetch();
            void potholesQuery.refetch();
            void roadsQuery.refetch();
          }}
        />
      ) : allPoints.length === 0 ? (
        <EmptyState
          icon={Navigation}
          title="No geotagged coordinates in database"
          description="No inspections, potholes, or road corridors currently have latitude/longitude coordinates stored. Log a pothole, corridor, or inspection with GPS coordinates to plot pins here."
          action={
            <div className="flex flex-wrap gap-2">
              <Button asChild variant="primary" size="sm">
                <Link href="/inspections">Create Inspection with GPS</Link>
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link href="/projects">Register Road Corridor</Link>
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Interactive Map Canvas */}
          <Card className="lg:col-span-8">
            <CardHeader className="flex flex-row items-center justify-between border-b border-border pb-4">
              <div>
                <CardTitle>Interactive Corridor Map</CardTitle>
                <CardDescription>
                  Showing {filteredPoints.length} of {allPoints.length} geotagged records
                </CardDescription>
              </div>
              <div className="hidden items-center gap-3 text-xs text-muted-foreground sm:flex">
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full bg-[#B91C1C]" /> Critical
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full bg-[#C2410C]" /> High
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full bg-[#B45309]" /> Medium
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full bg-[#1B3B6F]" /> Inspection
                </span>
              </div>
            </CardHeader>
            <CardContent className="pt-4">
              {filteredPoints.length === 0 ? (
                <div className="flex h-[420px] flex-col items-center justify-center rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
                  <p>No GPS markers match the active filter combination.</p>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="mt-3"
                    onClick={resetFilters}
                  >
                    Clear Map Filters
                  </Button>
                </div>
              ) : (
                <div className="overflow-hidden rounded-lg border border-border">
                  <DynamicLeafletMap
                    points={filteredPoints}
                    selectedId={selectedPoint?.id ?? ""}
                    onSelectPoint={setSelectedId}
                  />
                </div>
              )}
            </CardContent>
          </Card>

          {/* GPS Coordinate Inspector List */}
          <Card className="lg:col-span-4">
            <CardHeader className="border-b border-border pb-4">
              <CardTitle>Geotagged Records ({filteredPoints.length})</CardTitle>
              <CardDescription>
                Select any coordinate row to focus its map marker
              </CardDescription>
            </CardHeader>
            <CardContent className="max-h-[480px] space-y-2 overflow-y-auto pt-4">
              {filteredPoints.map((pt) => {
                const active = selectedPoint?.id === pt.id;
                return (
                  <button
                    key={pt.id}
                    type="button"
                    onClick={() => setSelectedId(pt.id)}
                    className={cn(
                      "w-full rounded-md border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active
                        ? "border-primary bg-primary/5"
                        : "border-border bg-card hover:bg-muted/40"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="outline" className="text-[10px] uppercase">
                        {pt.source}
                      </Badge>
                      <StatusBadge status={pt.severity === "live" ? pt.verificationStatus : pt.severity} />
                    </div>
                    <div className="mt-1.5 text-sm font-semibold text-foreground">
                      {pt.roadName}
                    </div>
                    <div className="mt-0.5 text-xs text-muted-foreground">
                      {pt.subtitle}
                    </div>
                    <div className="mt-2 flex items-center justify-between font-mono text-[11px] tabular-nums text-muted-foreground">
                      <span>
                        {pt.latitude.toFixed(5)}, {pt.longitude.toFixed(5)}
                      </span>
                      <span>{formatDateTime(pt.capturedAt)}</span>
                    </div>
                  </button>
                );
              })}
            </CardContent>
          </Card>
        </div>
      )}
    </motion.div>
  );
}
