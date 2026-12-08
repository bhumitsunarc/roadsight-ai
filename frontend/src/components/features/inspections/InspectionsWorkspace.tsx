"use client";

import * as React from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertOctagon,
  Camera,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileImage,
  FileVideo,
  MapPin,
  Plus,
  RefreshCw,
  Search,
  UploadCloud,
  X,
} from "lucide-react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import {
  useCreateInspectionMutation,
  useInspectionDetailQuery,
  useInspectionsQuery,
  useUploadInspectionMediaMutation,
} from "@/lib/api/endpoints";
import type { ApiError, CaptureSource, InspectionStatus } from "@/lib/api/types";
import { cn, formatBytes, formatDateTime } from "@/lib/utils";
import { useAppDispatch } from "@/store";
import { setActiveInspectionId } from "@/store/slices/workspaceSlice";

const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".webm"];
const ALLOWED_MIME_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
  "video/mp4",
  "video/quicktime",
  "video/webm",
]);

function validateMediaFile(file: File): string | null {
  if (file.size === 0) {
    return "The selected file is empty (0 bytes). Please choose a valid image or video.";
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return `File size (${formatBytes(file.size)}) exceeds the 50 MB maximum upload limit.`;
  }
  const lowerName = file.name.toLowerCase();
  const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  const hasValidMime = file.type ? ALLOWED_MIME_TYPES.has(file.type.toLowerCase()) : true;

  if (!hasValidExt || !hasValidMime) {
    return `Unsupported file type (${file.type || file.name}). Allowed formats: .jpg, .jpeg, .png, .webp, .mp4, .mov, .webm.`;
  }
  return null;
}

const createInspectionSchema = z.object({
  title: z
    .string()
    .trim()
    .min(3, "Title must be at least 3 characters")
    .max(200, "Title must be 200 characters or fewer"),
  road_name_snapshot: z.string().trim().max(200).optional(),
  inspector_name: z.string().trim().max(120).optional(),
  capture_source: z.enum(["manual_upload", "dashcam", "drone", "mobile"]),
  latitude: z
    .string()
    .trim()
    .optional()
    .refine(
      (val) => !val || (!Number.isNaN(Number(val)) && Number(val) >= -90 && Number(val) <= 90),
      "Latitude must be between -90 and 90"
    ),
  longitude: z
    .string()
    .trim()
    .optional()
    .refine(
      (val) => !val || (!Number.isNaN(Number(val)) && Number(val) >= -180 && Number(val) <= 180),
      "Longitude must be between -180 and 180"
    ),
  weather_conditions: z.string().trim().max(100).optional(),
  description: z.string().trim().max(2000).optional(),
});

type CreateInspectionValues = z.infer<typeof createInspectionSchema>;

export function InspectionsWorkspace() {
  const dispatch = useAppDispatch();
  const shouldReduceMotion = useReducedMotion();

  const [searchInput, setSearchInput] = React.useState("");
  const [debouncedSearch, setDebouncedSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"all" | InspectionStatus>("all");
  const [page, setPage] = React.useState(1);
  const [selectedInspectionId, setSelectedInspectionId] = React.useState<string | null>(null);
  const [intakeTab, setIntakeTab] = React.useState<"upload" | "create">("upload");

  // Upload state
  const fileInputRef = React.useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = React.useState(false);
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = React.useState<number>(0);
  const [uploadTitle, setUploadTitle] = React.useState("");
  const [uploadRoadName, setUploadRoadName] = React.useState("");
  const [uploadSource, setUploadSource] = React.useState<CaptureSource>("manual_upload");
  const [attachToInspectionId, setAttachToInspectionId] = React.useState<string>("");
  const [uploadLat, setUploadLat] = React.useState("");
  const [uploadLng, setUploadLng] = React.useState("");
  const [lastUploadResult, setLastUploadResult] = React.useState<{
    inspectionId: string;
    storageKey: string;
    cvStatus: string;
  } | null>(null);

  React.useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const idParam = params.get("id");
    if (idParam) {
      setSelectedInspectionId(idParam);
    }
  }, []);

  const inspectionsQuery = useInspectionsQuery({
    page,
    page_size: 10,
    status: statusFilter === "all" ? undefined : statusFilter,
    search: debouncedSearch || undefined,
  });

  const detailQuery = useInspectionDetailQuery(selectedInspectionId);
  const createMutation = useCreateInspectionMutation();
  const uploadMutation = useUploadInspectionMediaMutation();

  const createForm = useForm<CreateInspectionValues>({
    resolver: zodResolver(createInspectionSchema),
    defaultValues: {
      title: "",
      road_name_snapshot: "",
      inspector_name: "",
      capture_source: "manual_upload",
      latitude: "",
      longitude: "",
      weather_conditions: "",
      description: "",
    },
  });

  const handleFileSelection = (file: File | undefined | null) => {
    setFileError(null);
    setUploadProgress(0);
    setLastUploadResult(null);
    if (!file) return;

    const validationMsg = validateMediaFile(file);
    if (validationMsg) {
      setSelectedFile(null);
      setFileError(validationMsg);
      return;
    }
    setSelectedFile(file);
    if (!uploadTitle.trim()) {
      const baseName = file.name.replace(/\.[^/.]+$/, "").replace(/[_-]+/g, " ");
      setUploadTitle(baseName.slice(0, 120));
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    handleFileSelection(file);
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setFileError("Please select or drop an image or video file before uploading.");
      return;
    }
    const validationMsg = validateMediaFile(selectedFile);
    if (validationMsg) {
      setFileError(validationMsg);
      return;
    }

    const parsedLat = uploadLat.trim() ? Number(uploadLat) : undefined;
    const parsedLng = uploadLng.trim() ? Number(uploadLng) : undefined;
    if (
      parsedLat !== undefined &&
      (Number.isNaN(parsedLat) || parsedLat < -90 || parsedLat > 90)
    ) {
      setFileError("Latitude must be a valid number between -90 and 90.");
      return;
    }
    if (
      parsedLng !== undefined &&
      (Number.isNaN(parsedLng) || parsedLng < -180 || parsedLng > 180)
    ) {
      setFileError("Longitude must be a valid number between -180 and 180.");
      return;
    }

    setFileError(null);
    setUploadProgress(0);

    try {
      const res = await uploadMutation.mutateAsync({
        file: selectedFile,
        metadata: {
          inspection_id: attachToInspectionId.trim() || undefined,
          title: uploadTitle.trim() || undefined,
          road_name_snapshot: uploadRoadName.trim() || undefined,
          capture_source: uploadSource,
          latitude: parsedLat,
          longitude: parsedLng,
        },
        onProgress: (pct) => setUploadProgress(pct),
      });

      setUploadProgress(100);
      setLastUploadResult({
        inspectionId: res.inspection_id,
        storageKey: res.storage_key,
        cvStatus: res.cv_pipeline_status,
      });
      toast.success("Media uploaded successfully", {
        description: `${res.original_filename} stored (${res.storage_backend}).`,
      });
      setSelectedFile(null);
      setUploadTitle("");
      setUploadRoadName("");
      setAttachToInspectionId("");
      setSelectedInspectionId(res.inspection_id);
      dispatch(setActiveInspectionId(res.inspection_id));
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    } catch (err) {
      const apiErr = err as ApiError;
      setFileError(
        apiErr?.message || "Upload failed. Verify the backend server and try again."
      );
      toast.error("Upload failed", {
        description: apiErr?.code ? `${apiErr.code}: ${apiErr.message}` : undefined,
      });
    }
  };

  const handleCreateSubmit = createForm.handleSubmit(async (values) => {
    try {
      const created = await createMutation.mutateAsync({
        title: values.title,
        road_name_snapshot: values.road_name_snapshot || null,
        inspector_name: values.inspector_name || null,
        capture_source: values.capture_source as CaptureSource,
        latitude: values.latitude ? Number(values.latitude) : null,
        longitude: values.longitude ? Number(values.longitude) : null,
        weather_conditions: values.weather_conditions || null,
        description: values.description || null,
      });
      toast.success("Inspection record created", {
        description: `Created "${created.title}".`,
      });
      createForm.reset();
      setSelectedInspectionId(created.id);
      dispatch(setActiveInspectionId(created.id));
    } catch (err) {
      const apiErr = err as ApiError;
      toast.error("Failed to create inspection", {
        description: apiErr?.message || "Unexpected error.",
      });
    }
  });

  const resetFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("all");
    setPage(1);
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  const items = inspectionsQuery.data?.items ?? [];
  const totalPages = inspectionsQuery.data?.total_pages ?? 1;

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Inspections & Media Intake"
        description="Upload road surface imagery or video to local/S3-compatible storage, create inspection records, and inspect metadata."
        badge={<StatusBadge status="healthy" label="Live FastAPI v1" />}
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void inspectionsQuery.refetch()}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              <span>Refresh List</span>
            </Button>
            <Button
              variant="accent"
              size="sm"
              onClick={() => setIntakeTab("create")}
            >
              <Plus className="size-4" aria-hidden="true" />
              <span>New Record</span>
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left 5-col: Upload & Create Intake */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Inspection Intake</CardTitle>
            <CardDescription>
              Media uploads stream directly to <code className="font-mono text-[11px]">POST /api/v1/inspections/upload</code> with MIME, magic-byte, and 50 MB validation.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <Tabs
              value={intakeTab}
              onValueChange={(v) => setIntakeTab(v as "upload" | "create")}
            >
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="upload">Upload Media</TabsTrigger>
                <TabsTrigger value="create">Create Metadata Only</TabsTrigger>
              </TabsList>

              <TabsContent value="upload">
                <form onSubmit={handleUploadSubmit} className="space-y-3.5" noValidate>
                  {/* Drag-and-drop dropzone */}
                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setIsDragging(true);
                    }}
                    onDragLeave={(e) => {
                      e.preventDefault();
                      setIsDragging(false);
                    }}
                    onDrop={handleDrop}
                    className={cn(
                      "rounded-lg border-2 border-dashed p-5 text-center transition-colors duration-150",
                      isDragging
                        ? "border-primary bg-primary/5"
                        : "border-input bg-muted/30 hover:border-primary/60"
                    )}
                  >
                    <input
                      ref={fileInputRef}
                      id="inspection-media-file"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"
                      className="sr-only"
                      onChange={(e) => handleFileSelection(e.target.files?.[0])}
                    />

                    <div className="mx-auto mb-2.5 inline-flex size-10 items-center justify-center rounded-lg border border-border bg-card text-primary">
                      <UploadCloud className="size-5" aria-hidden="true" />
                    </div>

                    <p className="text-xs font-medium text-foreground">
                      Drag and drop road image or video here
                    </p>
                    <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                      .jpg, .jpeg, .png, .webp, .mp4, .mov, .webm · Max 50 MB
                    </p>

                    <div className="mt-3">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        className="min-h-[44px] sm:min-h-[36px]"
                        onClick={() => fileInputRef.current?.click()}
                      >
                        Choose File
                      </Button>
                    </div>
                  </div>

                  {selectedFile && (
                    <div className="flex items-center justify-between gap-2 rounded-md border border-border bg-muted/40 px-3 py-2 text-xs">
                      <div className="flex min-w-0 items-center gap-2">
                        {selectedFile.type.startsWith("video/") ? (
                          <FileVideo className="size-4 shrink-0 text-primary" aria-hidden="true" />
                        ) : (
                          <FileImage className="size-4 shrink-0 text-primary" aria-hidden="true" />
                        )}
                        <div className="min-w-0">
                          <p className="truncate font-medium text-foreground">
                            {selectedFile.name}
                          </p>
                          <p className="font-mono text-[11px] tabular-nums text-muted-foreground">
                            {formatBytes(selectedFile.size)} · {selectedFile.type || "unknown"}
                          </p>
                        </div>
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label="Remove selected file"
                        onClick={() => {
                          setSelectedFile(null);
                          setUploadProgress(0);
                          if (fileInputRef.current) fileInputRef.current.value = "";
                        }}
                      >
                        <X className="size-4" aria-hidden="true" />
                      </Button>
                    </div>
                  )}

                  {(uploadMutation.isPending || uploadProgress > 0) && (
                    <div className="space-y-1.5" aria-live="polite">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground">Upload progress</span>
                        <span className="font-mono font-semibold tabular-nums text-foreground">
                          {uploadProgress}%
                        </span>
                      </div>
                      <Progress value={uploadProgress} />
                    </div>
                  )}

                  {fileError && (
                    <Alert variant="destructive">
                      <AlertOctagon className="size-4" aria-hidden="true" />
                      <AlertTitle>Upload Validation Error</AlertTitle>
                      <AlertDescription>{fileError}</AlertDescription>
                    </Alert>
                  )}

                  {lastUploadResult && (
                    <Alert variant="info">
                      <AlertTitle>Media Stored (CV Pipeline Stub Mode)</AlertTitle>
                      <AlertDescription className="space-y-1">
                        <p className="font-mono text-[11px] break-all">
                          Key: {lastUploadResult.storageKey}
                        </p>
                        <p>
                          CV Status:{" "}
                          <span className="font-mono font-semibold">
                            {lastUploadResult.cvStatus}
                          </span>{" "}
                          — YOLO detection is not yet integrated in Phase 1.
                        </p>
                      </AlertDescription>
                    </Alert>
                  )}

                  <div className="space-y-1.5">
                    <Label htmlFor="upload-title">Inspection Title (optional)</Label>
                    <Input
                      id="upload-title"
                      value={uploadTitle}
                      onChange={(e) => setUploadTitle(e.target.value)}
                      placeholder="Auto-derived from filename if left blank"
                    />
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="upload-road">Road Corridor</Label>
                      <Input
                        id="upload-road"
                        value={uploadRoadName}
                        onChange={(e) => setUploadRoadName(e.target.value)}
                        placeholder="e.g. I-90 WB Mile 14"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="upload-source">Capture Source</Label>
                      <Select
                        value={uploadSource}
                        onValueChange={(v) => setUploadSource(v as CaptureSource)}
                      >
                        <SelectTrigger id="upload-source">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="manual_upload">Manual Upload</SelectItem>
                          <SelectItem value="dashcam">Dashcam</SelectItem>
                          <SelectItem value="drone">Drone</SelectItem>
                          <SelectItem value="mobile">Mobile</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="upload-lat">Latitude (optional)</Label>
                      <Input
                        id="upload-lat"
                        type="number"
                        step="any"
                        value={uploadLat}
                        onChange={(e) => setUploadLat(e.target.value)}
                        placeholder="41.8818"
                        className="font-mono tabular-nums"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="upload-lng">Longitude (optional)</Label>
                      <Input
                        id="upload-lng"
                        type="number"
                        step="any"
                        value={uploadLng}
                        onChange={(e) => setUploadLng(e.target.value)}
                        placeholder="-87.6231"
                        className="font-mono tabular-nums"
                      />
                    </div>
                  </div>

                  {attachToInspectionId && (
                    <div className="flex items-center justify-between gap-2 rounded-md border border-primary/30 bg-primary/5 px-3 py-2 text-xs">
                      <span className="truncate font-mono">
                        Attaching to ID: {attachToInspectionId}
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => setAttachToInspectionId("")}
                      >
                        Detach
                      </Button>
                    </div>
                  )}

                  <Button
                    type="submit"
                    variant="primary"
                    className="w-full min-h-[44px] sm:min-h-[36px]"
                    disabled={uploadMutation.isPending}
                  >
                    <UploadCloud className="size-4" aria-hidden="true" />
                    <span>
                      {uploadMutation.isPending ? "Uploading..." : "Upload Inspection Media"}
                    </span>
                  </Button>
                </form>
              </TabsContent>

              <TabsContent value="create">
                <form onSubmit={handleCreateSubmit} className="space-y-3" noValidate>
                  <div className="space-y-1.5">
                    <Label htmlFor="create-title">Inspection Title</Label>
                    <Input
                      id="create-title"
                      placeholder="e.g. Ogden Logistics Corridor Morning Pass"
                      aria-invalid={Boolean(createForm.formState.errors.title)}
                      {...createForm.register("title")}
                    />
                    {createForm.formState.errors.title && (
                      <p className="text-xs text-destructive">
                        {createForm.formState.errors.title.message}
                      </p>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="create-road">Road Name</Label>
                      <Input
                        id="create-road"
                        placeholder="e.g. Ogden Bypass"
                        {...createForm.register("road_name_snapshot")}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="create-inspector">Inspector</Label>
                      <Input
                        id="create-inspector"
                        placeholder="Field Engineer"
                        {...createForm.register("inspector_name")}
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="create-source">Capture Source</Label>
                      <Select
                        value={createForm.watch("capture_source")}
                        onValueChange={(v) =>
                          createForm.setValue(
                            "capture_source",
                            v as CreateInspectionValues["capture_source"]
                          )
                        }
                      >
                        <SelectTrigger id="create-source">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="manual_upload">Manual Upload</SelectItem>
                          <SelectItem value="dashcam">Dashcam</SelectItem>
                          <SelectItem value="drone">Drone</SelectItem>
                          <SelectItem value="mobile">Mobile</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="create-weather">Weather Conditions</Label>
                      <Input
                        id="create-weather"
                        placeholder="Dry, 6°C, Overcast"
                        {...createForm.register("weather_conditions")}
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="create-lat">Latitude</Label>
                      <Input
                        id="create-lat"
                        placeholder="41.8742"
                        className="font-mono tabular-nums"
                        aria-invalid={Boolean(createForm.formState.errors.latitude)}
                        {...createForm.register("latitude")}
                      />
                      {createForm.formState.errors.latitude && (
                        <p className="text-xs text-destructive">
                          {createForm.formState.errors.latitude.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="create-lng">Longitude</Label>
                      <Input
                        id="create-lng"
                        placeholder="-87.6611"
                        className="font-mono tabular-nums"
                        aria-invalid={Boolean(createForm.formState.errors.longitude)}
                        {...createForm.register("longitude")}
                      />
                      {createForm.formState.errors.longitude && (
                        <p className="text-xs text-destructive">
                          {createForm.formState.errors.longitude.message}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="create-desc">Description / Field Notes</Label>
                    <Textarea
                      id="create-desc"
                      rows={3}
                      placeholder="Corridor conditions, lane closures, reference markers..."
                      {...createForm.register("description")}
                    />
                  </div>

                  <Button
                    type="submit"
                    variant="primary"
                    className="w-full min-h-[44px] sm:min-h-[36px]"
                    disabled={createMutation.isPending}
                  >
                    <Plus className="size-4" aria-hidden="true" />
                    <span>
                      {createMutation.isPending ? "Saving..." : "Create Inspection Record"}
                    </span>
                  </Button>
                </form>
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>

        {/* Right 7-col: Searchable & Filterable Inspection History */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle>Inspection History</CardTitle>
                <CardDescription>
                  {inspectionsQuery.data
                    ? `${inspectionsQuery.data.total} total inspection records`
                    : "Filterable database records"}
                </CardDescription>
              </div>
              {(searchInput || statusFilter !== "all") && (
                <Button variant="ghost" size="sm" onClick={resetFilters}>
                  Reset Filters
                </Button>
              )}
            </div>

            <div className="mt-2 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <div className="relative sm:col-span-2">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  aria-label="Search inspections by title or road"
                  placeholder="Search title or road corridor..."
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  className="pl-9"
                />
              </div>

              <Select
                value={statusFilter}
                onValueChange={(val) => {
                  setStatusFilter(val as "all" | InspectionStatus);
                  setPage(1);
                }}
              >
                <SelectTrigger aria-label="Filter inspections by status">
                  <SelectValue placeholder="All statuses" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Statuses</SelectItem>
                  <SelectItem value="pending">Pending</SelectItem>
                  <SelectItem value="uploaded">Uploaded</SelectItem>
                  <SelectItem value="processing">Processing</SelectItem>
                  <SelectItem value="completed">Completed</SelectItem>
                  <SelectItem value="failed">Failed</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            {inspectionsQuery.isLoading ? (
              <LoadingState rows={6} />
            ) : inspectionsQuery.isError ? (
              <ErrorState
                title="Unable to fetch inspections"
                error={inspectionsQuery.error}
                onRetry={() => void inspectionsQuery.refetch()}
              />
            ) : items.length === 0 ? (
              <EmptyState
                icon={Camera}
                title="No matching inspections found"
                description={
                  debouncedSearch || statusFilter !== "all"
                    ? "Try clearing your search query or changing the status filter."
                    : "Upload road imagery or create a new inspection record using the intake panel."
                }
                actionLabel={
                  debouncedSearch || statusFilter !== "all"
                    ? "Reset Filters"
                    : "Focus File Uploader"
                }
                onAction={() => {
                  if (debouncedSearch || statusFilter !== "all") {
                    resetFilters();
                  } else {
                    setIntakeTab("upload");
                    fileInputRef.current?.click();
                  }
                }}
              />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Title</TableHead>
                      <TableHead>Road</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Media</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead className="text-right">Details</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {items.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-medium text-foreground">
                          <div className="max-w-[200px] truncate" title={item.title}>
                            {item.title}
                          </div>
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          <div className="max-w-[150px] truncate">
                            {item.road_name_snapshot || "—"}
                          </div>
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
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setSelectedInspectionId(item.id);
                              dispatch(setActiveInspectionId(item.id));
                            }}
                          >
                            <Eye className="size-3.5" aria-hidden="true" />
                            <span>Inspect</span>
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>

                {/* Pagination */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                  <span className="font-mono tabular-nums">
                    Page {page} of {Math.max(1, totalPages)}
                  </span>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      <ChevronLeft className="size-3.5" aria-hidden="true" />
                      <span>Previous</span>
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page >= totalPages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      <span>Next</span>
                      <ChevronRight className="size-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Inspection Detail Slide-Over Sheet */}
      <Sheet
        open={Boolean(selectedInspectionId)}
        onOpenChange={(open) => {
          if (!open) setSelectedInspectionId(null);
        }}
      >
        <SheetContent side="right" className="overflow-y-auto">
          <SheetHeader className="pr-8">
            <SheetTitle>Inspection Record Details</SheetTitle>
            <SheetDescription>
              Live metadata and stored media references from <code className="font-mono text-[11px]">GET /api/v1/inspections/{"{id}"}</code>.
            </SheetDescription>
          </SheetHeader>

          <div className="mt-5 space-y-4">
            {detailQuery.isLoading ? (
              <LoadingState rows={5} />
            ) : detailQuery.isError ? (
              <ErrorState
                title="Could not load inspection details"
                error={detailQuery.error}
                onRetry={() => void detailQuery.refetch()}
              />
            ) : detailQuery.data ? (
              <>
                <div className="rounded-lg border border-border bg-muted/30 p-3.5 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-heading text-sm font-semibold text-foreground">
                      {detailQuery.data.title}
                    </h3>
                    <StatusBadge status={detailQuery.data.status} />
                  </div>
                  <p className="font-mono text-[11px] text-muted-foreground break-all">
                    ID: {detailQuery.data.id}
                  </p>
                  {detailQuery.data.description && (
                    <p className="text-xs leading-relaxed text-foreground">
                      {detailQuery.data.description}
                    </p>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      Road Corridor
                    </span>
                    <span className="font-medium text-foreground">
                      {detailQuery.data.road_name_snapshot || "Unspecified"}
                    </span>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      Capture Source
                    </span>
                    <span className="font-mono uppercase text-foreground">
                      {detailQuery.data.capture_source}
                    </span>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      Inspector
                    </span>
                    <span className="font-medium text-foreground">
                      {detailQuery.data.inspector_name || "Unassigned"}
                    </span>
                  </div>
                  <div className="rounded-md border border-border p-2.5">
                    <span className="block text-[11px] text-muted-foreground">
                      GPS Coordinates
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono tabular-nums text-foreground">
                      <MapPin className="size-3 text-primary" aria-hidden="true" />
                      {detailQuery.data.latitude !== null &&
                      detailQuery.data.longitude !== null
                        ? `${detailQuery.data.latitude.toFixed(4)}, ${detailQuery.data.longitude.toFixed(4)}`
                        : "Not tagged"}
                    </span>
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h4 className="font-heading text-xs font-semibold text-foreground">
                      Attached Media ({detailQuery.data.images.length})
                    </h4>
                    <StatusBadge status="not_integrated" label="CV Pipeline: Stub" />
                  </div>

                  {detailQuery.data.images.length === 0 ? (
                    <EmptyState
                      icon={FileImage}
                      title="No media files attached"
                      description="Attach an image or video directly to this inspection record."
                      actionLabel="Attach Media to Record"
                      onAction={() => {
                        setAttachToInspectionId(detailQuery.data.id);
                        setIntakeTab("upload");
                        setSelectedInspectionId(null);
                      }}
                    />
                  ) : (
                    <div className="space-y-2">
                      {detailQuery.data.images.map((img) => (
                        <div
                          key={img.id}
                          className="rounded-md border border-border bg-card p-3 space-y-1.5 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate font-medium text-foreground">
                              {img.original_filename}
                            </span>
                            <StatusBadge
                              status={img.calibration_status || "uncalibrated"}
                            />
                          </div>
                          <div className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-[11px] text-muted-foreground tabular-nums">
                            <span>{img.mime_type}</span>
                            <span>{formatBytes(img.file_size_bytes)}</span>
                            <span>backend: {img.storage_backend}</span>
                          </div>
                          <p className="font-mono text-[11px] text-muted-foreground break-all">
                            key: {img.storage_key}
                          </p>
                          <p className="font-mono text-[10px] text-muted-foreground break-all">
                            sha256: {img.sha256_checksum}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setAttachToInspectionId(detailQuery.data.id);
                      setIntakeTab("upload");
                      setSelectedInspectionId(null);
                      toast.info("Uploader bound to inspection ID");
                    }}
                  >
                    <UploadCloud className="size-3.5" aria-hidden="true" />
                    <span>Attach More Media</span>
                  </Button>
                  <Button variant="outline" size="sm" asChild>
                    <Link href="/ai-assistant">
                      <span>Ask AI Assistant</span>
                    </Link>
                  </Button>
                </div>
              </>
            ) : null}
          </div>
        </SheetContent>
      </Sheet>
    </motion.div>
  );
}
