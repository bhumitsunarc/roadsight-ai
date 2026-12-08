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
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  const overlayStroke =
    selectedPothole?.severity === "critical"
      ? "#DC2626"
      : selectedPothole?.severity === "high"
      ? "#EA580C"
      : selectedPothole?.severity === "medium"
      ? "#D97706"
      : "#16A34A";

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Pothole Defect Catalog"
        description="Sample pavement distress records paired with an interactive SVG segmentation overlay preview."
        badge={<StatusBadge status="not_integrated" label="CV Detection: Stub" />}
        actions={
          <div className="flex items-center gap-1.5 rounded-md border border-border bg-card p-1">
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

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Search pothole ID, road, or notes"
              placeholder="Search PH-ID, corridor, road code..."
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
      </Card>

      {/* 7/5 Split: Records + Visual Overlay Preview */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-7">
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
                <CardTitle>
                  Sample Pothole Records ({filteredPotholes.length})
                </CardTitle>
                <CardDescription>
                  Select any row to inspect its illustrative pavement overlay and notes.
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
                            <div className="max-w-[200px]">
                              <p className="truncate font-medium text-foreground">
                                {item.roadName}
                              </p>
                              <p className="font-mono text-[11px] text-muted-foreground">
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
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {filteredPotholes.map((item) => {
                const active = selectedPothole?.id === item.id;
                return (
                  <Card
                    key={item.id}
                    className={cn(
                      "p-4 transition-colors duration-150",
                      active ? "border-primary ring-1 ring-primary/40" : "hover:border-primary/40"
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

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2.5">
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
        </div>

        {/* Right 5-col: Visual Overlay Preview */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>
                  {selectedPothole ? selectedPothole.id : "Overlay Preview"}
                </CardTitle>
                <CardDescription>
                  Illustrative road surface frame &amp; segmentation polygon placeholder.
                </CardDescription>
              </div>
              <StatusBadge status="demo" label="Placeholder" showIcon={false} />
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            {selectedPothole ? (
              <>
                {/* Overlay Toggle Controls */}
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

                {/* Procedural Asphalt Road Surface SVG with Polygon Overlay */}
                <div className="overflow-hidden rounded-lg border border-border bg-slate-900">
                  <svg
                    viewBox="0 0 100 75"
                    className="block h-56 w-full"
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
                        <rect width="4" height="4" fill="#1E293B" />
                        <circle cx="1" cy="1" r="0.45" fill="#334155" />
                        <circle cx="3" cy="2.5" r="0.4" fill="#0F172A" />
                      </pattern>
                    </defs>

                    {/* Pavement background */}
                    <rect width="100" height="75" fill="url(#asphalt-grain)" />
                    {/* Subtle lane edge & dashed centerline */}
                    <line
                      x1="6"
                      y1="0"
                      x2="6"
                      y2="75"
                      stroke="#E2E8F0"
                      strokeWidth="0.9"
                      strokeOpacity="0.4"
                    />
                    <line
                      x1="92"
                      y1="0"
                      x2="92"
                      y2="75"
                      stroke="#F59E0B"
                      strokeWidth="1"
                      strokeDasharray="6 4"
                      strokeOpacity="0.6"
                    />

                    {/* Sample pavement crack & crater shadow */}
                    <polygon
                      points={selectedPothole.segmentationPolygon}
                      fill="#090D16"
                      stroke="#475569"
                      strokeWidth="0.6"
                    />

                    {/* Optional Bounding Box */}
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

                    {/* Optional Segmentation Mask Overlay */}
                    {showOverlay && (
                      <polygon
                        points={selectedPothole.segmentationPolygon}
                        fill={overlayStroke}
                        fillOpacity="0.32"
                        stroke={overlayStroke}
                        strokeWidth="0.9"
                      />
                    )}

                    {/* HUD Label */}
                    <rect
                      x="3"
                      y="3"
                      width="50"
                      height="7"
                      rx="1"
                      fill="#0B1120"
                      fillOpacity="0.82"
                    />
                    <text
                      x="5"
                      y="7.8"
                      fill="#F8FAFC"
                      fontSize="3.1"
                      fontFamily="monospace"
                    >
                      {selectedPothole.id} · CV STUB PREVIEW
                    </text>
                  </svg>
                </div>

                {/* Metadata & Notes */}
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      Severity &amp; Status
                    </span>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <StatusBadge status={selectedPothole.severity} />
                      <StatusBadge status={selectedPothole.repairStatus} />
                    </div>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      CV Detection Status
                    </span>
                    <div className="mt-1">
                      <StatusBadge
                        status="not_integrated"
                        label="YOLO Stub (No Score)"
                      />
                    </div>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      GPS Coordinates
                    </span>
                    <span className="mt-0.5 inline-flex items-center gap-1 font-mono tabular-nums text-foreground">
                      <MapPin className="size-3 text-primary" aria-hidden="true" />
                      {selectedPothole.latitude.toFixed(4)},{" "}
                      {selectedPothole.longitude.toFixed(4)}
                    </span>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      Captured At
                    </span>
                    <span className="mt-0.5 block font-mono text-[11px] tabular-nums text-foreground">
                      {formatDateTime(selectedPothole.capturedAt)}
                    </span>
                  </div>
                </div>

                <div className="rounded-md border border-border bg-muted/40 p-3 text-xs">
                  <span className="block font-heading text-[11px] font-semibold text-foreground">
                    Engineering Notes
                  </span>
                  <p className="mt-1 leading-relaxed text-muted-foreground">
                    {selectedPothole.notes}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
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
              </>
            ) : (
              <EmptyState
                title="No pothole selected"
                description="Select a sample pothole record to inspect its segmentation overlay."
              />
            )}
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
}
