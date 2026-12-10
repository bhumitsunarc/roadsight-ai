"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  Bell,
  BookOpen,
  Building2,
  FileText,
  KeyRound,
  Monitor,
  Moon,
  SlidersHorizontal,
  Sun,
  Trash2,
  UploadCloud,
  UserCheck,
} from "lucide-react";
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
  useDeleteKnowledgeDocumentMutation,
  useKnowledgeDocumentsQuery,
  useUploadKnowledgeDocumentMutation,
} from "@/lib/api/endpoints";
import { isClerkConfigured, useAppAuth } from "@/lib/auth";
import { MATERIAL_PRESETS } from "@/lib/materials";
import { formatDateTime } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import {
  markAllNotificationsRead,
  setTheme,
  type ThemeMode,
} from "@/store/slices/uiSlice";
import {
  setDefaultCurrency,
  setDefaultInspectorName,
  setDefaultMaterialCode,
  setOrganizationName,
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

  // Repair guideline upload state
  const guidelineInputRef = React.useRef<HTMLInputElement>(null);
  const [guidelineTitle, setGuidelineTitle] = React.useState("");
  const [guidelineFile, setGuidelineFile] = React.useState<File | null>(null);

  const docsQuery = useKnowledgeDocumentsQuery(1, 50);
  const uploadDocMutation = useUploadKnowledgeDocumentMutation();
  const deleteDocMutation = useDeleteKnowledgeDocumentMutation();

  const handleGuidelineUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!guidelineFile) {
      toast.error("Please select a repair guideline file first");
      return;
    }

    try {
      const res = await uploadDocMutation.mutateAsync({
        file: guidelineFile,
        title: guidelineTitle.trim() || undefined,
        documentType: "repair_guideline",
      });
      toast.success("Repair guideline saved", {
        description: `${res.title} is now active for pothole material recommendations.`,
      });
      setGuidelineFile(null);
      setGuidelineTitle("");
      if (guidelineInputRef.current) {
        guidelineInputRef.current.value = "";
      }
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not upload repair guideline.";
      toast.error("Upload failed", { description: msg });
    }
  };

  const handleDeleteGuideline = async (docId: string, docTitle: string) => {
    try {
      await deleteDocMutation.mutateAsync(docId);
      toast.success("Guideline removed", { description: docTitle });
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Could not delete guideline.";
      toast.error("Removal failed", { description: msg });
    }
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const docs = docsQuery.data?.items ?? [];

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage your workspace appearance, units, account access, report defaults, and road repair guidelines."
      />

      {/* Row 1: Workspace Preferences & Authentication (Clerk) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex items-center gap-2">
              <SlidersHorizontal
                className="size-4 text-muted-foreground"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <CardTitle>Workspace Preferences</CardTitle>
            </div>
            <CardDescription>
              Customize theme, measurement units, currency, and default repair material.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-theme">Appearance Theme</Label>
                <Select
                  value={uiTheme}
                  onValueChange={(val) => {
                    dispatch(setTheme(val as ThemeMode));
                    const label =
                      val === "system"
                        ? "Match System"
                        : val === "dark"
                          ? "Dark Mode"
                          : "Light Mode";
                    toast.success(`Theme set to ${label}`);
                  }}
                >
                  <SelectTrigger id="pref-theme">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="light">
                      <span className="inline-flex items-center gap-2">
                        <Sun className="size-3.5" aria-hidden="true" />
                        <span>Light Mode</span>
                      </span>
                    </SelectItem>
                    <SelectItem value="dark">
                      <span className="inline-flex items-center gap-2">
                        <Moon className="size-3.5" aria-hidden="true" />
                        <span>Dark Mode</span>
                      </span>
                    </SelectItem>
                    <SelectItem value="system">
                      <span className="inline-flex items-center gap-2">
                        <Monitor className="size-3.5" aria-hidden="true" />
                        <span>Match System Theme</span>
                      </span>
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-unit-system">Measurement Units</Label>
                <Select
                  value={workspace.unitSystem}
                  onValueChange={(val) => {
                    dispatch(setUnitSystem(val as UnitSystem));
                    toast.success(`Measurement units set to ${val}`);
                  }}
                >
                  <SelectTrigger id="pref-unit-system">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="metric">Metric (m, mm, kg)</SelectItem>
                    <SelectItem value="imperial">Imperial (ft, in, lb)</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-currency">Currency</Label>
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
                <Label htmlFor="pref-material">Preferred Repair Material</Label>
                <Select
                  value={workspace.defaultMaterialCode}
                  onValueChange={(val) => {
                    dispatch(setDefaultMaterialCode(val));
                    toast.success("Preferred repair material updated");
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
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-raised/50 px-3 py-2.5 text-xs">
              <span className="inline-flex items-center gap-2 text-muted-foreground">
                <Bell
                  className="size-4 text-muted-foreground"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <span>
                  Unread notifications:{" "}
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
                <KeyRound
                  className="size-4 text-muted-foreground"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <CardTitle>Authentication (Clerk)</CardTitle>
              </div>
              <StatusBadge
                status={clerkEnabled ? "configured" : "unconfigured"}
                label={clerkEnabled ? "Active" : "Guest Preview"}
              />
            </div>
            <CardDescription>
              Manage your signed-in account and access session.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4 text-xs">
            <div className="space-y-1.5 rounded-md border border-border bg-raised/50 p-3.5">
              <div className="flex items-center gap-2 font-medium text-sm text-foreground">
                <UserCheck
                  className="size-4 text-primary"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <span>{auth.user?.fullName || "Guest User"}</span>
              </div>
              <p className="text-muted-foreground">
                {auth.user?.email || "No email associated with current session"}
              </p>
              <p className="text-muted-foreground">
                Status:{" "}
                <span className="font-medium text-foreground">
                  {auth.isSignedIn ? "Signed in via Clerk" : "Preview session"}
                </span>
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" asChild>
                <Link href="/sign-in">Sign In / Switch Account</Link>
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link href="/sign-up">Create Account</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Row 2: Report Branding & Company Repair Guidelines */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Building2
                className="size-4 text-muted-foreground"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <CardTitle>Report Header &amp; Inspector Defaults</CardTitle>
            </div>
            <CardDescription>
              Displayed on generated pothole repair reports and printable PDFs.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="pref-org-name">Organization / Municipality Name</Label>
              <Input
                id="pref-org-name"
                value={workspace.organizationName}
                onChange={(e) => dispatch(setOrganizationName(e.target.value))}
                placeholder="Municipal Road Maintenance"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pref-inspector-name">Default Inspector Name</Label>
              <Input
                id="pref-inspector-name"
                value={workspace.defaultInspectorName}
                onChange={(e) => dispatch(setDefaultInspectorName(e.target.value))}
                placeholder="Field Operations Team"
              />
            </div>
            <p className="text-xs text-muted-foreground">
              Changes save automatically and appear in newly printed inspection reports.
            </p>
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex items-center gap-2">
              <BookOpen
                className="size-4 text-muted-foreground"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <CardTitle>Company Repair Guidelines</CardTitle>
            </div>
            <CardDescription>
              Upload your repair manual or material rules (.txt, .md, .pdf, .docx, .csv). RoadSight references these guidelines automatically when recommending repair materials for uploaded pothole photos.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={handleGuidelineUpload}
              className="grid grid-cols-1 gap-3 rounded-md border border-border bg-raised/40 p-3 sm:grid-cols-12 sm:items-end"
            >
              <div className="space-y-1.5 sm:col-span-5">
                <Label htmlFor="guideline-title">Guideline Title (optional)</Label>
                <Input
                  id="guideline-title"
                  placeholder="City Patching Standard 2026"
                  value={guidelineTitle}
                  onChange={(e) => setGuidelineTitle(e.target.value)}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-4">
                <Label htmlFor="guideline-file">Document File</Label>
                <Input
                  id="guideline-file"
                  ref={guidelineInputRef}
                  type="file"
                  accept=".txt,.md,.markdown,.csv,.json,.pdf,.docx,.xlsx"
                  onChange={(e) => setGuidelineFile(e.target.files?.[0] ?? null)}
                />
              </div>
              <div className="sm:col-span-3">
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  className="w-full"
                  disabled={uploadDocMutation.isPending}
                >
                  <UploadCloud className="size-4" aria-hidden="true" />
                  <span>
                    {uploadDocMutation.isPending ? "Uploading..." : "Add Guideline"}
                  </span>
                </Button>
              </div>
            </form>

            {docsQuery.isLoading ? (
              <LoadingState rows={3} />
            ) : docsQuery.isError ? (
              <ErrorState
                title="Unable to load repair guidelines"
                error={docsQuery.error}
                onRetry={() => void docsQuery.refetch()}
              />
            ) : docs.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No custom guidelines uploaded"
                description="Default road engineering material rules are active. Upload your agency manual above if you want customized patching guidelines."
              />
            ) : (
              <div className="divide-y divide-border rounded-md border border-border">
                {docs.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium text-foreground">{doc.title}</p>
                      <p className="truncate text-muted-foreground">
                        {doc.source_filename} · {doc.chunk_count} sections · Added{" "}
                        {formatDateTime(doc.created_at)}
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      aria-label={`Remove ${doc.title}`}
                      onClick={() => void handleDeleteGuideline(doc.id, doc.title)}
                      disabled={deleteDocMutation.isPending}
                    >
                      <Trash2 className="size-4 text-muted-foreground hover:text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
}
