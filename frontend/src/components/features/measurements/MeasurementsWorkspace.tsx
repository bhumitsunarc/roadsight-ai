"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { Calculator, Plus, RefreshCw, Ruler, Search } from "lucide-react";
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
import {
  useCreateMeasurementMutation,
  useMeasurementsQuery,
  usePotholesQuery,
} from "@/lib/api/endpoints";
import type { MeasurementRecord, VerificationStatus } from "@/lib/api/types";
import { formatDateTime, formatNumber } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { setUnitSystem } from "@/store/slices/workspaceSlice";

const M_TO_FT = 3.28084;
const M2_TO_FT2 = 10.7639;
const M3_TO_FT3 = 35.3147;

export function MeasurementsWorkspace() {
  const dispatch = useAppDispatch();
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);
  const shouldReduceMotion = useReducedMotion();

  const [search, setSearch] = React.useState("");
  const [methodologyFilter, setMethodologyFilter] = React.useState("all");
  const [calibrationFilter, setCalibrationFilter] = React.useState("all");
  const [verificationFilter, setVerificationFilter] = React.useState("all");
  const [selectedId, setSelectedId] = React.useState<string>("");

  const [createOpen, setCreateOpen] = React.useState(false);
  const [formPotholeId, setFormPotholeId] = React.useState("");
  const [formLengthM, setFormLengthM] = React.useState("1.0");
  const [formWidthM, setFormWidthM] = React.useState("0.75");
  const [formDepthM, setFormDepthM] = React.useState("0.08");
  const [formMethodology, setFormMethodology] = React.useState("rectangular_prism");
  const [formVerification, setFormVerification] =
    React.useState<VerificationStatus>("physically_verified");
  const [formCalibration, setFormCalibration] = React.useState("calibrated");
  const [formCalRef, setFormCalRef] = React.useState("");

  const measurementsQuery = useMeasurementsQuery({ page: 1, page_size: 100 });
  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const createMeasurementMutation = useCreateMeasurementMutation();

  const filtered = React.useMemo(() => {
    const rows = measurementsQuery.data?.items ?? [];
    const q = search.trim().toLowerCase();
    return rows.filter((m) => {
      if (methodologyFilter !== "all" && m.methodology !== methodologyFilter) {
        return false;
      }
      if (calibrationFilter !== "all" && m.calibration_status !== calibrationFilter) {
        return false;
      }
      if (verificationFilter !== "all" && m.verification_status !== verificationFilter) {
        return false;
      }
      if (
        q &&
        !m.id.toLowerCase().includes(q) &&
        !m.pothole_id.toLowerCase().includes(q) &&
        !(m.calibration_reference ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [
    measurementsQuery.data,
    search,
    methodologyFilter,
    calibrationFilter,
    verificationFilter,
  ]);

  const selected: MeasurementRecord | null = React.useMemo(() => {
    return filtered.find((m) => m.id === selectedId) ?? filtered[0] ?? null;
  }, [filtered, selectedId]);

  const totalVolumeM3 = filtered.reduce((sum, item) => sum + item.volume_m3, 0);
  const verifiedCount = filtered.filter(
    (item) => item.verification_status === "physically_verified"
  ).length;
  const calibratedCount = filtered.filter(
    (item) => item.calibration_status === "calibrated"
  ).length;
  const withConfidence = filtered.filter((i) => i.confidence_score !== null);
  const avgConfidence =
    withConfidence.length > 0
      ? (withConfidence.reduce(
          (sum, item) => sum + (item.confidence_score ?? 0),
          0
        ) /
          withConfidence.length) *
        100
      : null;

  const isImperial = unitSystem === "imperial";
  const lengthLabel = isImperial ? "ft" : "m";
  const areaLabel = isImperial ? "ft²" : "m²";
  const volumeLabel = isImperial ? "ft³" : "m³";

  const fmtLength = (m: number) =>
    isImperial ? (m * M_TO_FT).toFixed(2) : m.toFixed(3);
  const fmtArea = (m2: number) =>
    isImperial ? (m2 * M2_TO_FT2).toFixed(2) : m2.toFixed(3);
  const fmtVol = (m3: number) =>
    isImperial ? (m3 * M3_TO_FT3).toFixed(3) : m3.toFixed(4);

  const handleCreateMeasurement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formPotholeId) {
      toast.error("Please select a parent pothole record");
      return;
    }
    const len = Number(formLengthM);
    const wid = Number(formWidthM);
    const dep = Number(formDepthM);
    if (!(len > 0 && wid > 0 && dep > 0)) {
      toast.error("Length, width, and depth must be positive numbers");
      return;
    }
    try {
      const created = await createMeasurementMutation.mutateAsync({
        pothole_id: formPotholeId,
        length_m: len,
        width_m: wid,
        depth_m: dep,
        methodology: formMethodology,
        verification_status: formVerification,
        calibration_status: formCalibration,
        calibration_reference: formCalRef.trim() || null,
      });
      toast.success("Measurement recorded", { description: `ID: ${created.id}` });
      setSelectedId(created.id);
      setCreateOpen(false);
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not save measurement.";
      toast.error("Failed to create measurement", { description: msg });
    }
  };

  const resetFilters = () => {
    setSearch("");
    setMethodologyFilter("all");
    setCalibrationFilter("all");
    setVerificationFilter("all");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const toEstimatorHref = (m: MeasurementRecord) => {
    const shape =
      m.methodology === "elliptical_prism" ? "elliptical" : "rectangular";
    const params = new URLSearchParams({
      length: String(m.length_m),
      width: String(m.width_m),
      depth: String(m.depth_m),
      shape,
      verified:
        m.verification_status === "physically_verified"
          ? "physically_verified"
          : "estimated",
    });
    return `/estimates?${params.toString()}`;
  };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Pothole Metrology & Measurements"
        description="Live database dimensional geometry, surface area, volume methodology, and field verification"
        badge={
          <StatusBadge
            status={measurementsQuery.isError ? "unreachable" : "healthy"}
            label={measurementsQuery.isError ? "API Offline" : "Live DB"}
          />
        }
        actions={
          <>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void measurementsQuery.refetch()}
            >
              <RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>Refresh</span>
            </Button>

            <div className="flex items-center gap-1 rounded-md border border-border bg-card p-1">
              <Button
                type="button"
                variant={unitSystem === "metric" ? "primary" : "ghost"}
                size="sm"
                onClick={() => dispatch(setUnitSystem("metric"))}
                aria-pressed={unitSystem === "metric"}
              >
                Metric (m / m³)
              </Button>
              <Button
                type="button"
                variant={unitSystem === "imperial" ? "primary" : "ghost"}
                size="sm"
                onClick={() => dispatch(setUnitSystem("imperial"))}
                aria-pressed={unitSystem === "imperial"}
              >
                Imperial (ft / ft³)
              </Button>
            </div>

            <Dialog open={createOpen} onOpenChange={setCreateOpen}>
              <DialogTrigger asChild>
                <Button variant="accent" size="sm">
                  <Plus className="size-4" aria-hidden="true" />
                  <span>Record Measurement</span>
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Record Pothole Measurement</DialogTitle>
                  <DialogDescription>
                    Persist dimensional field or calibrated measurements in meters for a logged pothole.
                  </DialogDescription>
                </DialogHeader>

                <form onSubmit={handleCreateMeasurement} className="space-y-3.5">
                  <div className="space-y-1.5">
                    <Label htmlFor="msr-pothole">Parent Pothole</Label>
                    <Select value={formPotholeId} onValueChange={setFormPotholeId}>
                      <SelectTrigger id="msr-pothole">
                        <SelectValue placeholder="Select pothole record" />
                      </SelectTrigger>
                      <SelectContent>
                        {(potholesQuery.data?.items ?? []).map((p) => (
                          <SelectItem key={p.id} value={p.id}>
                            {p.id.slice(0, 8)} · {p.label} ({p.severity})
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="grid grid-cols-3 gap-2.5">
                    <div className="space-y-1">
                      <Label htmlFor="msr-len">Length (m)</Label>
                      <Input
                        id="msr-len"
                        type="number"
                        step="any"
                        value={formLengthM}
                        onChange={(e) => setFormLengthM(e.target.value)}
                        className="font-mono tabular-nums"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="msr-wid">Width (m)</Label>
                      <Input
                        id="msr-wid"
                        type="number"
                        step="any"
                        value={formWidthM}
                        onChange={(e) => setFormWidthM(e.target.value)}
                        className="font-mono tabular-nums"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="msr-dep">Depth (m)</Label>
                      <Input
                        id="msr-dep"
                        type="number"
                        step="any"
                        value={formDepthM}
                        onChange={(e) => setFormDepthM(e.target.value)}
                        className="font-mono tabular-nums"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2.5">
                    <div className="space-y-1">
                      <Label htmlFor="msr-meth">Methodology</Label>
                      <Select value={formMethodology} onValueChange={setFormMethodology}>
                        <SelectTrigger id="msr-meth">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="rectangular_prism">rectangular_prism</SelectItem>
                          <SelectItem value="elliptical_prism">elliptical_prism</SelectItem>
                          <SelectItem value="pixel_depth_grid">pixel_depth_grid</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="msr-ver">Verification</Label>
                      <Select
                        value={formVerification}
                        onValueChange={(v) => setFormVerification(v as VerificationStatus)}
                      >
                        <SelectTrigger id="msr-ver">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="physically_verified">Physically Verified</SelectItem>
                          <SelectItem value="estimated">Estimated</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="msr-cal">Calibration</Label>
                      <Select value={formCalibration} onValueChange={setFormCalibration}>
                        <SelectTrigger id="msr-cal">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="calibrated">Calibrated</SelectItem>
                          <SelectItem value="uncalibrated">Uncalibrated</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <Label htmlFor="msr-calref">Calibration Reference (optional)</Label>
                    <Input
                      id="msr-calref"
                      value={formCalRef}
                      onChange={(e) => setFormCalRef(e.target.value)}
                      placeholder="Straightedge / laser rod reference"
                    />
                  </div>

                  <DialogFooter>
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={createMeasurementMutation.isPending}
                    >
                      {createMeasurementMutation.isPending ? "Saving..." : "Save Measurement"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </>
        }
      />

      {/* Compact Instrument Summary Strip */}
      <div className="grid grid-cols-2 divide-y divide-border rounded-lg border border-border bg-card sm:divide-y-0 sm:divide-x lg:grid-cols-4">
        <div className="p-4">
          <span className="text-xs font-medium text-muted-foreground">
            Filtered Volume ({volumeLabel})
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-foreground">
            {fmtVol(totalVolumeM3)}
          </div>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            {filtered.length} measurement records
          </span>
        </div>
        <div className="p-4">
          <span className="text-xs font-medium text-muted-foreground">
            Physically Verified
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-foreground">
            {verifiedCount} / {filtered.length}
          </div>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            Laser rod / straightedge
          </span>
        </div>
        <div className="p-4">
          <span className="text-xs font-medium text-muted-foreground">
            Calibrated Captures
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-foreground">
            {calibratedCount} / {filtered.length}
          </div>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            Known GSD or target
          </span>
        </div>
        <div className="p-4">
          <span className="text-xs font-medium text-muted-foreground">
            Mean Confidence
          </span>
          <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-foreground">
            {avgConfidence !== null ? `${formatNumber(avgConfidence, 1)}%` : "—"}
          </div>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            {withConfidence.length > 0 ? "Scored records" : "No CV scores yet"}
          </span>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-border bg-card p-3 md:grid-cols-12">
        <div className="relative md:col-span-4">
          <Search
            className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            aria-label="Search measurement ID, pothole ID, or reference"
            placeholder="Search measurement ID, pothole ID, or ref"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>

        <div className="md:col-span-3">
          <Select value={methodologyFilter} onValueChange={setMethodologyFilter}>
            <SelectTrigger aria-label="Filter by methodology">
              <SelectValue placeholder="All Methodologies" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Methodologies</SelectItem>
              <SelectItem value="rectangular_prism">rectangular_prism</SelectItem>
              <SelectItem value="elliptical_prism">elliptical_prism</SelectItem>
              <SelectItem value="pixel_depth_grid">pixel_depth_grid</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-2">
          <Select value={calibrationFilter} onValueChange={setCalibrationFilter}>
            <SelectTrigger aria-label="Filter by calibration status">
              <SelectValue placeholder="All Calibration" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Calibration</SelectItem>
              <SelectItem value="calibrated">Calibrated</SelectItem>
              <SelectItem value="uncalibrated">Uncalibrated</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="md:col-span-2">
          <Select value={verificationFilter} onValueChange={setVerificationFilter}>
            <SelectTrigger aria-label="Filter by verification status">
              <SelectValue placeholder="All Verification" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Verification</SelectItem>
              <SelectItem value="physically_verified">Physically Verified</SelectItem>
              <SelectItem value="estimated">Estimated</SelectItem>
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

      {/* Main Metrology Table */}
      {measurementsQuery.isLoading ? (
        <LoadingState rows={5} />
      ) : measurementsQuery.isError ? (
        <ErrorState
          title="Unable to load measurements"
          error={measurementsQuery.error}
          onRetry={() => void measurementsQuery.refetch()}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Ruler}
          title={
            (measurementsQuery.data?.total ?? 0) === 0
              ? "No measurements recorded yet"
              : "No measurement records match filters"
          }
          description={
            (measurementsQuery.data?.total ?? 0) === 0
              ? "Record dimensional measurements for a logged pothole to compute volumes and dispatch material estimates."
              : "Clear one or more metrology filters to view records."
          }
          actionLabel={
            (measurementsQuery.data?.total ?? 0) === 0
              ? "Record Measurement"
              : "Reset Filters"
          }
          onAction={() => {
            if ((measurementsQuery.data?.total ?? 0) === 0) {
              setCreateOpen(true);
            } else {
              resetFilters();
            }
          }}
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Dimensional Metrology Table</CardTitle>
            <CardDescription>
              Values display in{" "}
              {isImperial ? "Imperial (ft / ft² / ft³)" : "Metric (m / m² / m³)"}{" "}
              using workspace preferences
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID / Pothole</TableHead>
                  <TableHead className="text-right">L ({lengthLabel})</TableHead>
                  <TableHead className="text-right">W ({lengthLabel})</TableHead>
                  <TableHead className="text-right">D ({lengthLabel})</TableHead>
                  <TableHead className="text-right">Area ({areaLabel})</TableHead>
                  <TableHead className="text-right">Vol ({volumeLabel})</TableHead>
                  <TableHead>Methodology</TableHead>
                  <TableHead>Calibration</TableHead>
                  <TableHead>Verification</TableHead>
                  <TableHead className="text-right">Conf.</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((item) => {
                  const active = selected?.id === item.id;
                  return (
                    <TableRow
                      key={item.id}
                      data-state={active ? "selected" : undefined}
                    >
                      <TableCell className="whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setSelectedId(item.id)}
                          className="rounded text-left font-mono text-xs font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {item.id.slice(0, 8)}
                        </button>
                        <span className="block font-mono text-xs text-muted-foreground">
                          {item.pothole_id.slice(0, 8)}
                        </span>
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.length_m)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.width_m)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.depth_m)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {item.surface_area_m2 !== null
                          ? fmtArea(item.surface_area_m2)
                          : "—"}
                      </TableCell>
                      <TableCell className="text-right font-mono font-semibold tabular-nums whitespace-nowrap">
                        {fmtVol(item.volume_m3)}
                      </TableCell>
                      <TableCell>
                        <code className="rounded border border-border bg-raised px-1.5 py-0.5 font-mono text-xs text-foreground">
                          {item.methodology}
                        </code>
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.calibration_status} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.verification_status} />
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {item.confidence_score !== null
                          ? `${Math.round(item.confidence_score * 100)}%`
                          : "—"}
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        <Button variant="outline" size="sm" asChild>
                          <Link href={toEstimatorHref(item)}>
                            <Calculator className="size-3.5" aria-hidden="true" />
                            <span>Estimate</span>
                          </Link>
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Selected Measurement Breakdown */}
      {selected && (
        <Card className="border-l-2 border-l-accent">
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>
                Selected Record Breakdown: {selected.id.slice(0, 8)}
              </CardTitle>
              <CardDescription>
                Pothole {selected.pothole_id.slice(0, 8)} · Recorded{" "}
                {formatDateTime(selected.created_at)}
              </CardDescription>
            </div>
            <Button variant="primary" size="sm" asChild>
              <Link href={toEstimatorHref(selected)}>
                <Calculator className="size-3.5" aria-hidden="true" />
                <span>Send Dimensions to Estimation Studio</span>
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Calibration Reference
                </span>
                <span className="mt-1 block font-medium text-foreground">
                  {selected.calibration_reference || "None"}
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Pixel Ground Sample Distance
                </span>
                <span className="mt-1 block font-mono tabular-nums font-semibold text-foreground">
                  {selected.pixel_gsd_mm !== null
                    ? `${selected.pixel_gsd_mm.toFixed(2)} mm/px`
                    : "Not applicable"}
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Canonical Metric Dimensions
                </span>
                <span className="mt-1 block font-mono tabular-nums text-foreground">
                  {selected.length_m.toFixed(2)}m × {selected.width_m.toFixed(2)}m ×{" "}
                  {selected.depth_m.toFixed(3)}m
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Audit Status
                </span>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  <StatusBadge status={selected.calibration_status} />
                  <StatusBadge status={selected.verification_status} />
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </motion.div>
  );
}
