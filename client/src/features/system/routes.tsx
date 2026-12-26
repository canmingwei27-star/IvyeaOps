import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const Terminal = lazyRetry(() => import("../../pages/workbench/Terminal"));
const ServerMonitor = lazyRetry(() => import("../../pages/workbench/ServerMonitor"));
const Users = lazyRetry(() => import("../../pages/workbench/Users"));
const SystemUpdates = lazyRetry(() => import("./SystemUpdates"));
const HubSettings = lazyRetry(() => import("../../pages/workbench/HubSettings"));

export const systemRoutes = (
  <>
    <Route path="terminal" element={<Terminal />} />
    <Route path="servmon" element={<ServerMonitor />} />
    <Route path="users" element={<Users />} />
    <Route path="system-updates" element={<SystemUpdates />} />
    <Route path="hub-settings" element={<HubSettings />} />
  </>
);
