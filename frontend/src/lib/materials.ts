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
    notes: "Standard arterial and highway structural patching mix.",
  },
  {
    code: "cold_mix_asphalt",
    name: "Cold Mix Asphalt",
    category: "asphalt",
    compactedDensityKgM3: 2150.0,
    pricePerKgUsd: 0.22,
    defaultCompactionPct: 8.0,
    defaultWastagePct: 5.0,
    notes: "Rapid all-weather emergency pothole fill.",
  },
  {
    code: "polymer_modified_bitumen",
    name: "Polymer Modified Bitumen (PMB)",
    category: "asphalt",
    compactedDensityKgM3: 2400.0,
    pricePerKgUsd: 0.28,
    defaultCompactionPct: 10.0,
    defaultWastagePct: 5.0,
    notes: "Heavy-axle load and high-rutting corridor overlay.",
  },
  {
    code: "rapid_set_concrete",
    name: "Rapid-Set Concrete Patch",
    category: "concrete",
    compactedDensityKgM3: 2280.0,
    pricePerKgUsd: 0.32,
    defaultCompactionPct: 5.0,
    defaultWastagePct: 5.0,
    notes: "Rigid pavement slab repair and bridge deck joints.",
  },
  {
    code: "bitumen_tack_coat",
    name: "Bitumen Tack Coat Emulsion",
    category: "primer",
    compactedDensityKgM3: 1020.0,
    pricePerKgUsd: 0.95,
    defaultCompactionPct: 0.0,
    defaultWastagePct: 8.0,
    notes: "Bonding emulsion applied to milled edges prior to HMA lift.",
  },
];

