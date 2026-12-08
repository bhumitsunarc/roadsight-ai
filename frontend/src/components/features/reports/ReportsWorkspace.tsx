"use client";

import * as React from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  Download,
  Eye,
  FileSpreadsheet,
  FileText,
  Printer,
  Search,
} from "lucide-react";
import { toast } from "sonner";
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
import { DEMO_REPORTS, type DemoReportRecord } from "@/lib/demo-data";
import {
  cn,
  downloadCsv,
  downloadJson,
  formatCurrency,
  formatDateTime,
  formatNumber,
} from "@/lib/utils";
import { useAppSelector } from "@/store";

export function ReportsWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const currency = useAppSelector((state) => state.workspace.defaultCurrency);

  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [typeFilter, setTypeFilter] = React.useState("all");
  const [selectedId, setSelectedId] = React.useState<string>(
    DEMO_REPORTS[0]?.id ?? ""
  );
  const [printModalOpen, setPrintModalOpen] = React.useState(false);

  const filteredReports = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return DEMO_REPORTS.filter((r) => {
      if (statusFilter !== "all" && r.status !== statusFilter) return false;
      if (typeFilter !== "all" && r.reportType !== typeFilter) return false;
      if (
        q &&
        !r.id.toLowerCase().includes(q) &&
        !r.title.toLowerCase().includes(q) &&
        !r.corridor.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [search, statusFilter, typeFilter]);

  const selectedReport: DemoReportRecord | null = React.useMemo(() => {
    return (
      filteredReports.find((r) => r.id === selectedId) ??
      filteredReports[0] ??
      null
    );
  }, [filteredReports, selectedId]);

  const handleExportCsv = (report: DemoReportRecord) => {
    downloadCsv(
      `${report.id}-repair-schedule.csv`,
      [
        "Report ID",
        "Report Title",
        "Corridor",
        "Pothole ID",
        "Location",
        "Severity",
        "Dimensions",
        "Volume (m3)",
        "Material (kg)",
        "Estimated Cost (USD)",
      ],
      report.lineItems.map((line) => [
        report.id,
        report.title,
        report.corridor,
        line.potholeId,
        line.location,
        line.severity,
        line.dimensions,
        line.volumeM3,
        line.materialKg,
        line.costUsd,
      ])
    );
    toast.success("Exported Excel-compatible CSV", {
      description: `${report.id}-repair-schedule.csv downloaded.`,
    });
  };

  const handleExportJson = (report: DemoReportRecord) => {
    downloadJson(`${report.id}-summary.json`, report);
    toast.success("Exported report JSON");
  };

  const handlePrint = () => {
    if (typeof window !== "undefined") {
      window.print();
    }
  };

  const resetFilters = () => {
    setSearch("");
    setStatusFilter("all");
    setTypeFilter("all");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  const renderReportDocument = (report: DemoReportRecord) => (
    <div className="space-y-5">
      <div className="flex flex-col gap-2 border-b border-border pb-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-semibold text-primary">
              {report.id}
            </span>
            <StatusBadge status={report.status} />
            <StatusBadge status="demo" label="Demo / Sample Data" showIcon={false} />
          </div>
          <h2 className="mt-1 font-heading text-lg font-semibold text-foreground">
            {report.title}
          </h2>
          <p className="text-xs text-muted-foreground">
            Corridor: {report.corridor} · Generated{" "}
            <span className="font-mono tabular-nums">
              {formatDateTime(report.generatedAt)}
            </span>
          </p>
        </div>
      </div>

      {/* Totals Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
        <div className="rounded-md border border-border bg-muted/30 p-3">
          <span className="block text-[11px] text-muted-foreground">
            Sampled Potholes
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-foreground">
            {report.potholeCount}
          </span>
          <span className="font-mono text-[11px] text-muted-foreground">
            {report.verifiedCount} verified
          </span>
        </div>
        <div className="rounded-md border border-border bg-muted/30 p-3">
          <span className="block text-[11px] text-muted-foreground">
            Total Volume
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-foreground">
            {report.totalVolumeM3.toFixed(4)} m³
          </span>
        </div>
        <div className="rounded-md border border-border bg-muted/30 p-3">
          <span className="block text-[11px] text-muted-foreground">
            Recommended Mix
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-foreground">
            {formatNumber(report.estimatedMassTonnes, 3)} t
          </span>
          <span className="block truncate text-[11px] text-muted-foreground">
            {report.recommendedMaterial}
          </span>
        </div>
        <div className="rounded-md border border-border bg-muted/30 p-3">
          <span className="block text-[11px] text-muted-foreground">
            Estimated Cost
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-foreground">
            {formatCurrency(report.estimatedCostUsd, currency)}
          </span>
        </div>
      </div>

      {/* Executive Summary */}
      <div className="rounded-lg border border-border bg-muted/20 p-3.5 text-xs leading-relaxed text-foreground">
        <span className="block font-heading text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
          Executive Engineering Summary
        </span>
        <p className="mt-1.5">{report.summaryMarkdown}</p>
      </div>

      {/* Line Items Table */}
      <div className="space-y-2">
        <h3 className="font-heading text-xs font-semibold text-foreground">
          Itemized Repair Schedule ({report.lineItems.length} locations)
        </h3>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Pothole ID</TableHead>
              <TableHead>Location</TableHead>
              <TableHead>Severity</TableHead>
              <TableHead>Dimensions</TableHead>
              <TableHead className="text-right">Vol (m³)</TableHead>
              <TableHead className="text-right">Mass (kg)</TableHead>
              <TableHead className="text-right">Est. Cost</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {report.lineItems.map((line) => (
              <TableRow key={line.potholeId}>
                <TableCell className="font-mono text-xs font-semibold whitespace-nowrap">
                  {line.potholeId}
                </TableCell>
                <TableCell className="max-w-[180px] truncate">
                  {line.location}
                </TableCell>
                <TableCell>
                  <StatusBadge status={line.severity} />
                </TableCell>
                <TableCell className="font-mono text-xs tabular-nums whitespace-nowrap">
                  {line.dimensions}
                </TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {line.volumeM3.toFixed(4)}
                </TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {line.materialKg.toFixed(1)}
                </TableCell>
                <TableCell className="text-right font-mono font-semibold tabular-nums">
                  {formatCurrency(line.costUsd, currency)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );

  return (
    <motion.div {...motionProps} className="space-y-6">
      <div className="print:hidden space-y-6">
        <PageHeader
          title="Inspection & Repair Reports"
          description="Corridor repair briefs, itemized pothole/material rollups, print-ready PDF views, and Excel-compatible CSV exports."
          badge={<StatusBadge status="demo" label="Demo / Sample Data" />}
          actions={
            selectedReport && (
              <>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setPrintModalOpen(true)}
                >
                  <Eye className="size-3.5" aria-hidden="true" />
                  <span>Print Preview</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleExportCsv(selectedReport)}
                >
                  <FileSpreadsheet className="size-3.5" aria-hidden="true" />
                  <span>Export CSV</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleExportJson(selectedReport)}
                >
                  <Download className="size-3.5" aria-hidden="true" />
                  <span>JSON</span>
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  onClick={handlePrint}
                >
                  <Printer className="size-3.5" aria-hidden="true" />
                  <span>Print / Save PDF</span>
                </Button>
              </>
            )
          }
        />

        <DemoDataBanner
          title="Demo / Sample Data — Report Storage Foundation"
          description="These engineering summaries use labeled sample corridor telemetry. Client-side CSV (Excel-compatible), JSON, and print-to-PDF exports are fully operational."
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left 4-col Selector */}
        <Card className="print:hidden lg:col-span-4">
          <CardHeader>
            <CardTitle>Report Registry</CardTitle>
            <CardDescription>
              Filter and select a corridor summary to preview or export.
            </CardDescription>
            <div className="mt-2 space-y-2">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  aria-label="Search reports"
                  placeholder="Search report ID or title..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-9"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Select value={typeFilter} onValueChange={setTypeFilter}>
                  <SelectTrigger aria-label="Filter by report type">
                    <SelectValue placeholder="All Types" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Types</SelectItem>
                    <SelectItem value="corridor_audit">Corridor Audit</SelectItem>
                    <SelectItem value="material_forecast">
                      Material Forecast
                    </SelectItem>
                    <SelectItem value="inspection_summary">
                      Inspection Summary
                    </SelectItem>
                  </SelectContent>
                </Select>
                <Select value={statusFilter} onValueChange={setStatusFilter}>
                  <SelectTrigger aria-label="Filter by report status">
                    <SelectValue placeholder="All Statuses" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Statuses</SelectItem>
                    <SelectItem value="finalized">Finalized</SelectItem>
                    <SelectItem value="draft">Draft</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </CardHeader>

          <CardContent className="space-y-2.5">
            {filteredReports.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No reports match filters"
                description="Reset filters to view available sample reports."
                actionLabel="Reset Filters"
                onAction={resetFilters}
              />
            ) : (
              filteredReports.map((report) => {
                const active = selectedReport?.id === report.id;
                return (
                  <button
                    key={report.id}
                    type="button"
                    onClick={() => setSelectedId(report.id)}
                    className={cn(
                      "w-full rounded-lg border p-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      active
                        ? "border-primary bg-primary/5"
                        : "border-border bg-card hover:bg-muted/50"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-primary">
                        {report.id}
                      </span>
                      <StatusBadge status={report.status} />
                    </div>
                    <p className="mt-1 text-sm font-medium text-foreground">
                      {report.title}
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {report.corridor} ·{" "}
                      <span className="font-mono tabular-nums">
                        {report.potholeCount} potholes
                      </span>
                    </p>
                  </button>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Right 8-col Document Preview */}
        <Card className="lg:col-span-8 print:col-span-12 print:border-0 print:shadow-none">
          <CardContent className="p-5 sm:p-6">
            {selectedReport ? (
              renderReportDocument(selectedReport)
            ) : (
              <EmptyState
                icon={FileText}
                title="No report selected"
                description="Select a report from the registry to inspect and export."
              />
            )}
          </CardContent>
        </Card>
      </div>

      {/* Print-Ready Detail Modal */}
      <Dialog open={printModalOpen} onOpenChange={setPrintModalOpen}>
        <DialogContent className="max-w-3xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Print-Ready Report Preview</DialogTitle>
            <DialogDescription>
              Formatted for clean A4/Letter PDF export via your browser print dialog.
            </DialogDescription>
          </DialogHeader>

          {selectedReport && renderReportDocument(selectedReport)}

          <DialogFooter className="print:hidden">
            {selectedReport && (
              <Button
                type="button"
                variant="outline"
                onClick={() => handleExportCsv(selectedReport)}
              >
                <FileSpreadsheet className="size-3.5" aria-hidden="true" />
                <span>Download CSV</span>
              </Button>
            )}
            <Button type="button" variant="primary" onClick={handlePrint}>
              <Printer className="size-3.5" aria-hidden="true" />
              <span>Print / Save as PDF</span>
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </motion.div>
  );
}
