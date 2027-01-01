// Needed so that phones offer "Install app". The chat itself always needs the internet.
self.addEventListener("fetch", () => {});

// A tap on a learning reminder opens the Learning page.
self.addEventListener("notificationclick", (e) => { e.notification.close(); e.waitUntil(self.clients.openWindow(e.notification.data || "/")); });
