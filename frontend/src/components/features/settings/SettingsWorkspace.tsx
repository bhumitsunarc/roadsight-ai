"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  Bell,
  Cpu,
  Database,
  KeyRound,
  RefreshCw,
  Server,
  SlidersHorizontal,
  UserCheck,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/PageHeader";
import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
  useAiStatusQuery,
  useDatabaseHealthQuery,
  useSystemInfoQuery,
} from "@/lib/api/endpoints";
import { isClerkConfigured, useAppAuth } from "@/lib/auth";
import { MATERIAL_PRESETS } from "@/lib/demo-data";
import { formatCurrency, formatNumber } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { markAllNotificationsRead, setTheme, type ThemeMode } from "@/store/slices/uiSlice";
import {
  setDefaultCurrency,
  setDefaultMaterialCode,
  setUnitSystem,
  type UnitSystem,
} from "@/store/slices/workspaceSlice";

export function SettingsWorkspace() {
  const dispatch = useAppDispatch();
  const shouldReduceMotion = useReducedMotion();
  const auth = useAppAuth();
  const clerkEnabled = isClerkConfigured();

  const workspace = useAppSelector((state) => state.workspace);
  const uiTheme = useAppSelector((state) => state.ui.theme);
  const unreadNotifs = useAppSelector(
    (state) => state.ui.notifications.filter((n) => !n.read).length
  );

  const systemInfoQuery = useSystemInfoQuery();
  const dbHealthQuery = useDatabaseHealthQuery();
  const aiStatusQuery = useAiStatusQuery();

  const refreshDiagnostics = () => {
    void systemInfoQuery.refetch();
    void dbHealthQuery.refetch();
    void aiStatusQuery.refetch();
    toast.info("Refreshing backend diagnostics");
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
        title="Workspace & System Settings"
        description="Configure unit and currency preferences, inspect Clerk auth posture, and verify FastAPI, Database, Gemini, and CV subsystem health"
        actions={
          <Button variant="secondary" size="sm" onClick={refreshDiagnostics}>
            <RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
            <span>Refresh Diagnostics</span>
          </Button>
        }
      />

      {/* Row 1: Workspace Preferences & Auth Status */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
              <CardTitle>Workspace Preferences</CardTitle>
            </div>
            <CardDescription>
              Stored in Redux state and applied across Measurements, Dashboard, Reports, and Material Estimation
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-unit-system">Default Unit System</Label>
                <Select
                  value={workspace.unitSystem}
                  onValueChange={(val) => {
                    dispatch(setUnitSystem(val as UnitSystem));
                    toast.success(`Unit system set to ${val}`);
                  }}
                >
                  <SelectTrigger id="pref-unit-system">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="metric">Metric (m, mm, kg, t)</SelectItem>
                    <SelectItem value="imperial">
                      Imperial (ft, in, lb, US tons)
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-currency">Display Currency</Label>
                <Select
                  value={workspace.defaultCurrency}
                  onValueChange={(val) => {
                    dispatch(setDefaultCurrency(val));
                    toast.success(`Currency set to ${val}`);
                  }}
                >
                  <SelectTrigger id="pref-currency">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="USD">USD ($)</SelectItem>
                    <SelectItem value="EUR">EUR (€)</SelectItem>
                    <SelectItem value="GBP">GBP (£)</SelectItem>
                    <SelectItem value="CAD">CAD ($)</SelectItem>
                    <SelectItem value="INR">INR (₹)</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-material">Default Repair Material</Label>
                <Select
                  value={workspace.defaultMaterialCode}
                  onValueChange={(val) => {
                    dispatch(setDefaultMaterialCode(val));
                    toast.success("Default material preset updated");
                  }}
                >
                  <SelectTrigger id="pref-material">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {MATERIAL_PRESETS.map((preset) => (
                      <SelectItem key={preset.code} value={preset.code}>
                        {preset.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-theme">Appearance Mode</Label>
                <Select
                  value={uiTheme}
                  onValueChange={(val) => {
                    dispatch(setTheme(val as ThemeMode));
                    toast.success(`Theme switched to ${val}`);
                  }}
                >
                  <SelectTrigger id="pref-theme">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="light">Light Mode (Survey Paper)</SelectItem>
                    <SelectItem value="dark">Dark Mode (Asphalt Graphite)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-raised/50 px-3 py-2.5 text-xs">
              <span className="inline-flex items-center gap-2 text-muted-foreground">
                <Bell className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
                <span>
                  Unread workspace notifications:{" "}
                  <strong className="font-mono tabular-nums text-foreground">
                    {unreadNotifs}
                  </strong>
                </span>
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={unreadNotifs === 0}
                onClick={() => {
                  dispatch(markAllNotificationsRead());
                  toast.success("All notifications marked read");
                }}
              >
                Mark All Read
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <KeyRound className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
                <CardTitle>Authentication (Clerk)</CardTitle>
              </div>
              <StatusBadge
                status={clerkEnabled ? "configured" : "unconfigured"}
                label={clerkEnabled ? "Clerk Active" : "Preview Mode"}
              />
            </div>
            <CardDescription>
              Conditional Clerk middleware and hook-safe{" "}
              <code className="font-mono text-xs">AppAuthContext</code>
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-3 text-xs">
            <div className="rounded-md border border-border bg-raised/50 p-3 space-y-1">
              <div className="flex items-center gap-2 font-medium text-foreground">
                <UserCheck className="size-4 text-primary" strokeWidth={1.75} aria-hidden="true" />
                <span>{auth.user?.fullName || "Unauthenticated"}</span>
              </div>
              <p className="font-mono text-xs text-muted-foreground">
                {auth.user?.email || "No email"} · {auth.user?.roleLabel || auth.mode}
              </p>
            </div>

            {!clerkEnabled && (
              <Alert variant="info">
                <AlertTitle>Clerk Keys Not Configured</AlertTitle>
                <AlertDescription className="space-y-1">
                  <p>
                    Set <code className="font-mono">NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY</code> and{" "}
                    <code className="font-mono">CLERK_SECRET_KEY</code> in{" "}
                    <code className="font-mono">frontend/.env.local</code> (see{" "}
                    <code className="font-mono">frontend/.env.example</code>) to enforce Clerk authentication.
                  </p>
                </AlertDescription>
              </Alert>
            )}

            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" asChild>
                <Link href="/sign-in">View Sign-In Route</Link>
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link href="/sign-up">View Sign-Up Route</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Row 2: Live System Info & Database Health */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Server className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
              <CardTitle>Backend System &amp; Storage Info</CardTitle>
            </div>
            <CardDescription>
              Live response from{" "}
              <code className="font-mono text-xs">GET /api/v1/system/info</code>
            </CardDescription>
          </CardHeader>
          <CardContent>
            {systemInfoQuery.isLoading ? (
              <LoadingState rows={4} />
            ) : systemInfoQuery.isError ? (
              <ErrorState
                title="Unable to fetch system info"
                error={systemInfoQuery.error}
                onRetry={() => void systemInfoQuery.refetch()}
              />
            ) : systemInfoQuery.data ? (
              <div className="space-y-2 text-xs">
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">Application</span>
                  <span className="font-mono font-medium">
                    {systemInfoQuery.data.app_name} v{systemInfoQuery.data.version} ({systemInfoQuery.data.environment})
                  </span>
                </div>
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">Python Runtime</span>
                  <span className="font-mono">{systemInfoQuery.data.python_version}</span>
                </div>
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">Storage Backend</span>
                  <span className="font-mono">
                    {systemInfoQuery.data.storage.backend} · max{" "}
                    {systemInfoQuery.data.storage.max_upload_mb} MB
                  </span>
                </div>
                <div className="rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="block text-muted-foreground">Allowed Media Types</span>
                  <span className="mt-1 block font-mono text-xs break-all">
                    {[
                      ...systemInfoQuery.data.storage.allowed_image_types,
                      ...systemInfoQuery.data.storage.allowed_video_types,
                    ].join(", ")}
                  </span>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Database className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
                <CardTitle>Database &amp; Extensions Health</CardTitle>
              </div>
              {dbHealthQuery.data && (
                <StatusBadge status={dbHealthQuery.data.status} />
              )}
            </div>
            <CardDescription>
              Live probe from{" "}
              <code className="font-mono text-xs">GET /api/v1/health/database</code>
            </CardDescription>
          </CardHeader>
          <CardContent>
            {dbHealthQuery.isLoading ? (
              <LoadingState rows={4} />
            ) : dbHealthQuery.isError ? (
              <ErrorState
                title="Database health probe failed"
                error={dbHealthQuery.error}
                onRetry={() => void dbHealthQuery.refetch()}
              />
            ) : dbHealthQuery.data ? (
              <div className="space-y-2 text-xs">
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">Dialect &amp; Reachable</span>
                  <span className="font-mono">
                    {dbHealthQuery.data.dialect} ·{" "}
                    {dbHealthQuery.data.reachable ? "reachable" : "unreachable"}
                  </span>
                </div>
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">Query Latency</span>
                  <span className="font-mono tabular-nums">
                    {dbHealthQuery.data.latency_ms !== null
                      ? `${dbHealthQuery.data.latency_ms.toFixed(2)} ms`
                      : "N/A"}
                  </span>
                </div>
                <div className="flex justify-between rounded border border-border bg-raised/50 px-3 py-2">
                  <span className="text-muted-foreground">PostGIS / pgvector</span>
                  <span className="font-mono">
                    postgis: {String(dbHealthQuery.data.extensions.postgis ?? "n/a")} · pgvector:{" "}
                    {String(dbHealthQuery.data.extensions.pgvector ?? "n/a")}
                  </span>
                </div>
                <div className="rounded border border-border bg-raised/50 px-3 py-2 text-muted-foreground">
                  {dbHealthQuery.data.message}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>

      {/* Row 3: AI & CV Subsystem Registry */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Cpu className="size-4 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
            <CardTitle>AI, CV Services &amp; Agent Readiness</CardTitle>
          </div>
          <CardDescription>
            Live capability matrix from{" "}
            <code className="font-mono text-xs">GET /api/v1/ai/status</code>. Unintegrated CV models are explicitly marked rather than simulated.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {aiStatusQuery.isLoading ? (
            <LoadingState rows={5} />
          ) : aiStatusQuery.isError ? (
            <ErrorState
              title="AI status endpoint unavailable"
              error={aiStatusQuery.error}
              onRetry={() => void aiStatusQuery.refetch()}
            />
          ) : aiStatusQuery.data ? (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
                <div className="rounded-md border border-border bg-raised/40 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">Gemini LLM</span>
                    <StatusBadge
                      status={
                        aiStatusQuery.data.gemini.configured
                          ? "ready"
                          : "unconfigured"
                      }
                    />
                  </div>
                  <p className="mt-1.5 font-mono text-xs text-muted-foreground">
                    {aiStatusQuery.data.gemini.model} · {aiStatusQuery.data.gemini.sdk}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-raised/40 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">RAG Pipeline</span>
                    <StatusBadge
                      status={
                        aiStatusQuery.data.rag.embeddings_configured
                          ? "ready"
                          : "unconfigured"
                      }
                      label={aiStatusQuery.data.rag.status}
                    />
                  </div>
                  <p className="mt-1.5 font-mono text-xs text-muted-foreground">
                    {aiStatusQuery.data.rag.vector_backend}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-raised/40 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">Logical Agents</span>
                    <StatusBadge status="ready" label={`${aiStatusQuery.data.agents.length} Ready`} />
                  </div>
                  <p className="mt-1.5 font-mono text-xs text-muted-foreground truncate">
                    {aiStatusQuery.data.agents.map((a) => a.name).join(", ")}
                  </p>
                </div>
              </div>

              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>CV Service Interface</TableHead>
                    <TableHead>Target Stack</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Implementation Note</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {aiStatusQuery.data.cv_services.map((svc) => (
                    <TableRow key={svc.name}>
                      <TableCell className="font-mono text-xs font-semibold">
                        {svc.name}
                      </TableCell>
                      <TableCell className="font-mono text-xs text-muted-foreground">
                        {svc.target_stack}
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={svc.status} />
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {svc.message}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Row 4: Reference Material Presets */}
      <Card>
        <CardHeader>
          <CardTitle>Reference Material Presets Catalog</CardTitle>
          <CardDescription>
            Standard densities, unit prices, and default compaction/wastage factors used by the deterministic estimator
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code</TableHead>
                <TableHead>Material Name</TableHead>
                <TableHead>Category</TableHead>
                <TableHead className="text-right">Density (kg/m³)</TableHead>
                <TableHead className="text-right">Ref. Price / kg</TableHead>
                <TableHead className="text-right">Compaction %</TableHead>
                <TableHead className="text-right">Wastage %</TableHead>
                <TableHead>Engineering Notes</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {MATERIAL_PRESETS.map((preset) => (
                <TableRow key={preset.code}>
                  <TableCell className="font-mono text-xs font-semibold whitespace-nowrap">
                    {preset.code}
                  </TableCell>
                  <TableCell className="font-medium text-foreground">
                    {preset.name}
                  </TableCell>
                  <TableCell className="capitalize text-muted-foreground">
                    {preset.category}
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums">
                    {formatNumber(preset.compactedDensityKgM3, 0)}
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums">
                    {formatCurrency(preset.pricePerKgUsd, "USD", 2)}
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums">
                    {preset.defaultCompactionPct}%
                  </TableCell>
                  <TableCell className="text-right font-mono tabular-nums">
                    {preset.defaultWastagePct}%
                  </TableCell>
                  <TableCell className="max-w-64 text-xs text-muted-foreground">
                    {preset.notes}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </motion.div>
  );
}
