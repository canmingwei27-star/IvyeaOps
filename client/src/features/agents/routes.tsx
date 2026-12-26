import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const Console = lazyRetry(() => import("../../pages/workbench/Console"));
const BotsHome = lazyRetry(() => import("../../pages/bots/BotsHome"));
const MissionPage = lazyRetry(() => import("../../pages/bots/MissionPage"));
const Approvals = lazyRetry(() => import("../../pages/workbench/Approvals"));
const Automation = lazyRetry(() => import("../../pages/workbench/Automation"));
const Agents = lazyRetry(() => import("../../pages/workbench/Agents"));

export const agentsRoutes = (
  <>
    <Route path="console" element={<Console />} />
    <Route path="bots" element={<BotsHome />} />
    <Route path="bots/:id" element={<MissionPage />} />
    <Route path="approvals" element={<Approvals />} />
    <Route path="automation" element={<Automation />} />
    <Route path="agents" element={<Agents />} />
  </>
);
