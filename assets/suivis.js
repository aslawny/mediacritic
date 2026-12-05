/* App mobile, étape 4a (05/12/2026, skill mediacritic-mobile) : SUIVRE une
 * émission ou une chaîne YouTube, et voir ses NOUVEAUTÉS. Chargé par app.js.
 *  - Bouton « Suivre » dans l'en-tête des fiches et des pages critiques.
 *  - Nouveautés : épisodes et vidéos des 14 derniers jours des émissions
 *    suivies, mêlés par date, avec ▶ et +. En tête de l'accueil (après
 *    « Continuer l'écoute ») et dans Ma liste, avec la gestion des suivis.
 *  - Pastille sur « Ma liste » (navigation de l'app) tant qu'il y a du neuf.
 *  - Option par émission : ajouter d'office ses nouveaux épisodes à ma liste.
 * Sans compte : tout reste sur l'appareil (localStorage « mc-suivis-v1 »,
 * exporté avec Ma liste). Podcasts : API Apple en direct ; YouTube : vidéos
 * gardées par le robot (data/content). Lecture : MCListe / MCBarre. */
(function () {
  'use strict';
  if (window.MCSuivis) return;
  var d = document, h = d.documentElement;
  var CLE = 'mc-suivis-v1', CACHE = 'mc-suivis-cache', LISTE = 'mc-liste-v1';
  var DUREE = 3600e3, MAX = 50, PAR = 3, JOURS = 14, SLUG = /^[a-z0-9][a-z0-9-]*$/;
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function el(t, c, x) { var n = d.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; }
  function toast(t) { if (window.MCListe && MCListe.toast) MCListe.toast(t); }

  /* ---------- données ---------- */
  function lire() {
    var s = null;
    try { s = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch (e) {}
    if (!s || s.v !== 1 || typeof s.suivis !== 'object' || !s.suivis) s = { v: 1, suivis: {} };
    s.vus = s.vus || {}; s.ajoutes = s.ajoutes || {};
    return s;
  }
  function ecrire(s) {
    // Mémoire bornée : ne garder que les marques des 60 derniers jours.
    var limite = jourIl(60);
    ['vus', 'ajoutes'].forEach(function (k) {
      Object.keys(s[k]).forEach(function (id) { if (s[k][id] < limite) delete s[k][id]; });
    });
    try { localStorage.setItem(CLE, JSON.stringify(s)); } catch (e) {}
    try { d.dispatchEvent(new CustomEvent('mc-suivis')); } catch (e) {}
  }
  function jourIl(n) { return new Date(Date.now() - n * 864e5).toISOString().slice(0, 10); }
  function suivis() { return Object.keys(lire().suivis); }
  function suit(slug) { return !!lire().suivis[slug]; }
  function basculer(slug, info) {
    if (!SLUG.test(slug || '')) return false;
    var s = lire();
    if (s.suivis[slug]) {
      delete s.suivis[slug];
      ecrire(s); ga('suivre', { action: 'retirer' });
      toast('Tu ne suis plus « ' + (info.titre || slug) + ' ».');
      return false;
    }
    if (Object.keys(s.suivis).length >= MAX) { toast('Tu suis déjà ' + MAX + ' émissions : retire-en une dans Ma liste.'); return false; }
    s.suivis[slug] = { titre: String(info.titre || '').slice(0, 120), image: /^https:\/\//.test(info.image || '') ? info.image : '',
                       depuis: jourIl(0), auto: false };
    ecrire(s); ga('suivre', { action: 'ajouter' });
    toast('Tu suis « ' + (info.titre || slug) + ' » : ses nouveautés arrivent sur l\'accueil et dans Ma liste.');
    return true;
  }
  function auto(slug, oui) {
    var s = lire(); if (!s.suivis[slug]) return;
    s.suivis[slug].auto = !!oui; s.suivis[slug].autoDepuis = jourIl(0);
    ecrire(s); ga('suivre_auto', { actif: !!oui });
  }

  /* ---------- nouveautés ---------- */
  function cache() { try { return JSON.parse(sessionStorage.getItem(CACHE) || '{}') || {}; } catch (e) { return {}; } }
  function episodes(slug) {
    var c = cache()[slug];
    if (c && Date.now() - c.t < DUREE) return Promise.resolve(c.l);
    return MCListe.episodes(slug, true).then(function (l) {
      l = (l || []).slice(0, 8);
      var tout = cache(); tout[slug] = { t: Date.now(), l: l };
      try { sessionStorage.setItem(CACHE, JSON.stringify(tout)); } catch (e) {}
      return l;
    });
  }
  function ecoute() {
    var l = null;
    try { l = JSON.parse(localStorage.getItem(LISTE) || 'null'); } catch (e) {}
    var pos = (l && l.positions) || {}, ec = (l && l.ecoutes) || {};
    return function (id) { return !!(ec[id] || pos[id] > 0); };
  }
  var calcul = null;
  function nouveautes(forcer) {
    if (calcul && !forcer) return calcul;
    var s = lire(), slugs = Object.keys(s.suivis);
    if (!slugs.length || !window.MCListe || !MCListe.episodes) return Promise.resolve([]);
    var limite = jourIl(JOURS);
    calcul = Promise.all(slugs.map(function (sl) {
      return episodes(sl).then(function (l) {
        var vus = {}, r = [];
        l.forEach(function (x) {
          var k = (x.titre || '').toLowerCase() + '|' + x.date;    // Apple et robot : même épisode, deux adresses
          if (!x.date || x.date < limite || vus[k]) return;
          vus[k] = 1; x.suivi = sl; r.push(x);
        });
        return r.slice(0, PAR);
      }, function () { return []; });
    })).then(function (listes) {
      var deja = ecoute(), s2 = lire(), tout = [];
      listes.forEach(function (l) { tout = tout.concat(l); });
      // Ajout d'office (option par émission), une seule fois par épisode.
      var change = false;
      tout.forEach(function (x) {
        var f = s2.suivis[x.suivi];
        if (f && f.auto && x.date >= (f.autoDepuis || f.depuis) && !s2.ajoutes[x.id] && !deja(x.id)) {
          var copie = {}; Object.keys(x).forEach(function (k) { if (k !== 'suivi') copie[k] = x[k]; });
          MCListe.ajouter(copie); s2.ajoutes[x.id] = jourIl(0); change = true;
        }
      });
      if (change) ecrire(s2);
      return tout.filter(function (x) { return !s2.vus[x.id] && !s2.ajoutes[x.id] && !deja(x.id); })
        .sort(function (a, b) { return a.date < b.date ? 1 : -1; }).slice(0, 30);
    });
    return calcul;
  }
  function marquerVu(ids) {
    var s = lire(), j = jourIl(0);
    ids.forEach(function (id) { s.vus[id] = j; });
    ecrire(s); calcul = null;
  }
  // Pastille « du neuf » : nouveautés plus récentes que la dernière fois qu'on les a vues.
  function vueLe(maj) {
    var s = lire();
    if (maj) { s.vueLe = new Date().toISOString(); ecrire(s); }
    return s.vueLe || '';
  }

  /* ---------- affichage ---------- */
  function quand(date) {
    var n = Math.round((Date.parse(jourIl(0)) - Date.parse(date)) / 864e5);
    return n <= 0 ? 'aujourd\'hui' : n === 1 ? 'hier' : 'il y a ' + n + ' j';
  }
  function copie(x) { var c = {}; Object.keys(x).forEach(function (k) { if (k !== 'suivi') c[k] = x[k]; }); return c; }
  function jouer(x) {
    var it = copie(x), b = window.MCBarre;
    ga('nouveaute_lire', { type: it.type });
    MCListe.ajouter(it);
    if (b && b.dispo && b.dispo()) b.jouer(it.id); else MCListe.ecouter(it);
  }
  function ligne(x, apres) {
    var li = el('li', 'mc-nv-l');
    if (x.image) { var img = el('img', 'mc-nv-img'); img.alt = ''; img.width = 48; img.height = 48; img.loading = 'lazy'; img.referrerPolicy = 'no-referrer'; img.src = x.image; li.appendChild(img); }
    var t = el('div', 'mc-nv-txt');
    var e = el('a', 'mc-nv-em', x.emission || ''); e.href = x.lien || '#'; t.appendChild(e);
    t.appendChild(el('p', 'mc-nv-ti', x.titre || 'Épisode'));
    t.appendChild(el('p', 'mc-nv-q', (x.type === 'youtube' ? 'Vidéo · ' : 'Épisode · ') + quand(x.date)));
    li.appendChild(t);
    var p = el('button', 'mc-nv-b mc-nv-lire', '▶'); p.type = 'button';
    p.setAttribute('aria-label', 'Écouter « ' + (x.titre || 'l\'épisode') + ' »');
    p.addEventListener('click', function () { jouer(x); });
    var a = el('button', 'mc-nv-b', '+'); a.type = 'button';
    a.setAttribute('aria-label', 'Ajouter « ' + (x.titre || 'l\'épisode') + ' » à ma liste');
    a.addEventListener('click', function () {
      var r = MCListe.ajouter(copie(x));
      toast(r === 'deja' ? 'Déjà dans ta liste' : 'Ajouté à ta liste 🎧');
      ga('nouveaute_ajouter', { type: x.type });
    });
    var v = el('button', 'mc-nv-b mc-nv-vu', '✓'); v.type = 'button';
    v.setAttribute('aria-label', 'Marquer comme vu : « ' + (x.titre || 'l\'épisode') + ' »'); v.title = 'Marquer comme vu';
    v.addEventListener('click', function () { marquerVu([x.id]); li.remove(); if (apres) apres(); });
    li.appendChild(p); li.appendChild(a); li.appendChild(v);
    return li;
  }
  function bloc(l, max, titre, plus) {
    var sec = el('section', 'mc-nv'); sec.setAttribute('aria-label', titre);
    var tete = el('div', 'mc-nv-tete');
    tete.appendChild(el('h2', 'mc-nv-h', titre + ' (' + l.length + ')'));
    if (plus) { var a = el('a', 'mc-nv-tout', 'Tout voir ›'); a.href = '/ecouter.html#suivis'; tete.appendChild(a); }
    sec.appendChild(tete);
    var ul = el('ul', 'mc-nv-liste');
    function vide() { if (!ul.children.length) sec.remove(); }
    l.slice(0, max).forEach(function (x) { ul.appendChild(ligne(x, vide)); });
    sec.appendChild(ul);
    return sec;
  }

  // Bouton « Suivre » : en-tête des fiches et des pages critiques.
  function boutonSuivre() {
    var m = /^\/(fiches|episodes)\/([a-z0-9][a-z0-9-]*)\.html$/.exec(location.pathname);
    if (!m) return;
    var hd = d.querySelector(m[1] === 'fiches' ? '.fiche-header' : '.ep-header');
    if (!hd || hd.querySelector('.mc-suivre')) return;
    function poser(slug) {
      if (!slug || hd.querySelector('.mc-suivre')) return;
      var img = hd.querySelector('.fiche-cover, .ep-cover-lg'), col = img && img.nextElementSibling;
      var cov = img && img.tagName === 'IMG' ? img : hd.querySelector('img');
      var h1 = hd.querySelector('h1'), info = { titre: h1 ? h1.textContent.trim() : slug, image: cov ? (cov.currentSrc || cov.src || '') : '' };
      var b = el('button', 'mc-suivre'); b.type = 'button';
      function maj() {
        var oui = suit(slug);
        b.textContent = oui ? '✓ Suivi' : 'Suivre';
        b.setAttribute('aria-pressed', oui ? 'true' : 'false');
        b.title = oui ? 'Ne plus suivre' : 'Suivre : ses nouveautés arrivent sur l\'accueil et dans Ma liste';
      }
      b.addEventListener('click', function () { basculer(slug, info); maj(); });
      d.addEventListener('mc-suivis', maj);
      maj();
      var duo = hd.querySelector('.cs-lire-tetes');
      if (duo) duo.appendChild(b); else if (col) col.appendChild(b); else hd.appendChild(b);
    }
    if (m[1] === 'fiches') { setTimeout(function () { poser(m[2]); }, 400); return; }   // après les ▶ de console.js
    if (window.MCListe && MCListe.chargerCritiques) MCListe.chargerCritiques().then(function () { setTimeout(function () { poser(MCListe.slugCritique(m[2] + '.html')); }, 400); });
  }

  // Accueil : après « Continuer l'écoute ».
  var blocAccueil = null;
  function accueil() {
    if (!/^\/(index\.html)?$/.test(location.pathname) || !suivis().length) return;
    nouveautes().then(function (l) {
      if (blocAccueil) { blocAccueil.remove(); blocAccueil = null; }
      if (!l.length) return;
      var ref = d.querySelector('.cs-haut') || d.querySelector('body > .hero');
      if (!ref) return;
      blocAccueil = bloc(l, 4, 'Nouveautés de tes suivis', true);
      ref.before(blocAccueil);
      vueLe(true); pastille();
      ga('nouveautes_vues', { nombre: l.length, ou: 'accueil' });
    });
  }

  // Ma liste : nouveautés + gestion des suivis, avant la file.
  function maListe() {
    var main = d.getElementById('ecl'), file = main && main.querySelector('.ecl-file');
    if (!file) return;
    var zone = d.getElementById('suivis') || el('section', 'mc-suivis');
    zone.id = 'suivis'; zone.setAttribute('aria-labelledby', 'mc-suivis-h');
    if (!zone.parentNode) file.before(zone);
    function rendre() {
      zone.textContent = '';
      var s = lire(), slugs = Object.keys(s.suivis);
      zone.appendChild(el('h2', 'mc-nv-h', 'Mes suivis' + (slugs.length ? ' (' + slugs.length + ')' : ''))).id = 'mc-suivis-h';
      if (!slugs.length) {
        zone.appendChild(el('p', 'mc-suivis-vide', 'Suis une émission ou une chaîne YouTube avec « Suivre » sur sa fiche : ses nouveaux épisodes et vidéos arriveront ici, réunis.'));
        return;
      }
      var nv = el('div', 'mc-suivis-nv'); nv.appendChild(el('p', 'mc-suivis-att', 'Recherche des nouveautés…'));
      zone.appendChild(nv);
      nouveautes(true).then(function (l) {
        nv.textContent = '';
        if (!l.length) { nv.appendChild(el('p', 'mc-suivis-vide', 'Rien de neuf ces ' + JOURS + ' derniers jours. Tout est écouté !')); return; }
        var b = bloc(l, 30, 'Nouveautés', false);
        var tout = el('button', 'mc-suivis-btn', 'Tout marquer comme vu'); tout.type = 'button';
        tout.addEventListener('click', function () { marquerVu(l.map(function (x) { return x.id; })); rendre(); });
        b.appendChild(tout);
        nv.appendChild(b);
        vueLe(true); pastille();
        ga('nouveautes_vues', { nombre: l.length, ou: 'ma_liste' });
      });
      var det = el('details', 'mc-suivis-gerer'); det.appendChild(el('summary', '', 'Gérer mes suivis'));
      var ul = el('ul', 'mc-suivis-liste');
      slugs.sort(function (a, b) { return (s.suivis[a].titre || a).localeCompare(s.suivis[b].titre || b, 'fr'); }).forEach(function (sl) {
        var f = s.suivis[sl], li = el('li');
        var a = el('a', 'mc-suivis-nom', f.titre || sl); a.href = '/fiches/' + sl + '.html'; li.appendChild(a);
        var lab = el('label', 'mc-suivis-auto'), c = el('input'); c.type = 'checkbox'; c.checked = !!f.auto;
        c.addEventListener('change', function () { auto(sl, c.checked); });
        lab.appendChild(c); lab.appendChild(d.createTextNode(' Ajouter ses nouveautés à ma liste'));
        li.appendChild(lab);
        var x = el('button', 'mc-suivis-btn', 'Ne plus suivre'); x.type = 'button';
        x.addEventListener('click', function () { basculer(sl, f); calcul = null; rendre(); });
        li.appendChild(x);
        ul.appendChild(li);
      });
      det.appendChild(ul); zone.appendChild(det);
    }
    rendre();
    if (location.hash === '#suivis') setTimeout(function () { zone.scrollIntoView({ block: 'start' }); }, 300);
  }

  // Pastille sur l'onglet « Ma liste » de la navigation de l'app.
  function pastille() {
    var lien = d.querySelector('.mc-app-nav a[href="/ecouter.html"]');
    if (!lien || !suivis().length) return;
    nouveautes().then(function (l) {
      var vu = vueLe(false), neuf = l.some(function (x) { return !vu || x.date > vu.slice(0, 10); });
      var p = lien.querySelector('.mc-app-nav-neuf');
      if (neuf && !p) { p = el('span', 'mc-app-nav-neuf'); p.setAttribute('aria-label', 'Nouveautés'); lien.appendChild(p); }
      if (!neuf && p) p.remove();
    });
  }

  function demarrer() {
    if (!window.MCListe || !MCListe.episodes) return;
    boutonSuivre(); accueil(); maListe(); pastille();
    window.addEventListener('storage', function (e) { if (e.key === CLE) { calcul = null; pastille(); } });
  }
  window.MCSuivis = { suit: suit, basculer: basculer, nouveautes: nouveautes, pastille: pastille,
    exporter: function () { var s = lire(), r = {}; Object.keys(s.suivis).forEach(function (k) { var f = s.suivis[k]; r[k] = { titre: f.titre, image: f.image, auto: !!f.auto }; }); return r; },
    importer: function (o) {
      if (!o || typeof o !== 'object') return 0;
      var s = lire(), n = 0;
      Object.keys(o).slice(0, MAX).forEach(function (k) {
        var f = o[k];
        if (!SLUG.test(k) || s.suivis[k] || !f || Object.keys(s.suivis).length >= MAX) return;
        s.suivis[k] = { titre: String(f.titre || '').slice(0, 120), image: /^https:\/\//.test(f.image || '') ? f.image : '',
                        depuis: jourIl(0), auto: !!f.auto, autoDepuis: jourIl(0) };
        n++;
      });
      if (n) { ecrire(s); calcul = null; }
      return n;
    }
  };
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
