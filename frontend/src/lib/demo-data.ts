import type { VerificationStatus } from "@/lib/api/types";

export interface DemoTrendPoint {
  month: string;
  inspections: number;
  potholesDetected: number;
  estimatedTonnes: number;
}

export interface DemoSeverityBreakdown {
  severity: "critical" | "high" | "medium" | "low";
  label: string;
  count: number;
  estimatedCostUsd: number;
}

export interface DemoPotholeRecord {
  id: string;
  inspectionCode: string;
  roadName: string;
  roadCode: string;
  severity: "critical" | "high" | "medium" | "low";
  repairStatus: "open" | "scheduled" | "in_progress" | "repaired";
  confidenceScore: number | null;
  detectionSource: string;
  latitude: number;
  longitude: number;
  capturedAt: string;
  bbox: { x: number; y: number; width: number; height: number };
  segmentationPolygon: string;
  notes: string;
  isDemo: true;
}

export interface DemoMeasurementRecord {
  id: string;
  potholeId: string;
  roadName: string;
  lengthM: number;
  widthM: number;
  depthM: number;
  surfaceAreaM2: number;
  volumeM3: number;
  methodology: "rectangular_prism" | "elliptical_prism" | "pixel_depth_grid";
  calibrationStatus: "calibrated" | "uncalibrated";
  verificationStatus: VerificationStatus;
  calibrationReference: string | null;
  pixelGsdMm: number | null;
  confidenceScore: number;
  measuredAt: string;
  isDemo: true;
}

export interface DemoReportRecord {
  id: string;
  title: string;
  reportType: "inspection_summary" | "corridor_audit" | "material_forecast";
  status: "draft" | "finalized";
  corridor: string;
  generatedAt: string;
  potholeCount: number;
  verifiedCount: number;
  totalVolumeM3: number;
  recommendedMaterial: string;
  estimatedMassTonnes: number;
  estimatedCostUsd: number;
  summaryMarkdown: string;
  lineItems: Array<{
    potholeId: string;
    location: string;
    severity: "critical" | "high" | "medium" | "low";
    dimensions: string;
    volumeM3: number;
    materialKg: number;
    costUsd: number;
  }>;
  isDemo: true;
}

export interface DemoRoadMapPoint {
  id: string;
  label: string;
  roadName: string;
  roadCode: string;
  severity: "critical" | "high" | "medium" | "low";
  verificationStatus: VerificationStatus;
  latitude: number;
  longitude: number;
  estimatedVolumeM3: number;
  capturedAt: string;
  source: "demo";
}

export interface DemoProjectCorridor {
  id: string;
  code: string;
  name: string;
  region: string;
  jurisdiction: string;
  status: "active" | "planning" | "completed";
  roads: Array<{
    id: string;
    roadCode: string;
    name: string;
    surfaceType: "asphalt" | "concrete" | "composite";
    lengthKm: number;
    lanes: number;
    inspectionCount: number;
    openPotholes: number;
  }>;
  isDemo: true;
}

export interface MaterialPreset {
  code: string;
  name: string;
  category: string;
  compactedDensityKgM3: number;
  pricePerKgUsd: number;
  defaultCompactionPct: number;
  defaultWastagePct: number;
  notes: string;
}

export const MATERIAL_PRESETS: MaterialPreset[] = [
  {
    code: "hot_mix_asphalt",
    name: "Hot Mix Asphalt (HMA)",
    category: "asphalt",
    compactedDensityKgM3: 2350.0,
    pricePerKgUsd: 0.14,
    defaultCompactionPct: 10.0,
    defaultWastagePct: 5.0,
    notes: "Standard arterial & highway structural patching mix (reference default).",
  },
  {
    code: "cold_mix_asphalt",
    name: "Cold Mix Asphalt",
    category: "asphalt",
    compactedDensityKgM3: 2150.0,
    pricePerKgUsd: 0.22,
    defaultCompactionPct: 8.0,
    defaultWastagePct: 5.0,
    notes: "Rapid all-weather emergency pothole fill (reference default).",
  },
  {
    code: "polymer_modified_bitumen",
    name: "Polymer Modified Bitumen (PMB)",
    category: "asphalt",
    compactedDensityKgM3: 2400.0,
    pricePerKgUsd: 0.28,
    defaultCompactionPct: 10.0,
    defaultWastagePct: 5.0,
    notes: "Heavy-axle load & high-rutting corridor overlay (reference default).",
  },
  {
    code: "rapid_set_concrete",
    name: "Rapid-Set Concrete Patch",
    category: "concrete",
    compactedDensityKgM3: 2280.0,
    pricePerKgUsd: 0.32,
    defaultCompactionPct: 5.0,
    defaultWastagePct: 5.0,
    notes: "Rigid pavement slab repair & bridge deck joints (reference default).",
  },
  {
    code: "bitumen_tack_coat",
    name: "Bitumen Tack Coat Emulsion",
    category: "primer",
    compactedDensityKgM3: 1020.0,
    pricePerKgUsd: 0.95,
    defaultCompactionPct: 0.0,
    defaultWastagePct: 8.0,
    notes: "Bonding emulsion applied to milled edges prior to HMA lift (reference default).",
  },
];

export const DEMO_MONTHLY_TRENDS: DemoTrendPoint[] = [
  { month: "Jul", inspections: 14, potholesDetected: 38, estimatedTonnes: 4.2 },
  { month: "Aug", inspections: 19, potholesDetected: 51, estimatedTonnes: 6.1 },
  { month: "Sep", inspections: 22, potholesDetected: 47, estimatedTonnes: 5.8 },
  { month: "Oct", inspections: 28, potholesDetected: 64, estimatedTonnes: 8.4 },
  { month: "Nov", inspections: 24, potholesDetected: 55, estimatedTonnes: 7.3 },
  { month: "Dec", inspections: 31, potholesDetected: 72, estimatedTonnes: 9.6 },
];

export const DEMO_SEVERITY_BREAKDOWN: DemoSeverityBreakdown[] = [
  { severity: "critical", label: "Critical (> 75 mm)", count: 9, estimatedCostUsd: 3840 },
  { severity: "high", label: "High (50–75 mm)", count: 18, estimatedCostUsd: 4920 },
  { severity: "medium", label: "Medium (25–50 mm)", count: 29, estimatedCostUsd: 3410 },
  { severity: "low", label: "Low (< 25 mm)", count: 16, estimatedCostUsd: 1120 },
];

export const DEMO_POTHOLES: DemoPotholeRecord[] = [
  {
    id: "PH-2026-0104",
    inspectionCode: "INSP-NORTH-041",
    roadName: "I-90 Express Corridor (WB Mile 14.2)",
    roadCode: "I90-WB-14",
    severity: "critical",
    repairStatus: "open",
    confidenceScore: null,
    detectionSource: "manual_demo_fixture",
    latitude: 41.8818,
    longitude: -87.6231,
    capturedAt: "2026-12-04T09:15:00Z",
    bbox: { x: 24, y: 34, width: 46, height: 34 },
    segmentationPolygon: "28,44 40,35 58,36 69,47 64,61 48,66 31,61 25,51",
    notes: "Deep wheel-path delamination with exposed base aggregate; priority cold-patch or HMA mill-and-fill.",
    isDemo: true,
  },
  {
    id: "PH-2026-0105",
    inspectionCode: "INSP-NORTH-041",
    roadName: "N. Michigan Ave Freight Spur",
    roadCode: "MI-SPUR-03",
    severity: "high",
    repairStatus: "scheduled",
    confidenceScore: null,
    detectionSource: "manual_demo_fixture",
    latitude: 41.8902,
    longitude: -87.6244,
    capturedAt: "2026-12-04T10:40:00Z",
    bbox: { x: 32, y: 28, width: 38, height: 32 },
    segmentationPolygon: "35,34 52,29 67,38 68,53 54,59 38,56 32,45",
    notes: "Alligator cracking transitioning to spalled crater near bus bay.",
    isDemo: true,
  },
  {
    id: "PH-2026-0106",
    inspectionCode: "INSP-WEST-019",
    roadName: "W. Madison Arterial Segment B",
    roadCode: "MAD-ART-02",
    severity: "medium",
    repairStatus: "open",
    confidenceScore: null,
    detectionSource: "manual_demo_fixture",
    latitude: 41.8819,
    longitude: -87.6475,
    capturedAt: "2026-12-05T14:22:00Z",
    bbox: { x: 18, y: 40, width: 36, height: 26 },
    segmentationPolygon: "21,45 36,40 50,43 53,55 43,64 26,62 19,53",
    notes: "Moderate surface raveling around utility valve cover.",
    isDemo: true,
  },
  {
    id: "PH-2026-0107",
    inspectionCode: "INSP-SOUTH-008",
    roadName: "S. Lake Shore Connector",
    roadCode: "LSC-CON-07",
    severity: "low",
    repairStatus: "repaired",
    confidenceScore: null,
    detectionSource: "manual_demo_fixture",
    latitude: 41.8675,
    longitude: -87.6169,
    capturedAt: "2026-12-06T08:05:00Z",
    bbox: { x: 38, y: 38, width: 28, height: 22 },
    segmentationPolygon: "40,42 53,38 64,44 63,56 50,59 39,53",
    notes: "Shallow wearing-course popout; sealed with tack coat and HMA patch.",
    isDemo: true,
  },
  {
    id: "PH-2026-0108",
    inspectionCode: "INSP-WEST-022",
    roadName: "Ogden Logistics Bypass",
    roadCode: "OGD-BYP-11",
    severity: "critical",
    repairStatus: "in_progress",
    confidenceScore: null,
    detectionSource: "manual_demo_fixture",
    latitude: 41.8742,
    longitude: -87.6611,
    capturedAt: "2026-12-06T16:12:00Z",
    bbox: { x: 20, y: 26, width: 54, height: 42 },
    segmentationPolygon: "24,33 44,26 66,31 73,48 63,65 40,67 22,56",
    notes: "Heavy truck braking zone depression; water pooling observed after thaw.",
    isDemo: true,
  },
];

export const DEMO_MEASUREMENTS: DemoMeasurementRecord[] = [
  {
    id: "MSR-801",
    potholeId: "PH-2026-0104",
    roadName: "I-90 Express Corridor (WB Mile 14.2)",
    lengthM: 1.15,
    widthM: 0.84,
    depthM: 0.095,
    surfaceAreaM2: 0.758,
    volumeM3: 0.072,
    methodology: "elliptical_prism",
    calibrationStatus: "calibrated",
    verificationStatus: "physically_verified",
    calibrationReference: "Checkerboard-Target-120mm / Field Laser Rod",
    pixelGsdMm: 2.1,
    confidenceScore: 0.94,
    measuredAt: "2026-12-04T09:40:00Z",
    isDemo: true,
  },
  {
    id: "MSR-802",
    potholeId: "PH-2026-0105",
    roadName: "N. Michigan Ave Freight Spur",
    lengthM: 0.92,
    widthM: 0.68,
    depthM: 0.068,
    surfaceAreaM2: 0.626,
    volumeM3: 0.043,
    methodology: "rectangular_prism",
    calibrationStatus: "uncalibrated",
    verificationStatus: "estimated",
    calibrationReference: null,
    pixelGsdMm: null,
    confidenceScore: 0.78,
    measuredAt: "2026-12-04T11:02:00Z",
    isDemo: true,
  },
  {
    id: "MSR-803",
    potholeId: "PH-2026-0106",
    roadName: "W. Madison Arterial Segment B",
    lengthM: 0.64,
    widthM: 0.51,
    depthM: 0.042,
    surfaceAreaM2: 0.256,
    volumeM3: 0.011,
    methodology: "pixel_depth_grid",
    calibrationStatus: "calibrated",
    verificationStatus: "estimated",
    calibrationReference: "Lane-Width-3.65m Reference",
    pixelGsdMm: 1.8,
    confidenceScore: 0.86,
    measuredAt: "2026-12-05T14:35:00Z",
    isDemo: true,
  },
  {
    id: "MSR-804",
    potholeId: "PH-2026-0107",
    roadName: "S. Lake Shore Connector",
    lengthM: 0.48,
    widthM: 0.42,
    depthM: 0.022,
    surfaceAreaM2: 0.158,
    volumeM3: 0.0035,
    methodology: "elliptical_prism",
    calibrationStatus: "calibrated",
    verificationStatus: "physically_verified",
    calibrationReference: "Manual Straightedge Gauge",
    pixelGsdMm: null,
    confidenceScore: 0.97,
    measuredAt: "2026-12-06T08:25:00Z",
    isDemo: true,
  },
  {
    id: "MSR-805",
    potholeId: "PH-2026-0108",
    roadName: "Ogden Logistics Bypass",
    lengthM: 1.42,
    widthM: 1.05,
    depthM: 0.11,
    surfaceAreaM2: 1.491,
    volumeM3: 0.164,
    methodology: "rectangular_prism",
    calibrationStatus: "uncalibrated",
    verificationStatus: "estimated",
    calibrationReference: null,
    pixelGsdMm: null,
    confidenceScore: 0.72,
    measuredAt: "2026-12-06T16:30:00Z",
    isDemo: true,
  },
];

export const DEMO_REPORTS: DemoReportRecord[] = [
  {
    id: "RPT-2026-12-A",
    title: "Q4 Arterial Corridor Repair & HMA Dispatch Brief",
    reportType: "corridor_audit",
    status: "finalized",
    corridor: "Central & West Arterial Network",
    generatedAt: "2026-12-06T17:00:00Z",
    potholeCount: 5,
    verifiedCount: 2,
    totalVolumeM3: 0.2935,
    recommendedMaterial: "Hot Mix Asphalt (HMA)",
    estimatedMassTonnes: 0.796,
    estimatedCostUsd: 111.49,
    summaryMarkdown:
      "Field survey across 5 sampled corridor segments identified 2 critical wheel-path defects exceeding 90 mm depth requiring immediate saw-cut and HMA compaction.",
    lineItems: [
      {
        potholeId: "PH-2026-0104",
        location: "I-90 Express Corridor (WB Mile 14.2)",
        severity: "critical",
        dimensions: "1.15m x 0.84m x 0.095m",
        volumeM3: 0.072,
        materialKg: 195.4,
        costUsd: 27.36,
      },
      {
        potholeId: "PH-2026-0105",
        location: "N. Michigan Ave Freight Spur",
        severity: "high",
        dimensions: "0.92m x 0.68m x 0.068m",
        volumeM3: 0.043,
        materialKg: 116.7,
        costUsd: 16.34,
      },
      {
        potholeId: "PH-2026-0106",
        location: "W. Madison Arterial Segment B",
        severity: "medium",
        dimensions: "0.64m x 0.51m x 0.042m",
        volumeM3: 0.011,
        materialKg: 29.9,
        costUsd: 4.19,
      },
      {
        potholeId: "PH-2026-0107",
        location: "S. Lake Shore Connector",
        severity: "low",
        dimensions: "0.48m x 0.42m x 0.022m",
        volumeM3: 0.0035,
        materialKg: 9.5,
        costUsd: 1.33,
      },
      {
        potholeId: "PH-2026-0108",
        location: "Ogden Logistics Bypass",
        severity: "critical",
        dimensions: "1.42m x 1.05m x 0.110m",
        volumeM3: 0.164,
        materialKg: 445.1,
        costUsd: 62.31,
      },
    ],
    isDemo: true,
  },
  {
    id: "RPT-2026-12-B",
    title: "Winter Freeze-Thaw Emergency Cold-Mix Readiness",
    reportType: "material_forecast",
    status: "draft",
    corridor: "Metro Freight Spurs",
    generatedAt: "2026-12-07T08:15:00Z",
    potholeCount: 2,
    verifiedCount: 1,
    totalVolumeM3: 0.236,
    recommendedMaterial: "Cold Mix Asphalt",
    estimatedMassTonnes: 0.575,
    estimatedCostUsd: 126.5,
    summaryMarkdown:
      "Preliminary tonnage allocation for sub-freezing emergency patching along I-90 WB and Ogden Logistics Bypass using 8% compaction + 5% wastage allowances.",
    lineItems: [
      {
        potholeId: "PH-2026-0104",
        location: "I-90 Express Corridor (WB Mile 14.2)",
        severity: "critical",
        dimensions: "1.15m x 0.84m x 0.095m",
        volumeM3: 0.072,
        materialKg: 175.5,
        costUsd: 38.61,
      },
      {
        potholeId: "PH-2026-0108",
        location: "Ogden Logistics Bypass",
        severity: "critical",
        dimensions: "1.42m x 1.05m x 0.110m",
        volumeM3: 0.164,
        materialKg: 399.8,
        costUsd: 87.96,
      },
    ],
    isDemo: true,
  },
];

export const DEMO_ROAD_MAP_POINTS: DemoRoadMapPoint[] = DEMO_POTHOLES.map(
  (pothole, idx) => ({
    id: pothole.id,
    label: `${pothole.id} — ${pothole.roadName}`,
    roadName: pothole.roadName,
    roadCode: pothole.roadCode,
    severity: pothole.severity,
    verificationStatus:
      DEMO_MEASUREMENTS[idx]?.verificationStatus ?? "estimated",
    latitude: pothole.latitude,
    longitude: pothole.longitude,
    estimatedVolumeM3: DEMO_MEASUREMENTS[idx]?.volumeM3 ?? 0.04,
    capturedAt: pothole.capturedAt,
    source: "demo",
  })
);

export const DEMO_PROJECTS: DemoProjectCorridor[] = [
  {
    id: "PRJ-METRO-01",
    code: "DOT-MTR-2026",
    name: "Metro Central Arterial Rehabilitation",
    region: "District 1 — Urban Core",
    jurisdiction: "Municipal DOT",
    status: "active",
    roads: [
      {
        id: "RD-001",
        roadCode: "I90-WB-14",
        name: "I-90 Express Corridor (WB Mile 14.2)",
        surfaceType: "asphalt",
        lengthKm: 12.4,
        lanes: 4,
        inspectionCount: 18,
        openPotholes: 7,
      },
      {
        id: "RD-002",
        roadCode: "MAD-ART-02",
        name: "W. Madison Arterial Segment B",
        surfaceType: "composite",
        lengthKm: 5.8,
        lanes: 4,
        inspectionCount: 11,
        openPotholes: 4,
      },
    ],
    isDemo: true,
  },
  {
    id: "PRJ-FREIGHT-02",
    code: "FRT-COR-2026",
    name: "Intermodal Freight & Bus Corridor Audit",
    region: "District 2 — Logistics Belt",
    jurisdiction: "Regional Transit & Freight Authority",
    status: "active",
    roads: [
      {
        id: "RD-003",
        roadCode: "OGD-BYP-11",
        name: "Ogden Logistics Bypass",
        surfaceType: "asphalt",
        lengthKm: 8.6,
        lanes: 2,
        inspectionCount: 9,
        openPotholes: 5,
      },
      {
        id: "RD-004",
        roadCode: "MI-SPUR-03",
        name: "N. Michigan Ave Freight Spur",
        surfaceType: "concrete",
        lengthKm: 3.2,
        lanes: 4,
        inspectionCount: 6,
        openPotholes: 3,
      },
    ],
    isDemo: true,
  },
];
