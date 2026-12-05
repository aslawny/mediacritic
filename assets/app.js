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
    gestes();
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

  /* ---------- gestes au pouce (05/12/2026, app installée seulement) ----------
   * Comme Facebook / Instagram : balayer vers la droite = page précédente ;
   * vers la gauche = podcast (fiche ou critique) suivant de la liste d'où l'on vient (résultats,
   * catégorie, classement…), retenue au clic dans sessionStorage « mc-suite ».
   * Jamais sur une rangée qui défile sur le côté, un champ, une vidéo, la
   * barre ou l'écran de lecture. Lien « Podcast suivant » visible aussi. */
  var SUITE = 'mc-suite';
  function slugDe(href) {
    try { var u = new URL(href, location.href); } catch (e) { return null; }
    if (u.origin !== location.origin) return null;
    // Fiche d'un podcast ou page critique : la clé est le chemin.
    return /^\/(fiches|episodes)\/[\w-]+\.html$/.test(u.pathname) ? u.pathname : null;
  }
  function titreDe(a) {
    var n = a.querySelector('.card-title,h2,h3,h4,strong'), i = a.querySelector('img[alt]');
    var t = (n && n.textContent) || (i && i.alt) || a.getAttribute('aria-label') || a.textContent || '';
    return t.replace(/\s+/g, ' ').trim().slice(0, 80);
  }
  function memoriserSuite(ev) {
    if (!h.classList.contains('mc-app') || ev.defaultPrevented) return;
    var a = ev.target.closest && ev.target.closest('a[href]');
    if (!a || !slugDe(a.href)) return;
    var zone = a.parentElement, liens = [];
    for (; zone && zone !== d.body; zone = zone.parentElement) {
      liens = [].slice.call(zone.querySelectorAll('a[href]')).filter(function (x) { return slugDe(x.href); });
      if (liens.length >= 3) break;
    }
    var vus = {}, slugs = [], titres = [];
    liens.forEach(function (x) { var k = slugDe(x.href); if (!vus[k]) { vus[k] = 1; slugs.push(k); titres.push(titreDe(x)); } });
    if (slugs.length < 2) return;
    try { sessionStorage.setItem(SUITE, JSON.stringify({ slugs: slugs.slice(0, 300), titres: titres.slice(0, 300) })); } catch (e) {}
  }
  function suivant() {
    var ici = slugDe(location.href), l = null;
    if (!ici) return null;
    try { l = JSON.parse(sessionStorage.getItem(SUITE) || 'null'); } catch (e) {}
    if (!l || !Array.isArray(l.slugs)) return null;
    var i = l.slugs.indexOf(ici);
    return i >= 0 && i + 1 < l.slugs.length ? { slug: l.slugs[i + 1], titre: l.titres[i + 1] || '' } : null;
  }
  function allerSuivant(s, comment) {
    ga('app_geste', { sens: 'suivant', par: comment });
    location.href = s.slug;
  }
  function retour() {
    ga('app_geste', { sens: 'retour', par: 'geste' });
    if (history.length > 1) history.back(); else location.href = '/';
  }
  function lienSuivant() {
    var s = suivant();
    if (!s || !h.classList.contains('mc-app') || d.querySelector('.mc-suite-lien')) return;
    var a = el('a', 'mc-suite-lien'); a.href = s.slug;
    a.appendChild(el('span', 'mc-suite-eyebrow', 'Podcast suivant · ou balaie vers la gauche'));
    a.appendChild(el('span', 'mc-suite-titre', (s.titre || 'Suivant') + ' ›'));
    a.addEventListener('click', function (e) { e.preventDefault(); allerSuivant(s, 'lien'); });
    var pied = d.querySelector('footer');
    if (pied) pied.before(a); else d.body.appendChild(a);
  }
  function defilable(n) {
    for (; n && n !== d.body && n !== h; n = n.parentElement) {
      if (n.scrollWidth > n.clientWidth + 4) { var o = getComputedStyle(n).overflowX; if (o === 'auto' || o === 'scroll') return true; }
    }
    return false;
  }
  var g = null, pastille = null;
  function montrer(sens, force, texte) {
    if (!pastille) { pastille = el('div', 'mc-geste'); pastille.setAttribute('aria-hidden', 'true'); d.body.appendChild(pastille); }
    pastille.className = 'mc-geste ' + (sens === 'retour' ? 'mc-geste-g' : 'mc-geste-d') + (force >= 1 ? ' mc-geste-pret' : '');
    pastille.textContent = texte;
    pastille.style.opacity = String(Math.min(1, 0.25 + force));
  }
  function cacher() { if (pastille) pastille.style.opacity = '0'; }
  // La page suit le doigt (05/12/2026 : « pas naturel comme une app ») :
  // tout le contenu glisse, sauf les éléments fixes (navigation, barre…).
  function decaler(px, anime) {
    h.classList.add('mc-glisse');
    h.classList.toggle('mc-glisse-fin', !!anime);
    h.style.setProperty('--mc-dx', Math.round(px) + 'px');
  }
  function remettre() {
    decaler(0, true);
    setTimeout(function () { if (!g) { h.classList.remove('mc-glisse', 'mc-glisse-fin'); h.style.removeProperty('--mc-dx'); } }, 220);
  }
  var gestesPoses = false;
  function gestes() {
    if (gestesPoses || !h.classList.contains('mc-app')) return;   // app installée seulement
    gestesPoses = true;
    var SEUIL = 80;
    d.addEventListener('touchstart', function (e) {
      g = null;
      if (e.touches.length !== 1 || h.classList.contains('cs-ecran-ouvert')) return;
      var t = e.touches[0], n = e.target;
      if (t.clientX < 24) return;                    // bord gauche : laissé au système
      if (n.closest && n.closest('input,textarea,select,video,iframe,.cs-ecran,.cs-barre,.cs-video,.mc-app-nav')) return;
      if (defilable(n)) return;
      g = { x: t.clientX, y: t.clientY, t: Date.now(), ok: null, s: suivant(), accueil: /^\/(index\.html)?$/.test(location.pathname) };
    }, { passive: true });
    // Non passif : une fois le geste reconnu horizontal, la page ne défile plus en même temps.
    d.addEventListener('touchmove', function (e) {
      if (!g) return;
      var t = e.touches[0], dx = t.clientX - g.x, dy = t.clientY - g.y;
      if (g.ok === null && (Math.abs(dx) > 10 || Math.abs(dy) > 10)) g.ok = Math.abs(dx) > 1.5 * Math.abs(dy);
      if (!g.ok) return;
      if (e.cancelable) e.preventDefault();
      g.dx = dx;
      var possible = dx > 0 ? !g.accueil : !!g.s;
      decaler(possible ? dx : dx * 0.2, false);       // rien à faire : petite résistance
      if (dx > 0 && possible) montrer('retour', dx / SEUIL, '‹ Retour');
      else if (dx < 0 && possible) montrer('suivant', -dx / SEUIL, (g.s.titre || 'Suivant') + ' ›');
      else cacher();
    }, { passive: false });
    function fin() {
      var x = g; g = null; cacher();
      if (!x || !x.ok) return;
      var vite = Date.now() - x.t < 300 && Math.abs(x.dx || 0) > 40;   // petit coup de pouce rapide
      var part = x.dx && (Math.abs(x.dx) >= SEUIL || vite) && (x.dx > 0 ? !x.accueil : !!x.s);
      if (!part) { remettre(); return; }
      decaler(x.dx > 0 ? innerWidth : -innerWidth, true);
      setTimeout(function () { if (x.dx > 0) retour(); else allerSuivant(x.s, 'geste'); }, 170);
    }
    d.addEventListener('touchend', fin, { passive: true });
    d.addEventListener('touchcancel', function () { g = null; cacher(); remettre(); }, { passive: true });
    // Retour par l'historique : la page revient de la mémoire du navigateur, remise en place.
    window.addEventListener('pageshow', function () { h.classList.remove('mc-glisse', 'mc-glisse-fin'); h.style.removeProperty('--mc-dx'); });
  }

  function tout() { majCompte(); continuer(); }
  function demarrer() {
    navigation(); continuer(); reseau(); pagesGardees(); lienSuivant();
    // Suivre et Nouveautés (étape 4a, 05/12/2026) : assets/suivis.js.
    if (!window.MCSuivis && !d.querySelector('script[src="/assets/suivis.js"]')) {
      var sv = d.createElement('script'); sv.src = '/assets/suivis.js'; sv.async = true; d.head.appendChild(sv);
    }
    d.addEventListener('click', memoriserSuite);
    window.addEventListener('online', reseau); window.addEventListener('offline', reseau);
    d.addEventListener('mc-barre', tout);
    window.addEventListener('storage', function (e) { if (e.key === CLE) tout(); });
    window.addEventListener('pageshow', function (e) { if (e.persisted) tout(); });
  }
  window.MCApp = { navigation: navigation, continuer: continuer, suite: lienSuivant };
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
