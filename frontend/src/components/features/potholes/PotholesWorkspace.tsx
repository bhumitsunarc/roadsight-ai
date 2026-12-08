"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  Calculator,
  Eye,
  EyeOff,
  LayoutGrid,
  List,
  MapPin,
  Search,
} from "lucide-react";
import { DemoDataBanner } from "@/components/shared/DemoDataBanner";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState } from "@/components/shared/StateViews";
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { DEMO_POTHOLES, type DemoPotholeRecord } from "@/lib/demo-data";
import { cn, formatDateTime } from "@/lib/utils";

export function PotholesWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [search, setSearch] = React.useState("");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");
  const [repairFilter, setRepairFilter] = React.useState<string>("all");
  const [viewMode, setViewMode] = React.useState<"table" | "cards">("table");
  const [showOverlay, setShowOverlay] = React.useState(true);
  const [showBbox, setShowBbox] = React.useState(true);
  const [selectedId, setSelectedId] = React.useState<string>(
    DEMO_POTHOLES[0]?.id ?? ""
  );

  const filteredPotholes = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return DEMO_POTHOLES.filter((item) => {
      if (severityFilter !== "all" && item.severity !== severityFilter) {
        return false;
      }
      if (repairFilter !== "all" && item.repairStatus !== repairFilter) {
        return false;
      }
      if (
        q &&
        !item.id.toLowerCase().includes(q) &&
        !item.roadName.toLowerCase().includes(q) &&
        !item.roadCode.toLowerCase().includes(q) &&
        !item.notes.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [search, severityFilter, repairFilter]);

  const selectedPothole: DemoPotholeRecord | null = React.useMemo(() => {
    return (
      filteredPotholes.find((p) => p.id === selectedId) ??
      filteredPotholes[0] ??
      null
    );
  }, [filteredPotholes, selectedId]);

  const resetFilters = () => {
    setSearch("");
    setSeverityFilter("all");
    setRepairFilter("all");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const overlayStroke =
    selectedPothole?.severity === "critical"
      ? "#B91C1C"
      : selectedPothole?.severity === "high"
        ? "#C2410C"
        : selectedPothole?.severity === "medium"
          ? "#B45309"
          : "#15803D";

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Pothole Defect Catalog"
        description="Sample pavement distress records paired with an interactive SVG segmentation overlay stage"
        badge={<StatusBadge status="not_integrated" label="CV Detection: Stub" />}
        actions={
          <div className="flex items-center gap-1 rounded-md border border-border bg-card p-1">
            <Button
              type="button"
              variant={viewMode === "table" ? "primary" : "ghost"}
              size="sm"
              onClick={() => setViewMode("table")}
              aria-pressed={viewMode === "table"}
            >
              <List className="size-3.5" aria-hidden="true" />
              <span>Table</span>
            </Button>
            <Button
              type="button"
              variant={viewMode === "cards" ? "primary" : "ghost"}
              size="sm"
              onClick={() => setViewMode("cards")}
              aria-pressed={viewMode === "cards"}
            >
              <LayoutGrid className="size-3.5" aria-hidden="true" />
              <span>Cards</span>
            </Button>
          </div>
        }
      />

      <DemoDataBanner
        title="Demo / Sample Data — CV Detection Not Integrated"
        description="Ultralytics YOLO pothole detection and SAM/OpenCV segmentation services are modular stubs in Phase 1. Confidence scores are intentionally omitted (null) rather than fabricated."
        actionHref="/settings"
        actionLabel="View CV Service Status"
      />

      {/* CV Segmentation Stage (Top Moment) */}
      <Card>
        <CardHeader className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>
                {selectedPothole
                  ? `Segmentation Stage — ${selectedPothole.id}`
                  : "Segmentation Stage"}
              </CardTitle>
              <StatusBadge status="demo" label="Placeholder Frame" showIcon={false} />
            </div>
            <CardDescription>
              Toggle segmentation mask and bounding-box overlays on the illustrative asphalt surface frame
            </CardDescription>
          </div>

          {selectedPothole && (
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant={showOverlay ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowOverlay((v) => !v)}
                aria-pressed={showOverlay}
              >
                {showOverlay ? (
                  <Eye className="size-3.5" aria-hidden="true" />
                ) : (
                  <EyeOff className="size-3.5" aria-hidden="true" />
                )}
                <span>{showOverlay ? "Hide Mask Overlay" : "Show Mask Overlay"}</span>
              </Button>
              <Button
                type="button"
                variant={showBbox ? "secondary" : "outline"}
                size="sm"
                onClick={() => setShowBbox((v) => !v)}
                aria-pressed={showBbox}
              >
                <span>{showBbox ? "Hide BBox" : "Show BBox"}</span>
              </Button>
            </div>
          )}
        </CardHeader>

        <CardContent className="pt-5">
          {selectedPothole ? (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="lg:col-span-7 overflow-hidden rounded-lg border border-border bg-[#14171C]">
                <svg
                  viewBox="0 0 100 68"
                  className="block h-64 w-full sm:h-72"
                  role="img"
                  aria-label={`Illustrative pavement surface preview for ${selectedPothole.id}`}
                >
                  <defs>
                    <pattern
                      id="asphalt-grain"
                      width="4"
                      height="4"
                      patternUnits="userSpaceOnUse"
                    >
                      <rect width="4" height="4" fill="#1C2026" />
                      <circle cx="1" cy="1" r="0.45" fill="#2D333D" />
                      <circle cx="3" cy="2.5" r="0.4" fill="#121519" />
                    </pattern>
                  </defs>

                  <rect width="100" height="68" fill="url(#asphalt-grain)" />
                  <line
                    x1="6"
                    y1="0"
                    x2="6"
                    y2="68"
                    stroke="#EDF0F5"
                    strokeWidth="0.9"
                    strokeOpacity="0.45"
                  />
                  <line
                    x1="92"
                    y1="0"
                    x2="92"
                    y2="68"
                    stroke="#F59E0B"
                    strokeWidth="1"
                    strokeDasharray="6 4"
                    strokeOpacity="0.7"
                  />

                  <polygon
                    points={selectedPothole.segmentationPolygon}
                    fill="#090B0E"
                    stroke="#525B68"
                    strokeWidth="0.6"
                  />

                  {showBbox && (
                    <rect
                      x={selectedPothole.bbox.x}
                      y={selectedPothole.bbox.y}
                      width={selectedPothole.bbox.width}
                      height={selectedPothole.bbox.height}
                      fill="none"
                      stroke="#F59E0B"
                      strokeWidth="0.6"
                      strokeDasharray="2 1.5"
                    />
                  )}

                  {showOverlay && (
                    <polygon
                      points={selectedPothole.segmentationPolygon}
                      fill={overlayStroke}
                      fillOpacity="0.34"
                      stroke={overlayStroke}
                      strokeWidth="0.9"
                    />
                  )}

                  <rect
                    x="3"
                    y="3"
                    width="52"
                    height="7"
                    rx="1"
                    fill="#0D0F12"
                    fillOpacity="0.88"
                  />
                  <text
                    x="5"
                    y="7.8"
                    fill="#EDF0F5"
                    fontSize="3.1"
                    fontFamily="monospace"
                  >
                    {selectedPothole.id} · CV STUB PREVIEW
                  </text>
                </svg>
              </div>

              <div className="lg:col-span-5 flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        Severity &amp; Status
                      </span>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        <StatusBadge status={selectedPothole.severity} />
                        <StatusBadge status={selectedPothole.repairStatus} />
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        CV Confidence
                      </span>
                      <div className="mt-1.5">
                        <StatusBadge
                          status="not_integrated"
                          label="YOLO Stub (No Score)"
                        />
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        GPS Coordinates
                      </span>
                      <span className="mt-1 inline-flex items-center gap-1.5 font-mono tabular-nums text-foreground">
                        <MapPin className="size-3.5 text-accent" aria-hidden="true" />
                        {selectedPothole.latitude.toFixed(4)},{" "}
                        {selectedPothole.longitude.toFixed(4)}
                      </span>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        Captured At
                      </span>
                      <span className="mt-1 block font-mono text-xs tabular-nums text-foreground">
                        {formatDateTime(selectedPothole.capturedAt)}
                      </span>
                    </div>
                  </div>

                  <div className="rounded-md border border-border p-3 text-xs">
                    <span className="block font-heading text-xs font-semibold text-foreground">
                      Engineering Notes
                    </span>
                    <p className="mt-1 leading-relaxed text-muted-foreground">
                      {selectedPothole.notes}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <Button variant="primary" size="sm" asChild>
                    <Link href="/measurements">
                      <span>View Measurements</span>
                    </Link>
                  </Button>
                  <Button variant="outline" size="sm" asChild>
                    <Link href="/estimates">
                      <Calculator className="size-3.5" aria-hidden="true" />
                      <span>Estimate Repair Cost</span>
                    </Link>
                  </Button>
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No pothole selected"
              description="Select a sample pothole record below to inspect its segmentation overlay."
            />
          )}
        </CardContent>
      </Card>

      {/* Filter Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-card p-3 md:grid-cols-12">
        <div className="relative md:col-span-5">
          <Search
            className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            aria-label="Search pothole ID, road, or notes"
            placeholder="Search PH-ID, corridor, or road code"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>

        <div className="md:col-span-3">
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
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-3">
          <Select value={repairFilter} onValueChange={setRepairFilter}>
            <SelectTrigger aria-label="Filter by repair status">
              <SelectValue placeholder="All Repair Statuses" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Repair Statuses</SelectItem>
              <SelectItem value="open">Open</SelectItem>
              <SelectItem value="scheduled">Scheduled</SelectItem>
              <SelectItem value="in_progress">In Progress</SelectItem>
              <SelectItem value="repaired">Repaired</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="flex items-center md:col-span-1">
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

      {/* Defect Ledger */}
      {filteredPotholes.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title="No sample potholes match filters"
          description="Adjust your severity, repair status, or search filter to inspect the sample records."
          actionLabel="Reset Filters"
          onAction={resetFilters}
        />
      ) : viewMode === "table" ? (
        <Card>
          <CardHeader>
            <CardTitle>Sample Pothole Records ({filteredPotholes.length})</CardTitle>
            <CardDescription>
              Select a row to load its pavement frame and polygon overlay above
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Road Corridor</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Repair</TableHead>
                  <TableHead>Confidence</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredPotholes.map((item) => {
                  const active = selectedPothole?.id === item.id;
                  return (
                    <TableRow
                      key={item.id}
                      data-state={active ? "selected" : undefined}
                    >
                      <TableCell className="font-mono text-xs font-semibold whitespace-nowrap">
                        {item.id}
                      </TableCell>
                      <TableCell>
                        <div className="max-w-52">
                          <p className="truncate font-medium text-foreground">
                            {item.roadName}
                          </p>
                          <p className="font-mono text-xs text-muted-foreground">
                            {item.roadCode}
                          </p>
                        </div>
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.severity} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.repairStatus} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge
                          status="not_integrated"
                          label={
                            item.confidenceScore !== null
                              ? `${Math.round(item.confidenceScore * 100)}%`
                              : "CV Off"
                          }
                          showIcon={false}
                        />
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          type="button"
                          variant={active ? "primary" : "outline"}
                          size="sm"
                          onClick={() => setSelectedId(item.id)}
                        >
                          Preview
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredPotholes.map((item) => {
            const active = selectedPothole?.id === item.id;
            return (
              <Card
                key={item.id}
                className={cn(
                  "p-4 transition-colors duration-150",
                  active && "border-l-2 border-l-accent bg-raised/30"
                )}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-xs font-semibold text-foreground">
                      {item.id}
                    </span>
                    <h3 className="mt-0.5 text-sm font-semibold text-foreground">
                      {item.roadName}
                    </h3>
                  </div>
                  <StatusBadge status={item.severity} />
                </div>

                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  {item.notes}
                </p>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5">
                  <StatusBadge status={item.repairStatus} />
                  <Button
                    type="button"
                    variant={active ? "primary" : "outline"}
                    size="sm"
                    onClick={() => setSelectedId(item.id)}
                  >
                    Inspect Overlay
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </motion.div>
  );
}
