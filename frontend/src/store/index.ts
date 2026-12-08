import { configureStore } from "@reduxjs/toolkit";
import {
  useDispatch,
  useSelector,
  type TypedUseSelectorHook,
} from "react-redux";
import uiReducer from "@/store/slices/uiSlice";
import workspaceReducer from "@/store/slices/workspaceSlice";

export function makeStore() {
  return configureStore({
    reducer: {
      ui: uiReducer,
      workspace: workspaceReducer,
    },
  });
}

export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<AppStore["getState"]>;
export type AppDispatch = AppStore["dispatch"];

export const useAppDispatch: () => AppDispatch = useDispatch;
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
