// Minimalny service worker: pozwala zainstalować panel jako PWA.
// Celowo NIE cache'uje danych – panel zawsze pokazuje świeży stan z bazy.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
