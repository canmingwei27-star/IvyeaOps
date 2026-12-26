import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const WarehousePage = lazyRetry(() => import("../../pages/workbench/WarehousePage"));

export const warehouseRoutes = (
  <>
    <Route path="warehouse" element={<WarehousePage />} />
  </>
);
