/* MediaCritic — réserve du navigateur (images 01/12/2026 ; hors ligne 03/12/2026).
 *
 * Images et fichiers fixes : servis depuis la réserve (ci-dessous).
 * Pages, scripts, styles et données légères (app mobile, étape 3) : TOUJOURS
 * le réseau d'abord, donc toujours à jour ; la copie gardée ne sert que sans
 * réseau. Au plus MAX_PAGES pages (les plus anciennes sortent). Sans réseau
 * et sans copie : /hors-ligne.html. Aucun épisode audio n'est gardé.
 *  - Vignettes des hébergeurs (Apple, YouTube, Spotify) : servies depuis la
 *    réserve dès la 2e vue. Vérifiées au-delà de 30 jours (en tâche de fond).
 *    Une image qui change chez l'hébergeur change d'adresse : rechargée d'office.
 *  - Fichiers fixes du site (polices, drapeaux, logo) : réserve + mise à jour
 *    en tâche de fond (GitHub Pages ne les garde que 10 min).
 *  - Au plus MAX images (les plus anciennes sortent), ~40 Mo (800 avant le 27/12/2026).
 * Les hébergeurs autorisent la lecture croisée (Access-Control-Allow-Origin: *),
 * donc les réponses sont « normales » (pas opaques) et pèsent leur vrai poids.
 *
 * Réseau lent (04/12/2026, iPhone, app installée : le 1er appui « ne faisait
 * rien » à chaque ouverture) : la requête part dès l'appui, sans attendre le
 * réveil de ce fichier (navigationPreload) ; si le réseau ne répond pas en
 * DELAI_PAGE / DELAI_FIXE, la copie gardée est servie et la réponse du réseau,
 * quand elle arrive, remplace la copie. Sans copie : on attend le réseau.
 *
 * ARRÊT D'URGENCE : remplacer ce fichier par
 *   self.addEventListener('install',()=>self.skipWaiting());
 *   self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.map(n=>caches.delete(n)))).then(()=>self.registration.unregister())));
 */
'use strict';
var RESERVE = 'mc-images-v1';
var PAGES = 'mc-pages-v1', FIXES = 'mc-fixes-v2', MAX_PAGES = 40;   // v2 (13/12/2026) : jette les anciennes copies de styles/scripts
var HORS_LIGNE = '/hors-ligne.html';
var GARDEES = ['/', '/ecouter.html', HORS_LIGNE];                 // pages prêtes dès l'installation
var A_GARDER = ['/assets/mc.css', '/assets/console.css', '/assets/ecouter.css', '/assets/liste.js', '/assets/console.js',
  '/assets/barre.js', '/assets/app.js', '/assets/suivis.js', '/assets/stats.js', '/assets/boussole.js', '/assets/ecouter.js', '/assets/i18n.js', '/assets/partage.js', '/assets/vendor/fuse-7.2.0.min.js',
  '/data/catalog-lite.json', '/data/non-lisible.json', '/manifest.webmanifest'];
var FIXES_RE = /^\/(assets\/[\w.\/-]+\.(js|css)|assets\/app\/[\w.-]+|data\/(catalog-lite|non-lisible|mc_reviews)\.json|manifest\.webmanifest)$/;
var MAX = 1500;
var DELAI_PAGE = 3000, DELAI_FIXE = 2000;     // ms avant de servir la copie gardée
var TRENTE_JOURS = 30 * 24 * 3600 * 1000;
var HOTES = /^https:\/\/(is\d-ssl\.mzstatic\.com|yt3\.(ggpht|googleusercontent)\.com|i\.ytimg\.com|image-cdn-(ak|fa)\.spotifycdn\.com|i\.scdn\.co)\//;
var LOCAUX = /^\/assets\/(polices\/|drapeaux\/|logo\.png$)/;

function remplir(nom, urls) {
  return caches.open(nom).then(function (c) {
    return Promise.all(urls.map(function (u) {
      return fetch(u, { cache: 'no-cache' }).then(function (res) { if (res.ok) return c.put(u, res); }).catch(function () {});
    }));
  });
}
self.addEventListener('install', function (e) {
  self.skipWaiting();
  // Une ressource absente ne bloque jamais l'installation.
  e.waitUntil(Promise.all([remplir(PAGES, GARDEES), remplir(FIXES, A_GARDER)]).catch(function () {}));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (noms) {
    return Promise.all(noms.filter(function (n) { return /^mc-(images|pages|fixes)-/.test(n) && [RESERVE, PAGES, FIXES].indexOf(n) < 0; })
      .map(function (n) { return caches.delete(n); }));
  }).then(function () {
    if (self.registration.navigationPreload) return self.registration.navigationPreload.enable().catch(function () {});
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  var r = e.request;
  if (r.method !== 'GET') return;
  var u = new URL(r.url);
  if (u.origin === self.location.origin && r.mode === 'navigate') { e.respondWith(page(e, r, u)); return; }
  if (u.origin === self.location.origin && FIXES_RE.test(u.pathname) && !LOCAUX.test(u.pathname)) {
    e.respondWith(reseauDabord(e, r, FIXES, u.pathname)); return;
  }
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

/* ---------- Hors ligne (app mobile, étape 3, 03/12/2026) ---------- */
// Une page = son chemin, sans paramètres (?source=app, ?a=&b= : même HTML).
function cle(u) { var c = u.pathname.replace(/\/index\.html$/, '/'); return self.location.origin + c; }
// Le réseau d'abord ; s'il tarde plus que « delai », la copie gardée (s'il y en a une).
function course(e, reseau, copie, delai) {
  return new Promise(function (ok, ko) {
    var fini = false, attente = setTimeout(function () {
      copie().then(function (t) {
        if (t && !fini) { fini = true; e.waitUntil(reseau.catch(function () {})); ok(t); }
      }).catch(function () {});
    }, delai);
    reseau.then(function (res) { clearTimeout(attente); if (!fini) { fini = true; ok(res); } }, function (err) {
      clearTimeout(attente);
      if (fini) return;
      copie().then(function (t) { fini = true; if (t) ok(t); else ko(err); }, function () { fini = true; ko(err); });
    });
  });
}
function page(e, r, u) {
  var k = cle(u);
  var depart = Promise.resolve(e.preloadResponse).then(function (p) { return p || fetch(r); });
  var reseau = depart.then(function (res) {
    var type = res.headers.get('content-type') || '';
    if (res.ok && res.status === 200 && type.indexOf('text/html') >= 0) {
      var copie = res.clone();
      e.waitUntil(caches.open(PAGES).then(function (c) {
        return c.delete(k).then(function () { return c.put(k, copie); }).then(function () { return elaguerPages(c); });
      }).catch(function () {}));
    }
    return res;
  });
  return course(e, reseau, function () {
    return caches.open(PAGES).then(function (c) { return c.match(k); });
  }, DELAI_PAGE).catch(function (err) {
    return caches.open(PAGES).then(function (c) { return c.match(self.location.origin + HORS_LIGNE); })
      .then(function (t) { if (t) return t; throw err; });
  });
}
function elaguerPages(c) {
  return c.keys().then(function (cles) {
    var libres = cles.filter(function (q) { return GARDEES.indexOf(new URL(q.url).pathname) < 0; });
    var trop = libres.length - MAX_PAGES;
    if (trop <= 0) return;
    return Promise.all(libres.slice(0, trop).map(function (q) { return c.delete(q); }));
  });
}
function reseauDabord(e, r, nom, chemin) {
  // cache:'no-cache' : toujours revalider auprès du serveur (ETag, réponse 304
  // légère). Sans cela, le cache HTTP du navigateur (10 min sur GitHub Pages)
  // pouvait servir l'ancien console.css sur une page et le nouveau sur la
  // suivante après une mise en ligne (en-tête qui changeait d'une page à l'autre, 13/12/2026).
  var reseau = fetch(r, { cache: 'no-cache' }).then(function (res) {
    if (res.ok && res.status === 200) {
      var copie = res.clone();
      e.waitUntil(caches.open(nom).then(function (c) { return c.put(chemin, copie); }).catch(function () {}));
    }
    return res;
  });
  return course(e, reseau, function () { return caches.open(nom).then(function (c) { return c.match(chemin); }); }, DELAI_FIXE);
}

