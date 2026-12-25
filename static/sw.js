const CACHE='krikbuzz-shell-v2';
const SHELL=['/','/static/style.css','/static/app.js','/static/icon.svg','/static/manifest.webmanifest'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('krikbuzz-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  const url=new URL(e.request.url);
  if(e.request.method!=='GET'||url.origin!==location.origin||!SHELL.includes(url.pathname))return;
  e.respondWith((async()=>{
    try{
      const response=await fetch(e.request);
      if(response.ok){try{const cache=await caches.open(CACHE);await cache.put(e.request,response.clone())}catch{}}
      return response;
    }catch{
      return (await caches.match(e.request))||(e.request.mode==='navigate'&&await caches.match('/'))||Response.error();
    }
  })());
});
