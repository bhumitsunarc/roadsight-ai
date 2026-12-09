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
  Plus,
  RefreshCw,
  Search,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import {
  useCreatePotholeMutation,
  useInspectionsQuery,
  usePotholesQuery,
} from "@/lib/api/endpoints";
import type { PotholeRecord } from "@/lib/api/types";
import { cn, formatDateTime } from "@/lib/utils";

function polygonPointsFromJson(raw: unknown): string | null {
  if (!Array.isArray(raw)) return null;
  const pts = raw
    .map((pt) => {
      if (Array.isArray(pt) && pt.length >= 2) {
        return `${Number(pt[0])},${Number(pt[1])}`;
      }
      if (pt && typeof pt === "object" && "x" in pt && "y" in pt) {
        return `${Number((pt as { x: number }).x)},${Number((pt as { y: number }).y)}`;
      }
      return null;
    })
    .filter((v): v is string => v !== null);
  return pts.length >= 3 ? pts.join(" ") : null;
}

export function PotholesWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [search, setSearch] = React.useState("");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");
  const [repairFilter, setRepairFilter] = React.useState<string>("all");
  const [viewMode, setViewMode] = React.useState<"table" | "cards">("table");
  const [showOverlay, setShowOverlay] = React.useState(true);
  const [showBbox, setShowBbox] = React.useState(true);
  const [selectedId, setSelectedId] = React.useState<string>("");

  const [createOpen, setCreateOpen] = React.useState(false);
  const [formInspectionId, setFormInspectionId] = React.useState("");
  const [formLabel, setFormLabel] = React.useState("pothole");
  const [formSeverity, setFormSeverity] = React.useState("medium");
  const [formLat, setFormLat] = React.useState("");
  const [formLng, setFormLng] = React.useState("");
  const [formNotes, setFormNotes] = React.useState("");

  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 100 });
  const createPotholeMutation = useCreatePotholeMutation();

  const inspectionsById = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const insp of inspectionsQuery.data?.items ?? []) {
      map.set(insp.id, insp.road_name_snapshot || insp.title);
    }
    return map;
  }, [inspectionsQuery.data]);

  const filteredPotholes = React.useMemo(() => {
    const rows = potholesQuery.data?.items ?? [];
    const q = search.trim().toLowerCase();
    return rows.filter((item) => {
      if (severityFilter !== "all" && item.severity !== severityFilter) {
        return false;
      }
      if (repairFilter !== "all" && item.repair_status !== repairFilter) {
        return false;
      }
      const roadLabel = (inspectionsById.get(item.inspection_id) ?? "").toLowerCase();
      if (
        q &&
        !item.id.toLowerCase().includes(q) &&
        !item.label.toLowerCase().includes(q) &&
        !roadLabel.includes(q) &&
        !(item.notes ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [potholesQuery.data, search, severityFilter, repairFilter, inspectionsById]);

  const selectedPothole: PotholeRecord | null = React.useMemo(() => {
    return (
      filteredPotholes.find((p) => p.id === selectedId) ??
      filteredPotholes[0] ??
      null
    );
  }, [filteredPotholes, selectedId]);

  const handleCreatePothole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formInspectionId) {
      toast.error("Please select an inspection record first");
      return;
    }
    try {
      const created = await createPotholeMutation.mutateAsync({
        inspection_id: formInspectionId,
        label: formLabel.trim() || "pothole",
        severity: formSeverity,
        latitude: formLat.trim() ? Number(formLat) : null,
        longitude: formLng.trim() ? Number(formLng) : null,
        notes: formNotes.trim() || null,
      });
      toast.success("Pothole record logged", { description: `ID: ${created.id}` });
      setSelectedId(created.id);
      setFormNotes("");
      setFormLat("");
      setFormLng("");
      setCreateOpen(false);
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not log pothole.";
      toast.error("Failed to create pothole", { description: msg });
    }
  };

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

  const polygonPts = selectedPothole
    ? polygonPointsFromJson(selectedPothole.segmentation_polygon_json)
    : null;
  const bbox = selectedPothole?.bbox_json;

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Pothole Defect Catalog"
        description="Live database pothole records and segmentation overlay stage (CV auto-detection awaiting Phase 2 integration)"
        badge={<StatusBadge status="not_integrated" label="CV Detection: Stub" />}
        actions={
          <>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void potholesQuery.refetch()}
            >
              <RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>Refresh</span>
            </Button>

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

            <Dialog open={createOpen} onOpenChange={setCreateOpen}>
              <DialogTrigger asChild>
                <Button variant="accent" size="sm">
                  <Plus className="size-4" aria-hidden="true" />
                  <span>Log Pothole</span>
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Log Pothole Record</DialogTitle>
                  <DialogDescription>
                    Create a real pothole record linked to an existing inspection in the database.
                  </DialogDescription>
                </DialogHeader>

                <form onSubmit={handleCreatePothole} className="space-y-3.5">
                  <div className="space-y-1.5">
                    <Label htmlFor="ph-inspection">Parent Inspection</Label>
                    <Select
                      value={formInspectionId}
                      onValueChange={setFormInspectionId}
                    >
                      <SelectTrigger id="ph-inspection">
                        <SelectValue placeholder="Select inspection" />
                      </SelectTrigger>
                      <SelectContent>
                        {(inspectionsQuery.data?.items ?? []).map((insp) => (
                          <SelectItem key={insp.id} value={insp.id}>
                            {insp.title}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1.5">
                      <Label htmlFor="ph-label">Defect Label</Label>
                      <Input
                        id="ph-label"
                        value={formLabel}
                        onChange={(e) => setFormLabel(e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="ph-severity">Severity</Label>
                      <Select value={formSeverity} onValueChange={setFormSeverity}>
                        <SelectTrigger id="ph-severity">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="critical">Critical</SelectItem>
                          <SelectItem value="high">High</SelectItem>
                          <SelectItem value="medium">Medium</SelectItem>
                          <SelectItem value="low">Low</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1.5">
                      <Label htmlFor="ph-lat">Latitude (optional)</Label>
                      <Input
                        id="ph-lat"
                        type="number"
                        step="any"
                        value={formLat}
                        onChange={(e) => setFormLat(e.target.value)}
                        className="font-mono tabular-nums"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="ph-lng">Longitude (optional)</Label>
                      <Input
                        id="ph-lng"
                        type="number"
                        step="any"
                        value={formLng}
                        onChange={(e) => setFormLng(e.target.value)}
                        className="font-mono tabular-nums"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="ph-notes">Field Notes</Label>
                    <Textarea
                      id="ph-notes"
                      rows={3}
                      value={formNotes}
                      onChange={(e) => setFormNotes(e.target.value)}
                      placeholder="Wheel-path delamination, drainage observations"
                    />
                  </div>

                  <DialogFooter>
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={createPotholeMutation.isPending}
                    >
                      {createPotholeMutation.isPending ? "Saving..." : "Save Pothole"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </>
        }
      />

      {/* CV Segmentation Stage */}
      {selectedPothole && (
        <Card>
          <CardHeader className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>
                Segmentation Stage —{" "}
                <span className="font-mono text-sm">{selectedPothole.id.slice(0, 8)}</span>
              </CardTitle>
              <CardDescription>
                {inspectionsById.get(selectedPothole.inspection_id) ??
                  selectedPothole.inspection_id}
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant={showOverlay ? "primary" : "outline"}
                size="sm"
                onClick={() => setShowOverlay((v) => !v)}
                aria-pressed={showOverlay}
                disabled={!polygonPts}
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
                disabled={!bbox}
              >
                <span>{showBbox ? "Hide BBox" : "Show BBox"}</span>
              </Button>
            </div>
          </CardHeader>

          <CardContent className="pt-5">
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="lg:col-span-7 overflow-hidden rounded-lg border border-border bg-[#14171C]">
                {polygonPts || bbox ? (
                  <svg
                    viewBox="0 0 100 68"
                    className="block h-64 w-full sm:h-72"
                    role="img"
                    aria-label={`Segmentation overlay for pothole ${selectedPothole.id}`}
                  >
                    <rect width="100" height="68" fill="#1C2026" />
                    {showBbox && bbox && (
                      <rect
                        x={bbox.x ?? 10}
                        y={bbox.y ?? 10}
                        width={bbox.width ?? 30}
                        height={bbox.height ?? 30}
                        fill="none"
                        stroke="#F59E0B"
                        strokeWidth="0.6"
                        strokeDasharray="2 1.5"
                      />
                    )}
                    {showOverlay && polygonPts && (
                      <polygon
                        points={polygonPts}
                        fill={overlayStroke}
                        fillOpacity="0.34"
                        stroke={overlayStroke}
                        strokeWidth="0.9"
                      />
                    )}
                  </svg>
                ) : (
                  <div className="flex h-64 flex-col items-center justify-center px-6 text-center text-xs text-muted-foreground sm:h-72">
                    <p className="font-heading text-sm font-semibold text-foreground">
                      No Segmentation Mask Attached
                    </p>
                    <p className="mt-1 max-w-md">
                      YOLOv8/SAM instance segmentation is not integrated yet. Real mask polygons and bounding boxes will render here once computer-vision inference runs.
                    </p>
                  </div>
                )}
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
                        <StatusBadge status={selectedPothole.repair_status} />
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        CV Confidence
                      </span>
                      <div className="mt-1.5">
                        {selectedPothole.confidence_score !== null ? (
                          <span className="font-mono text-sm font-semibold tabular-nums">
                            {Math.round(selectedPothole.confidence_score * 100)}%
                          </span>
                        ) : (
                          <StatusBadge
                            status="not_integrated"
                            label="Manual / Unscored"
                          />
                        )}
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        GPS Coordinates
                      </span>
                      <span className="mt-1 inline-flex items-center gap-1.5 font-mono tabular-nums text-foreground">
                        <MapPin className="size-3.5 text-accent" aria-hidden="true" />
                        {selectedPothole.latitude !== null &&
                        selectedPothole.longitude !== null
                          ? `${selectedPothole.latitude.toFixed(4)}, ${selectedPothole.longitude.toFixed(4)}`
                          : "Not tagged"}
                      </span>
                    </div>
                    <div className="rounded-md border border-border bg-raised/40 p-3">
                      <span className="block text-xs text-muted-foreground">
                        Logged At
                      </span>
                      <span className="mt-1 block font-mono text-xs tabular-nums text-foreground">
                        {formatDateTime(selectedPothole.created_at)}
                      </span>
                    </div>
                  </div>

                  <div className="rounded-md border border-border p-3 text-xs">
                    <span className="block font-heading text-xs font-semibold text-foreground">
                      Engineering Notes
                    </span>
                    <p className="mt-1 leading-relaxed text-muted-foreground">
                      {selectedPothole.notes || "No field notes recorded."}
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
          </CardContent>
        </Card>
      )}

      {/* Filter Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-card p-3 md:grid-cols-12">
        <div className="relative md:col-span-5">
          <Search
            className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            aria-label="Search pothole ID, label, or notes"
            placeholder="Search pothole ID, corridor, or notes"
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
      {potholesQuery.isLoading ? (
        <LoadingState rows={5} />
      ) : potholesQuery.isError ? (
        <ErrorState
          title="Unable to load potholes"
          error={potholesQuery.error}
          onRetry={() => void potholesQuery.refetch()}
        />
      ) : filteredPotholes.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title={
            (potholesQuery.data?.total ?? 0) === 0
              ? "No potholes logged in database"
              : "No potholes match filters"
          }
          description={
            (potholesQuery.data?.total ?? 0) === 0
              ? "Log a pothole record linked to an inspection, or integrate CV detection in Phase 2."
              : "Adjust your severity, repair status, or search filter."
          }
          actionLabel={
            (potholesQuery.data?.total ?? 0) === 0
              ? "Log Pothole"
              : "Reset Filters"
          }
          onAction={() => {
            if ((potholesQuery.data?.total ?? 0) === 0) {
              setCreateOpen(true);
            } else {
              resetFilters();
            }
          }}
        />
      ) : viewMode === "table" ? (
        <Card>
          <CardHeader>
            <CardTitle>Pothole Records ({filteredPotholes.length})</CardTitle>
            <CardDescription>
              Select a row to inspect details and segmentation status above
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Inspection / Corridor</TableHead>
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
                        {item.id.slice(0, 8)}
                      </TableCell>
                      <TableCell>
                        <div className="max-w-52">
                          <p className="truncate font-medium text-foreground">
                            {inspectionsById.get(item.inspection_id) ?? "Inspection"}
                          </p>
                          <p className="font-mono text-xs text-muted-foreground">
                            {item.label}
                          </p>
                        </div>
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.severity} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.repair_status} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge
                          status="not_integrated"
                          label={
                            item.confidence_score !== null
                              ? `${Math.round(item.confidence_score * 100)}%`
                              : "Manual"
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
                          Inspect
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
                      {item.id.slice(0, 8)}
                    </span>
                    <h3 className="mt-0.5 text-sm font-semibold text-foreground">
                      {inspectionsById.get(item.inspection_id) ?? item.label}
                    </h3>
                  </div>
                  <StatusBadge status={item.severity} />
                </div>

                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  {item.notes || "No notes recorded."}
                </p>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5">
                  <StatusBadge status={item.repair_status} />
                  <Button
                    type="button"
                    variant={active ? "primary" : "outline"}
                    size="sm"
                    onClick={() => setSelectedId(item.id)}
                  >
                    Inspect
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
