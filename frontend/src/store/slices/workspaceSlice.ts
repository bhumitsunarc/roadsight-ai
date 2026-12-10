import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

export type UnitSystem = "metric" | "imperial";

export interface WorkspaceState {
  unitSystem: UnitSystem;
  defaultCurrency: string;
  selectedProjectId: string | null;
  activeInspectionId: string | null;
  defaultMaterialCode: string;
  organizationName: string;
  defaultInspectorName: string;
}

const initialState: WorkspaceState = {
  unitSystem: "metric",
  defaultCurrency: "USD",
  selectedProjectId: null,
  activeInspectionId: null,
  defaultMaterialCode: "hot_mix_asphalt",
  organizationName: "Municipal Road Maintenance",
  defaultInspectorName: "",
};

const workspaceSlice = createSlice({
  name: "workspace",
  initialState,
  reducers: {
    setUnitSystem(state, action: PayloadAction<UnitSystem>) {
      state.unitSystem = action.payload;
    },
    setDefaultCurrency(state, action: PayloadAction<string>) {
      state.defaultCurrency = action.payload.toUpperCase().slice(0, 3);
    },
    setSelectedProjectId(state, action: PayloadAction<string | null>) {
      state.selectedProjectId = action.payload;
    },
    setActiveInspectionId(state, action: PayloadAction<string | null>) {
      state.activeInspectionId = action.payload;
    },
    setDefaultMaterialCode(state, action: PayloadAction<string>) {
      state.defaultMaterialCode = action.payload;
    },
    setOrganizationName(state, action: PayloadAction<string>) {
      state.organizationName = action.payload;
    },
    setDefaultInspectorName(state, action: PayloadAction<string>) {
      state.defaultInspectorName = action.payload;
    },
  },
});

export const {
  setUnitSystem,
  setDefaultCurrency,
  setSelectedProjectId,
  setActiveInspectionId,
  setDefaultMaterialCode,
  setOrganizationName,
  setDefaultInspectorName,
} = workspaceSlice.actions;

export default workspaceSlice.reducer;
