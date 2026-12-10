export interface MaterialPreset {
  code: string;
  name: string;
  category: string;
  compactedDensityKgM3: number;
  looseDensityKgM3?: number | null;
  applicationRateKgM2?: number | null;
  pricePerKgUsd: number;
  defaultCompactionPct: number;
  defaultWastagePct: number;
  specificationReference: string;
  notes: string;
}

/**
 * Standard civil engineering material presets synchronized with backend/app/core/constants.py.
 * Compacted densities already reflect in-place compaction (default extra compaction = 0%).
 */
export const MATERIAL_PRESETS: MaterialPreset[] = [
  {
    code: "hot_mix_asphalt",
    name: "Hot Mix Asphalt (HMA)",
    category: "asphalt",
    compactedDensityKgM3: 2400,
    looseDensityKgM3: 1920,
    pricePerKgUsd: 0.14,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "ASTM D3515 Dense-Graded HMA (Indicative Default)",
    notes:
      "Dense-graded hot mix asphalt for permanent dry-condition patching. Compacted density reflects in-place mix.",
  },
  {
    code: "cold_mix_asphalt",
    name: "Cold Mix Asphalt",
    category: "asphalt",
    compactedDensityKgM3: 2150,
    looseDensityKgM3: 1750,
    pricePerKgUsd: 0.22,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "All-Weather Cold Patch Specification (Indicative Default)",
    notes: "All-weather cold patch for temporary, emergency, wet, or freezing conditions.",
  },
  {
    code: "polymer_modified_bitumen",
    name: "Polymer Modified Bitumen (PMB)",
    category: "bitumen",
    compactedDensityKgM3: 2420,
    looseDensityKgM3: 1950,
    pricePerKgUsd: 0.28,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "Heavy Arterial PMB Specification (Indicative Default)",
    notes: "High-stability polymer-modified mix for heavy traffic and arterial corridors.",
  },
  {
    code: "rapid_set_concrete",
    name: "Rapid-Set Concrete Patch",
    category: "concrete",
    compactedDensityKgM3: 2280,
    pricePerKgUsd: 0.32,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "ASTM C928 Rapid-Set Concrete (Indicative Default)",
    notes: "Fast-curing structural repair mortar for rigid concrete pavement.",
  },
  {
    code: "bitumen_tack_coat",
    name: "Bitumen Tack Coat Emulsion",
    category: "emulsion",
    compactedDensityKgM3: 1020,
    applicationRateKgM2: 0.35,
    pricePerKgUsd: 0.95,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "ASTM D977 / 0.35 kg/m2 Surface Rate (Indicative Default)",
    notes: "Surface-applied bonding emulsion calculated strictly from treated area (kg/m2).",
  },
  {
    code: "granular_base_aggregate",
    name: "Granular Base Aggregate (Crushed Stone)",
    category: "base_aggregate",
    compactedDensityKgM3: 2100,
    looseDensityKgM3: 1680,
    pricePerKgUsd: 0.04,
    defaultCompactionPct: 0,
    defaultWastagePct: 5,
    specificationReference: "AASHTO M147 Aggregate Base Course (Indicative Default)",
    notes: "Compacted crushed stone base layer used when sub-base damage or deep cuts exist.",
  },
];
