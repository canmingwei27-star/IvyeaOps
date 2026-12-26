import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
import Home, { Store } from "../../pages/workbench/Home";
const Inbox = lazyRetry(() => import("../../pages/workbench/Inbox"));
const BiPage = lazyRetry(() => import("../../pages/workbench/bi/BiPage"));

export const commerceRoutes = (
  <>
    <Route path="dashboard" element={<Home />} />
    <Route path="store" element={<Store />} />
    <Route path="inbox" element={<Inbox />} />
    <Route path="bi" element={<BiPage />} />
  </>
);
