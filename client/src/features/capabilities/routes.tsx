import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const Capabilities = lazyRetry(() => import("../../pages/workbench/Capabilities"));
const Brain = lazyRetry(() => import("../../pages/workbench/Brain"));

export const capabilitiesRoutes = (
  <>
    <Route path="capabilities" element={<Capabilities />} />
    <Route path="brain" element={<Brain />} />
  </>
);
