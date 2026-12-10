"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  Camera,
  FileText,
  LayoutGrid,
  List,
  Package,
  RefreshCw,
  Ruler,
  Search,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { resolveBackendMediaUrl } from "@/lib/api/client";
import {
  useDeletePotholeMutation,
  usePotholesQuery,
  useReportsQuery,
  useUpdatePotholeMutation,
} from "@/lib/api/endpoints";
import type { AnalyzedMaterialItem, PotholeRecord } from "@/lib/api/types";
import { cn, formatCurrency, formatDateTime } from "@/lib/utils";

function extractMaterialsFromPothole(p: PotholeRecord): {
  items: AnalyzedMaterialItem[];
  totalKg: number | null;
  totalCost: number | null;
  currency: string;
} {
  const est = p.latest_estimate;
  if (!est) {
    return { items: [], totalKg: null, totalCost: null, currency: "USD" };
  }
  const rawMaterials = est.breakdown_json?.materials;
  if (Array.isArray(rawMaterials) && rawMaterials.length > 0) {
    const items = rawMaterials as AnalyzedMaterialItem[];
    const totalKg =
      typeof est.breakdown_json?.total_mass_kg === "number"
        ? est.breakdown_json.total_mass_kg
        : items.reduce((s, m) => s + (m.mass_kg || 0), 0);
    const totalCost =
      typeof est.breakdown_json?.total_estimated_cost === "number"
        ? est.breakdown_json.total_estimated_cost
        : items.reduce((s, m) => s + (m.estimated_cost || 0), 0);
    return {
      items,
      totalKg,
      totalCost,
      currency: est.currency || "USD",
    };
  }
  return {
    items: [
      {
        material_code: est.material_code,
        material_name: est.material_name,
        role: "primary_fill",
        mass_kg: est.mass_kg,
        mass_tonnes: est.mass_kg / 1000,
        volume_m3: 0,
        compacted_density_kg_m3: est.compacted_density_kg_m3 ?? 2350,
        compaction_allowance_pct: est.compaction_allowance_pct ?? 10,
        wastage_allowance_pct: est.wastage_allowance_pct ?? 5,
        applicable_allowance_factor: 1.155,
        price_per_kg: 0,
        estimated_cost: est.estimated_cost,
        currency: est.currency || "USD",
      },
    ],
    totalKg: est.mass_kg,
    totalCost: est.estimated_cost,
    currency: est.currency || "USD",
  };
}

export function PotholesWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [search, setSearch] = React.useState("");
  const [severityFilter, setSeverityFilter] = React.useState<string>("all");
  const [repairFilter, setRepairFilter] = React.useState<string>("all");
  const [viewMode, setViewMode] = React.useState<"cards" | "table">("cards");
  const [selectedId, setSelectedId] = React.useState<string>("");

  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const reportsQuery = useReportsQuery(1, 100);
  const updatePotholeMutation = useUpdatePotholeMutation();
  const deletePotholeMutation = useDeletePotholeMutation();

  const reportByInspectionId = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const rep of reportsQuery.data?.items ?? []) {
      if (rep.inspection_id && !map.has(rep.inspection_id)) {
        map.set(rep.inspection_id, rep.id);
      }
    }
    return map;
  }, [reportsQuery.data]);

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
      const roadLabel = (item.road_name ?? "").toLowerCase();
      const matLabel = (item.latest_estimate?.material_name ?? "").toLowerCase();
      if (
        q &&
        !item.label.toLowerCase().includes(q) &&
        !roadLabel.includes(q) &&
        !matLabel.includes(q) &&
        !(item.notes ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [potholesQuery.data, search, severityFilter, repairFilter]);

  const selectedPothole: PotholeRecord | null = React.useMemo(() => {
    return (
      filteredPotholes.find((p) => p.id === selectedId) ??
      filteredPotholes[0] ??
      null
    );
  }, [filteredPotholes, selectedId]);

  const handleStatusChange = async (potholeId: string, nextStatus: string) => {
    try {
      await updatePotholeMutation.mutateAsync({
        potholeId,
        payload: { repair_status: nextStatus },
      });
      toast.success(`Repair status updated to ${nextStatus.replace(/_/g, " ")}`);
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not update repair status.";
      toast.error("Update failed", { description: msg });
    }
  };

  const handleDelete = async (potholeId: string) => {
    try {
      await deletePotholeMutation.mutateAsync(potholeId);
      toast.success("Pothole entry removed from log");
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not remove entry.";
      toast.error("Delete failed", { description: msg });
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

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Potholes Log"
        description="Logged road defects with uploaded photos, analyzed dimensions, repair material quantities in kilograms, and linked repair reports."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-md border border-border bg-card p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("cards")}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors",
                  viewMode === "cards"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <LayoutGrid className="size-3.5" aria-hidden="true" />
                Cards
              </button>
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors",
                  viewMode === "table"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <List className="size-3.5" aria-hidden="true" />
                Table
              </button>
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void potholesQuery.refetch()}
              disabled={potholesQuery.isFetching}
            >
              <RefreshCw
                className={cn("size-3.5", potholesQuery.isFetching && "animate-spin")}
                aria-hidden="true"
              />
              Refresh
            </Button>

            <Button asChild variant="primary" size="sm">
              <Link href="/inspections">
                <Camera className="size-3.5" aria-hidden="true" />
                <span>Inspect New Photo</span>
              </Link>
            </Button>
          </div>
        }
      />

      {/* Selected Pothole Highlight Panel */}
      {selectedPothole && (
        <Card>
          <CardHeader className="border-b border-border pb-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={selectedPothole.severity} />
                  <StatusBadge status={selectedPothole.repair_status} />
                  {selectedPothole.confidence_score != null && (
                    <Badge variant="outline" className="font-mono text-xs tabular-nums">
                      {Math.round(selectedPothole.confidence_score * 100)}% confidence
                    </Badge>
                  )}
                </div>
                <CardTitle className="mt-2">
                  {selectedPothole.road_name || "Road Pothole Entry"}
                </CardTitle>
                <CardDescription>
                  Logged {formatDateTime(selectedPothole.created_at)}
                </CardDescription>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Select
                  value={selectedPothole.repair_status}
                  onValueChange={(val) =>
                    void handleStatusChange(selectedPothole.id, val)
                  }
                >
                  <SelectTrigger className="h-8 w-36 text-xs" aria-label="Repair status">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="open">Open</SelectItem>
                    <SelectItem value="scheduled">Scheduled</SelectItem>
                    <SelectItem value="in_progress">In Progress</SelectItem>
                    <SelectItem value="repaired">Repaired</SelectItem>
                  </SelectContent>
                </Select>

                {reportByInspectionId.get(selectedPothole.inspection_id) && (
                  <Button asChild variant="primary" size="sm">
                    <Link
                      href={`/reports?reportId=${reportByInspectionId.get(selectedPothole.inspection_id)}`}
                    >
                      <FileText className="size-3.5" aria-hidden="true" />
                      <span>View Report</span>
                    </Link>
                  </Button>
                )}
              </div>
            </div>
          </CardHeader>

          <CardContent className="grid grid-cols-1 gap-6 pt-5 lg:grid-cols-12">
            {/* Uploaded Pothole Image */}
            <div className="lg:col-span-5">
              {resolveBackendMediaUrl(selectedPothole.image_url) ? (
                <div className="overflow-hidden rounded-lg border border-border bg-muted/20">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={resolveBackendMediaUrl(selectedPothole.image_url) ?? ""}
                    alt={selectedPothole.road_name || "Logged pothole photograph"}
                    className="h-64 w-full object-cover"
                  />
                </div>
              ) : (
                <div className="flex h-64 flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/10 text-xs text-muted-foreground">
                  <Camera className="mb-2 size-6" />
                  No photo attached to this log entry
                </div>
              )}
              {selectedPothole.notes && (
                <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
                  {selectedPothole.notes}
                </p>
              )}
            </div>

            {/* Measurements & Materials Needed */}
            <div className="space-y-4 lg:col-span-7">
              <div>
                <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  <Ruler className="size-3.5" aria-hidden="true" />
                  <span>Analyzed Dimensions</span>
                </h3>
                {selectedPothole.latest_measurement ? (
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    <div className="rounded-md border border-border bg-raised/30 p-3">
                      <div className="text-xs text-muted-foreground">Length</div>
                      <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                        {selectedPothole.latest_measurement.length_m.toFixed(2)} m
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/30 p-3">
                      <div className="text-xs text-muted-foreground">Width</div>
                      <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                        {selectedPothole.latest_measurement.width_m.toFixed(2)} m
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/30 p-3">
                      <div className="text-xs text-muted-foreground">Depth</div>
                      <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                        {Math.round(selectedPothole.latest_measurement.depth_m * 1000)} mm
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-raised/30 p-3">
                      <div className="text-xs text-muted-foreground">Volume</div>
                      <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                        {selectedPothole.latest_measurement.volume_m3.toFixed(4)} m³
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    No dimensions recorded for this pothole yet.
                  </p>
                )}
              </div>

              <div>
                {(() => {
                  const matInfo = extractMaterialsFromPothole(selectedPothole);
                  return (
                    <>
                      <div className="mb-2 flex items-center justify-between">
                        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          <Package className="size-3.5" aria-hidden="true" />
                          <span>Materials Required</span>
                        </h3>
                        {matInfo.totalKg !== null && (
                          <span className="font-mono text-xs font-semibold text-foreground tabular-nums">
                            Total: {matInfo.totalKg.toFixed(2)} kg
                            {matInfo.totalCost !== null &&
                              ` · ${formatCurrency(matInfo.totalCost, matInfo.currency)}`}
                          </span>
                        )}
                      </div>

                      {matInfo.items.length > 0 ? (
                        <div className="overflow-x-auto rounded-md border border-border">
                          <Table>
                            <TableHeader>
                              <TableRow className="bg-muted/40">
                                <TableHead>Material</TableHead>
                                <TableHead className="text-right">Needed (kg)</TableHead>
                                <TableHead className="text-right">Est. Cost</TableHead>
                              </TableRow>
                            </TableHeader>
                            <TableBody>
                              {matInfo.items.map((item, idx) => (
                                <TableRow key={`${item.material_code}-${idx}`}>
                                  <TableCell className="font-medium text-foreground">
                                    {item.material_name}
                                  </TableCell>
                                  <TableCell className="text-right font-mono font-semibold tabular-nums">
                                    {item.mass_kg.toFixed(2)} kg
                                  </TableCell>
                                  <TableCell className="text-right font-mono text-xs tabular-nums">
                                    {formatCurrency(
                                      item.estimated_cost,
                                      item.currency || matInfo.currency
                                    )}
                                  </TableCell>
                                </TableRow>
                              ))}
                            </TableBody>
                          </Table>
                        </div>
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          No material calculation saved for this entry.
                        </p>
                      )}
                    </>
                  );
                })()}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Search & Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-card p-3 md:grid-cols-12">
        <div className="relative md:col-span-5">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            aria-label="Search logged potholes"
            placeholder="Search by road name, material, or notes..."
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

      {/* Pothole Catalog */}
      {potholesQuery.isLoading ? (
        <LoadingState rows={5} />
      ) : potholesQuery.isError ? (
        <ErrorState
          title="Unable to load potholes log"
          error={potholesQuery.error}
          onRetry={() => void potholesQuery.refetch()}
        />
      ) : filteredPotholes.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title={
            (potholesQuery.data?.total ?? 0) === 0
              ? "No potholes logged yet"
              : "No potholes match your filters"
          }
          description={
            (potholesQuery.data?.total ?? 0) === 0
              ? "Upload a pothole photograph on the Inspections page to analyze dimensions, calculate required materials in kilograms, and automatically log it here."
              : "Adjust your search or severity filters to view logged potholes."
          }
          actionLabel={
            (potholesQuery.data?.total ?? 0) === 0 ? "Upload Road Photo" : "Reset Filters"
          }
          onAction={() => {
            if ((potholesQuery.data?.total ?? 0) === 0) {
              window.location.href = "/inspections";
            } else {
              resetFilters();
            }
          }}
        />
      ) : viewMode === "cards" ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filteredPotholes.map((item) => {
            const imgUrl = resolveBackendMediaUrl(item.image_url);
            const matInfo = extractMaterialsFromPothole(item);
            const active = selectedPothole?.id === item.id;
            const reportId = reportByInspectionId.get(item.inspection_id);

            return (
              <Card
                key={item.id}
                className={cn(
                  "overflow-hidden transition-colors cursor-pointer",
                  active && "border-primary ring-1 ring-primary"
                )}
                onClick={() => setSelectedId(item.id)}
              >
                {imgUrl ? (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img
                    src={imgUrl}
                    alt={item.road_name || item.label}
                    className="h-44 w-full border-b border-border object-cover"
                  />
                ) : (
                  <div className="flex h-44 items-center justify-center border-b border-border bg-muted/20 text-xs text-muted-foreground">
                    No photo attached
                  </div>
                )}

                <CardContent className="space-y-3 pt-4">
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge status={item.severity} />
                    <StatusBadge status={item.repair_status} />
                  </div>

                  <div>
                    <h3 className="truncate font-heading text-sm font-semibold text-foreground">
                      {item.road_name || item.label}
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      {formatDateTime(item.created_at)}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2 rounded-md border border-border bg-raised/30 p-2.5 text-xs">
                    <div>
                      <span className="block text-muted-foreground">Dimensions</span>
                      <span className="font-mono font-medium tabular-nums">
                        {item.latest_measurement
                          ? `${item.latest_measurement.length_m.toFixed(2)} × ${item.latest_measurement.width_m.toFixed(2)} m`
                          : "—"}
                      </span>
                    </div>
                    <div>
                      <span className="block text-muted-foreground">Material Needed</span>
                      <span className="font-mono font-semibold text-foreground tabular-nums">
                        {matInfo.totalKg !== null
                          ? `${matInfo.totalKg.toFixed(1)} kg`
                          : "—"}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    {reportId ? (
                      <Button
                        asChild
                        variant="outline"
                        size="sm"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <Link href={`/reports?reportId=${reportId}`}>
                          <FileText className="size-3.5" aria-hidden="true" />
                          <span>Report</span>
                        </Link>
                      </Button>
                    ) : (
                      <span className="text-xs text-muted-foreground capitalize">
                        {item.label.replace(/_/g, " ")}
                      </span>
                    )}

                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      aria-label="Delete pothole entry"
                      onClick={(e) => {
                        e.stopPropagation();
                        void handleDelete(item.id);
                      }}
                    >
                      <Trash2 className="size-3.5 text-muted-foreground hover:text-destructive" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <Card>
          <CardContent className="pt-4">
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/40">
                    <TableHead>Location / Defect</TableHead>
                    <TableHead>Severity</TableHead>
                    <TableHead>Repair Status</TableHead>
                    <TableHead className="text-right">Dimensions</TableHead>
                    <TableHead className="text-right">Material (kg)</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Report</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredPotholes.map((item) => {
                    const matInfo = extractMaterialsFromPothole(item);
                    const reportId = reportByInspectionId.get(item.inspection_id);
                    return (
                      <TableRow
                        key={item.id}
                        className={cn(
                          "cursor-pointer",
                          selectedPothole?.id === item.id && "bg-primary/5"
                        )}
                        onClick={() => setSelectedId(item.id)}
                      >
                        <TableCell className="font-medium text-foreground">
                          {item.road_name || item.label}
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={item.severity} />
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={item.repair_status} />
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs tabular-nums">
                          {item.latest_measurement
                            ? `${item.latest_measurement.length_m.toFixed(2)}×${item.latest_measurement.width_m.toFixed(2)}×${item.latest_measurement.depth_m.toFixed(2)} m`
                            : "—"}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs font-semibold tabular-nums">
                          {matInfo.totalKg !== null
                            ? `${matInfo.totalKg.toFixed(2)} kg`
                            : "—"}
                        </TableCell>
                        <TableCell className="whitespace-nowrap font-mono text-xs text-muted-foreground tabular-nums">
                          {formatDateTime(item.created_at)}
                        </TableCell>
                        <TableCell className="text-right">
                          {reportId ? (
                            <Button asChild variant="ghost" size="sm">
                              <Link href={`/reports?reportId=${reportId}`}>Open</Link>
                            </Button>
                          ) : (
                            "—"
                          )}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      )}
    </motion.div>
  );
}
