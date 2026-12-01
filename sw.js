/* MediaCritic — réserve d'images dans le navigateur (01/12/2026).
 *
 * Seulement des IMAGES et des fichiers fixes ; jamais les pages : le contenu
 * reste toujours à jour.
 *  - Vignettes des hébergeurs (Apple, YouTube, Spotify) : servies depuis la
 *    réserve dès la 2e vue. Vérifiées au-delà de 30 jours (en tâche de fond).
 *    Une image qui change chez l'hébergeur change d'adresse : rechargée d'office.
 *  - Fichiers fixes du site (polices, drapeaux, logo) : réserve + mise à jour
 *    en tâche de fond (GitHub Pages ne les garde que 10 min).
 *  - Au plus MAX images (les plus anciennes sortent), ~25 Mo.
 * Les hébergeurs autorisent la lecture croisée (Access-Control-Allow-Origin: *),
 * donc les réponses sont « normales » (pas opaques) et pèsent leur vrai poids.
 *
 * ARRÊT D'URGENCE : remplacer ce fichier par
 *   self.addEventListener('install',()=>self.skipWaiting());
 *   self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.map(n=>caches.delete(n)))).then(()=>self.registration.unregister())));
 */
'use strict';
var RESERVE = 'mc-images-v1';
var MAX = 800;
var TRENTE_JOURS = 30 * 24 * 3600 * 1000;
var HOTES = /^https:\/\/(is\d-ssl\.mzstatic\.com|yt3\.(ggpht|googleusercontent)\.com|i\.ytimg\.com|image-cdn-(ak|fa)\.spotifycdn\.com|i\.scdn\.co)\//;
var LOCAUX = /^\/assets\/(polices\/|drapeaux\/|logo\.png$)/;

self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (noms) {
    return Promise.all(noms.filter(function (n) { return n.indexOf('mc-images-') === 0 && n !== RESERVE; })
      .map(function (n) { return caches.delete(n); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  var r = e.request;
  if (r.method !== 'GET') return;
  var u = new URL(r.url);
  var externe = HOTES.test(r.url) && (r.destination === 'image' || r.destination === '');
  var local = u.origin === self.location.origin && LOCAUX.test(u.pathname);
  if (!externe && !local) return;
  e.respondWith(servir(e, r, externe));
});

function telecharger(r, externe) {
  // Images externes : requête CORS sans cookie (réponse lisible, mise en réserve).
  return fetch(externe ? new Request(r.url, { mode: 'cors', credentials: 'omit' }) : r);
}

function ranger(reserve, url, res) {
  return res.blob().then(function (b) {
    var h = new Headers(res.headers);
    h.set('x-mc-date', String(Date.now()));
    return reserve.put(url, new Response(b, { status: res.status, statusText: res.statusText, headers: h }));
  }).then(function () { return elaguer(reserve); });
}

function elaguer(reserve) {
  return reserve.keys().then(function (cles) {
    var trop = cles.length - MAX;
    if (trop <= 0) return;
    return Promise.all(cles.slice(0, trop).map(function (k) { return reserve.delete(k); }));
  });
}

function servir(e, r, externe) {
  return caches.open(RESERVE).then(function (reserve) {
    return reserve.match(r.url).then(function (trouve) {
      if (trouve) {
        var age = Date.now() - Number(trouve.headers.get('x-mc-date') || 0);
        if (!externe || age > TRENTE_JOURS) {
          e.waitUntil(telecharger(r, externe).then(function (res) {
            if (res.ok) return ranger(reserve, r.url, res);
          }).catch(function () {}));
        }
        return trouve;
      }
      return telecharger(r, externe).then(function (res) {
        if (res.ok) e.waitUntil(ranger(reserve, r.url, res.clone()));
        return res;
      }).catch(function () { return fetch(r); });   // hébergeur sans CORS : sans réserve
    });
  });
}
