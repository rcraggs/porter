import { clientsClaim } from "workbox-core";
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from "workbox-precaching";
import { registerRoute, NavigationRoute } from "workbox-routing";
import { CacheFirst } from "workbox-strategies";
import { RangeRequestsPlugin } from "workbox-range-requests";

self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

clientsClaim();

cleanupOutdatedCaches();

precacheAndRoute(self.__WB_MANIFEST);

registerRoute(
  ({ url }) => /^\/samples\/\d+\/audio$/.test(url.pathname),
  new CacheFirst({
    cacheName: "song-ideas-audio-v3",
    plugins: [new RangeRequestsPlugin()],
  }),
  "GET",
);

const navigationHandler = createHandlerBoundToURL("/index.html");

registerRoute(
  new NavigationRoute(navigationHandler, {
    denylist: [
      /^\/samples(?:\/|$)/,
      /^\/songs(?:\/|$)/,
      /^\/tag-admin(?:\/|$)/,
      /^\/tag-categories(?:\/|$)/,
      /^\/ingest(?:\/|$)/,
      /^\/health(?:\/|$)/,
    ],
  }),
);