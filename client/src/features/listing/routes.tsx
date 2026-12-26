import { Route } from "react-router-dom";
import { lazyRetry } from "../../lib/lazyRetry";
const ListingWorkbench = lazyRetry(() => import("../../pages/workbench/listing/ListingWorkbench"));
const ImageTranslate = lazyRetry(() => import("../../pages/workbench/ImageTranslate"));

export const listingRoutes = (
  <>
    <Route path="listing" element={<ListingWorkbench />} />
    <Route path="image-translate" element={<ImageTranslate />} />
  </>
);
