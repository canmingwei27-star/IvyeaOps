import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const AsinDetail = lazyRetry(() => import("../../pages/workbench/AsinDetail"));
const Tools = lazyRetry(() => import("../../pages/workbench/Tools"));
const Market = lazyRetry(() => import("../../pages/workbench/Market"));
const Playbook = lazyRetry(() => import("../../pages/workbench/Playbook"));
const KeywordStrategy = lazyRetry(() => import("../../pages/workbench/KeywordStrategy"));

export const researchRoutes = (
  <>
    <Route path="asin/:asin" element={<AsinDetail />} />
    <Route path="tools" element={<Tools />} />
    <Route path="market" element={<Market />} />
    <Route path="playbook" element={<Playbook />} />
    <Route path="keywords" element={<KeywordStrategy />} />
  </>
);
