"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Calculator,
  Camera,
  FileText,
  Package,
  RefreshCw,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PageHeader } from "@/components/shared/PageHeader";
import { GeospatialDashboardSection } from "@/components/features/dashboard/GeospatialDashboardSection";
import { StatCard } from "@/components/shared/StatCard";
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useInspectionsQuery,
  usePotholesQuery,
  useReportsQuery,
} from "@/lib/api/endpoints";
import { cn, formatCurrency, formatDateTime, formatNumber } from "@/lib/utils";
import { useAppSelector } from "@/store";

export function DashboardWorkspace() {
  const router = useRouter();
  const shouldReduceMotion = useReducedMotion();
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);

  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 50 });
  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const reportsQuery = useReportsQuery(1, 50);

  const inspections = React.useMemo(
    () => inspectionsQuery.data?.items ?? [],
    [inspectionsQuery.data?.items]
  );
  const potholes = React.useMemo(
    () => potholesQuery.data?.items ?? [],
    [potholesQuery.data?.items]
  );
  const reports = React.useMemo(
    () => reportsQuery.data?.items ?? [],
    [reportsQuery.data?.items]
  );

  const totalInspections = inspectionsQuery.data?.total ?? 0;
  const totalPotholes = potholesQuery.data?.total ?? 0;
  const totalReports = reportsQuery.data?.total ?? 0;
  const openPotholes = potholes.filter(
    (p) => p.repair_status !== "repaired"
  ).length;

  const totalMaterialKg = React.useMemo(() => {
    return potholes.reduce((sum, p) => {
      const bKg = p.latest_estimate?.breakdown_json?.total_mass_kg;
      if (typeof bKg === "number") return sum + bKg;
      return sum + (p.latest_estimate?.mass_kg ?? 0);
    }, 0);
  }, [potholes]);

  const displayedMaterial =
    unitSystem === "imperial"
      ? `${formatNumber(totalMaterialKg * 2.20462, 1)} lb`
      : `${formatNumber(totalMaterialKg, 1)} kg`;

  const monthlyActivity = React.useMemo(() => {
    const bucket = new Map<
      string,
      { month: string; inspections: number; potholes: number }
    >();

    for (const item of inspections) {
      const dt = new Date(item.created_at);
      if (Number.isNaN(dt.getTime())) continue;
      const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
      const label = dt.toLocaleDateString("en-US", {
        month: "short",
        year: "2-digit",
      });
      const entry = bucket.get(key) ?? {
        month: label,
        inspections: 0,
        potholes: 0,
      };
      entry.inspections += 1;
      bucket.set(key, entry);
    }

    for (const p of potholes) {
      const dt = new Date(p.created_at);
      if (Number.isNaN(dt.getTime())) continue;
      const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
      const label = dt.toLocaleDateString("en-US", {
        month: "short",
        year: "2-digit",
      });
      const entry = bucket.get(key) ?? {
        month: label,
        inspections: 0,
        potholes: 0,
      };
      entry.potholes += 1;
      bucket.set(key, entry);
    }

    return Array.from(bucket.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .slice(-6)
      .map(([, val]) => val);
  }, [inspections, potholes]);

  const severityBreakdown = React.useMemo(() => {
    const counts = { Critical: 0, High: 0, Medium: 0, Low: 0 };
    for (const p of potholes) {
      if (p.severity === "critical") counts.Critical += 1;
      else if (p.severity === "high") counts.High += 1;
      else if (p.severity === "medium") counts.Medium += 1;
      else counts.Low += 1;
    }
    return [
      { severity: "Critical", count: counts.Critical },
      { severity: "High", count: counts.High },
      { severity: "Medium", count: counts.Medium },
      { severity: "Low", count: counts.Low },
    ];
  }, [potholes]);

  const refreshAll = () => {
    void inspectionsQuery.refetch();
    void potholesQuery.refetch();
    void reportsQuery.refetch();
  };

  const isFetchingAny =
    inspectionsQuery.isFetching ||
    potholesQuery.isFetching ||
    reportsQuery.isFetching;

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
        title="Road Repair Overview"
        description="Upload pothole photographs to estimate dimensions, calculate repair material quantities in kilograms, and track generated reports."
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={refreshAll}
              disabled={isFetchingAny}
            >
              <RefreshCw
                className={cn("size-3.5", isFetchingAny && "animate-spin")}
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>Refresh</span>
            </Button>

            <Button asChild variant="primary" size="sm">
              <Link href="/inspections">
                <Camera className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                <span>Inspect Road Photo</span>
              </Link>
            </Button>
          </>
        }
      />

      {/* Primary KPIs */}
      <section
        aria-label="Key Metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <StatCard
          label="Road Inspections"
          value={totalInspections}
          icon={Camera}
          footer="Photos uploaded & inspected"
        />

        <StatCard
          label="Logged Potholes"
          value={totalPotholes}
          icon={AlertTriangle}
          footer={`${openPotholes} awaiting repair`}
        />

        <StatCard
          label="Material Required"
          value={displayedMaterial}
          icon={Package}
          footer="Calculated patching weight"
        />

        <StatCard
          label="Generated Reports"
          value={totalReports}
          icon={FileText}
          footer="Ready for download or print"
        />
      </section>

      {/* Charts + Quick Actions */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="pb-2">
            <CardTitle>Inspection &amp; Defect Trends</CardTitle>
            <CardDescription>
              Monthly inspection volume and pothole severity distribution
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Tabs defaultValue="activity">
              <TabsList className="mb-4">
                <TabsTrigger value="activity">Monthly Activity</TabsTrigger>
                <TabsTrigger value="severity">Pothole Severity</TabsTrigger>
              </TabsList>

              <TabsContent value="activity">
                {monthlyActivity.length === 0 ? (
                  <EmptyState
                    icon={Activity}
                    title="No inspection history yet"
                    description="Upload a pothole photograph to see monthly inspection and defect trends."
                    actionLabel="Upload Road Photo"
                    onAction={() => router.push("/inspections")}
                  />
                ) : (
                  <div className="h-[240px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart
                        data={monthlyActivity}
                        margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                        <XAxis
                          dataKey="month"
                          tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                        />
                        <YAxis
                          allowDecimals={false}
                          tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--color-card)",
                            borderColor: "var(--color-border)",
                            borderRadius: "6px",
                            fontSize: "12px",
                          }}
                        />
                        <Area
                          type="monotone"
                          dataKey="inspections"
                          name="Inspections"
                          stroke="var(--color-primary)"
                          fill="var(--color-primary)"
                          fillOpacity={0.14}
                          strokeWidth={2}
                        />
                        <Area
                          type="monotone"
                          dataKey="potholes"
                          name="Potholes"
                          stroke="var(--color-accent)"
                          fill="var(--color-accent)"
                          fillOpacity={0.18}
                          strokeWidth={2}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </TabsContent>

              <TabsContent value="severity">
                {potholes.length === 0 ? (
                  <EmptyState
                    icon={AlertTriangle}
                    title="No potholes logged yet"
                    description="Analyze a pothole photo to view defect severity breakdown."
                    actionLabel="Inspect Road Photo"
                    onAction={() => router.push("/inspections")}
                  />
                ) : (
                  <div className="h-[240px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={severityBreakdown}
                        margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                        <XAxis
                          dataKey="severity"
                          tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                        />
                        <YAxis
                          allowDecimals={false}
                          tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--color-card)",
                            borderColor: "var(--color-border)",
                            borderRadius: "6px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar
                          dataKey="count"
                          name="Potholes"
                          fill="var(--color-primary)"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>

        {/* Quick Workflow Panel */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Quick Workflow</CardTitle>
            <CardDescription>
              Step-by-step road inspection &amp; repair planning
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link
              href="/inspections"
              className="flex items-start justify-between gap-3 rounded-md border border-border bg-raised/30 p-3.5 transition-colors hover:bg-raised/70"
            >
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-foreground">
                  1. Upload Pothole Photo
                </p>
                <p className="text-xs text-muted-foreground">
                  Detect damage and calculate required asphalt in kg
                </p>
              </div>
              <Camera className="size-4 shrink-0 text-primary" />
            </Link>

            <Link
              href="/potholes"
              className="flex items-start justify-between gap-3 rounded-md border border-border bg-raised/30 p-3.5 transition-colors hover:bg-raised/70"
            >
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-foreground">
                  2. Review Potholes Log
                </p>
                <p className="text-xs text-muted-foreground">
                  Track open defects, photos, and material quantities
                </p>
              </div>
              <AlertTriangle className="size-4 shrink-0 text-primary" />
            </Link>

            <Link
              href="/reports"
              className="flex items-start justify-between gap-3 rounded-md border border-border bg-raised/30 p-3.5 transition-colors hover:bg-raised/70"
            >
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-foreground">
                  3. Export Repair Reports
                </p>
                <p className="text-xs text-muted-foreground">
                  Print PDFs or download CSV summaries with photos
                </p>
              </div>
              <FileText className="size-4 shrink-0 text-primary" />
            </Link>

            <Link
              href="/estimates"
              className="flex items-start justify-between gap-3 rounded-md border border-border bg-raised/30 p-3.5 transition-colors hover:bg-raised/70"
            >
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-foreground">
                  Manual Material Calculator
                </p>
                <p className="text-xs text-muted-foreground">
                  Enter custom pothole measurements manually
                </p>
              </div>
              <Calculator className="size-4 shrink-0 text-muted-foreground" />
            </Link>
          </CardContent>
        </Card>
      </section>

      {/* Geospatial PostGIS Map & Spatial Analytics */}
      <GeospatialDashboardSection />

      {/* Recent Potholes Table */}
      <section aria-label="Recent Logged Potholes">
        <Card>
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Recent Logged Potholes</CardTitle>
              <CardDescription>
                Latest inspected defects and calculated repair material weights
              </CardDescription>
            </div>
            <Button variant="outline" size="sm" asChild>
              <Link href="/potholes">
                <span>View Full Log</span>
                <ArrowRight className="size-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>

          <CardContent>
            {potholesQuery.isLoading ? (
              <LoadingState rows={4} />
            ) : potholesQuery.isError ? (
              <ErrorState
                title="Unable to load recent potholes"
                error={potholesQuery.error}
                onRetry={refreshAll}
              />
            ) : potholes.length === 0 ? (
              <EmptyState
                icon={Camera}
                title="No potholes logged yet"
                description="Upload your first road pothole photo to analyze dimensions, calculate required material in kg, and generate a repair report."
                actionLabel="Upload Road Photo"
                onAction={() => router.push("/inspections")}
              />
            ) : (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Road / Location</TableHead>
                      <TableHead>Severity</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Material Needed</TableHead>
                      <TableHead className="text-right">Est. Cost</TableHead>
                      <TableHead>Logged</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {potholes.slice(0, 6).map((p) => {
                      const massKg =
                        typeof p.latest_estimate?.breakdown_json?.total_mass_kg ===
                        "number"
                          ? p.latest_estimate.breakdown_json.total_mass_kg
                          : p.latest_estimate?.mass_kg;
                      const estCost =
                        typeof p.latest_estimate?.breakdown_json
                          ?.total_estimated_cost === "number"
                          ? p.latest_estimate.breakdown_json.total_estimated_cost
                          : p.latest_estimate?.estimated_cost;
                      return (
                        <TableRow key={p.id}>
                          <TableCell className="font-medium text-foreground">
                            {p.road_name || p.label}
                          </TableCell>
                          <TableCell>
                            <StatusBadge status={p.severity} />
                          </TableCell>
                          <TableCell>
                            <StatusBadge status={p.repair_status} />
                          </TableCell>
                          <TableCell className="text-right font-mono font-semibold tabular-nums">
                            {typeof massKg === "number"
                              ? `${massKg.toFixed(1)} kg`
                              : "—"}
                          </TableCell>
                          <TableCell className="text-right font-mono tabular-nums">
                            {typeof estCost === "number"
                              ? formatCurrency(
                                  estCost,
                                  p.latest_estimate?.currency || "USD"
                                )
                              : "—"}
                          </TableCell>
                          <TableCell className="whitespace-nowrap font-mono text-xs text-muted-foreground tabular-nums">
                            {formatDateTime(p.created_at)}
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {reports[0] && (
        <div className="flex items-center justify-between rounded-lg border border-border bg-card px-4 py-3 text-xs text-muted-foreground">
          <span>
            Latest generated report:{" "}
            <strong className="text-foreground">{reports[0].title}</strong>
          </span>
          <Link
            href={`/reports?reportId=${reports[0].id}`}
            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
          >
            <span>Open Report</span>
            <ArrowRight className="size-3.5" aria-hidden="true" />
          </Link>
        </div>
      )}
    </motion.div>
  );
}
