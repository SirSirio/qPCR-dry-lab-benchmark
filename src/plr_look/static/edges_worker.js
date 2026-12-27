// Finds the edges of shapes beside the page, so that the picture does not stand still for it.

import { edgesOf } from "./edges.js";

self.onmessage = ({ data: { id, places, corners, angle } }) => {
  const { points, widths } = edgesOf(places, corners, angle);
  self.postMessage({ id, points, widths }, [points.buffer, widths.buffer]);
};
