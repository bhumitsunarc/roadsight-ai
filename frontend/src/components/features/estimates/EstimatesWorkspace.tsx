"use client";

import * as React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion, useReducedMotion } from "framer-motion";
import {
  Calculator,
  CheckCircle2,
  Copy,
  Download,
  FileSpreadsheet,
  Info,
  RotateCcw,
  ShieldCheck,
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { useCalculateEstimateMutation } from "@/lib/api/endpoints";
import type {
  DensityUnit,
  DimensionUnit,
  EstimateCalculateRequest,
  EstimateCalculateResponse,
  PriceUnit,
  ShapeMode,
  VerificationStatus,
} from "@/lib/api/types";
import { MATERIAL_PRESETS } from "@/lib/demo-data";
import {
  downloadCsv,
  downloadJson,
  formatCurrency,
  formatNumber,
} from "@/lib/utils";
import { useAppSelector } from "@/store";

const DEFAULT_DEPTH_GRID_JSON = JSON.stringify(
  [
    [0.02, 0.04, 0.05, 0.02],
    [0.04, 0.09, 0.11, 0.05],
    [0.03, 0.08, 0.09, 0.04],
    [0.01, 0.03, 0.04, 0.01],
  ],
  null,
  2
);

const estimateFormSchema = z
  .object({
    shape_mode: z.enum(["rectangular", "elliptical", "pixel_depth_grid"]),
    length: z.coerce.number().optional(),
    width: z.coerce.number().optional(),
    depth: z.coerce.number().optional(),
    length_unit: z.enum(["mm", "cm", "m", "in", "ft"]),
    width_unit: z.enum(["mm", "cm", "m", "in", "ft"]),
    depth_unit: z.enum(["mm", "cm", "m", "in", "ft"]),
    pixel_gsd_mm: z.coerce.number().optional(),
    depth_grid_text: z.string().optional(),
    material_code: z.string().min(1, "Material code is required"),
    compacted_density: z.coerce
      .number()
      .positive("Density must be greater than 0"),
    density_unit: z.enum(["kg/m3", "g/cm3", "t/m3", "lb/ft3"]),
    material_price: z.coerce
      .number()
      .min(0, "Material price cannot be negative"),
    price_unit: z.enum(["per_kg", "per_tonne", "per_lb"]),
    currency: z.string().trim().min(3).max(3),
    compaction_allowance_pct: z.coerce
      .number()
      .min(0, "Min 0%")
      .max(100, "Max 100%"),
    wastage_allowance_pct: z.coerce
      .number()
      .min(0, "Min 0%")
      .max(100, "Max 100%"),
    measurement_verification_status: z.enum([
      "estimated",
      "physically_verified",
    ]),
    calibration_reference: z.string().trim().max(200).optional(),
    persist: z.boolean().default(false),
  })
  .superRefine((data, ctx) => {
    if (data.shape_mode === "pixel_depth_grid") {
      if (!data.pixel_gsd_mm || data.pixel_gsd_mm <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["pixel_gsd_mm"],
          message: "Pixel GSD (mm/px) must be greater than 0",
        });
      }
      try {
        const parsed = JSON.parse(data.depth_grid_text || "");
        if (!Array.isArray(parsed) || parsed.length === 0) {
          throw new Error("Invalid matrix");
        }
      } catch {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["depth_grid_text"],
          message: "Depth grid must be a valid non-empty 2D JSON number array",
        });
      }
    } else {
      if (!data.length || data.length <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["length"],
          message: "Length must be greater than 0",
        });
      }
      if (!data.width || data.width <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["width"],
          message: "Width must be greater than 0",
        });
      }
      if (!data.depth || data.depth <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["depth"],
          message: "Depth must be greater than 0",
        });
      }
    }
  });

type EstimateFormValues = z.infer<typeof estimateFormSchema>;

const UNIT_OPTIONS: DimensionUnit[] = ["mm", "cm", "m", "in", "ft"];

export function EstimatesWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const defaultCurrency = useAppSelector(
    (state) => state.workspace.defaultCurrency
  );
  const defaultMaterialCode = useAppSelector(
    (state) => state.workspace.defaultMaterialCode
  );
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);

  const initialPreset =
    MATERIAL_PRESETS.find((p) => p.code === defaultMaterialCode) ??
    MATERIAL_PRESETS[0]!;

  const defaultDimUnit: DimensionUnit = unitSystem === "imperial" ? "ft" : "m";
  const defaultDepthUnit: DimensionUnit =
    unitSystem === "imperial" ? "in" : "mm";

  const form = useForm<EstimateFormValues>({
    resolver: zodResolver(estimateFormSchema),
    defaultValues: {
      shape_mode: "rectangular",
      length: 1.15,
      width: 0.84,
      depth: 95,
      length_unit: defaultDimUnit,
      width_unit: defaultDimUnit,
      depth_unit: defaultDepthUnit,
      pixel_gsd_mm: 2.5,
      depth_grid_text: DEFAULT_DEPTH_GRID_JSON,
      material_code: initialPreset.code,
      compacted_density: initialPreset.compactedDensityKgM3,
      density_unit: "kg/m3",
      material_price: initialPreset.pricePerKgUsd,
      price_unit: "per_kg",
      currency: defaultCurrency || "USD",
      compaction_allowance_pct: initialPreset.defaultCompactionPct,
      wastage_allowance_pct: initialPreset.defaultWastagePct,
      measurement_verification_status: "estimated",
      calibration_reference: "",
      persist: false,
    },
  });

  const calculateMutation = useCalculateEstimateMutation();
  const [result, setResult] = React.useState<EstimateCalculateResponse | null>(
    null
  );
  const [customMaterialMode, setCustomMaterialMode] = React.useState(false);

  // Pre-fill from /measurements link params if provided
  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const len = params.get("length");
    const wid = params.get("width");
    const dep = params.get("depth");
    const shape = params.get("shape");
    const verified = params.get("verified");

    if (len && !Number.isNaN(Number(len))) {
      form.setValue("length", Number(len));
      form.setValue("length_unit", "m");
    }
    if (wid && !Number.isNaN(Number(wid))) {
      form.setValue("width", Number(wid));
      form.setValue("width_unit", "m");
    }
    if (dep && !Number.isNaN(Number(dep))) {
      form.setValue("depth", Number(dep));
      form.setValue("depth_unit", "m");
    }
    if (shape === "rectangular" || shape === "elliptical") {
      form.setValue("shape_mode", shape);
    }
    if (verified === "estimated" || verified === "physically_verified") {
      form.setValue("measurement_verification_status", verified);
    }
  }, [form]);

  const handleMaterialPresetChange = (value: string) => {
    if (value === "__custom__") {
      setCustomMaterialMode(true);
      form.setValue("material_code", "custom_asphalt_mix");
      return;
    }
    setCustomMaterialMode(false);
    const preset = MATERIAL_PRESETS.find((p) => p.code === value);
    if (preset) {
      form.setValue("material_code", preset.code);
      form.setValue("compacted_density", preset.compactedDensityKgM3);
      form.setValue("density_unit", "kg/m3");
      form.setValue("material_price", preset.pricePerKgUsd);
      form.setValue("price_unit", "per_kg");
      form.setValue("compaction_allowance_pct", preset.defaultCompactionPct);
      form.setValue("wastage_allowance_pct", preset.defaultWastagePct);
    }
  };

  const runCalculation = async (values: EstimateFormValues) => {
    const payload: EstimateCalculateRequest = {
      shape_mode: values.shape_mode as ShapeMode,
      material_code: values.material_code,
      compacted_density: values.compacted_density,
      density_unit: values.density_unit as DensityUnit,
      material_price: values.material_price,
      price_unit: values.price_unit as PriceUnit,
      currency: values.currency.toUpperCase(),
      compaction_allowance_pct: values.compaction_allowance_pct,
      wastage_allowance_pct: values.wastage_allowance_pct,
      measurement_verification_status:
        values.measurement_verification_status as VerificationStatus,
      calibration_reference: values.calibration_reference || null,
      persist: values.persist,
    };

    if (values.shape_mode === "pixel_depth_grid") {
      payload.pixel_gsd_mm = values.pixel_gsd_mm;
      payload.depth_grid_m = JSON.parse(values.depth_grid_text || "[]") as number[][];
    } else {
      payload.length = values.length;
      payload.width = values.width;
      payload.depth = values.depth;
      payload.dimension_unit = values.length_unit as DimensionUnit;
      payload.length_unit = values.length_unit as DimensionUnit;
      payload.width_unit = values.width_unit as DimensionUnit;
      payload.depth_unit = values.depth_unit as DimensionUnit;
    }

    try {
      const response = await calculateMutation.mutateAsync(payload);
      setResult(response);
      toast.success("Material estimate calculated", {
        description: `${formatNumber(response.mass_kg, 2)} kg · ${formatCurrency(
          response.estimated_cost,
          response.currency
        )}`,
      });
    } catch (err) {
      const msg =
        err && typeof err === "object" && "message" in err
          ? String((err as { message: string }).message)
          : "Calculation failed.";
      toast.error("Estimation error", { description: msg });
    }
  };

  const handleSubmit = form.handleSubmit(runCalculation);

  const loadCriticalSample = () => {
    setCustomMaterialMode(false);
    const hma = MATERIAL_PRESETS[0];
    if (!hma) return;
    form.reset({
      shape_mode: "elliptical",
      length: 1.15,
      width: 0.84,
      depth: 95,
      length_unit: "m",
      width_unit: "m",
      depth_unit: "mm",
      pixel_gsd_mm: 2.1,
      depth_grid_text: DEFAULT_DEPTH_GRID_JSON,
      material_code: hma.code,
      compacted_density: hma.compactedDensityKgM3,
      density_unit: "kg/m3",
      material_price: hma.pricePerKgUsd,
      price_unit: "per_kg",
      currency: defaultCurrency || "USD",
      compaction_allowance_pct: hma.defaultCompactionPct,
      wastage_allowance_pct: hma.defaultWastagePct,
      measurement_verification_status: "physically_verified",
      calibration_reference: "Field Laser Rod + 120mm Target",
      persist: false,
    });
    toast.info("Loaded critical sample dimensions (PH-2026-0104)");
  };

  const handleExportJson = () => {
    if (!result) return;
    downloadJson(`roadsight-estimate-${result.material_code}.json`, result);
    toast.success("Exported quote JSON");
  };

  const handleExportCsv = () => {
    if (!result) return;
    downloadCsv(
      `roadsight-estimate-${result.material_code}.csv`,
      [
        "Material Code",
        "Material Name",
        "Length (m)",
        "Width (m)",
        "Depth (m)",
        "Volume (m3)",
        "Compacted Density (kg/m3)",
        "Allowance Factor",
        "Base Mass (kg)",
        "Total Mass (kg)",
        "Total Mass (tonnes)",
        "Price Per Kg",
        "Estimated Cost",
        "Currency",
        "Verification Status",
      ],
      [
        [
          result.material_code,
          result.material_name,
          result.normalized_dimensions_m.length_m,
          result.normalized_dimensions_m.width_m,
          result.normalized_dimensions_m.depth_m,
          result.volume_m3,
          result.compacted_density_kg_m3,
          result.applicable_allowance_factor,
          result.base_mass_kg,
          result.mass_kg,
          result.mass_tonnes,
          result.price_per_kg,
          result.estimated_cost,
          result.currency,
          result.measurement_verification_status,
        ],
      ]
    );
    toast.success("Exported quote CSV");
  };

  const handleCopySummary = async () => {
    if (!result) return;
    const text = [
      `RoadSight AI — Repair Material Quote`,
      `Material: ${result.material_name} (${result.material_code})`,
      `Normalized Dimensions: ${result.normalized_dimensions_m.length_m.toFixed(3)}m x ${result.normalized_dimensions_m.width_m.toFixed(3)}m x ${result.normalized_dimensions_m.depth_m.toFixed(3)}m`,
      `Volume: ${result.volume_m3.toFixed(5)} m3`,
      `Required Mass: ${result.mass_kg.toFixed(2)} kg (${result.mass_tonnes.toFixed(4)} tonnes)`,
      `Estimated Cost: ${formatCurrency(result.estimated_cost, result.currency)}`,
      `Verification: ${result.measurement_verification_status}`,
    ].join("\n");

    try {
      await navigator.clipboard.writeText(text);
      toast.success("Quote summary copied to clipboard");
    } catch {
      toast.error("Clipboard access unavailable");
    }
  };

  const shapeMode = form.watch("shape_mode");
  const verificationStatus = form.watch("measurement_verification_status");

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Material Estimation Studio"
        description="Deterministic volume, compacted tonnage, allowance factor, and cost calculator powered by Python physics & engineering presets."
        badge={
          <StatusBadge
            status="operational"
            label="Deterministic Python Engine — Zero LLM Math"
          />
        }
        actions={
          <>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={loadCriticalSample}
            >
              Load Sample Pothole
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                form.reset();
                setCustomMaterialMode(false);
                setResult(null);
              }}
            >
              <RotateCcw className="size-3.5" aria-hidden="true" />
              <span>Reset</span>
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left 5-col: React Hook Form + Zod Inputs */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Geometry &amp; Material Parameters</CardTitle>
            <CardDescription>
              Submits directly to <code className="font-mono text-[11px]">POST /api/v1/estimates/calculate</code>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              {/* Shape Mode */}
              <div className="space-y-1.5">
                <Label htmlFor="est-shape">Geometry Shape Mode</Label>
                <Select
                  value={shapeMode}
                  onValueChange={(v) =>
                    form.setValue("shape_mode", v as EstimateFormValues["shape_mode"])
                  }
                >
                  <SelectTrigger id="est-shape">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="rectangular">
                      Rectangular Prism (L × W × D)
                    </SelectItem>
                    <SelectItem value="elliptical">
                      Elliptical Cavity (π/4 × L × W × D)
                    </SelectItem>
                    <SelectItem value="pixel_depth_grid">
                      Pixel Depth Grid Integration
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {shapeMode === "pixel_depth_grid" ? (
                <div className="space-y-3 rounded-lg border border-border bg-muted/30 p-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="est-gsd">Pixel GSD (mm/px)</Label>
                    <Input
                      id="est-gsd"
                      type="number"
                      step="any"
                      className="font-mono tabular-nums"
                      aria-invalid={Boolean(form.formState.errors.pixel_gsd_mm)}
                      aria-describedby={
                        form.formState.errors.pixel_gsd_mm
                          ? "est-gsd-error"
                          : undefined
                      }
                      {...form.register("pixel_gsd_mm")}
                    />
                    {form.formState.errors.pixel_gsd_mm && (
                      <p
                        id="est-gsd-error"
                        className="text-xs text-destructive"
                        role="alert"
                      >
                        {form.formState.errors.pixel_gsd_mm.message}
                      </p>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="est-grid">
                      Depth Grid Matrix (meters, 2D JSON)
                    </Label>
                    <Textarea
                      id="est-grid"
                      rows={5}
                      className="font-mono text-xs tabular-nums"
                      aria-invalid={Boolean(form.formState.errors.depth_grid_text)}
                      aria-describedby={
                        form.formState.errors.depth_grid_text
                          ? "est-grid-error"
                          : undefined
                      }
                      {...form.register("depth_grid_text")}
                    />
                    {form.formState.errors.depth_grid_text && (
                      <p
                        id="est-grid-error"
                        className="text-xs text-destructive"
                        role="alert"
                      >
                        {form.formState.errors.depth_grid_text.message}
                      </p>
                    )}
                  </div>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {/* Length */}
                  <div className="grid grid-cols-3 gap-2">
                    <div className="col-span-2 space-y-1">
                      <Label htmlFor="est-length">Length</Label>
                      <Input
                        id="est-length"
                        type="number"
                        step="any"
                        className="font-mono tabular-nums"
                        aria-invalid={Boolean(form.formState.errors.length)}
                        aria-describedby={
                          form.formState.errors.length
                            ? "est-length-error"
                            : undefined
                        }
                        {...form.register("length")}
                      />
                      {form.formState.errors.length && (
                        <p
                          id="est-length-error"
                          className="text-xs text-destructive"
                          role="alert"
                        >
                          {form.formState.errors.length.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="est-length-unit">Unit</Label>
                      <Select
                        value={form.watch("length_unit")}
                        onValueChange={(v) =>
                          form.setValue("length_unit", v as DimensionUnit)
                        }
                      >
                        <SelectTrigger id="est-length-unit">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {UNIT_OPTIONS.map((u) => (
                            <SelectItem key={u} value={u}>
                              {u}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  {/* Width */}
                  <div className="grid grid-cols-3 gap-2">
                    <div className="col-span-2 space-y-1">
                      <Label htmlFor="est-width">Width</Label>
                      <Input
                        id="est-width"
                        type="number"
                        step="any"
                        className="font-mono tabular-nums"
                        aria-invalid={Boolean(form.formState.errors.width)}
                        aria-describedby={
                          form.formState.errors.width
                            ? "est-width-error"
                            : undefined
                        }
                        {...form.register("width")}
                      />
                      {form.formState.errors.width && (
                        <p
                          id="est-width-error"
                          className="text-xs text-destructive"
                          role="alert"
                        >
                          {form.formState.errors.width.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="est-width-unit">Unit</Label>
                      <Select
                        value={form.watch("width_unit")}
                        onValueChange={(v) =>
                          form.setValue("width_unit", v as DimensionUnit)
                        }
                      >
                        <SelectTrigger id="est-width-unit">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {UNIT_OPTIONS.map((u) => (
                            <SelectItem key={u} value={u}>
                              {u}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  {/* Depth */}
                  <div className="grid grid-cols-3 gap-2">
                    <div className="col-span-2 space-y-1">
                      <Label htmlFor="est-depth">Depth</Label>
                      <Input
                        id="est-depth"
                        type="number"
                        step="any"
                        className="font-mono tabular-nums"
                        aria-invalid={Boolean(form.formState.errors.depth)}
                        aria-describedby={
                          form.formState.errors.depth
                            ? "est-depth-error"
                            : undefined
                        }
                        {...form.register("depth")}
                      />
                      {form.formState.errors.depth && (
                        <p
                          id="est-depth-error"
                          className="text-xs text-destructive"
                          role="alert"
                        >
                          {form.formState.errors.depth.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="est-depth-unit">Unit</Label>
                      <Select
                        value={form.watch("depth_unit")}
                        onValueChange={(v) =>
                          form.setValue("depth_unit", v as DimensionUnit)
                        }
                      >
                        <SelectTrigger id="est-depth-unit">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {UNIT_OPTIONS.map((u) => (
                            <SelectItem key={u} value={u}>
                              {u}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                </div>
              )}

              <Separator />

              {/* Material Preset */}
              <div className="space-y-1.5">
                <Label htmlFor="est-preset">Material Preset</Label>
                <Select
                  value={
                    customMaterialMode
                      ? "__custom__"
                      : form.watch("material_code")
                  }
                  onValueChange={handleMaterialPresetChange}
                >
                  <SelectTrigger id="est-preset">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {MATERIAL_PRESETS.map((preset) => (
                      <SelectItem key={preset.code} value={preset.code}>
                        {preset.name}
                      </SelectItem>
                    ))}
                    <SelectItem value="__custom__">
                      Custom Material Override
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {customMaterialMode && (
                <div className="space-y-1">
                  <Label htmlFor="est-custom-code">Custom Material Code</Label>
                  <Input
                    id="est-custom-code"
                    className="font-mono"
                    aria-invalid={Boolean(form.formState.errors.material_code)}
                    aria-describedby={
                      form.formState.errors.material_code
                        ? "est-custom-code-error"
                        : undefined
                    }
                    {...form.register("material_code")}
                  />
                  {form.formState.errors.material_code && (
                    <p
                      id="est-custom-code-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.material_code.message}
                    </p>
                  )}
                </div>
              )}

              {/* Density & Price */}
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2 space-y-1">
                  <Label htmlFor="est-density">Compacted Density</Label>
                  <Input
                    id="est-density"
                    type="number"
                    step="any"
                    className="font-mono tabular-nums"
                    aria-invalid={Boolean(form.formState.errors.compacted_density)}
                    aria-describedby={
                      form.formState.errors.compacted_density
                        ? "est-density-error"
                        : undefined
                    }
                    {...form.register("compacted_density")}
                  />
                  {form.formState.errors.compacted_density && (
                    <p
                      id="est-density-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.compacted_density.message}
                    </p>
                  )}
                </div>
                <div className="space-y-1">
                  <Label htmlFor="est-density-unit">Unit</Label>
                  <Select
                    value={form.watch("density_unit")}
                    onValueChange={(v) =>
                      form.setValue("density_unit", v as DensityUnit)
                    }
                  >
                    <SelectTrigger id="est-density-unit">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="kg/m3">kg/m³</SelectItem>
                      <SelectItem value="g/cm3">g/cm³</SelectItem>
                      <SelectItem value="t/m3">t/m³</SelectItem>
                      <SelectItem value="lb/ft3">lb/ft³</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="grid grid-cols-4 gap-2">
                <div className="col-span-2 space-y-1">
                  <Label htmlFor="est-price">Material Price</Label>
                  <Input
                    id="est-price"
                    type="number"
                    step="any"
                    className="font-mono tabular-nums"
                    aria-invalid={Boolean(form.formState.errors.material_price)}
                    aria-describedby={
                      form.formState.errors.material_price
                        ? "est-price-error"
                        : undefined
                    }
                    {...form.register("material_price")}
                  />
                  {form.formState.errors.material_price && (
                    <p
                      id="est-price-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.material_price.message}
                    </p>
                  )}
                </div>
                <div className="space-y-1">
                  <Label htmlFor="est-price-unit">Basis</Label>
                  <Select
                    value={form.watch("price_unit")}
                    onValueChange={(v) =>
                      form.setValue("price_unit", v as PriceUnit)
                    }
                  >
                    <SelectTrigger id="est-price-unit">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="per_kg">/ kg</SelectItem>
                      <SelectItem value="per_tonne">/ tonne</SelectItem>
                      <SelectItem value="per_lb">/ lb</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="est-currency">Curr.</Label>
                  <Input
                    id="est-currency"
                    maxLength={3}
                    className="font-mono uppercase"
                    aria-invalid={Boolean(form.formState.errors.currency)}
                    aria-describedby={
                      form.formState.errors.currency
                        ? "est-currency-error"
                        : undefined
                    }
                    {...form.register("currency")}
                  />
                  {form.formState.errors.currency && (
                    <p
                      id="est-currency-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.currency.message}
                    </p>
                  )}
                </div>
              </div>

              {/* Allowances */}
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label htmlFor="est-compaction">Compaction Allowance (%)</Label>
                  <Input
                    id="est-compaction"
                    type="number"
                    step="any"
                    className="font-mono tabular-nums"
                    aria-invalid={Boolean(
                      form.formState.errors.compaction_allowance_pct
                    )}
                    aria-describedby={
                      form.formState.errors.compaction_allowance_pct
                        ? "est-compaction-error"
                        : undefined
                    }
                    {...form.register("compaction_allowance_pct")}
                  />
                  {form.formState.errors.compaction_allowance_pct && (
                    <p
                      id="est-compaction-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.compaction_allowance_pct.message}
                    </p>
                  )}
                </div>
                <div className="space-y-1">
                  <Label htmlFor="est-wastage">Wastage Allowance (%)</Label>
                  <Input
                    id="est-wastage"
                    type="number"
                    step="any"
                    className="font-mono tabular-nums"
                    aria-invalid={Boolean(
                      form.formState.errors.wastage_allowance_pct
                    )}
                    aria-describedby={
                      form.formState.errors.wastage_allowance_pct
                        ? "est-wastage-error"
                        : undefined
                    }
                    {...form.register("wastage_allowance_pct")}
                  />
                  {form.formState.errors.wastage_allowance_pct && (
                    <p
                      id="est-wastage-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.wastage_allowance_pct.message}
                    </p>
                  )}
                </div>
              </div>

              {/* Verification Status & Persist */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="est-verification">Verification Status</Label>
                  <Select
                    value={verificationStatus}
                    onValueChange={(v) =>
                      form.setValue(
                        "measurement_verification_status",
                        v as VerificationStatus
                      )
                    }
                  >
                    <SelectTrigger id="est-verification">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="estimated">Estimated</SelectItem>
                      <SelectItem value="physically_verified">
                        Physically Verified
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="est-cal-ref">Calibration Reference</Label>
                  <Input
                    id="est-cal-ref"
                    placeholder="Optional field gauge ref"
                    aria-invalid={Boolean(
                      form.formState.errors.calibration_reference
                    )}
                    aria-describedby={
                      form.formState.errors.calibration_reference
                        ? "est-cal-ref-error"
                        : undefined
                    }
                    {...form.register("calibration_reference")}
                  />
                  {form.formState.errors.calibration_reference && (
                    <p
                      id="est-cal-ref-error"
                      className="text-xs text-destructive"
                      role="alert"
                    >
                      {form.formState.errors.calibration_reference.message}
                    </p>
                  )}
                </div>
              </div>

              <label className="flex items-center gap-2 rounded-md border border-border bg-muted/40 px-3 py-2 text-xs text-foreground cursor-pointer">
                <input
                  type="checkbox"
                  className="size-4 rounded border-input accent-primary"
                  {...form.register("persist")}
                />
                <span>Persist estimate record to FastAPI database</span>
              </label>

              <Button
                type="submit"
                variant="accent"
                className="w-full min-h-[44px]"
                disabled={calculateMutation.isPending}
              >
                <Calculator className="size-4" aria-hidden="true" />
                <span>
                  {calculateMutation.isPending
                    ? "Calculating..."
                    : "Calculate Material & Cost"}
                </span>
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Right 7-col: Deterministic Output & Breakdown */}
        <div className="lg:col-span-7 space-y-4">
          {calculateMutation.isPending ? (
            <LoadingState cards={2} rows={5} />
          ) : calculateMutation.isError ? (
            <ErrorState
              title="Calculation Request Failed"
              error={calculateMutation.error}
              onRetry={() => void handleSubmit()}
            />
          ) : !result ? (
            <Card className="p-6">
              <EmptyState
                icon={Calculator}
                title="Ready for Deterministic Calculation"
                description="Enter dimensions or choose pixel depth grid parameters on the left, then submit to compute exact volume, compacted tonnage, allowance factors, and repair cost via Python."
                actionLabel="Run Calculation Now"
                onAction={() => void handleSubmit()}
              />
            </Card>
          ) : (
            <>
              {/* Hero Quote Card */}
              <Card>
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle>{result.material_name}</CardTitle>
                      <StatusBadge
                        status={result.measurement_verification_status}
                      />
                    </div>
                    <CardDescription className="mt-1 font-mono text-[11px]">
                      code: {result.material_code}
                      {result.estimate_id
                        ? ` · saved ID: ${result.estimate_id}`
                        : " · transient calculation"}
                    </CardDescription>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleCopySummary}
                    >
                      <Copy className="size-3.5" aria-hidden="true" />
                      <span>Copy</span>
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleExportCsv}
                    >
                      <FileSpreadsheet className="size-3.5" aria-hidden="true" />
                      <span>CSV</span>
                    </Button>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={handleExportJson}
                    >
                      <Download className="size-3.5" aria-hidden="true" />
                      <span>JSON Quote</span>
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  {/* Top Metric Readouts */}
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-lg border border-border bg-muted/40 p-3.5">
                      <span className="text-xs text-muted-foreground">
                        Estimated Material Cost
                      </span>
                      <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-foreground">
                        {formatCurrency(result.estimated_cost, result.currency)}
                      </div>
                      <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                        @ {formatCurrency(result.price_per_kg, result.currency, 4)} / kg
                      </span>
                    </div>

                    <div className="rounded-lg border border-border bg-muted/40 p-3.5">
                      <span className="text-xs text-muted-foreground">
                        Required Material Mass
                      </span>
                      <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-foreground">
                        {formatNumber(result.mass_kg, 2)} kg
                      </div>
                      <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                        {result.mass_tonnes.toFixed(4)} metric tonnes
                      </span>
                    </div>

                    <div className="rounded-lg border border-border bg-muted/40 p-3.5">
                      <span className="text-xs text-muted-foreground">
                        Excavation / Cavity Volume
                      </span>
                      <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-foreground">
                        {result.volume_m3.toFixed(5)} m³
                      </div>
                      <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                        Factor ×{result.applicable_allowance_factor.toFixed(4)}
                      </span>
                    </div>
                  </div>

                  {/* Step-by-Step Intermediate Breakdown */}
                  <div className="rounded-lg border border-border p-4 space-y-2.5">
                    <h3 className="font-heading text-xs font-semibold text-foreground">
                      Deterministic Calculation Trace
                    </h3>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
                      <div className="flex items-center justify-between rounded bg-muted/40 px-2.5 py-1.5">
                        <span className="text-muted-foreground">Normalized L × W × D</span>
                        <span className="font-mono tabular-nums font-medium">
                          {result.normalized_dimensions_m.length_m.toFixed(3)}m ×{" "}
                          {result.normalized_dimensions_m.width_m.toFixed(3)}m ×{" "}
                          {result.normalized_dimensions_m.depth_m.toFixed(3)}m
                        </span>
                      </div>
                      <div className="flex items-center justify-between rounded bg-muted/40 px-2.5 py-1.5">
                        <span className="text-muted-foreground">Compacted Density</span>
                        <span className="font-mono tabular-nums font-medium">
                          {formatNumber(result.compacted_density_kg_m3, 1)} kg/m³
                        </span>
                      </div>
                      <div className="flex items-center justify-between rounded bg-muted/40 px-2.5 py-1.5">
                        <span className="text-muted-foreground">Base Mass (pre-allowance)</span>
                        <span className="font-mono tabular-nums font-medium">
                          {result.base_mass_kg.toFixed(2)} kg
                        </span>
                      </div>
                      <div className="flex items-center justify-between rounded bg-muted/40 px-2.5 py-1.5">
                        <span className="text-muted-foreground">Allowance Multiplier</span>
                        <span className="font-mono tabular-nums font-medium">
                          {result.applicable_allowance_factor.toFixed(4)}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Formula Summary */}
                  <div className="rounded-lg border border-border p-4 space-y-2">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                      <h3 className="font-heading text-xs font-semibold text-foreground">
                        Formula Summary
                      </h3>
                    </div>
                    <div className="space-y-1.5 font-mono text-xs">
                      {Object.entries(result.formula_summary).map(([key, expr]) => (
                        <div
                          key={key}
                          className="flex flex-col gap-0.5 rounded border border-border/60 bg-muted/30 px-2.5 py-1.5 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <span className="font-semibold capitalize text-foreground">
                            {key.replace(/_/g, " ")}
                          </span>
                          <span className="text-muted-foreground break-all">
                            {expr}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Stored Assumptions */}
                  <Alert variant={result.measurement_verification_status === "physically_verified" ? "success" : "info"}>
                    {result.measurement_verification_status === "physically_verified" ? (
                      <CheckCircle2 className="size-4" aria-hidden="true" />
                    ) : (
                      <Info className="size-4" aria-hidden="true" />
                    )}
                    <AlertTitle>Stored Engineering Assumptions</AlertTitle>
                    <AlertDescription>
                      <ul className="mt-1 list-disc space-y-1 pl-4">
                        {result.assumptions.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </AlertDescription>
                  </Alert>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </motion.div>
  );
}
