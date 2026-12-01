self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  if (event.request.mode !== 'navigate' || event.request.method !== 'GET' || new URL(event.request.url).origin !== self.location.origin) return;
  event.respondWith(fetch(event.request, {cache:'no-store'}).catch(() => new Response('<!doctype html><html lang="en"><meta charset="utf-8"><title>AyuSphere offline</title><h1>AyuSphere backend unavailable</h1><p>Start the local Flask server and reload. No medical records are stored by this worker.</p></html>', {status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}})));
});
