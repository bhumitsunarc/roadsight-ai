"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Calculator,
  Camera,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  Plus,
  RefreshCw,
  Scale,
  Server,
} from "lucide-react";
import { useForm } from "react-hook-form";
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
import { toast } from "sonner";
import { z } from "zod";
import { PageHeader } from "@/components/shared/PageHeader";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import {
  useAiStatusQuery,
  useCreateInspectionMutation,
  useDatabaseHealthQuery,
  useHealthQuery,
  useInspectionsQuery,
  useMeasurementsQuery,
  usePotholesQuery,
  useReportsQuery,
} from "@/lib/api/endpoints";
import type { CaptureSource } from "@/lib/api/types";
import { formatDateTime, formatNumber } from "@/lib/utils";
import { useAppSelector } from "@/store";

const quickInspectionSchema = z.object({
  title: z
    .string()
    .trim()
    .min(3, "Title must be at least 3 characters")
    .max(200, "Title must be 200 characters or fewer"),
  road_name_snapshot: z.string().trim().max(200).optional(),
  inspector_name: z.string().trim().max(120).optional(),
  capture_source: z.enum(["manual_upload", "dashcam", "drone", "mobile"]),
  description: z.string().trim().max(2000).optional(),
});

type QuickInspectionValues = z.infer<typeof quickInspectionSchema>;

const M3_TO_FT3 = 35.3147;

export function DashboardWorkspace() {
  const router = useRouter();
  const shouldReduceMotion = useReducedMotion();
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);
  const [quickDialogOpen, setQuickDialogOpen] = React.useState(false);

  const healthQuery = useHealthQuery();
  const dbHealthQuery = useDatabaseHealthQuery();
  const aiStatusQuery = useAiStatusQuery();
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 100 });
  const potholesQuery = usePotholesQuery({ page: 1, page_size: 100 });
  const measurementsQuery = useMeasurementsQuery({ page: 1, page_size: 100 });
  const reportsQuery = useReportsQuery(1, 100);
  const createMutation = useCreateInspectionMutation();

  const form = useForm<QuickInspectionValues>({
    resolver: zodResolver(quickInspectionSchema),
    defaultValues: {
      title: "",
      road_name_snapshot: "",
      inspector_name: "",
      capture_source: "manual_upload",
      description: "",
    },
  });

  const handleQuickCreate = form.handleSubmit(async (values) => {
    try {
      const created = await createMutation.mutateAsync({
        title: values.title,
        road_name_snapshot: values.road_name_snapshot || null,
        inspector_name: values.inspector_name || null,
        capture_source: values.capture_source as CaptureSource,
        description: values.description || null,
      });
      toast.success("Inspection created", {
        description: `Record "${created.title}" saved to database`,
      });
      form.reset();
      setQuickDialogOpen(false);
    } catch (err) {
      const message =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not create inspection.";
      toast.error("Failed to create inspection", { description: message });
    }
  });

  const inspections = React.useMemo(
    () => inspectionsQuery.data?.items ?? [],
    [inspectionsQuery.data?.items]
  );
  const potholes = React.useMemo(
    () => potholesQuery.data?.items ?? [],
    [potholesQuery.data?.items]
  );
  const measurements = React.useMemo(
    () => measurementsQuery.data?.items ?? [],
    [measurementsQuery.data?.items]
  );

  const totalInspections = inspectionsQuery.data?.total ?? 0;
  const totalPotholes = potholesQuery.data?.total ?? 0;
  const openPotholes = potholes.filter(
    (p) => p.repair_status !== "repaired"
  ).length;
  const totalVolumeM3 = measurements.reduce(
    (sum, item) => sum + (item.volume_m3 || 0),
    0
  );
  const displayedVolume =
    unitSystem === "imperial"
      ? `${(totalVolumeM3 * M3_TO_FT3).toFixed(2)} ft³`
      : `${totalVolumeM3.toFixed(3)} m³`;
  const totalReports = reportsQuery.data?.total ?? 0;

  const monthlyTrends = React.useMemo(() => {
    const buckets = new Map<
      string,
      { month: string; inspections: number; potholesDetected: number }
    >();
    for (const item of inspections) {
      const key = item.created_at.slice(0, 7);
      const entry = buckets.get(key) ?? {
        month: key,
        inspections: 0,
        potholesDetected: 0,
      };
      entry.inspections += 1;
      buckets.set(key, entry);
    }
    for (const p of potholes) {
      const key = p.created_at.slice(0, 7);
      const entry = buckets.get(key) ?? {
        month: key,
        inspections: 0,
        potholesDetected: 0,
      };
      entry.potholesDetected += 1;
      buckets.set(key, entry);
    }
    return Array.from(buckets.values()).sort((a, b) =>
      a.month.localeCompare(b.month)
    );
  }, [inspections, potholes]);

  const severityBreakdown = React.useMemo(() => {
    const tiers = ["critical", "high", "medium", "low"] as const;
    return tiers.map((sev) => ({
      severity: sev,
      count: potholes.filter((p) => p.severity === sev).length,
    }));
  }, [potholes]);

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const refreshAll = () => {
    void healthQuery.refetch();
    void dbHealthQuery.refetch();
    void aiStatusQuery.refetch();
    void inspectionsQuery.refetch();
    void potholesQuery.refetch();
    void measurementsQuery.refetch();
    void reportsQuery.refetch();
    toast.info("Refreshing live telemetry");
  };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Operations Dashboard"
        description="Live FastAPI telemetry, inspection activity, and verified database rollups"
        badge={
          <StatusBadge
            status={
              healthQuery.isSuccess
                ? "healthy"
                : healthQuery.isError
                  ? "unreachable"
                  : "pending"
            }
            label={
              healthQuery.isSuccess
                ? "FastAPI Connected"
                : healthQuery.isError
                  ? "Backend Offline"
                  : "Checking API"
            }
          />
        }
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={refreshAll}>
              <RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>Refresh</span>
            </Button>

            <Dialog open={quickDialogOpen} onOpenChange={setQuickDialogOpen}>
              <DialogTrigger asChild>
                <Button variant="accent" size="sm">
                  <Plus className="size-4" strokeWidth={1.75} aria-hidden="true" />
                  <span>New Inspection</span>
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Create Road Inspection</DialogTitle>
                  <DialogDescription>
                    Register an inspection record in the database. Attach road imagery or video on the Inspections workspace.
                  </DialogDescription>
                </DialogHeader>

                <form onSubmit={handleQuickCreate} className="space-y-4" noValidate>
                  <div className="space-y-1.5">
                    <Label htmlFor="quick-title">Inspection Title</Label>
                    <Input
                      id="quick-title"
                      placeholder="I-90 Milepost 14.2 Westbound Survey"
                      aria-invalid={Boolean(form.formState.errors.title)}
                      {...form.register("title")}
                    />
                    {form.formState.errors.title && (
                      <p className="text-xs text-destructive" role="alert">
                        {form.formState.errors.title.message}
                      </p>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="quick-road">Road Corridor</Label>
                      <Input
                        id="quick-road"
                        placeholder="W. Madison Arterial"
                        {...form.register("road_name_snapshot")}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="quick-source">Capture Source</Label>
                      <Select
                        value={form.watch("capture_source")}
                        onValueChange={(value) =>
                          form.setValue(
                            "capture_source",
                            value as QuickInspectionValues["capture_source"]
                          )
                        }
                      >
                        <SelectTrigger id="quick-source">
                          <SelectValue placeholder="Select capture source" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="manual_upload">Manual Upload</SelectItem>
                          <SelectItem value="dashcam">Dashcam</SelectItem>
                          <SelectItem value="drone">Drone Survey</SelectItem>
                          <SelectItem value="mobile">Mobile Field App</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="quick-inspector">Inspector Name</Label>
                    <Input
                      id="quick-inspector"
                      placeholder="A. Rivera, PE"
                      {...form.register("inspector_name")}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="quick-desc">Field Notes</Label>
                    <Textarea
                      id="quick-desc"
                      rows={3}
                      placeholder="Surface distress observations, lane closure status, weather"
                      {...form.register("description")}
                    />
                  </div>

                  <DialogFooter className="pt-2">
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => router.push("/inspections")}
                    >
                      Open Full Uploader
                    </Button>
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={createMutation.isPending}
                    >
                      {createMutation.isPending ? "Saving..." : "Create Inspection"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </>
        }
      />

      {/* Top 4 Live DB KPI StatCards */}
      <section aria-label="Key Performance Metrics">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Total Inspections"
            value={
              inspectionsQuery.isLoading
                ? "—"
                : formatNumber(totalInspections, 0)
            }
            icon={Camera}
            footer={
              inspectionsQuery.isError
                ? "Backend unavailable"
                : `${inspections.length} loaded`
            }
            sourceBadge={
              <StatusBadge
                status={inspectionsQuery.isError ? "unreachable" : "healthy"}
                label={inspectionsQuery.isError ? "API Offline" : "Live DB"}
                showIcon={false}
              />
            }
          />
          <StatCard
            label="Logged Potholes"
            value={
              potholesQuery.isLoading ? "—" : formatNumber(totalPotholes, 0)
            }
            icon={AlertTriangle}
            footer={
              potholesQuery.isError
                ? "Backend unavailable"
                : `${openPotholes} open`
            }
            sourceBadge={
              <StatusBadge
                status={potholesQuery.isError ? "unreachable" : "healthy"}
                label={potholesQuery.isError ? "API Offline" : "Live DB"}
                showIcon={false}
              />
            }
          />
          <StatCard
            label="Measured Volume"
            value={measurementsQuery.isLoading ? "—" : displayedVolume}
            icon={Scale}
            footer={
              measurementsQuery.isError
                ? "Backend unavailable"
                : `${measurements.length} measurements`
            }
            sourceBadge={
              <StatusBadge
                status={measurementsQuery.isError ? "unreachable" : "healthy"}
                label={measurementsQuery.isError ? "API Offline" : "Live DB"}
                showIcon={false}
              />
            }
          />
          <StatCard
            label="Saved Reports"
            value={reportsQuery.isLoading ? "—" : formatNumber(totalReports, 0)}
            icon={FileText}
            footer={
              reportsQuery.isError ? "Backend unavailable" : "Corridor summaries"
            }
            sourceBadge={
              <StatusBadge
                status={reportsQuery.isError ? "unreachable" : "healthy"}
                label={reportsQuery.isError ? "API Offline" : "Live DB"}
                showIcon={false}
              />
            }
          />
        </div>
      </section>

      {/* Analytical 8/4 Split: Live DB Analytics + Subsystem Status */}
      <section
        aria-label="Analytics and Subsystem Status"
        className="grid grid-cols-1 gap-4 lg:grid-cols-12"
      >
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Corridor Inspection &amp; Severity Analytics</CardTitle>
              <CardDescription>
                Aggregated directly from live inspections and logged pothole records
              </CardDescription>
            </div>
          </CardHeader>

          <CardContent>
            <Tabs defaultValue="trends" className="w-full">
              <TabsList aria-label="Analytics chart view">
                <TabsTrigger value="trends">Monthly Activity</TabsTrigger>
                <TabsTrigger value="severity">Severity Breakdown</TabsTrigger>
              </TabsList>

              <TabsContent value="trends">
                {monthlyTrends.length === 0 ? (
                  <div className="pt-3">
                    <EmptyState
                      icon={Camera}
                      title="No inspection telemetry recorded yet"
                      description="Create an inspection or log potholes to populate live monthly activity trends."
                      actionLabel="Go to Inspections"
                      onAction={() => router.push("/inspections")}
                    />
                  </div>
                ) : (
                  <>
                    <div
                      className="h-72 w-full pt-3 sm:h-80"
                      role="img"
                      aria-label="Area chart showing monthly recorded inspections and potholes"
                    >
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart
                          data={monthlyTrends}
                          margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                        >
                          <CartesianGrid
                            strokeDasharray="3 3"
                            className="stroke-border"
                          />
                          <XAxis
                            dataKey="month"
                            tick={{ fontSize: 12, fill: "currentColor" }}
                            className="font-mono text-muted-foreground"
                          />
                          <YAxis
                            allowDecimals={false}
                            tick={{ fontSize: 12, fill: "currentColor" }}
                            className="font-mono text-muted-foreground"
                          />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: "var(--color-card)",
                              borderColor: "var(--color-border)",
                              borderRadius: "6px",
                              fontSize: "12px",
                              fontFamily: "var(--font-mono)",
                            }}
                          />
                          <Area
                            type="monotone"
                            dataKey="potholesDetected"
                            name="Potholes"
                            stroke="var(--color-accent)"
                            fill="var(--color-accent)"
                            fillOpacity={0.14}
                            strokeWidth={2}
                          />
                          <Area
                            type="monotone"
                            dataKey="inspections"
                            name="Inspections"
                            stroke="var(--color-muted-foreground)"
                            fill="var(--color-muted-foreground)"
                            fillOpacity={0.08}
                            strokeWidth={1.75}
                            strokeDasharray="4 4"
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
                      <span className="font-mono tabular-nums">
                        {totalInspections} inspections · {totalPotholes} potholes across{" "}
                        {monthlyTrends.length} month(s)
                      </span>
                      <Link
                        href="/estimates"
                        className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
                      >
                        <Calculator className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                        <span>Open Deterministic Estimator</span>
                      </Link>
                    </div>
                  </>
                )}
              </TabsContent>

              <TabsContent value="severity">
                {potholes.length === 0 ? (
                  <div className="pt-3">
                    <EmptyState
                      icon={AlertTriangle}
                      title="No pothole severity data yet"
                      description="Log potholes on the Potholes workspace to view live severity distribution."
                      actionLabel="Open Pothole Catalog"
                      onAction={() => router.push("/potholes")}
                    />
                  </div>
                ) : (
                  <>
                    <div
                      className="h-72 w-full pt-3 sm:h-80"
                      role="img"
                      aria-label="Bar chart showing pothole counts across critical, high, medium, and low tiers"
                    >
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={severityBreakdown}
                          margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                        >
                          <CartesianGrid
                            strokeDasharray="3 3"
                            className="stroke-border"
                          />
                          <XAxis
                            dataKey="severity"
                            tick={{ fontSize: 12, fill: "currentColor" }}
                            className="font-mono text-muted-foreground"
                          />
                          <YAxis
                            allowDecimals={false}
                            tick={{ fontSize: 12, fill: "currentColor" }}
                            className="font-mono text-muted-foreground"
                          />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: "var(--color-card)",
                              borderColor: "var(--color-border)",
                              borderRadius: "6px",
                              fontSize: "12px",
                              fontFamily: "var(--font-mono)",
                            }}
                          />
                          <Bar
                            dataKey="count"
                            name="Defect Count"
                            fill="var(--color-primary)"
                            radius={[4, 4, 0, 0]}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
                      <span className="font-mono tabular-nums">
                        {potholes.filter((p) => p.severity === "critical" || p.severity === "high").length}{" "}
                        Critical/High priority of {totalPotholes} logged potholes
                      </span>
                      <Link
                        href="/potholes"
                        className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
                      >
                        <span>Inspect Pothole Catalog</span>
                        <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                      </Link>
                    </div>
                  </>
                )}
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>

        {/* Live Subsystem Health Rail */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Live Subsystem Status</CardTitle>
              <Link
                href="/settings"
                className="text-xs font-medium text-primary hover:underline"
              >
                Diagnostics
              </Link>
            </div>
            <CardDescription>
              Real-time probes for FastAPI, database, Gemini, and CV interfaces
            </CardDescription>
          </CardHeader>

          <CardContent>
            {healthQuery.isLoading ||
            dbHealthQuery.isLoading ||
            aiStatusQuery.isLoading ? (
              <LoadingState rows={4} />
            ) : healthQuery.isError &&
              dbHealthQuery.isError &&
              aiStatusQuery.isError ? (
              <ErrorState
                title="FastAPI Backend Unreachable"
                error={healthQuery.error}
                onRetry={refreshAll}
              />
            ) : (
              <div className="divide-y divide-border rounded-md border border-border bg-raised/40">
                <div className="flex items-center justify-between gap-2 px-3 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <Server
                      className="size-4 shrink-0 text-muted-foreground"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">
                        FastAPI v1 Service
                      </p>
                      <p className="truncate font-mono text-xs text-muted-foreground">
                        {healthQuery.data
                          ? `${healthQuery.data.service} v${healthQuery.data.version}`
                          : "Unreachable"}
                      </p>
                    </div>
                  </div>
                  <StatusBadge
                    status={healthQuery.isSuccess ? "healthy" : "unreachable"}
                  />
                </div>

                <div className="flex items-center justify-between gap-2 px-3 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <Database
                      className="size-4 shrink-0 text-muted-foreground"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">
                        Database Engine
                      </p>
                      <p className="truncate font-mono text-xs tabular-nums text-muted-foreground">
                        {dbHealthQuery.data
                          ? `${dbHealthQuery.data.dialect} · ${
                              dbHealthQuery.data.latency_ms !== null
                                ? `${dbHealthQuery.data.latency_ms.toFixed(1)} ms`
                                : dbHealthQuery.data.status
                            }`
                          : "Status unknown"}
                      </p>
                    </div>
                  </div>
                  <StatusBadge
                    status={dbHealthQuery.data?.status ?? "unconfigured"}
                  />
                </div>

                <div className="flex items-center justify-between gap-2 px-3 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <Cpu
                      className="size-4 shrink-0 text-muted-foreground"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">
                        Gemini LLM Service
                      </p>
                      <p className="truncate font-mono text-xs tabular-nums text-muted-foreground">
                        {aiStatusQuery.data?.gemini
                          ? `${aiStatusQuery.data.gemini.model} (${aiStatusQuery.data.gemini.rate_limit_rpm} rpm)`
                          : "Status unavailable"}
                      </p>
                    </div>
                  </div>
                  <StatusBadge
                    status={
                      aiStatusQuery.data?.gemini?.configured
                        ? "ready"
                        : "unconfigured"
                    }
                  />
                </div>

                <div className="flex items-center justify-between gap-2 px-3 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <Activity
                      className="size-4 shrink-0 text-muted-foreground"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">
                        CV Detection &amp; Depth
                      </p>
                      <p className="truncate text-xs text-muted-foreground">
                        {aiStatusQuery.data?.cv_services?.length ?? 5} interfaces prepared
                      </p>
                    </div>
                  </div>
                  <StatusBadge status="not_integrated" />
                </div>

                <div className="flex items-center justify-between gap-2 px-3 py-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <CheckCircle2
                      className="size-4 shrink-0 text-emerald-600 dark:text-emerald-400"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">
                        Material Estimator
                      </p>
                      <p className="truncate text-xs text-muted-foreground">
                        Deterministic Python math
                      </p>
                    </div>
                  </div>
                  <StatusBadge status="operational" />
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Operational Tier: Recent Inspections */}
      <section aria-label="Recent Inspections">
        <Card>
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Recent Inspections</CardTitle>
              <CardDescription>
                Live records fetched from{" "}
                <code className="font-mono text-xs">GET /api/v1/inspections</code>
              </CardDescription>
            </div>
            <Button variant="outline" size="sm" asChild>
              <Link href="/inspections">
                <span>View All Inspections</span>
                <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>

          <CardContent>
            {inspectionsQuery.isLoading ? (
              <LoadingState rows={4} />
            ) : inspectionsQuery.isError ? (
              <ErrorState
                title="Could not load recent inspections"
                error={inspectionsQuery.error}
                onRetry={() => void inspectionsQuery.refetch()}
              />
            ) : inspections.length === 0 ? (
              <EmptyState
                icon={Camera}
                title="No inspections recorded yet"
                description="Create your first inspection or upload road surface imagery or video to populate your field database."
                actionLabel="Open Inspections & Uploader"
                onAction={() => router.push("/inspections")}
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Title</TableHead>
                    <TableHead>Road Corridor</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Media</TableHead>
                    <TableHead>Created</TableHead>
                    <TableHead className="text-right">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {inspections.slice(0, 6).map((item) => (
                    <TableRow key={item.id}>
                      <TableCell className="font-medium text-foreground">
                        {item.title}
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {item.road_name_snapshot || "—"}
                      </TableCell>
                      <TableCell className="font-mono text-xs text-muted-foreground">
                        {item.capture_source.replace(/_/g, " ")}
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.status} />
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">
                        {item.image_count}
                      </TableCell>
                      <TableCell className="font-mono text-xs tabular-nums text-muted-foreground whitespace-nowrap">
                        {formatDateTime(item.created_at)}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button variant="ghost" size="sm" asChild>
                          <Link href={`/inspections?id=${item.id}`}>
                            <span>Inspect</span>
                          </Link>
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </section>
    </motion.div>
  );
}
