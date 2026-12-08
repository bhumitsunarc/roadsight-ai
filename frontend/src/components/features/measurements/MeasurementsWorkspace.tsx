"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { Calculator, Ruler, Search } from "lucide-react";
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
import { DEMO_MEASUREMENTS, type DemoMeasurementRecord } from "@/lib/demo-data";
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
  const [selectedId, setSelectedId] = React.useState<string>(
    DEMO_MEASUREMENTS[0]?.id ?? ""
  );

  const filtered = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return DEMO_MEASUREMENTS.filter((m) => {
      if (methodologyFilter !== "all" && m.methodology !== methodologyFilter) {
        return false;
      }
      if (calibrationFilter !== "all" && m.calibrationStatus !== calibrationFilter) {
        return false;
      }
      if (verificationFilter !== "all" && m.verificationStatus !== verificationFilter) {
        return false;
      }
      if (
        q &&
        !m.id.toLowerCase().includes(q) &&
        !m.potholeId.toLowerCase().includes(q) &&
        !m.roadName.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [search, methodologyFilter, calibrationFilter, verificationFilter]);

  const selected: DemoMeasurementRecord | null = React.useMemo(() => {
    return filtered.find((m) => m.id === selectedId) ?? filtered[0] ?? null;
  }, [filtered, selectedId]);

  const totalVolumeM3 = filtered.reduce((sum, item) => sum + item.volumeM3, 0);
  const verifiedCount = filtered.filter(
    (item) => item.verificationStatus === "physically_verified"
  ).length;
  const calibratedCount = filtered.filter(
    (item) => item.calibrationStatus === "calibrated"
  ).length;
  const avgConfidence =
    filtered.length > 0
      ? (filtered.reduce((sum, item) => sum + item.confidenceScore, 0) /
          filtered.length) *
        100
      : 0;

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

  const toEstimatorHref = (m: DemoMeasurementRecord) => {
    const shape =
      m.methodology === "elliptical_prism" ? "elliptical" : "rectangular";
    const params = new URLSearchParams({
      length: String(m.lengthM),
      width: String(m.widthM),
      depth: String(m.depthM),
      shape,
      verified: m.verificationStatus,
    });
    return `/estimates?${params.toString()}`;
  };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Pothole Metrology & Measurements"
        description="Dimensional geometry, surface area, volume integration methodology, and field verification"
        badge={<StatusBadge status="demo" label="Demo / Sample Data" />}
        actions={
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
        }
      />

      <DemoDataBanner
        title="Demo / Sample Data — Automated Depth Estimation Not Integrated"
        description="Depth Anything V2 and OpenCV camera calibration interfaces are prepared on the backend. These sample rows illustrate how calibrated/verified field measurements separate from uncalibrated estimates."
        actionHref="/estimates"
        actionLabel="Open Estimation Studio"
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
            {formatNumber(avgConfidence, 1)}%
          </div>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            Sample metrology precision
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
            aria-label="Search measurement ID, pothole ID, or road"
            placeholder="Search MSR-ID, PH-ID, or road"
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
      {filtered.length === 0 ? (
        <EmptyState
          icon={Ruler}
          title="No measurement records match filters"
          description="Clear one or more metrology filters to view the sample dimension table."
          actionLabel="Reset Filters"
          onAction={resetFilters}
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
                  <TableHead>Road Corridor</TableHead>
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
                          {item.id}
                        </button>
                        <span className="block font-mono text-xs text-muted-foreground">
                          {item.potholeId}
                        </span>
                      </TableCell>
                      <TableCell className="max-w-44 truncate font-medium text-foreground">
                        {item.roadName}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.lengthM)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.widthM)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtLength(item.depthM)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {fmtArea(item.surfaceAreaM2)}
                      </TableCell>
                      <TableCell className="text-right font-mono font-semibold tabular-nums whitespace-nowrap">
                        {fmtVol(item.volumeM3)}
                      </TableCell>
                      <TableCell>
                        <code className="rounded border border-border bg-raised px-1.5 py-0.5 font-mono text-xs text-foreground">
                          {item.methodology}
                        </code>
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.calibrationStatus} />
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.verificationStatus} />
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                        {Math.round(item.confidenceScore * 100)}%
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
                Selected Record Breakdown: {selected.id} ({selected.potholeId})
              </CardTitle>
              <CardDescription>
                {selected.roadName} · Measured {formatDateTime(selected.measuredAt)}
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
                  {selected.calibrationReference || "None (Uncalibrated heuristic)"}
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Pixel Ground Sample Distance
                </span>
                <span className="mt-1 block font-mono tabular-nums font-semibold text-foreground">
                  {selected.pixelGsdMm !== null
                    ? `${selected.pixelGsdMm.toFixed(2)} mm/px`
                    : "Not applicable"}
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Canonical Metric Dimensions
                </span>
                <span className="mt-1 block font-mono tabular-nums text-foreground">
                  {selected.lengthM.toFixed(2)}m × {selected.widthM.toFixed(2)}m ×{" "}
                  {selected.depthM.toFixed(3)}m
                </span>
              </div>
              <div className="rounded-md border border-border bg-raised/40 p-3">
                <span className="block text-xs text-muted-foreground">
                  Audit Status
                </span>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  <StatusBadge status={selected.calibrationStatus} />
                  <StatusBadge status={selected.verificationStatus} />
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </motion.div>
  );
}
