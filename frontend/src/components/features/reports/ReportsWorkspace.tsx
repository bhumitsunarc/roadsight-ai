"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  BookOpen,
  Camera,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  Layers,
  Package,
  Printer,
  RefreshCw,
  Ruler,
} from "lucide-react";
import { toast } from "sonner";
import { DefectDetectionOverlay } from "@/components/shared/DefectDetectionOverlay";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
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
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { resolveBackendMediaUrl } from "@/lib/api/client";
import { useReportsQuery } from "@/lib/api/endpoints";
import type {
  AnalyzedMaterialItem,
  AnalyzedMeasurementSummary,
  DetectedPotholeItem,
  PotholeAnalysisBreakdownItem,
  RagCitationSummary,
  ReportRecord,
} from "@/lib/api/types";
import { cn, formatCurrency, formatDateTime } from "@/lib/utils";
import { useAppSelector } from "@/store";

function downloadBlob(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function escapeCsvCell(value: string | number | null | undefined): string {
  const str = String(value ?? "");
  if (str.includes(",") || str.includes('"') || str.includes("\n")) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

interface ExcludedMaterialNote {
  material_code: string;
  reason: string;
}

interface ParsedReportDetails {
  imageUrl: string | null;
  annotatedImageUrl: string | null;
  yoloDetections: DetectedPotholeItem[];
  roadName: string | null;
  severity: string | null;
  damageType: string | null;
  confidenceScore: number | null;
  measurementConfidence: number | null;
  recommendedMethod: string | null;
  recommendationReasons: string[];
  excludedMaterials: ExcludedMaterialNote[];
  assumptions: string[];
  warnings: string[];
  measurements: AnalyzedMeasurementSummary | null;
  materials: AnalyzedMaterialItem[];
  repairSteps: string[];
  ragCitations: RagCitationSummary[];
  totalMassKg: number | null;
  totalCost: number | null;
  currency: string;
  totalPotholes: number;
  estimatedPotholeCount: number | null;
  potholeBreakdown: PotholeAnalysisBreakdownItem[];
}

function parseReportDetails(report: ReportRecord | null): ParsedReportDetails {
  const empty: ParsedReportDetails = {
    imageUrl: null,
    annotatedImageUrl: null,
    yoloDetections: [],
    roadName: null,
    severity: null,
    damageType: null,
    confidenceScore: null,
    measurementConfidence: null,
    recommendedMethod: null,
    recommendationReasons: [],
    excludedMaterials: [],
    assumptions: [],
    warnings: [],
    measurements: null,
    materials: [],
    repairSteps: [],
    ragCitations: [],
    totalMassKg: null,
    totalCost: null,
    currency: "USD",
    totalPotholes: 0,
    estimatedPotholeCount: null,
    potholeBreakdown: [],
  };
  if (!report || !report.totals_json) return empty;
  const t = report.totals_json;

  const rawMaterials = Array.isArray(t.materials) ? t.materials : [];
  const materials: AnalyzedMaterialItem[] = rawMaterials
    .filter((m): m is Record<string, unknown> => Boolean(m && typeof m === "object"))
    .map((m) => ({
      material_code: String(m.material_code ?? ""),
      material_name: String(m.material_name ?? m.material ?? "Repair Material"),
      role:
        m.role === "bonding_coat"
          ? "bonding_coat"
          : m.role === "base_layer"
            ? "base_layer"
            : "primary_fill",
      calculation_basis:
        m.calculation_basis === "treated_surface_area"
          ? "treated_surface_area"
          : m.calculation_basis === "compacted_volume"
            ? "compacted_volume"
            : undefined,
      mass_kg: Number(m.mass_kg ?? 0) || 0,
      mass_tonnes: Number(m.mass_tonnes ?? 0) || 0,
      volume_m3: Number(m.volume_m3 ?? 0) || 0,
      compacted_density_kg_m3: Number(m.compacted_density_kg_m3 ?? 0) || 0,
      application_rate_kg_m2:
        typeof m.application_rate_kg_m2 === "number"
          ? m.application_rate_kg_m2
          : undefined,
      compaction_allowance_pct: Number(m.compaction_allowance_pct ?? 0) || 0,
      wastage_allowance_pct: Number(m.wastage_allowance_pct ?? 0) || 0,
      applicable_allowance_factor: Number(m.applicable_allowance_factor ?? 1) || 1,
      price_per_kg: Number(m.price_per_kg ?? 0) || 0,
      price_available:
        typeof m.price_available === "boolean" ? m.price_available : undefined,
      price_source: typeof m.price_source === "string" ? m.price_source : undefined,
      is_indicative_price:
        typeof m.is_indicative_price === "boolean"
          ? m.is_indicative_price
          : undefined,
      estimated_cost: Number(m.estimated_cost ?? 0) || 0,
      currency: String(m.currency ?? t.currency ?? "USD"),
      formula: typeof m.formula === "string" ? m.formula : undefined,
      suitability_reason:
        typeof m.suitability_reason === "string" ? m.suitability_reason : undefined,
    }));

  const rawMeas =
    t.measurements && typeof t.measurements === "object"
      ? (t.measurements as Record<string, unknown>)
      : null;

  const rawShape = rawMeas ? String(rawMeas.shape_mode ?? "bowl_paraboloid") : "bowl_paraboloid";
  const shapeMode: AnalyzedMeasurementSummary["shape_mode"] =
    rawShape === "rectangular" ||
    rawShape === "elliptical" ||
    rawShape === "cross_section" ||
    rawShape === "bowl_paraboloid"
      ? rawShape
      : "bowl_paraboloid";

  const measurements: AnalyzedMeasurementSummary | null = rawMeas
    ? {
        length_m: Number(rawMeas.length_m ?? 0) || 0,
        width_m: Number(rawMeas.width_m ?? 0) || 0,
        depth_m: Number(rawMeas.depth_m ?? 0) || 0,
        surface_area_m2: Number(rawMeas.surface_area_m2 ?? 0) || 0,
        volume_m3: Number(rawMeas.volume_m3 ?? 0) || 0,
        shape_mode: shapeMode,
        verification_status: String(rawMeas.verification_status ?? "estimated"),
        calibration_status: String(rawMeas.calibration_status ?? "uncalibrated"),
        measurement_source:
          typeof rawMeas.measurement_source === "string"
            ? rawMeas.measurement_source
            : undefined,
        calibration_reference:
          typeof rawMeas.calibration_reference === "string"
            ? rawMeas.calibration_reference
            : undefined,
        measurement_confidence:
          typeof rawMeas.measurement_confidence === "number"
            ? rawMeas.measurement_confidence
            : undefined,
        volume_formula:
          typeof rawMeas.volume_formula === "string" ? rawMeas.volume_formula : undefined,
      }
    : null;

  const rawSteps = Array.isArray(t.repair_steps) ? t.repair_steps : [];
  const repairSteps = rawSteps.map((s) => String(s)).filter(Boolean);

  const rawReasons = Array.isArray(t.recommendation_reasons)
    ? t.recommendation_reasons
    : [];
  const recommendationReasons = rawReasons.map((s) => String(s)).filter(Boolean);

  const rawExcluded = Array.isArray(t.excluded_materials) ? t.excluded_materials : [];
  const excludedMaterials: ExcludedMaterialNote[] = rawExcluded
    .filter((e): e is Record<string, unknown> => Boolean(e && typeof e === "object"))
    .map((e) => ({
      material_code: String(e.material_code ?? ""),
      reason: String(e.reason ?? ""),
    }))
    .filter((e) => e.material_code || e.reason);

  const rawAssumptions = Array.isArray(t.assumptions) ? t.assumptions : [];
  const assumptions = rawAssumptions.map((s) => String(s)).filter(Boolean);

  const rawWarnings = Array.isArray(t.warnings) ? t.warnings : [];
  const warnings = rawWarnings.map((s) => String(s)).filter(Boolean);

  const rawCitations = Array.isArray(t.rag_citations) ? t.rag_citations : [];
  const ragCitations: RagCitationSummary[] = rawCitations
    .filter((c): c is Record<string, unknown> => Boolean(c && typeof c === "object"))
    .map((c) => ({
      document_id: String(c.document_id ?? ""),
      document_title: String(c.document_title ?? "Repair Guideline"),
      source_filename: String(c.source_filename ?? ""),
      content: String(c.content ?? ""),
      score: Number(c.score ?? 0) || 0,
    }));

  const totalMassKg =
    typeof t.total_mass_kg === "number"
      ? t.total_mass_kg
      : materials.length > 0
        ? materials.reduce((s, m) => s + m.mass_kg, 0)
        : null;

  const totalCost =
    typeof t.total_cost_usd === "number"
      ? t.total_cost_usd
      : materials.length > 0
        ? materials.reduce((s, m) => s + m.estimated_cost, 0)
        : null;

  const rawYolo = Array.isArray(t.yolo_detections) ? t.yolo_detections : [];
  const yoloDetections: DetectedPotholeItem[] = rawYolo
    .filter((d): d is Record<string, unknown> => Boolean(d && typeof d === "object"))
    .map((d, idx) => ({
      pothole_id: String(d.pothole_id ?? `det-${idx}`),
      index: Number(d.index ?? idx + 1) || idx + 1,
      label: String(d.label ?? "pothole"),
      severity: String(d.severity ?? "medium"),
      confidence_score:
        typeof d.confidence_score === "number" ? d.confidence_score : null,
      detection_source: String(d.detection_source ?? "yolo"),
      bbox_json:
        d.bbox_json && typeof d.bbox_json === "object"
          ? (d.bbox_json as DetectedPotholeItem["bbox_json"])
          : null,
      segmentation_polygon_json:
        d.segmentation_polygon_json && typeof d.segmentation_polygon_json === "object"
          ? (d.segmentation_polygon_json as DetectedPotholeItem["segmentation_polygon_json"])
          : null,
      has_mask: Boolean(d.has_mask),
    }));

  const rawBreakdown = Array.isArray(t.pothole_breakdown) ? t.pothole_breakdown : [];
  const potholeBreakdown: PotholeAnalysisBreakdownItem[] = rawBreakdown
    .filter((b): b is Record<string, unknown> => Boolean(b && typeof b === "object"))
    .map((b, idx) => ({
      pothole_id: String(b.pothole_id ?? `pothole-${idx}`),
      index: Number(b.index ?? idx + 1) || idx + 1,
      label: String(b.label ?? "pothole"),
      severity: String(b.severity ?? "medium"),
      confidence_score:
        typeof b.confidence_score === "number" ? b.confidence_score : null,
      length_m: Number(b.length_m ?? 0) || 0,
      width_m: Number(b.width_m ?? 0) || 0,
      depth_m: Number(b.depth_m ?? 0) || 0,
      surface_area_m2: Number(b.surface_area_m2 ?? 0) || 0,
      volume_m3: Number(b.volume_m3 ?? 0) || 0,
      total_mass_kg: Number(b.total_mass_kg ?? 0) || 0,
      estimated_cost: Number(b.estimated_cost ?? 0) || 0,
      currency: String(b.currency ?? t.currency ?? "USD"),
      primary_material_name: String(b.primary_material_name ?? "Repair Material"),
    }));

  const totalPotholes =
    typeof t.total_potholes === "number" && t.total_potholes > 0
      ? t.total_potholes
      : potholeBreakdown.length > 0
        ? potholeBreakdown.length
        : yoloDetections.length > 0
          ? yoloDetections.length
          : 1;

  const estimatedPotholeCount =
    typeof t.estimated_pothole_count === "number" ? t.estimated_pothole_count : null;

  return {
    imageUrl: typeof t.image_url === "string" ? t.image_url : null,
    annotatedImageUrl:
      typeof t.annotated_image_url === "string" ? t.annotated_image_url : null,
    yoloDetections,
    roadName: typeof t.road_name === "string" ? t.road_name : null,
    severity: typeof t.severity === "string" ? t.severity : null,
    damageType: typeof t.damage_type === "string" ? t.damage_type : null,
    confidenceScore:
      typeof t.confidence_score === "number" ? t.confidence_score : null,
    measurementConfidence:
      typeof t.measurement_confidence === "number"
        ? t.measurement_confidence
        : measurements?.measurement_confidence ?? null,
    recommendedMethod:
      typeof t.recommended_method === "string" ? t.recommended_method : null,
    recommendationReasons,
    excludedMaterials,
    assumptions,
    warnings,
    measurements,
    materials,
    repairSteps,
    ragCitations,
    totalMassKg,
    totalCost,
    currency: typeof t.currency === "string" ? t.currency : "USD",
    totalPotholes,
    estimatedPotholeCount,
    potholeBreakdown,
  };
}

export function ReportsWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [selectedId, setSelectedId] = React.useState<string>("");
  const [previewOpen, setPreviewOpen] = React.useState(false);

  const organizationName = useAppSelector(
    (state) => state.workspace.organizationName
  );
  const defaultInspectorName = useAppSelector(
    (state) => state.workspace.defaultInspectorName
  );

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const idParam = params.get("reportId");
    if (idParam) {
      setSelectedId(idParam);
    }
  }, []);

  const reportsQuery = useReportsQuery(1, 50);

  const reports = React.useMemo(
    () => reportsQuery.data?.items ?? [],
    [reportsQuery.data?.items]
  );

  const selectedReport: ReportRecord | null = React.useMemo(() => {
    return reports.find((r) => r.id === selectedId) ?? reports[0] ?? null;
  }, [reports, selectedId]);

  const details = React.useMemo(
    () => parseReportDetails(selectedReport),
    [selectedReport]
  );

  const resolvedImageUrl = resolveBackendMediaUrl(
    details.annotatedImageUrl ?? details.imageUrl
  );

  const handleExportCsv = () => {
    if (!selectedReport) return;

    const lines: string[] = [
      [
        "Report Title",
        "Location",
        "Severity",
        "Date",
        "Length (m)",
        "Width (m)",
        "Depth (m)",
        "Volume (m3)",
        "Total Material (kg)",
        "Estimated Cost",
      ]
        .map(escapeCsvCell)
        .join(","),
      [
        selectedReport.title,
        details.roadName ?? "",
        details.severity ?? "",
        selectedReport.generated_at ?? selectedReport.created_at,
        details.measurements?.length_m ?? "",
        details.measurements?.width_m ?? "",
        details.measurements?.depth_m ?? "",
        details.measurements?.volume_m3 ?? "",
        details.totalMassKg ?? "",
        details.totalCost ?? "",
      ]
        .map(escapeCsvCell)
        .join(","),
    ];

    if (details.materials.length > 0) {
      lines.push("");
      lines.push(
        ["Material Name", "Purpose", "Quantity (kg)", "Estimated Cost", "Currency"]
          .map(escapeCsvCell)
          .join(",")
      );
      for (const item of details.materials) {
        lines.push(
          [
            item.material_name,
            item.role === "primary_fill" ? "Primary Patch Mix" : "Bonding Coat",
            item.mass_kg.toFixed(2),
            item.estimated_cost.toFixed(2),
            item.currency,
          ]
            .map(escapeCsvCell)
            .join(",")
        );
      }
    }

    downloadBlob(
      lines.join("\n"),
      `roadsight-report-${selectedReport.id.slice(0, 8)}.csv`,
      "text/csv;charset=utf-8;"
    );
    toast.success("CSV report downloaded");
  };

  const handleExportJson = () => {
    if (!selectedReport) return;
    downloadBlob(
      JSON.stringify(
        {
          exportedAt: new Date().toISOString(),
          organization: organizationName,
          report: selectedReport,
        },
        null,
        2
      ),
      `roadsight-report-${selectedReport.id.slice(0, 8)}.json`,
      "application/json"
    );
    toast.success("JSON report downloaded");
  };

  const handlePrintPdf = () => {
    toast.info("Opening Print / Save as PDF dialog...");
    window.print();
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
        title="Repair Reports"
        description="Complete repair reports generated from inspected pothole photos, including analyzed dimensions, material quantities in kilograms, and printable PDF export."
        actions={
          <div className="print:hidden flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void reportsQuery.refetch()}
              disabled={reportsQuery.isFetching}
            >
              <RefreshCw
                className={cn(
                  "size-3.5",
                  reportsQuery.isFetching && "animate-spin"
                )}
                aria-hidden="true"
              />
              Refresh
            </Button>
            {selectedReport && (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setPreviewOpen(true)}
                >
                  <FileText className="size-3.5" aria-hidden="true" />
                  Print Preview
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportCsv}
                >
                  <FileSpreadsheet className="size-3.5" aria-hidden="true" />
                  Export CSV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportJson}
                >
                  <Download className="size-3.5" aria-hidden="true" />
                  Export JSON
                </Button>
              </>
            )}
            <Button asChild variant="primary" size="sm">
              <Link href="/inspections">
                <Camera className="size-3.5" aria-hidden="true" />
                Inspect New Photo
              </Link>
            </Button>
          </div>
        }
      />

      {reportsQuery.isLoading ? (
        <LoadingState rows={5} />
      ) : reportsQuery.isError ? (
        <ErrorState
          title="Unable to load reports"
          error={reportsQuery.error}
          onRetry={() => void reportsQuery.refetch()}
        />
      ) : reports.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No reports generated yet"
          description="Upload a pothole photograph on the Inspections page. A complete repair report with the photo, analyzed measurements, and material weights in kg will appear here automatically."
          actionLabel="Upload Road Photo"
          onAction={() => {
            window.location.href = "/inspections";
          }}
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Report Selector Rail */}
          <Card className="print:hidden lg:col-span-4">
            <CardHeader className="border-b border-border pb-4">
              <CardTitle>Generated Reports ({reports.length})</CardTitle>
              <CardDescription>Select a report to view or print</CardDescription>
            </CardHeader>
            <CardContent className="max-h-[680px] space-y-2 overflow-y-auto pt-4">
              {reports.map((report) => {
                const active = selectedReport?.id === report.id;
                const repDetails = parseReportDetails(report);
                return (
                  <button
                    key={report.id}
                    type="button"
                    onClick={() => setSelectedId(report.id)}
                    className={cn(
                      "w-full rounded-md border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active
                        ? "border-primary bg-primary/5"
                        : "border-border bg-card hover:bg-muted/40"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      {repDetails.severity ? (
                        <StatusBadge status={repDetails.severity} />
                      ) : (
                        <StatusBadge status={report.status} />
                      )}
                      {repDetails.totalMassKg !== null && (
                        <span className="font-mono text-xs font-semibold text-foreground tabular-nums">
                          {repDetails.totalMassKg.toFixed(1)} kg
                        </span>
                      )}
                    </div>
                    <div className="mt-1.5 text-sm font-semibold text-foreground">
                      {report.title}
                    </div>
                    <div className="mt-1 font-mono text-xs text-muted-foreground tabular-nums">
                      {formatDateTime(report.generated_at ?? report.created_at)}
                    </div>
                  </button>
                );
              })}
            </CardContent>
          </Card>

          {/* Report Document View */}
          {selectedReport && (
            <div className="space-y-6 lg:col-span-8">
              <Card>
                <CardHeader className="border-b border-border pb-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <span className="font-semibold text-primary">
                          {organizationName || "Municipal Road Maintenance"}
                        </span>
                        {defaultInspectorName && (
                          <span>· Inspector: {defaultInspectorName}</span>
                        )}
                      </div>
                      <CardTitle className="mt-1.5 font-heading text-xl">
                        {selectedReport.title}
                      </CardTitle>
                      <CardDescription className="mt-1 flex flex-wrap items-center gap-2">
                        <span>
                          Generated{" "}
                          {formatDateTime(
                            selectedReport.generated_at ?? selectedReport.created_at
                          )}
                        </span>
                        {details.severity && <StatusBadge status={details.severity} />}
                        {details.measurements && (
                          <>
                            <StatusBadge status={details.measurements.verification_status} />
                            <StatusBadge status={details.measurements.calibration_status} />
                          </>
                        )}
                        {details.damageType && (
                          <Badge variant="outline" className="capitalize text-[11px]">
                            {details.damageType.replace(/_/g, " ")}
                          </Badge>
                        )}
                        {details.measurementConfidence != null && (
                          <Badge variant="outline" className="font-mono text-[11px] tabular-nums">
                            Dim. confidence: {Math.round(details.measurementConfidence * 100)}%
                          </Badge>
                        )}
                        {details.totalPotholes > 1 && (
                          <Badge variant="outline" className="font-mono text-[11px] tabular-nums">
                            {details.totalPotholes} potholes analyzed
                          </Badge>
                        )}
                      </CardDescription>
                    </div>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      className="print:hidden"
                      onClick={handlePrintPdf}
                    >
                      <Printer className="size-4" aria-hidden="true" />
                      Print / Save PDF
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="space-y-6 pt-5">
                  {details.measurements &&
                    (details.measurements.verification_status !== "physically_verified" ||
                      details.warnings.length > 0) && (
                      <Alert variant="warning">
                        <AlertTriangle className="size-4" />
                        <AlertTitle>Approximate / Uncalibrated Measurements</AlertTitle>
                        <AlertDescription>
                          {details.warnings.length > 0 ? (
                            <ul className="list-disc space-y-1 pl-4">
                              {details.warnings.map((warning, idx) => (
                                <li key={idx}>{warning}</li>
                              ))}
                            </ul>
                          ) : (
                            "These dimensions are visual estimates without field calibration and should be verified on-site before dispatching bulk repair materials."
                          )}
                        </AlertDescription>
                      </Alert>
                    )}

                  {details.recommendedMethod && (
                    <div className="rounded-md border border-border bg-raised/20 px-4 py-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="text-muted-foreground">
                            Recommended Repair Method:{" "}
                          </span>
                          <strong className="text-foreground">
                            {details.recommendedMethod}
                          </strong>
                        </div>
                        {details.measurements?.calibration_reference && (
                          <span className="font-mono text-[11px] text-muted-foreground">
                            Ref: {details.measurements.calibration_reference}
                          </span>
                        )}
                      </div>
                      {details.recommendationReasons.length > 0 && (
                        <ul className="mt-2 list-disc space-y-0.5 pl-4 text-muted-foreground">
                          {details.recommendationReasons.map((reason, idx) => (
                            <li key={idx}>{reason}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}

                  {/* Pothole Photo + Condition Overview */}
                  <div className="grid grid-cols-1 gap-5 md:grid-cols-12">
                    <div className="md:col-span-5">
                      {details.imageUrl || details.annotatedImageUrl ? (
                        <DefectDetectionOverlay
                          originalImageUrl={details.imageUrl}
                          annotatedImageUrl={details.annotatedImageUrl}
                          detections={details.yoloDetections}
                          alt={details.roadName || selectedReport.title}
                          compact
                        />
                      ) : (
                        <div className="flex h-56 flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/10 text-xs text-muted-foreground">
                          <Camera className="mb-2 size-6" />
                          No pothole photo attached
                        </div>
                      )}
                    </div>

                    <div className="space-y-3 md:col-span-7">
                      <div>
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Assessment Summary
                        </h3>
                        <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-foreground">
                          {selectedReport.summary_markdown ||
                            "No summary recorded for this report."}
                        </p>
                      </div>

                      <div className="grid grid-cols-2 gap-3 pt-1">
                        <div className="rounded-md border border-border bg-raised/30 p-3">
                          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                            <CheckCircle2 className="size-3.5 text-primary" />
                            <span>Total Material Needed</span>
                          </div>
                          <div className="mt-1 font-mono text-lg font-bold tabular-nums text-foreground">
                            {details.totalMassKg !== null
                              ? `${details.totalMassKg.toFixed(2)} kg`
                              : "—"}
                          </div>
                        </div>

                        <div className="rounded-md border border-border bg-raised/30 p-3">
                          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                            <Layers className="size-3.5 text-primary" />
                            <span>Estimated Cost</span>
                          </div>
                          <div className="mt-1 font-mono text-lg font-bold tabular-nums text-foreground">
                            {details.totalCost !== null
                              ? formatCurrency(details.totalCost, details.currency)
                              : "—"}
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* AI-Analyzed Measurements */}
                  <div>
                    <h3 className="mb-2.5 flex items-center justify-between gap-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      <span className="flex items-center gap-1.5">
                        <Ruler className="size-3.5" aria-hidden="true" />
                        <span>
                          {details.measurements?.verification_status === "physically_verified"
                            ? "Physically Verified Measurements"
                            : "Estimated Dimensions (Uncalibrated)"}
                        </span>
                      </span>
                      {details.measurements && (
                        <span className="font-mono lowercase">
                          {details.measurements.shape_mode.replace(/_/g, " ")}
                        </span>
                      )}
                    </h3>
                    {details.measurements ? (
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Length</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {details.measurements.length_m.toFixed(2)} m
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Width</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {details.measurements.width_m.toFixed(2)} m
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Depth</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {Math.round(details.measurements.depth_m * 1000)} mm
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Surface Area</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {details.measurements.surface_area_m2.toFixed(3)} m²
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Volume</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {details.measurements.volume_m3.toFixed(4)} m³
                          </div>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        No dimensional measurements stored in this report.
                      </p>
                    )}
                  </div>

                  {/* Materials Needed Table */}
                  <div>
                    <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      <Package className="size-3.5" aria-hidden="true" />
                      <span>Materials Required for Repair</span>
                    </h3>
                    {details.materials.length > 0 ? (
                      <div className="overflow-x-auto rounded-md border border-border">
                        <Table>
                          <TableHeader>
                            <TableRow className="bg-muted/40">
                              <TableHead>Material &amp; Formula</TableHead>
                              <TableHead>Purpose</TableHead>
                              <TableHead>Density / Rate</TableHead>
                              <TableHead className="text-right">Allowance</TableHead>
                              <TableHead className="text-right">Quantity (kg)</TableHead>
                              <TableHead className="text-right">Cost</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {details.materials.map((item, idx) => (
                              <TableRow key={`${item.material_code}-${idx}`}>
                                <TableCell className="align-top text-sm">
                                  <div className="font-medium text-foreground">
                                    {item.material_name}
                                  </div>
                                  {item.formula && (
                                    <div className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                                      {item.formula}
                                    </div>
                                  )}
                                  {item.suitability_reason && (
                                    <div className="mt-0.5 text-[11px] text-muted-foreground">
                                      {item.suitability_reason}
                                    </div>
                                  )}
                                </TableCell>
                                <TableCell className="align-top text-xs text-muted-foreground">
                                  {item.role === "primary_fill"
                                    ? "Primary Patch Mix"
                                    : item.role === "base_layer"
                                      ? "Base Layer Course"
                                      : "Edge Bonding Coat"}
                                </TableCell>
                                <TableCell className="align-top font-mono text-xs text-muted-foreground">
                                  {item.calculation_basis === "treated_surface_area" &&
                                  item.application_rate_kg_m2
                                    ? `${item.application_rate_kg_m2.toFixed(2)} kg/m²`
                                    : `${item.compacted_density_kg_m3} kg/m³`}
                                </TableCell>
                                <TableCell className="align-top text-right font-mono text-xs tabular-nums">
                                  {item.applicable_allowance_factor.toFixed(2)}×
                                </TableCell>
                                <TableCell className="align-top text-right font-mono text-sm font-semibold tabular-nums">
                                  {item.mass_kg.toFixed(2)} kg
                                </TableCell>
                                <TableCell className="align-top text-right font-mono text-xs tabular-nums">
                                  {item.price_available === false ? (
                                    <span className="text-muted-foreground">Unavailable</span>
                                  ) : item.price_per_kg > 0 || item.estimated_cost > 0 ? (
                                    <>
                                      <div>
                                        {formatCurrency(
                                          item.estimated_cost,
                                          item.currency || details.currency
                                        )}
                                      </div>
                                      <div className="text-[10px] text-muted-foreground">
                                        {item.is_indicative_price === false
                                          ? "Verified rate"
                                          : "Indicative"}
                                      </div>
                                    </>
                                  ) : (
                                    <span className="text-muted-foreground">Unavailable</span>
                                  )}
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        No repair material breakdown saved for this report yet.
                      </p>
                    )}
                  </div>

                  {/* Per-Pothole Breakdown (when multiple defects detected) */}
                  {details.potholeBreakdown.length > 1 && (
                    <div>
                      <div className="mb-2 flex items-center justify-between">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Per-Pothole Breakdown ({details.potholeBreakdown.length} analyzed)
                        </h3>
                        <span className="font-mono text-[11px] text-muted-foreground">
                          scaled relative to primary defect
                        </span>
                      </div>
                      <div className="overflow-x-auto rounded-md border border-border">
                        <Table>
                          <TableHeader>
                            <TableRow>
                              <TableHead>#</TableHead>
                              <TableHead>Severity</TableHead>
                              <TableHead className="text-right">L × W × D</TableHead>
                              <TableHead className="text-right">Area (m²)</TableHead>
                              <TableHead className="text-right">Volume (m³)</TableHead>
                              <TableHead className="text-right">Mass (kg)</TableHead>
                              <TableHead className="text-right">Cost</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {details.potholeBreakdown.map((item) => (
                              <TableRow key={item.pothole_id}>
                                <TableCell className="font-mono text-xs font-medium tabular-nums">
                                  #{item.index}{" "}
                                  {item.confidence_score != null && (
                                    <span className="text-muted-foreground">
                                      ({Math.round(item.confidence_score * 100)}%)
                                    </span>
                                  )}
                                </TableCell>
                                <TableCell>
                                  <StatusBadge status={item.severity} />
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.length_m.toFixed(2)} × {item.width_m.toFixed(2)} m ·{" "}
                                  {Math.round(item.depth_m * 1000)} mm
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.surface_area_m2.toFixed(3)}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.volume_m3.toFixed(4)}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs font-semibold tabular-nums">
                                  {item.total_mass_kg.toFixed(2)} kg
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {formatCurrency(item.estimated_cost, item.currency)}
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    </div>
                  )}

                  {/* Engineering Assumptions & Excluded Materials */}
                  {(details.assumptions.length > 0 ||
                    details.excludedMaterials.length > 0) && (
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                      {details.assumptions.length > 0 && (
                        <div className="rounded-md border border-border bg-card p-3.5 text-xs">
                          <div className="font-semibold text-foreground">
                            Calculation Assumptions
                          </div>
                          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-muted-foreground">
                            {details.assumptions.map((assumption, idx) => (
                              <li key={idx}>{assumption}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {details.excludedMaterials.length > 0 && (
                        <div className="rounded-md border border-border bg-card p-3.5 text-xs">
                          <div className="font-semibold text-foreground">
                            Excluded Materials
                          </div>
                          <ul className="mt-1.5 space-y-1 text-muted-foreground">
                            {details.excludedMaterials.map((ex, idx) => (
                              <li key={`${ex.material_code}-${idx}`}>
                                <span className="font-mono text-foreground">
                                  {ex.material_code}
                                </span>
                                : {ex.reason}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Repair Guidance & Notes */}
                  {selectedReport.ai_narrative && (
                    <div>
                      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Repair Guidance &amp; Material Notes
                      </h3>
                      <div className="whitespace-pre-wrap rounded-md border border-border bg-raised/20 p-4 text-sm leading-relaxed text-foreground">
                        {selectedReport.ai_narrative}
                      </div>
                    </div>
                  )}

                  {/* Referenced Company Repair Guidelines */}
                  {details.ragCitations.length > 0 && (
                    <div className="rounded-md border border-border bg-card p-3.5 text-xs">
                      <div className="flex items-center gap-1.5 font-semibold text-foreground">
                        <BookOpen className="size-3.5 text-primary" />
                        <span>Applied Company Guidelines</span>
                      </div>
                      <ul className="mt-2 space-y-1 text-muted-foreground">
                        {details.ragCitations.map((cit, idx) => (
                          <li key={`${cit.document_id}-${idx}`}>
                            <strong className="text-foreground">
                              {cit.document_title}:
                            </strong>{" "}
                            {cit.content.slice(0, 180)}
                            {cit.content.length > 180 ? "…" : ""}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* Print Preview Dialog */}
      {selectedReport && (
        <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
          <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-[760px]">
            <DialogHeader>
              <DialogTitle>Print Preview — {selectedReport.title}</DialogTitle>
              <DialogDescription>
                {organizationName || "Municipal Road Maintenance"} · Generated{" "}
                {formatDateTime(
                  selectedReport.generated_at ?? selectedReport.created_at
                )}
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 rounded-md border border-border bg-card p-6 text-sm">
              {resolvedImageUrl && (
                /* eslint-disable-next-line @next/next/no-img-element */
                <img
                  src={resolvedImageUrl}
                  alt={selectedReport.title}
                  className="max-h-64 w-full rounded-md border border-border bg-muted/20 object-contain"
                />
              )}

              {details.measurements &&
                details.measurements.verification_status !== "physically_verified" && (
                  <Alert variant="warning">
                    <AlertTriangle className="size-4" />
                    <AlertTitle>Estimated Uncalibrated Measurements</AlertTitle>
                    <AlertDescription>
                      {details.warnings.length > 0 ? (
                        <ul className="list-disc space-y-1 pl-4">
                          {details.warnings.map((warning, idx) => (
                            <li key={idx}>{warning}</li>
                          ))}
                        </ul>
                      ) : (
                        "Dimensions are approximate visual estimates and should be verified on-site before dispatch."
                      )}
                    </AlertDescription>
                  </Alert>
                )}

              {details.recommendedMethod && (
                <div className="rounded-md border border-border bg-muted/20 px-3 py-2 text-xs">
                  <span className="text-muted-foreground">Recommended Method: </span>
                  <strong className="text-foreground">{details.recommendedMethod}</strong>
                </div>
              )}

              <p className="whitespace-pre-wrap leading-relaxed text-foreground">
                {selectedReport.summary_markdown}
              </p>

              {details.measurements && (
                <div className="grid grid-cols-5 gap-2 rounded-md border border-border bg-muted/20 p-3 text-xs">
                  <div>
                    <span className="block text-muted-foreground">Length</span>
                    <span className="font-mono font-semibold">
                      {details.measurements.length_m.toFixed(2)} m
                    </span>
                  </div>
                  <div>
                    <span className="block text-muted-foreground">Width</span>
                    <span className="font-mono font-semibold">
                      {details.measurements.width_m.toFixed(2)} m
                    </span>
                  </div>
                  <div>
                    <span className="block text-muted-foreground">Depth</span>
                    <span className="font-mono font-semibold">
                      {Math.round(details.measurements.depth_m * 1000)} mm
                    </span>
                  </div>
                  <div>
                    <span className="block text-muted-foreground">Area</span>
                    <span className="font-mono font-semibold">
                      {details.measurements.surface_area_m2.toFixed(3)} m²
                    </span>
                  </div>
                  <div>
                    <span className="block text-muted-foreground">Volume</span>
                    <span className="font-mono font-semibold">
                      {details.measurements.volume_m3.toFixed(4)} m³
                    </span>
                  </div>
                </div>
              )}

              {details.materials.length > 0 && (
                <div className="overflow-x-auto rounded-md border border-border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Material</TableHead>
                        <TableHead>Density / Rate</TableHead>
                        <TableHead className="text-right">Allowance</TableHead>
                        <TableHead className="text-right">Quantity (kg)</TableHead>
                        <TableHead className="text-right">Cost</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {details.materials.map((item, idx) => (
                        <TableRow key={`${item.material_code}-${idx}`}>
                          <TableCell>
                            <div className="font-medium">{item.material_name}</div>
                            {item.formula && (
                              <div className="font-mono text-[11px] text-muted-foreground">
                                {item.formula}
                              </div>
                            )}
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted-foreground">
                            {item.calculation_basis === "treated_surface_area" &&
                            item.application_rate_kg_m2
                              ? `${item.application_rate_kg_m2.toFixed(2)} kg/m²`
                              : `${item.compacted_density_kg_m3} kg/m³`}
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {item.applicable_allowance_factor.toFixed(2)}×
                          </TableCell>
                          <TableCell className="text-right font-mono font-semibold">
                            {item.mass_kg.toFixed(2)} kg
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {item.price_available === false
                              ? "Unavailable"
                              : `${formatCurrency(item.estimated_cost, item.currency)}${item.is_indicative_price !== false ? " (Indicative)" : ""}`}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}

              {details.potholeBreakdown.length > 1 && (
                <div className="overflow-x-auto rounded-md border border-border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Defect #</TableHead>
                        <TableHead>Severity</TableHead>
                        <TableHead className="text-right">L × W × D</TableHead>
                        <TableHead className="text-right">Volume (m³)</TableHead>
                        <TableHead className="text-right">Mass (kg)</TableHead>
                        <TableHead className="text-right">Cost</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {details.potholeBreakdown.map((item) => (
                        <TableRow key={item.pothole_id}>
                          <TableCell className="font-mono text-xs font-medium">
                            #{item.index}
                          </TableCell>
                          <TableCell className="capitalize text-xs">{item.severity}</TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {item.length_m.toFixed(2)} × {item.width_m.toFixed(2)} m ·{" "}
                            {Math.round(item.depth_m * 1000)} mm
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {item.volume_m3.toFixed(4)}
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs font-semibold">
                            {item.total_mass_kg.toFixed(2)} kg
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {formatCurrency(item.estimated_cost, item.currency)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}

              {details.assumptions.length > 0 && (
                <div className="rounded-md border border-border bg-muted/10 p-3 text-xs text-muted-foreground">
                  <strong className="text-foreground">Assumptions: </strong>
                  {details.assumptions.join(" ")}
                </div>
              )}
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setPreviewOpen(false)}
              >
                Close
              </Button>
              <Button type="button" variant="primary" onClick={handlePrintPdf}>
                <Printer className="size-4" aria-hidden="true" />
                Print / Save PDF
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </motion.div>
  );
}
