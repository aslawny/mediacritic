/* App mobile, étape 2 (03/12/2026, skill mediacritic-mobile). Chargé par console.js.
 *  - Navigation du bas (Accueil, Découvrir, Ma liste) : app installée
 *    seulement (classe html.mc-app, posée par liste.js). La barre de lecture
 *    se place au-dessus.
 *  - « Continuer l'écoute » en tête de l'accueil : l'épisode commencé, sinon
 *    le premier de Ma liste pas encore écouté ; relancé d'un seul geste. Pour
 *    tous les visiteurs qui ont quelque chose en cours ; rien sinon.
 *  - Lecture seule de « mc-liste-v1 » : la barre (assets/barre.js) reste le
 *    seul lecteur et le seul à écrire. */
(function () {
  'use strict';
  if (window.MCApp) return;
  var d = document, h = d.documentElement, CLE = 'mc-liste-v1';
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function el(t, c, x) { var n = d.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; }
  function duree(s) {
    var m = Math.max(1, Math.round(s / 60));
    return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h ' + String(m % 60).padStart(2, '0');
  }
  function liste() {
    var l = null;
    try { l = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch (e) {}
    if (!l || typeof l !== 'object') return null;
    if (!(l.v === 2 && Array.isArray(l.listes))) {
      if (!Array.isArray(l.items)) return null;
      l = { v: 2, listes: [{ id: 'l1', nom: 'Ma liste', items: l.items }], active: 'l1',
            courant: l.courant, positions: l.positions, ecoutes: l.ecoutes };
    }
    l.positions = l.positions || {}; l.ecoutes = l.ecoutes || {};
    return l;
  }
  function active(l) { return l.listes.find(function (x) { return x.id === l.active; }) || l.listes[0]; }

  /* ---------- navigation du bas (app installée) ---------- */
  var ICONES = {
    accueil: '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/>',
    decouvrir: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    liste: '<path d="M4 6h16M4 12h10M4 18h8"/><path d="M16 14.5v6l5-3z"/>'
  };
  var nav = null, compte = null;
  function navigation() {
    if (nav || !h.classList.contains('mc-app') || !d.body) return;
    var p = location.pathname, ici = p === '/' || p === '/index.html' ? '/' : p;
    nav = el('nav', 'mc-app-nav'); nav.setAttribute('aria-label', 'Navigation de l\'app');
    [['/', 'Accueil', 'accueil'], ['/catalogue.html', 'Découvrir', 'decouvrir'], ['/ecouter.html', 'Ma liste', 'liste']]
      .forEach(function (x) {
        var a = el('a'); a.href = x[0];
        a.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
          'stroke-linejoin="round" aria-hidden="true" focusable="false">' + ICONES[x[2]] + '</svg>';
        a.appendChild(el('span', '', x[1]));
        if (x[2] === 'liste') { compte = el('span', 'mc-app-nav-n'); a.appendChild(compte); }
        if (x[0] === ici) a.setAttribute('aria-current', 'page');
        a.addEventListener('click', function () { ga('app_nav', { vers: x[2] }); });
        nav.appendChild(a);
      });
    d.body.appendChild(nav);
    majCompte();
  }
  function majCompte() {
    if (!compte) return;
    var l = liste(), n = l ? active(l).items.length : 0;
    compte.textContent = n ? String(n) : '';
    compte.hidden = !n;
    compte.parentNode.setAttribute('aria-label', 'Ma liste' + (n ? ' (' + n + ')' : ''));
  }

  /* ---------- « Continuer l'écoute » (accueil) ---------- */
  function aReprendre() {
    var l = liste();
    if (!l) return null;
    var pos = l.positions, ec = l.ecoutes, tous = [];
    l.listes.forEach(function (x) { tous = tous.concat(x.items || []); });
    function commence(x) {
      var p = pos[x.id] || 0;
      return p > 0 && !ec[x.id] && !(x.duree && p >= 0.95 * x.duree);
    }
    var c = l.courant && tous.find(function (x) { return x.id === l.courant; });
    if (c && commence(c)) return { item: c, pos: pos[c.id], mode: 'reprendre' };
    var autre = tous.find(commence);
    if (autre) return { item: autre, pos: pos[autre.id], mode: 'reprendre' };
    var a = active(l), reste = (a.items || []).filter(function (x) { return !ec[x.id]; });
    return reste.length ? { item: reste[0], pos: 0, mode: 'liste', n: reste.length } : null;
  }
  var carte = null;
  function continuer() {
    if (!/^\/(index\.html)?$/.test(location.pathname)) return;
    var ref = d.querySelector('.cs-haut') || d.querySelector('body > .hero');
    var r = aReprendre();
    if (!r || !ref) { if (carte) { carte.remove(); carte = null; } return; }
    var it = r.item, b = window.MCBarre, e = b && b.etat ? b.etat() : {};
    var enCours = e.id === it.id && e.joue;
    if (!carte) { carte = el('section', 'mc-continuer'); carte.setAttribute('aria-label', 'Continuer l\'écoute'); ref.before(carte); }
    carte.textContent = '';
    if (it.image) {
      var img = el('img', 'mc-co-img'); img.alt = ''; img.width = 64; img.height = 64;
      img.referrerPolicy = 'no-referrer'; img.src = it.image;
      carte.appendChild(img);
    }
    var txt = el('div', 'mc-co-txt');
    txt.appendChild(el('p', 'mc-co-eyebrow', enCours ? 'En cours d\'écoute'
      : r.mode === 'reprendre' ? 'Continuer l\'écoute' : 'Ta liste · ' + r.n + ' à écouter'));
    txt.appendChild(el('p', 'mc-co-titre', it.titre || 'Épisode'));
    if (it.emission) {
      var s = el(it.lien ? 'a' : 'span', 'mc-co-sous', it.emission);
      if (it.lien) s.href = it.lien;
      txt.appendChild(s);
    }
    if (r.mode === 'reprendre' && it.duree) {
      var barre = el('div', 'mc-co-prog'), plein = el('span');
      plein.style.width = Math.min(100, Math.round(100 * r.pos / it.duree)) + '%';
      barre.appendChild(plein); txt.appendChild(barre);
      txt.appendChild(el('p', 'mc-co-reste', 'Reste ' + duree(it.duree - r.pos)));
    }
    carte.appendChild(txt);
    var bt = el('button', 'mc-co-play', enCours ? '⤢' : '▶'); bt.type = 'button';
    var lab = enCours ? 'Ouvrir le lecteur' : (r.mode === 'reprendre' ? 'Reprendre « ' : 'Écouter « ') + (it.titre || 'l\'épisode') + ' »';
    bt.setAttribute('aria-label', lab); bt.title = lab;
    bt.addEventListener('click', function () {
      var m = window.MCBarre;
      if (enCours && m && m.ecran) { m.ecran(); return; }
      ga('continuer_ecoute', { mode: r.mode, type: it.type });
      if (m && m.dispo()) m.jouer(it.id); else location.href = '/ecouter.html';
    });
    carte.appendChild(bt);
  }

  /* ---------- sans réseau (étape 3) ---------- */
  var bandeau = null;
  function reseau() {
    var hors = navigator.onLine === false;
    h.classList.toggle('mc-hors-ligne', hors);
    if (hors && !bandeau && d.body && !d.getElementById('hors-ligne')) {
      bandeau = el('p', 'mc-hl-bandeau');
      bandeau.setAttribute('role', 'status');
      bandeau.textContent = 'Pas de réseau : tu vois la dernière version gardée. Ma liste reste disponible ; l\'écoute reprendra avec le réseau.';
      d.body.appendChild(bandeau);
      ga('hors_ligne', { page: location.pathname });
    } else if (!hors && bandeau) { bandeau.remove(); bandeau = null; }
  }
  // Page /hors-ligne.html : liste des pages gardées par sw.js, avec leur titre.
  function pagesGardees() {
    var zone = d.getElementById('hl-vues'), ul = d.getElementById('hl-liste'), bt = d.getElementById('hl-reessayer');
    if (bt) bt.addEventListener('click', function () { location.reload(); });
    if (!zone || !ul || !window.caches) return;
    caches.open('mc-pages-v1').then(function (c) {
      return c.keys().then(function (cles) {
        var autres = cles.filter(function (q) { return !/\/hors-ligne\.html$/.test(q.url); }).reverse().slice(0, 30);
        return Promise.all(autres.map(function (q) {
          return c.match(q).then(function (r) { return r ? r.text() : ''; }).then(function (t) {
            var m = /<title>([^<]*)<\/title>/.exec(t), tmp = d.createElement('textarea');
            tmp.innerHTML = m ? m[1] : '';
            return { url: new URL(q.url).pathname, titre: (tmp.value || '').replace(/\s*\|\s*MediaCritic\s*$/, '') };
          });
        }));
      });
    }).then(function (l) {
      if (!l.length) return;
      l.forEach(function (x) { var li = el('li'), a = el('a', '', x.titre || x.url); a.href = x.url; li.appendChild(a); ul.appendChild(li); });
      zone.hidden = false;
    }).catch(function () {});
  }

  function tout() { majCompte(); continuer(); }
  function demarrer() {
    navigation(); continuer(); reseau(); pagesGardees();
    window.addEventListener('online', reseau); window.addEventListener('offline', reseau);
    d.addEventListener('mc-barre', tout);
    window.addEventListener('storage', function (e) { if (e.key === CLE) tout(); });
    window.addEventListener('pageshow', function (e) { if (e.persisted) tout(); });
  }
  window.MCApp = { navigation: navigation, continuer: continuer };
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
