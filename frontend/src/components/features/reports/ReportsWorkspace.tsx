"use client";

import * as React from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  CheckCircle2,
  ClipboardCheck,
  DollarSign,
  Download,
  FileSpreadsheet,
  FileText,
  Layers,
  Plus,
  Printer,
  RefreshCw,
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
  useCreateReportMutation,
  useInspectionsQuery,
  useProjectsQuery,
  useReportsQuery,
} from "@/lib/api/endpoints";
import type { ReportRecord } from "@/lib/api/types";
import { cn, formatCurrency, formatDateTime } from "@/lib/utils";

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

function readNumericTotal(
  totals: Record<string, unknown> | null,
  keys: string[]
): number | null {
  if (!totals) return null;
  for (const key of keys) {
    const val = totals[key];
    if (typeof val === "number" && Number.isFinite(val)) {
      return val;
    }
    if (typeof val === "string" && val.trim() !== "" && !Number.isNaN(Number(val))) {
      return Number(val);
    }
  }
  return null;
}

interface ReportLineItem {
  id: string;
  material: string;
  potholeCount: number;
  volumeM3: number;
  massKg: number;
  estimatedCostUsd: number;
}

function extractLineItems(totals: Record<string, unknown> | null): ReportLineItem[] {
  if (!totals) return [];
  const raw = totals.line_items ?? totals.lineItems ?? totals.materials;
  if (!Array.isArray(raw)) return [];
  return raw
    .filter((item): item is Record<string, unknown> => Boolean(item && typeof item === "object"))
    .map((item, idx) => ({
      id: String(item.id ?? `item-${idx + 1}`),
      material: String(item.material ?? item.material_name ?? "Unspecified Material"),
      potholeCount: Number(item.potholeCount ?? item.pothole_count ?? 0) || 0,
      volumeM3: Number(item.volumeM3 ?? item.volume_m3 ?? 0) || 0,
      massKg: Number(item.massKg ?? item.mass_kg ?? 0) || 0,
      estimatedCostUsd: Number(item.estimatedCostUsd ?? item.estimated_cost_usd ?? 0) || 0,
    }));
}

export function ReportsWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const [selectedId, setSelectedId] = React.useState<string>("");
  const [previewOpen, setPreviewOpen] = React.useState(false);
  const [createOpen, setCreateOpen] = React.useState(false);

  // Create Report Form
  const [formTitle, setFormTitle] = React.useState("");
  const [formType, setFormType] = React.useState("inspection_summary");
  const [formProjectId, setFormProjectId] = React.useState<string>("none");
  const [formInspectionId, setFormInspectionId] = React.useState<string>("none");
  const [formSummary, setFormSummary] = React.useState("");

  const reportsQuery = useReportsQuery(1, 50);
  const projectsQuery = useProjectsQuery(1, 50);
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 50 });
  const createReportMutation = useCreateReportMutation();

  const reports = reportsQuery.data?.items ?? [];

  const projectsById = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const p of projectsQuery.data?.items ?? []) {
      map.set(p.id, p.name);
    }
    return map;
  }, [projectsQuery.data]);

  const inspectionsById = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const insp of inspectionsQuery.data?.items ?? []) {
      map.set(insp.id, insp.road_name_snapshot || insp.title);
    }
    return map;
  }, [inspectionsQuery.data]);

  const selectedReport: ReportRecord | null = React.useMemo(() => {
    return reports.find((r) => r.id === selectedId) ?? reports[0] ?? null;
  }, [reports, selectedId]);

  const lineItems = React.useMemo(
    () => extractLineItems(selectedReport?.totals_json ?? null),
    [selectedReport]
  );

  const metrics = React.useMemo(() => {
    const totals = selectedReport?.totals_json ?? null;
    const totalPotholes = readNumericTotal(totals, [
      "total_potholes",
      "totalPotholes",
      "pothole_count",
    ]);
    const totalVolumeM3 = readNumericTotal(totals, [
      "total_volume_m3",
      "totalVolumeM3",
      "volume_m3",
    ]);
    const totalMassKg = readNumericTotal(totals, [
      "total_mass_kg",
      "totalMassKg",
      "mass_kg",
    ]);
    const totalCostUsd = readNumericTotal(totals, [
      "total_cost_usd",
      "totalCostUsd",
      "estimated_cost_usd",
    ]);
    return { totalPotholes, totalVolumeM3, totalMassKg, totalCostUsd };
  }, [selectedReport]);

  const handleCreateReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formTitle.trim()) {
      toast.error("Please enter a report title");
      return;
    }

    try {
      const created = await createReportMutation.mutateAsync({
        title: formTitle.trim(),
        report_type: formType,
        project_id: formProjectId !== "none" ? formProjectId : null,
        inspection_id: formInspectionId !== "none" ? formInspectionId : null,
        summary_markdown: formSummary.trim() || null,
        status: "draft",
      });
      toast.success("Inspection report created", { description: `ID: ${created.id}` });
      setSelectedId(created.id);
      setFormTitle("");
      setFormSummary("");
      setFormProjectId("none");
      setFormInspectionId("none");
      setCreateOpen(false);
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not create report.";
      toast.error("Failed to create report", { description: msg });
    }
  };

  const handleExportCsv = () => {
    if (!selectedReport) return;

    const projectName = selectedReport.project_id
      ? projectsById.get(selectedReport.project_id) ?? selectedReport.project_id
      : "Unassigned";
    const inspectionName = selectedReport.inspection_id
      ? inspectionsById.get(selectedReport.inspection_id) ?? selectedReport.inspection_id
      : "Unassigned";

    const lines: string[] = [
      [
        "Report ID",
        "Title",
        "Type",
        "Status",
        "Project",
        "Inspection",
        "Generated At",
        "Total Potholes",
        "Total Volume (m3)",
        "Total Mass (kg)",
        "Estimated Cost (USD)",
      ]
        .map(escapeCsvCell)
        .join(","),
      [
        selectedReport.id,
        selectedReport.title,
        selectedReport.report_type,
        selectedReport.status,
        projectName,
        inspectionName,
        selectedReport.generated_at ?? selectedReport.created_at,
        metrics.totalPotholes ?? "",
        metrics.totalVolumeM3 ?? "",
        metrics.totalMassKg ?? "",
        metrics.totalCostUsd ?? "",
      ]
        .map(escapeCsvCell)
        .join(","),
    ];

    if (lineItems.length > 0) {
      lines.push("");
      lines.push(
        ["Line Item ID", "Material", "Pothole Count", "Volume (m3)", "Mass (kg)", "Estimated Cost (USD)"]
          .map(escapeCsvCell)
          .join(",")
      );
      for (const item of lineItems) {
        lines.push(
          [
            item.id,
            item.material,
            item.potholeCount,
            item.volumeM3.toFixed(4),
            item.massKg.toFixed(2),
            item.estimatedCostUsd.toFixed(2),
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
    toast.success("CSV export downloaded", {
      description: `roadsight-report-${selectedReport.id.slice(0, 8)}.csv`,
    });
  };

  const handleExportJson = () => {
    if (!selectedReport) return;
    const payload = {
      exportedAt: new Date().toISOString(),
      report: selectedReport,
    };
    downloadBlob(
      JSON.stringify(payload, null, 2),
      `roadsight-report-${selectedReport.id.slice(0, 8)}.json`,
      "application/json"
    );
    toast.success("JSON report payload downloaded");
  };

  const handlePrintPdf = () => {
    toast.info("Opening browser Print / Save as PDF dialog...");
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
        eyebrow="Engineering Deliverables"
        title="Inspection Reports"
        description="Structured road condition reports stored in PostgreSQL with CSV, JSON, and print-ready PDF exports."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void reportsQuery.refetch()}
              disabled={reportsQuery.isFetching}
            >
              <RefreshCw
                className={cn(
                  "size-4",
                  reportsQuery.isFetching && "animate-spin"
                )}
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
                  <FileText className="size-4" />
                  Print Preview
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportCsv}
                >
                  <FileSpreadsheet className="size-4" />
                  Export CSV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportJson}
                >
                  <Download className="size-4" />
                  Export JSON
                </Button>
              </>
            )}
            <Dialog open={createOpen} onOpenChange={setCreateOpen}>
              <DialogTrigger asChild>
                <Button type="button" variant="primary" size="sm">
                  <Plus className="size-4" />
                  Create Report
                </Button>
              </DialogTrigger>
              <DialogContent className="sm:max-w-[520px]">
                <DialogHeader>
                  <DialogTitle>Create Inspection Report</DialogTitle>
                  <DialogDescription>
                    Persist a new engineering report record linked to a project or field inspection.
                  </DialogDescription>
                </DialogHeader>
                <form onSubmit={handleCreateReport} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-title">Report Title</Label>
                    <Input
                      id="rep-title"
                      required
                      placeholder="Q4 Arterial Pothole & Patching Schedule"
                      value={formTitle}
                      onChange={(e) => setFormTitle(e.target.value)}
                    />
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="rep-type">Report Type</Label>
                      <Select value={formType} onValueChange={setFormType}>
                        <SelectTrigger id="rep-type">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="inspection_summary">Inspection Summary</SelectItem>
                          <SelectItem value="material_schedule">Material Schedule</SelectItem>
                          <SelectItem value="corridor_audit">Corridor Audit</SelectItem>
                          <SelectItem value="cost_estimate">Cost Estimate</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div className="space-y-1.5">
                      <Label htmlFor="rep-project">Project (optional)</Label>
                      <Select value={formProjectId} onValueChange={setFormProjectId}>
                        <SelectTrigger id="rep-project">
                          <SelectValue placeholder="None" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="none">Unassigned</SelectItem>
                          {(projectsQuery.data?.items ?? []).map((proj) => (
                            <SelectItem key={proj.id} value={proj.id}>
                              {proj.name}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="rep-inspection">Linked Inspection (optional)</Label>
                    <Select value={formInspectionId} onValueChange={setFormInspectionId}>
                      <SelectTrigger id="rep-inspection">
                        <SelectValue placeholder="None" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="none">None</SelectItem>
                        {(inspectionsQuery.data?.items ?? []).map((insp) => (
                          <SelectItem key={insp.id} value={insp.id}>
                            {insp.title}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="rep-summary">Executive Summary / Notes</Label>
                    <Textarea
                      id="rep-summary"
                      rows={4}
                      placeholder="Summarize inspected chainage, field verification status, and recommended asphalt patching scope."
                      value={formSummary}
                      onChange={(e) => setFormSummary(e.target.value)}
                    />
                  </div>

                  <DialogFooter>
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={createReportMutation.isPending}
                    >
                      {createReportMutation.isPending ? "Creating..." : "Save Report"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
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
          title="No reports recorded"
          description="No inspection reports exist in the database yet. Create a new engineering report to export CSV, JSON, or print-ready PDF deliverables."
          action={
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={() => setCreateOpen(true)}
            >
              <Plus className="size-4" />
              Create First Report
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Report Selector List */}
          <Card className="lg:col-span-4">
            <CardHeader className="border-b border-border pb-4">
              <CardTitle>Report Registry ({reports.length})</CardTitle>
              <CardDescription>Select a stored report to inspect and export</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 pt-4">
              {reports.map((report) => {
                const active = selectedReport?.id === report.id;
                const projectName = report.project_id
                  ? projectsById.get(report.project_id)
                  : undefined;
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
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-primary">
                        {report.id.slice(0, 8)}
                      </span>
                      <StatusBadge status={report.status} />
                    </div>
                    <div className="mt-1.5 text-sm font-semibold text-foreground">
                      {report.title}
                    </div>
                    <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                      <span>{projectName ?? report.report_type.replace(/_/g, " ")}</span>
                      <span className="font-mono tabular-nums">
                        {formatDateTime(report.generated_at ?? report.created_at)}
                      </span>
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
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline" className="font-mono text-[11px]">
                          {selectedReport.id}
                        </Badge>
                        <StatusBadge status={selectedReport.status} />
                        <Badge variant="secondary" className="text-[11px] capitalize">
                          {selectedReport.report_type.replace(/_/g, " ")}
                        </Badge>
                      </div>
                      <CardTitle className="mt-2 font-heading text-xl">
                        {selectedReport.title}
                      </CardTitle>
                      <CardDescription className="mt-1">
                        Created {formatDateTime(selectedReport.created_at)}
                        {selectedReport.project_id &&
                          ` · Project: ${projectsById.get(selectedReport.project_id) ?? selectedReport.project_id}`}
                        {selectedReport.inspection_id &&
                          ` · Inspection: ${inspectionsById.get(selectedReport.inspection_id) ?? selectedReport.inspection_id}`}
                      </CardDescription>
                    </div>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={handlePrintPdf}
                    >
                      <Printer className="size-4" />
                      Print / Save PDF
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="space-y-6 pt-5">
                  {/* Summary Metrics (only populated when stored in totals_json) */}
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-md border border-border bg-muted/20 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <ClipboardCheck className="size-3.5 text-primary" />
                        Potholes Logged
                      </div>
                      <div className="mt-1 font-mono text-lg font-bold tabular-nums">
                        {metrics.totalPotholes !== null ? metrics.totalPotholes : "—"}
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-muted/20 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <Layers className="size-3.5 text-accent-foreground" />
                        Total Volume
                      </div>
                      <div className="mt-1 font-mono text-lg font-bold tabular-nums">
                        {metrics.totalVolumeM3 !== null
                          ? `${metrics.totalVolumeM3.toFixed(3)} m³`
                          : "—"}
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-muted/20 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <CheckCircle2 className="size-3.5 text-primary" />
                        Material Mass
                      </div>
                      <div className="mt-1 font-mono text-lg font-bold tabular-nums">
                        {metrics.totalMassKg !== null
                          ? `${metrics.totalMassKg.toLocaleString("en-US", {
                              maximumFractionDigits: 1,
                            })} kg`
                          : "—"}
                      </div>
                    </div>
                    <div className="rounded-md border border-border bg-muted/20 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <DollarSign className="size-3.5 text-success" />
                        Material Cost
                      </div>
                      <div className="mt-1 font-mono text-lg font-bold tabular-nums">
                        {metrics.totalCostUsd !== null
                          ? formatCurrency(metrics.totalCostUsd)
                          : "—"}
                      </div>
                    </div>
                  </div>

                  {/* Executive Summary */}
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      Executive Summary
                    </h3>
                    <div className="mt-2 whitespace-pre-wrap rounded-md border border-border bg-card p-4 text-sm leading-relaxed text-foreground">
                      {selectedReport.summary_markdown ||
                        "No executive summary text recorded for this report."}
                    </div>
                  </div>

                  {/* AI Narrative (if generated) */}
                  {selectedReport.ai_narrative && (
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        AI Engineering Narrative
                      </h3>
                      <div className="mt-2 whitespace-pre-wrap rounded-md border border-border bg-muted/20 p-4 text-sm leading-relaxed text-foreground">
                        {selectedReport.ai_narrative}
                      </div>
                    </div>
                  )}

                  {/* Line Item Breakdown if present in totals_json */}
                  <div>
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      Material & Repair Breakdown
                    </h3>
                    {lineItems.length > 0 ? (
                      <div className="overflow-x-auto rounded-md border border-border">
                        <Table>
                          <TableHeader>
                            <TableRow className="bg-muted/40">
                              <TableHead>Material</TableHead>
                              <TableHead className="text-right">Potholes</TableHead>
                              <TableHead className="text-right">Volume (m³)</TableHead>
                              <TableHead className="text-right">Mass (kg)</TableHead>
                              <TableHead className="text-right">Cost</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {lineItems.map((item) => (
                              <TableRow key={item.id}>
                                <TableCell className="text-sm font-medium">
                                  {item.material}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.potholeCount}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.volumeM3.toFixed(4)}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {item.massKg.toFixed(1)}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs font-semibold tabular-nums">
                                  {formatCurrency(item.estimatedCostUsd)}
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    ) : (
                      <div className="rounded-md border border-dashed border-border p-4 text-xs text-muted-foreground">
                        No structured material line items stored in this report&apos;s{" "}
                        <span className="font-mono">totals_json</span> payload yet. Run
                        calculations in Material Estimates or populate line items from an
                        inspection workflow.
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* Print Preview Modal */}
      {selectedReport && (
        <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
          <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-[740px]">
            <DialogHeader>
              <DialogTitle>Print Preview — {selectedReport.title}</DialogTitle>
              <DialogDescription>
                Report {selectedReport.id} · Generated{" "}
                {formatDateTime(selectedReport.generated_at ?? selectedReport.created_at)}
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 rounded-md border border-border bg-card p-6 text-sm">
              <div className="flex items-start justify-between border-b border-border pb-4">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-primary">
                    RoadSight AI Engineering Report
                  </div>
                  <h2 className="mt-1 font-heading text-lg font-bold">
                    {selectedReport.title}
                  </h2>
                </div>
                <StatusBadge status={selectedReport.status} />
              </div>

              <p className="whitespace-pre-wrap leading-relaxed text-foreground">
                {selectedReport.summary_markdown ||
                  "No executive summary text recorded for this report."}
              </p>

              {selectedReport.ai_narrative && (
                <div className="rounded-md bg-muted/30 p-3 text-xs leading-relaxed text-muted-foreground">
                  {selectedReport.ai_narrative}
                </div>
              )}

              {lineItems.length > 0 && (
                <div className="overflow-x-auto rounded-md border border-border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Material</TableHead>
                        <TableHead className="text-right">Count</TableHead>
                        <TableHead className="text-right">Mass (kg)</TableHead>
                        <TableHead className="text-right">Cost</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {lineItems.map((item) => (
                        <TableRow key={item.id}>
                          <TableCell>{item.material}</TableCell>
                          <TableCell className="text-right font-mono">
                            {item.potholeCount}
                          </TableCell>
                          <TableCell className="text-right font-mono">
                            {item.massKg.toFixed(1)}
                          </TableCell>
                          <TableCell className="text-right font-mono">
                            {formatCurrency(item.estimatedCostUsd)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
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
                <Printer className="size-4" />
                Print / Save PDF
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </motion.div>
  );
}
