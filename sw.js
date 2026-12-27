// Keep only the public shell. Photos, speech, query strings and other URLs never enter storage.
const scope = self.registration.scope;
const cachePrefix = 'thaibraille-shell-' + scope + '-';
const shell = cachePrefix + 'v3';
const assets = ['index.html', 'manifest.webmanifest', 'icon.svg', 'icon-192.png', 'icon-512.png'];
const urlFor = asset => new URL(asset, scope).href;

// Some WebKit profiles report a successful Cache.put but immediately return a miss.
// Keep the backup scoped to this app. A missing database is never created by a read.
const backupDB = cachePrefix + 'fallback';
function backup(asset, files) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open(backupDB, 1);
    open.onupgradeneeded = () => {
      if (files) open.result.createObjectStore('files');
      else open.transaction.abort();
    };
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      const tx = db.transaction('files', files ? 'readwrite' : 'readonly');
      const store = tx.objectStore('files');
      let read;
      if (files) {
        // Replace prior versions in one transaction during installation.
        if (files.length === assets.length) store.clear();
        for (const file of files) store.put(file, shell + '/' + file.name);
      } else {
        read = store.get(shell + '/' + asset);
      }
      tx.onabort = () => { db.close(); reject(tx.error); };
      tx.oncomplete = () => { db.close(); resolve(read?.result); };
    };
  });
}

async function save(files) {
  try {
    const cache = await caches.open(shell);
    await Promise.all(files.map(([name, response]) => cache.put(urlFor(name), response.clone())));
    const hits = await Promise.all(files.map(([name]) => cache.match(urlFor(name))));
    if (hits.every(Boolean)) {
      if (files.length === assets.length && self.indexedDB) indexedDB.deleteDatabase(backupDB);
      return;
    }
  } catch { /* Cache Storage unavailable. Try the same public files in IndexedDB. */ }
  const records = await Promise.all(files.map(async ([name, response]) => ({
    name, type:response.headers.get('Content-Type'), body:await response.clone().arrayBuffer()
  })));
  await backup(null, records);
}

async function stored(name) {
  try {
    const hit = await (await caches.open(shell)).match(urlFor(name));
    if (hit) return hit;
  } catch { /* The backup may be the only working store. */ }
  const file = await backup(name).catch(() => null);
  return file && new Response(file.body, {headers:{'Content-Type':file.type}});
}

async function load(name, cache) {
  const response = await fetch(urlFor(name), {cache, redirect:'error', mode:'same-origin'});
  if (!response.ok || (name === 'index.html' && !response.headers.get('Content-Type')?.startsWith('text/html'))) {
    throw Error('App shell unavailable');
  }
  return response;
}

self.addEventListener('install', event => event.waitUntil((async () => {
  // Drain each response as it arrives. Holding the large reader body unread
  // while waiting for icons can stall the remaining requests on HTTP/1.1.
  const files = await Promise.all(assets.map(async name => {
    const response = await load(name, 'reload');
    await response.clone().arrayBuffer();
    return [name, response];
  }));
  await save(files);
  await self.skipWaiting();
})()));
self.addEventListener('activate', event => event.waitUntil((async () => {
  try {
    for (const key of await caches.keys()) {
      if (key.startsWith(cachePrefix) && key !== shell) await caches.delete(key);
    }
  } catch { /* The browser may be using the fallback. */ }
  await self.clients.claim();
})()));
self.addEventListener('message', event => {
  if (event.data?.type !== 'THAIBRAILLE_OFFLINE_READY' || !event.ports[0]) return;
  event.waitUntil(stored('index.html').then(hit => event.ports[0].postMessage({ready:!!hit})));
});
self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const root = new URL(scope);
  if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)) return;
  const name = url.pathname.slice(root.pathname.length) || 'index.html';
  if (!assets.includes(name)) return;
  event.respondWith((async () => {
    if (name === 'index.html') {
      try {
        const response = await load(name, 'no-store');
        try { await save([[name, response]]); } catch { /* Online reading still works. */ }
        return response;
      } catch { /* Try the last good shell. */ }
    }
    return (await stored(name)) || fetch(req);
  })());
});
