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
  DollarSign,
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
import { DemoDataBanner } from "@/components/shared/DemoDataBanner";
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
} from "@/lib/api/endpoints";
import type { CaptureSource } from "@/lib/api/types";
import {
  DEMO_MONTHLY_TRENDS,
  DEMO_POTHOLES,
  DEMO_SEVERITY_BREAKDOWN,
} from "@/lib/demo-data";
import { formatCurrency, formatDateTime, formatNumber } from "@/lib/utils";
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

export function DashboardWorkspace() {
  const router = useRouter();
  const shouldReduceMotion = useReducedMotion();
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);
  const currency = useAppSelector((state) => state.workspace.defaultCurrency);
  const [quickDialogOpen, setQuickDialogOpen] = React.useState(false);

  const healthQuery = useHealthQuery();
  const dbHealthQuery = useDatabaseHealthQuery();
  const aiStatusQuery = useAiStatusQuery();
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 6 });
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

  const totalInspections = inspectionsQuery.data?.total ?? 0;
  const openDemoPotholes = DEMO_POTHOLES.filter(
    (p) => p.repairStatus !== "repaired"
  ).length;
  const totalDemoTonnes = DEMO_MONTHLY_TRENDS.reduce(
    (sum, item) => sum + item.estimatedTonnes,
    0
  );
  const displayedMaterialMass =
    unitSystem === "imperial"
      ? `${formatNumber(totalDemoTonnes * 1.10231, 1)} US tons`
      : `${formatNumber(totalDemoTonnes, 1)} t`;
  const totalDemoBudgetUsd = DEMO_SEVERITY_BREAKDOWN.reduce(
    (sum, item) => sum + item.estimatedCostUsd,
    0
  );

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
    toast.info("Refreshing live telemetry");
  };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Operations Dashboard"
        description="Live FastAPI telemetry, road inspection intake, and labeled sample corridor analytics"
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
                    Register an inspection record in FastAPI/PostgreSQL. Attach road imagery or video on the Inspections workspace.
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

      <DemoDataBanner
        title="Live API + Sample Analytics"
        description="Subsystem health, AI readiness, and Recent Inspections query live FastAPI endpoints. Monthly trends and aggregate pothole/tonnage metrics display labeled sample fixtures until CV detection pipelines are integrated."
        actionHref="/inspections"
        actionLabel="Upload Inspection Media"
      />

      {/* Top 4 KPI StatCards */}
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
                : `${inspectionsQuery.data?.items.length ?? 0} loaded on page 1`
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
            label="Open Sample Potholes"
            value={formatNumber(openDemoPotholes, 0)}
            icon={AlertTriangle}
            footer="Across 5 sampled road corridors"
            sourceBadge={<StatusBadge status="demo" label="Sample" showIcon={false} />}
          />
          <StatCard
            label="6-Month Material Forecast"
            value={displayedMaterialMass}
            icon={Scale}
            footer="HMA + Cold Mix baseline"
            sourceBadge={<StatusBadge status="demo" label="Sample" showIcon={false} />}
          />
          <StatCard
            label="Sample Repair Allocation"
            value={formatCurrency(totalDemoBudgetUsd, currency, 0)}
            icon={DollarSign}
            footer="Critical through Low tiers"
            sourceBadge={<StatusBadge status="demo" label="Sample" showIcon={false} />}
          />
        </div>
      </section>

      {/* Analytical 8/4 Split: Dominant Chart + Quiet Telemetry Rail */}
      <section
        aria-label="Analytics and Subsystem Status"
        className="grid grid-cols-1 gap-4 lg:grid-cols-12"
      >
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle>Corridor Inspection &amp; Severity Analytics</CardTitle>
                <StatusBadge status="demo" label="Demo / Sample Data" />
              </div>
              <CardDescription>
                6-month sample inspection volume, estimated asphalt tonnage, and defect severity distribution
              </CardDescription>
            </div>
          </CardHeader>

          <CardContent>
            <Tabs defaultValue="trends" className="w-full">
              <TabsList aria-label="Analytics chart view">
                <TabsTrigger value="trends">Monthly Trends</TabsTrigger>
                <TabsTrigger value="severity">Severity Breakdown</TabsTrigger>
              </TabsList>

              <TabsContent value="trends">
                <div
                  className="h-72 w-full pt-3 sm:h-80"
                  role="img"
                  aria-label="Area chart showing monthly sample inspections and estimated asphalt tonnage from July to December"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={DEMO_MONTHLY_TRENDS}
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
                        name="Sample Potholes"
                        stroke="var(--color-accent)"
                        fill="var(--color-accent)"
                        fillOpacity={0.14}
                        strokeWidth={2}
                      />
                      <Area
                        type="monotone"
                        dataKey="inspections"
                        name="Sample Inspections"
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
                    Peak month: Dec (31 inspections / 72 sample defects)
                  </span>
                  <Link
                    href="/estimates"
                    className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
                  >
                    <Calculator className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                    <span>Open Deterministic Estimator</span>
                  </Link>
                </div>
              </TabsContent>

              <TabsContent value="severity">
                <div
                  className="h-72 w-full pt-3 sm:h-80"
                  role="img"
                  aria-label="Bar chart showing pothole counts across critical, high, medium, and low depth tiers"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={DEMO_SEVERITY_BREAKDOWN}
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
                    Critical + High priority share: 27 of 72 sample defects
                  </span>
                  <Link
                    href="/potholes"
                    className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
                  >
                    <span>Inspect Pothole Catalog</span>
                    <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                  </Link>
                </div>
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
            ) : !inspectionsQuery.data || inspectionsQuery.data.items.length === 0 ? (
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
                  {inspectionsQuery.data.items.map((item) => (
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
