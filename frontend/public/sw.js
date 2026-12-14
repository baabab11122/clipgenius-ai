/* ClipGenius AI — service worker.
 * De app heeft altijd de backend nodig, dus dit is bewust geen offline-cache:
 * het houdt de app installeerbaar en laat verzoeken gewoon door naar het netwerk.
 */
self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/media/")) return;
  event.respondWith(fetch(event.request));
});
