"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Camera,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileImage,
  FileText,
  Package,
  RefreshCw,
  Ruler,
  Search,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import { toast } from "sonner";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { resolveBackendMediaUrl } from "@/lib/api/client";
import {
  useAnalyzePotholeMutation,
  useInspectionDetailQuery,
  useInspectionsQuery,
} from "@/lib/api/endpoints";
import type {
  InspectionStatus,
  PotholeImageAnalysisResponse,
} from "@/lib/api/types";
import { MATERIAL_PRESETS } from "@/lib/materials";
import { cn, formatBytes, formatCurrency, formatDateTime } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { addNotification } from "@/store/slices/uiSlice";

const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;
const ALLOWED_IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"];
const ALLOWED_IMAGE_MIMES = new Set(["image/jpeg", "image/png", "image/webp"]);

function validateImageFile(file: File): string | null {
  if (file.size === 0) {
    return "The selected file is empty. Please choose a valid road photograph.";
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return `File size (${formatBytes(file.size)}) exceeds the 50 MB limit.`;
  }
  const lower = file.name.toLowerCase();
  const hasExt = ALLOWED_IMAGE_EXTENSIONS.some((ext) => lower.endsWith(ext));
  const hasMime = file.type ? ALLOWED_IMAGE_MIMES.has(file.type.toLowerCase()) : true;
  if (!hasExt || !hasMime) {
    return "Please select a road photograph in JPG, PNG, or WebP format.";
  }
  return null;
}

export function InspectionsWorkspace() {
  const dispatch = useAppDispatch();
  const shouldReduceMotion = useReducedMotion();
  const workspaceCurrency = useAppSelector(
    (state) => state.workspace.defaultCurrency
  );

  // History list state
  const [searchInput, setSearchInput] = React.useState("");
  const [debouncedSearch, setDebouncedSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"all" | InspectionStatus>("all");
  const [page, setPage] = React.useState(1);
  const [selectedInspectionId, setSelectedInspectionId] = React.useState<string | null>(
    null
  );

  // Upload & Analyze form state
  const fileInputRef = React.useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = React.useState(false);
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = React.useState<string | null>(null);
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = React.useState(0);
  const [roadName, setRoadName] = React.useState("");
  const [preferredMaterial, setPreferredMaterial] = React.useState<string>("auto");
  const [visionModel, setVisionModel] = React.useState<string>("auto");
  const [notes, setNotes] = React.useState("");
  const [showCalibrationOpts, setShowCalibrationOpts] = React.useState(false);
  const [surfaceCondition, setSurfaceCondition] = React.useState("unknown");
  const [roadSurfaceType, setRoadSurfaceType] = React.useState("asphalt");
  const [repairUrgency, setRepairUrgency] = React.useState("permanent");
  const [baseLayerDamaged, setBaseLayerDamaged] = React.useState(false);
  const [manualLengthM, setManualLengthM] = React.useState("");
  const [manualWidthM, setManualWidthM] = React.useState("");
  const [manualDepthM, setManualDepthM] = React.useState("");
  const [analysisResult, setAnalysisResult] =
    React.useState<PotholeImageAnalysisResponse | null>(null);

  React.useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  React.useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const objUrl = URL.createObjectURL(selectedFile);
    setPreviewUrl(objUrl);
    return () => URL.revokeObjectURL(objUrl);
  }, [selectedFile]);

  const inspectionsQuery = useInspectionsQuery({
    page,
    page_size: 10,
    status: statusFilter === "all" ? undefined : statusFilter,
    search: debouncedSearch || undefined,
  });
  const detailQuery = useInspectionDetailQuery(selectedInspectionId);
  const analyzeMutation = useAnalyzePotholeMutation();

  const handleFileSelection = (file: File | undefined | null) => {
    setFileError(null);
    setUploadProgress(0);
    if (!file) return;
    const msg = validateImageFile(file);
    if (msg) {
      setSelectedFile(null);
      setFileError(msg);
      return;
    }
    setSelectedFile(file);
    setAnalysisResult(null);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    handleFileSelection(e.dataTransfer.files?.[0]);
  };

  const handleAnalyzeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setFileError("Please choose or drop a pothole photograph first.");
      return;
    }
    const msg = validateImageFile(selectedFile);
    if (msg) {
      setFileError(msg);
      return;
    }

    setFileError(null);
    setUploadProgress(0);

    try {
      const res = await analyzeMutation.mutateAsync({
        file: selectedFile,
        roadName: roadName.trim() || undefined,
        materialCode: preferredMaterial === "auto" ? undefined : preferredMaterial,
        visionModel,
        currency: workspaceCurrency || "USD",
        notes: notes.trim() || undefined,
        surfaceCondition,
        roadSurfaceType,
        repairUrgency,
        baseLayerDamaged,
        manualLengthM: manualLengthM.trim() ? Number(manualLengthM) : undefined,
        manualWidthM: manualWidthM.trim() ? Number(manualWidthM) : undefined,
        manualDepthM: manualDepthM.trim() ? Number(manualDepthM) : undefined,
        onProgress: setUploadProgress,
      });

      setAnalysisResult(res);
      dispatch(
        addNotification({
          id: `analysis-${res.inspection_id}`,
          title: res.pothole_detected
            ? `Pothole analyzed (${res.total_mass_kg.toFixed(1)} kg needed)`
            : "Road photo analyzed",
          description: res.condition_summary,
          severity: res.pothole_detected ? "success" : "info",
          timestamp: new Date().toISOString(),
          read: false,
          href: res.report_id ? `/reports?reportId=${res.report_id}` : "/potholes",
        })
      );

      if (res.pothole_detected) {
        toast.success("Analysis complete & logged", {
          description: `${res.total_mass_kg.toFixed(1)} kg repair material calculated and report generated.`,
        });
      } else {
        toast.info("Photo reviewed", {
          description: "No pothole defect was detected in the uploaded image.",
        });
      }
    } catch (err) {
      const apiErr =
        err && typeof err === "object"
          ? (err as { message?: string; details?: Record<string, unknown> })
          : {};
      const detailErr =
        apiErr.details && typeof apiErr.details.error === "string"
          ? ` (${apiErr.details.error})`
          : "";
      const message = `${apiErr.message || "Could not analyze the uploaded image."}${detailErr}`;
      setFileError(message);
      toast.error("Analysis failed", { description: message });
    }
  };

  const inspections = inspectionsQuery.data?.items ?? [];
  const totalPages = inspectionsQuery.data?.total_pages ?? 0;

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: [0.22, 1, 0.36, 1] as const },
      };

  const resolvedResultImg = resolveBackendMediaUrl(analysisResult?.image_url);

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Inspect Road Photo"
        description="Upload a pothole photo to analyze damage dimensions, match repair guidelines, calculate required materials in kilograms, and automatically generate a repair report."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void inspectionsQuery.refetch()}
            disabled={inspectionsQuery.isFetching}
          >
            <RefreshCw
              className={cn("size-3.5", inspectionsQuery.isFetching && "animate-spin")}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        }
      />

      {/* Upload + Instant Analysis Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Upload Form Card */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Upload Pothole Photograph</CardTitle>
            <CardDescription>
              Supported images: JPG, PNG, or WebP (up to 50 MB)
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAnalyzeSubmit} className="space-y-4">
              <div
                role="button"
                tabIndex={0}
                onClick={() => fileInputRef.current?.click()}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    fileInputRef.current?.click();
                  }
                }}
                onDragEnter={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                className={cn(
                  "flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-6 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  isDragging
                    ? "border-primary bg-primary/5"
                    : "border-border bg-raised/30 hover:bg-raised/60"
                )}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  className="sr-only"
                  aria-label="Choose pothole photo"
                  onChange={(e) => handleFileSelection(e.target.files?.[0])}
                />

                {previewUrl ? (
                  <div className="w-full space-y-3">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={previewUrl}
                      alt="Selected road photograph preview"
                      className="mx-auto max-h-48 w-auto rounded-md border border-border object-contain"
                    />
                    <div className="flex items-center justify-center gap-2 text-xs text-muted-foreground">
                      <FileImage className="size-4 text-primary" />
                      <span className="max-w-[200px] truncate font-medium text-foreground">
                        {selectedFile?.name}
                      </span>
                      <span>
                        ({selectedFile ? formatBytes(selectedFile.size) : ""})
                      </span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedFile(null);
                          setFileError(null);
                          if (fileInputRef.current) fileInputRef.current.value = "";
                        }}
                        aria-label="Clear selected photo"
                        className="rounded p-1 hover:bg-muted"
                      >
                        <X className="size-3.5" />
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <UploadCloud className="size-8 text-muted-foreground" strokeWidth={1.5} />
                    <p className="mt-2 text-sm font-medium text-foreground">
                      Drag and drop a pothole photo here, or click to browse
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Photo will be analyzed and saved to your Potholes log &amp; Reports
                    </p>
                  </>
                )}
              </div>

              {fileError && (
                <Alert variant="destructive">
                  <AlertOctagon className="size-4" />
                  <AlertTitle>Unable to Process Photo</AlertTitle>
                  <AlertDescription>{fileError}</AlertDescription>
                </Alert>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="road-name">Road / Street Location (optional)</Label>
                <Input
                  id="road-name"
                  placeholder="e.g. Oak Avenue near Mile 4"
                  value={roadName}
                  onChange={(e) => setRoadName(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="preferred-material">Repair Material</Label>
                <Select
                  value={preferredMaterial}
                  onValueChange={setPreferredMaterial}
                >
                  <SelectTrigger id="preferred-material">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">
                      Auto-recommend using AI &amp; Guidelines
                    </SelectItem>
                    {MATERIAL_PRESETS.map((preset) => (
                      <SelectItem key={preset.code} value={preset.code}>
                        {preset.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="vision-model">Image Analysis Model</Label>
                <Select value={visionModel} onValueChange={setVisionModel}>
                  <SelectTrigger id="vision-model">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">
                      Auto (Best Available with Fallback)
                    </SelectItem>
                    <SelectItem value="gemini-3.5-flash">
                      Gemini 3.5 Flash
                    </SelectItem>
                    <SelectItem value="gemini-3.5-flash-lite">
                      Gemini 3.5 Flash Lite (Fast)
                    </SelectItem>
                    <SelectItem value="gemini-3.8-flash">
                      Gemini 3.8 Flash
                    </SelectItem>
                    <SelectItem value="openai_compatible">
                      OpenAI / OpenRouter / Groq / Ollama (.env)
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="field-notes">Notes (optional)</Label>
                <Textarea
                  id="field-notes"
                  rows={2}
                  placeholder="Optional details such as traffic volume, standing water, or lane position"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>

              <div className="rounded-md border border-border bg-raised/20 p-3">
                <button
                  type="button"
                  onClick={() => setShowCalibrationOpts((prev) => !prev)}
                  className="flex w-full items-center justify-between text-xs font-medium text-foreground"
                >
                  <span>Site Conditions &amp; Field Measurements (optional)</span>
                  <span className="text-muted-foreground">
                    {showCalibrationOpts ? "Hide" : "Configure"}
                  </span>
                </button>

                {showCalibrationOpts && (
                  <div className="mt-3 space-y-3 border-t border-border pt-3 text-xs">
                    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                      <div className="space-y-1">
                        <Label htmlFor="site-moisture" className="text-xs">
                          Moisture
                        </Label>
                        <Select value={surfaceCondition} onValueChange={setSurfaceCondition}>
                          <SelectTrigger id="site-moisture" className="h-8 text-xs">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="unknown">Auto-detect</SelectItem>
                            <SelectItem value="dry">Dry</SelectItem>
                            <SelectItem value="damp">Damp</SelectItem>
                            <SelectItem value="wet">Wet</SelectItem>
                            <SelectItem value="standing_water">Standing Water</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>

                      <div className="space-y-1">
                        <Label htmlFor="site-surface" className="text-xs">
                          Road Surface
                        </Label>
                        <Select value={roadSurfaceType} onValueChange={setRoadSurfaceType}>
                          <SelectTrigger id="site-surface" className="h-8 text-xs">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="asphalt">Asphalt</SelectItem>
                            <SelectItem value="concrete">Concrete</SelectItem>
                            <SelectItem value="composite">Composite</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>

                      <div className="space-y-1">
                        <Label htmlFor="site-urgency" className="text-xs">
                          Repair Type
                        </Label>
                        <Select value={repairUrgency} onValueChange={setRepairUrgency}>
                          <SelectTrigger id="site-urgency" className="h-8 text-xs">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="permanent">Permanent</SelectItem>
                            <SelectItem value="temporary">Temporary</SelectItem>
                            <SelectItem value="emergency">Emergency</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>

                    <label className="flex items-center gap-2 text-xs text-foreground">
                      <input
                        type="checkbox"
                        checked={baseLayerDamaged}
                        onChange={(e) => setBaseLayerDamaged(e.target.checked)}
                        className="rounded border-border"
                      />
                      <span>Base layer / crushed aggregate course exposed or damaged</span>
                    </label>

                    <div className="space-y-1.5">
                      <span className="block text-[11px] font-medium text-muted-foreground">
                        Measured Dimensions on-site in meters (leave blank for approximate AI visual estimate)
                      </span>
                      <div className="grid grid-cols-3 gap-2">
                        <Input
                          type="number"
                          step="0.01"
                          min="0.05"
                          placeholder="Length (m)"
                          value={manualLengthM}
                          onChange={(e) => setManualLengthM(e.target.value)}
                          className="h-8 text-xs font-mono"
                        />
                        <Input
                          type="number"
                          step="0.01"
                          min="0.05"
                          placeholder="Width (m)"
                          value={manualWidthM}
                          onChange={(e) => setManualWidthM(e.target.value)}
                          className="h-8 text-xs font-mono"
                        />
                        <Input
                          type="number"
                          step="0.005"
                          min="0.01"
                          placeholder="Depth (m)"
                          value={manualDepthM}
                          onChange={(e) => setManualDepthM(e.target.value)}
                          className="h-8 text-xs font-mono"
                        />
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {analyzeMutation.isPending && (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span>Uploading &amp; analyzing pothole photo...</span>
                    <span className="font-mono tabular-nums">{uploadProgress}%</span>
                  </div>
                  <Progress value={Math.max(uploadProgress, 25)} />
                </div>
              )}

              <Button
                type="submit"
                variant="primary"
                className="w-full"
                disabled={analyzeMutation.isPending || !selectedFile}
              >
                <Sparkles className="size-4" aria-hidden="true" />
                <span>
                  {analyzeMutation.isPending
                    ? "Analyzing & Calculating Materials..."
                    : "Analyze Photo & Calculate Materials"}
                </span>
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Analysis Output Card */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Analysis &amp; Material Requirements</CardTitle>
            <CardDescription>
              Results automatically update your Potholes log and generate a printable Report
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!analysisResult ? (
              <EmptyState
                icon={Camera}
                title="Ready to inspect a road photo"
                description="Upload a pothole photograph on the left to detect the defect, estimate dimensions, calculate repair material weight in kilograms, and generate a full report."
              />
            ) : (
              <div className="space-y-5">
                <div className="flex flex-col gap-4 rounded-lg border border-border bg-raised/30 p-4 sm:flex-row">
                  {resolvedResultImg && (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img
                      src={resolvedResultImg}
                      alt="Analyzed road pothole"
                      className="h-32 w-full rounded-md border border-border object-cover sm:w-44 shrink-0"
                    />
                  )}
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        status={analysisResult.severity}
                        label={
                          analysisResult.pothole_detected
                            ? `${analysisResult.severity} severity`
                            : "No pothole detected"
                        }
                      />
                      <Badge variant="outline" className="capitalize">
                        {analysisResult.damage_type.replace(/_/g, " ")}
                      </Badge>
                      <span className="font-mono text-xs text-muted-foreground tabular-nums">
                        {Math.round(analysisResult.confidence_score * 100)}% confidence
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed text-foreground">
                      {analysisResult.condition_summary}
                    </p>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {analysisResult.material_rationale}
                    </p>
                  </div>
                </div>

                {analysisResult.pothole_detected && analysisResult.measurements && (
                  <>
                    {/* Uncalibrated Warning Banner */}
                    {(analysisResult.measurements.calibration_status === "uncalibrated" ||
                      (analysisResult.warnings && analysisResult.warnings.length > 0)) && (
                      <Alert variant="warning">
                        <AlertTriangle className="size-4" />
                        <AlertTitle>Approximate Uncalibrated Dimensions</AlertTitle>
                        <AlertDescription>
                          {analysisResult.warnings?.[0] ||
                            "Measurements come from a single uncalibrated RGB photo and are approximate only. Verify on-site before dispatching material."}
                        </AlertDescription>
                      </Alert>
                    )}

                    {/* Recommended Repair Method */}
                    {analysisResult.recommended_method && (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-raised/20 px-3.5 py-2.5 text-xs">
                        <div>
                          <span className="text-muted-foreground">Recommended Method: </span>
                          <strong className="text-foreground">
                            {analysisResult.recommended_method}
                          </strong>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge status={analysisResult.measurements.verification_status} />
                          <Badge variant="outline" className="font-mono text-[11px] tabular-nums">
                            Dim. confidence:{" "}
                            {Math.round(
                              (analysisResult.measurement_confidence ??
                                analysisResult.measurements.measurement_confidence ??
                                0.4) * 100
                            )}
                            %
                          </Badge>
                        </div>
                      </div>
                    )}

                    {/* Dimensions */}
                    <div>
                      <h3 className="mb-2 flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        <span className="flex items-center gap-1.5">
                          <Ruler className="size-3.5" aria-hidden="true" />
                          <span>
                            Dimensions (
                            {analysisResult.measurements.verification_status ===
                            "physically_verified"
                              ? "Physically Verified"
                              : "Approximate Estimate"}
                            )
                          </span>
                        </span>
                        <span className="font-mono lowercase">
                          {analysisResult.measurements.shape_mode.replace(/_/g, " ")}
                        </span>
                      </h3>
                      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Length</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {analysisResult.measurements.length_m.toFixed(2)} m
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Width</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {analysisResult.measurements.width_m.toFixed(2)} m
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Depth</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {Math.round(analysisResult.measurements.depth_m * 1000)} mm
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Area</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {analysisResult.measurements.surface_area_m2.toFixed(3)} m²
                          </div>
                        </div>
                        <div className="rounded-md border border-border bg-card p-3">
                          <div className="text-xs text-muted-foreground">Volume</div>
                          <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                            {analysisResult.measurements.volume_m3.toFixed(4)} m³
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Materials in kg */}
                    <div>
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          <Package className="size-3.5" aria-hidden="true" />
                          <span>Materials Needed</span>
                        </h3>
                        <span className="font-mono text-xs font-semibold text-foreground tabular-nums">
                          Total: {analysisResult.total_mass_kg.toFixed(2)} kg ·{" "}
                          {formatCurrency(
                            analysisResult.total_estimated_cost,
                            analysisResult.currency
                          )}
                        </span>
                      </div>
                      <div className="overflow-x-auto rounded-md border border-border">
                        <Table>
                          <TableHeader>
                            <TableRow className="bg-muted/40">
                              <TableHead>Material</TableHead>
                              <TableHead>Basis / Density</TableHead>
                              <TableHead className="text-right">Allowance</TableHead>
                              <TableHead className="text-right">Quantity</TableHead>
                              <TableHead className="text-right">Indicative Cost</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {analysisResult.materials.map((mat, idx) => (
                              <TableRow key={`${mat.material_code}-${idx}`}>
                                <TableCell>
                                  <div className="font-medium text-foreground">
                                    {mat.material_name}
                                  </div>
                                  <div className="text-[11px] text-muted-foreground">
                                    {mat.role === "primary_fill"
                                      ? "Primary Patch Mix"
                                      : mat.role === "base_layer"
                                        ? "Base Layer Course"
                                        : "Edge Bonding Coat"}
                                  </div>
                                </TableCell>
                                <TableCell className="font-mono text-xs text-muted-foreground">
                                  {mat.calculation_basis === "treated_surface_area" &&
                                  mat.application_rate_kg_m2
                                    ? `${mat.application_rate_kg_m2.toFixed(2)} kg/m²`
                                    : `${mat.compacted_density_kg_m3} kg/m³`}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {mat.applicable_allowance_factor.toFixed(2)}×
                                </TableCell>
                                <TableCell className="text-right font-mono text-sm font-semibold tabular-nums">
                                  {mat.mass_kg.toFixed(2)} kg
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">
                                  {mat.price_available === false
                                    ? "Unavailable"
                                    : formatCurrency(mat.estimated_cost, mat.currency)}
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    </div>

                    {/* Rule Explanations & Excluded Materials */}
                    {((analysisResult.recommendation_reasons?.length ?? 0) > 0 ||
                      (analysisResult.excluded_materials?.length ?? 0) > 0) && (
                      <div className="rounded-md border border-border bg-card p-3.5 text-xs space-y-2">
                        <h4 className="font-semibold uppercase tracking-wider text-muted-foreground">
                          Material Selection Rationale
                        </h4>
                        <ul className="list-disc space-y-1 pl-4 text-foreground">
                          {(analysisResult.recommendation_reasons ?? []).map((r, i) => (
                            <li key={i}>{r}</li>
                          ))}
                        </ul>
                        {(analysisResult.excluded_materials ?? []).map((ex, i) => (
                          <p key={i} className="text-muted-foreground">
                            <strong>Skipped {ex.material_code.replace(/_/g, " ")}:</strong>{" "}
                            {ex.reason}
                          </p>
                        ))}
                      </div>
                    )}

                    {/* Recommended Steps */}
                    {analysisResult.recommended_repair_steps.length > 0 && (
                      <div className="rounded-md border border-border bg-raised/20 p-3.5">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Recommended Repair Steps
                        </h4>
                        <ol className="mt-2 list-decimal space-y-1 pl-4 text-xs leading-relaxed text-foreground">
                          {analysisResult.recommended_repair_steps.map((step, i) => (
                            <li key={i}>{step}</li>
                          ))}
                        </ol>
                      </div>
                    )}

                    {/* Applied Guidelines from RAG */}
                    {analysisResult.rag_context_used &&
                      analysisResult.rag_citations.length > 0 && (
                        <div className="rounded-md border border-border bg-card p-3.5 text-xs">
                          <div className="flex items-center gap-1.5 font-semibold text-foreground">
                            <BookOpen className="size-3.5 text-primary" />
                            <span>Referenced Company Repair Guidelines</span>
                          </div>
                          <ul className="mt-2 space-y-1.5 text-muted-foreground">
                            {analysisResult.rag_citations.map((cit, idx) => (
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

                    {/* Next Action Links */}
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <Button asChild variant="primary" size="sm">
                        <Link
                          href={
                            analysisResult.report_id
                              ? `/reports?reportId=${analysisResult.report_id}`
                              : "/reports"
                          }
                        >
                          <FileText className="size-4" aria-hidden="true" />
                          <span>Open Generated Report</span>
                        </Link>
                      </Button>
                      <Button asChild variant="outline" size="sm">
                        <Link href="/potholes">
                          <AlertTriangle className="size-4" aria-hidden="true" />
                          <span>View in Potholes Log</span>
                          <ArrowRight className="size-3.5" aria-hidden="true" />
                        </Link>
                      </Button>
                    </div>
                  </>
                )}

                {!analysisResult.pothole_detected && (
                  <Alert variant="info">
                    <CheckCircle2 className="size-4" />
                    <AlertTitle>No Pothole Found</AlertTitle>
                    <AlertDescription>
                      The uploaded photo was saved in inspection history, and no pothole repair log was created because no pavement cavity was detected.
                    </AlertDescription>
                  </Alert>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Inspection Upload History */}
      <Card>
        <CardHeader className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Recent Road Inspections</CardTitle>
            <CardDescription>
              History of uploaded road photos and completed defect inspections
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-56">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                aria-label="Search inspections"
                placeholder="Search road or title..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                className="h-8 pl-8 text-xs"
              />
            </div>
            <Select
              value={statusFilter}
              onValueChange={(v) => {
                setStatusFilter(v as "all" | InspectionStatus);
                setPage(1);
              }}
            >
              <SelectTrigger className="h-8 w-36 text-xs" aria-label="Filter status">
                <SelectValue placeholder="All Statuses" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Statuses</SelectItem>
                <SelectItem value="completed">Completed</SelectItem>
                <SelectItem value="uploaded">Uploaded</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardHeader>

        <CardContent className="pt-4">
          {inspectionsQuery.isLoading ? (
            <LoadingState rows={4} />
          ) : inspectionsQuery.isError ? (
            <ErrorState
              title="Unable to load inspections"
              error={inspectionsQuery.error}
              onRetry={() => void inspectionsQuery.refetch()}
            />
          ) : inspections.length === 0 ? (
            <EmptyState
              icon={Camera}
              title="No inspections recorded yet"
              description="Upload a pothole photograph above to analyze road damage, calculate required materials, and log your first inspection."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow className="bg-muted/40">
                      <TableHead>Inspection</TableHead>
                      <TableHead>Location</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Photos</TableHead>
                      <TableHead className="text-right">Potholes</TableHead>
                      <TableHead>Date</TableHead>
                      <TableHead className="text-right">Details</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {inspections.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-medium text-foreground">
                          {item.title}
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {item.road_name_snapshot || "—"}
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={item.status} />
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs tabular-nums">
                          {item.image_count}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs tabular-nums">
                          {item.pothole_count}
                        </TableCell>
                        <TableCell className="whitespace-nowrap font-mono text-xs text-muted-foreground tabular-nums">
                          {formatDateTime(item.created_at)}
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedInspectionId(item.id)}
                          >
                            <Eye className="size-3.5" aria-hidden="true" />
                            <span>View</span>
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              {totalPages > 1 && (
                <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
                  <span>
                    Page {page} of {totalPages}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      <ChevronLeft className="size-3.5" />
                      Prev
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={page >= totalPages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next
                      <ChevronRight className="size-3.5" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Inspection Details Drawer */}
      <Sheet
        open={Boolean(selectedInspectionId)}
        onOpenChange={(open) => {
          if (!open) setSelectedInspectionId(null);
        }}
      >
        <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>Inspection Details</SheetTitle>
            <SheetDescription>
              Uploaded photographs and logged road defects
            </SheetDescription>
          </SheetHeader>

          {detailQuery.isLoading ? (
            <div className="mt-6">
              <LoadingState rows={4} />
            </div>
          ) : detailQuery.isError ? (
            <div className="mt-6">
              <ErrorState
                title="Unable to load inspection details"
                error={detailQuery.error}
                onRetry={() => void detailQuery.refetch()}
              />
            </div>
          ) : detailQuery.data ? (
            <div className="mt-6 space-y-5 text-sm">
              <div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={detailQuery.data.status} />
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(detailQuery.data.created_at)}
                  </span>
                </div>
                <h3 className="mt-2 font-heading text-base font-semibold">
                  {detailQuery.data.title}
                </h3>
                {detailQuery.data.road_name_snapshot && (
                  <p className="text-xs text-muted-foreground">
                    Location: {detailQuery.data.road_name_snapshot}
                  </p>
                )}
                {detailQuery.data.description && (
                  <p className="mt-2 text-xs leading-relaxed text-foreground">
                    {detailQuery.data.description}
                  </p>
                )}
              </div>

              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Uploaded Media ({detailQuery.data.images.length})
                </h4>
                <div className="space-y-3">
                  {detailQuery.data.images.map((img) => {
                    const url = resolveBackendMediaUrl(img.download_url_hint);
                    return (
                      <div
                        key={img.id}
                        className="overflow-hidden rounded-md border border-border bg-card"
                      >
                        {url && img.media_type === "image" && (
                          /* eslint-disable-next-line @next/next/no-img-element */
                          <img
                            src={url}
                            alt={img.original_filename}
                            className="max-h-56 w-full object-cover"
                          />
                        )}
                        <div className="flex items-center justify-between px-3 py-2 text-xs">
                          <span className="truncate font-medium">
                            {img.original_filename}
                          </span>
                          <span className="font-mono text-muted-foreground">
                            {formatBytes(img.file_size_bytes)}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-2">
                <Button asChild variant="primary" size="sm">
                  <Link href="/potholes">Open Potholes Log</Link>
                </Button>
                <Button asChild variant="outline" size="sm">
                  <Link href="/reports">View Reports</Link>
                </Button>
              </div>
            </div>
          ) : null}
        </SheetContent>
      </Sheet>
    </motion.div>
  );
}
