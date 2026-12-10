"use client";

import * as React from "react";
import { Eye, Layers, ScanLine } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { resolveBackendMediaUrl } from "@/lib/api/client";
import type { DetectedPotholeItem } from "@/lib/api/types";
import { cn } from "@/lib/utils";

interface DefectDetectionOverlayProps {
  originalImageUrl: string | null | undefined;
  annotatedImageUrl?: string | null;
  detections?: DetectedPotholeItem[];
  alt: string;
  compact?: boolean;
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#dc2626",
  high: "#d9770b",
  medium: "#0ea5e9",
  low: "#16a34a",
};

export function DefectDetectionOverlay({
  originalImageUrl,
  annotatedImageUrl,
  detections = [],
  alt,
  compact = false,
}: DefectDetectionOverlayProps) {
  const resolvedOriginal = resolveBackendMediaUrl(originalImageUrl);
  const resolvedAnnotated = resolveBackendMediaUrl(annotatedImageUrl);
  const hasMasksOrBoxes = detections.some(
    (d) => Boolean(d.bbox_json?.x_max) || Boolean(d.segmentation_polygon_json?.polygon_normalized?.length)
  );

  const [viewMode, setViewMode] = React.useState<"annotated" | "overlay" | "original">(
    resolvedAnnotated ? "annotated" : hasMasksOrBoxes ? "overlay" : "original"
  );

  React.useEffect(() => {
    if (resolvedAnnotated) {
      setViewMode("annotated");
    } else if (hasMasksOrBoxes) {
      setViewMode("overlay");
    } else {
      setViewMode("original");
    }
  }, [resolvedAnnotated, hasMasksOrBoxes]);

  const activeSrc =
    viewMode === "annotated" && resolvedAnnotated ? resolvedAnnotated : resolvedOriginal;

  if (!activeSrc) {
    return (
      <div
        className={cn(
          "flex flex-col items-center justify-center rounded-md border border-dashed border-border bg-muted/20 text-xs text-muted-foreground",
          compact ? "h-44" : "h-64"
        )}
      >
        No photo attached
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {(resolvedAnnotated || hasMasksOrBoxes) && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-md border border-border bg-card p-0.5 text-[11px]">
            {resolvedAnnotated && (
              <button
                type="button"
                onClick={() => setViewMode("annotated")}
                className={cn(
                  "inline-flex items-center gap-1 rounded px-2 py-1 font-medium transition-colors",
                  viewMode === "annotated"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <ScanLine className="size-3" aria-hidden="true" />
                Annotated
              </button>
            )}
            {hasMasksOrBoxes && (
              <button
                type="button"
                onClick={() => setViewMode("overlay")}
                className={cn(
                  "inline-flex items-center gap-1 rounded px-2 py-1 font-medium transition-colors",
                  viewMode === "overlay"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Layers className="size-3" aria-hidden="true" />
                Vector Mask
              </button>
            )}
            <button
              type="button"
              onClick={() => setViewMode("original")}
              className={cn(
                "inline-flex items-center gap-1 rounded px-2 py-1 font-medium transition-colors",
                viewMode === "original"
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <Eye className="size-3" aria-hidden="true" />
              Original
            </button>
          </div>

          {detections.length > 0 && (
            <Badge variant="outline" className="font-mono text-[11px] tabular-nums">
              {detections.length} {detections.length === 1 ? "defect" : "defects"}
            </Badge>
          )}
        </div>
      )}

      <div className="relative overflow-hidden rounded-md border border-border bg-muted/20">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={activeSrc}
          alt={alt}
          className={cn("w-full object-contain", compact ? "max-h-56" : "max-h-72")}
        />

        {viewMode === "overlay" && hasMasksOrBoxes && (
          <svg
            viewBox="0 0 1000 1000"
            preserveAspectRatio="none"
            aria-label="Segmentation mask and bounding box overlay"
            className="pointer-events-none absolute inset-0 h-full w-full"
          >
            {detections.map((det) => {
              const color = SEVERITY_COLORS[det.severity.toLowerCase()] ?? "#0ea5e9";
              const poly = det.segmentation_polygon_json?.polygon_normalized ?? [];
              const pointsAttr =
                poly.length >= 3
                  ? poly
                      .map(
                        ([nx, ny]) =>
                          `${((nx ?? 0) * 1000).toFixed(1)},${((ny ?? 0) * 1000).toFixed(1)}`
                      )
                      .join(" ")
                  : "";
              const xMin = (det.bbox_json?.x_min ?? det.bbox_json?.x ?? 0) * 1000;
              const yMin = (det.bbox_json?.y_min ?? det.bbox_json?.y ?? 0) * 1000;
              const boxW =
                det.bbox_json?.x_max != null
                  ? (det.bbox_json.x_max - (det.bbox_json.x_min ?? 0)) * 1000
                  : (det.bbox_json?.width ?? 0) * 1000;
              const boxH =
                det.bbox_json?.y_max != null
                  ? (det.bbox_json.y_max - (det.bbox_json.y_min ?? 0)) * 1000
                  : (det.bbox_json?.height ?? 0) * 1000;

              return (
                <g key={det.pothole_id}>
                  {pointsAttr && (
                    <polygon
                      points={pointsAttr}
                      fill={color}
                      fillOpacity={0.28}
                      stroke={color}
                      strokeWidth={4}
                    />
                  )}
                  {boxW > 0 && boxH > 0 && (
                    <rect
                      x={xMin}
                      y={yMin}
                      width={boxW}
                      height={boxH}
                      fill="none"
                      stroke={color}
                      strokeWidth={3}
                      strokeDasharray={pointsAttr ? "8 6" : undefined}
                    />
                  )}
                </g>
              );
            })}
          </svg>
        )}
      </div>

      {resolvedAnnotated && viewMode === "annotated" && (
        <div className="flex justify-end">
          <Button asChild variant="ghost" size="sm" className="h-7 px-2 text-[11px]">
            <a href={resolvedAnnotated} target="_blank" rel="noreferrer">
              Open Annotated Image
            </a>
          </Button>
        </div>
      )}
    </div>
  );
}
