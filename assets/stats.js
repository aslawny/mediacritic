/* MediaCritic — « Mon écoute » (app mobile, étape 4c, 05/12/2026).
 *
 * Le miroir de l'auditeur, dans Ma liste (#mon-ecoute) : temps d'écoute,
 * podcasts / YouTube, thèmes, émissions les plus écoutées, épisodes finis,
 * série de jours, et un « bilan du mois » en image à partager.
 *
 * Les chiffres sont comptés par la barre de lecture (assets/barre.js) dans
 * localStorage « mc-stats-v1 » : { v:1, depuis, jours:{AAAA-MM-JJ:{a,y,f}},
 * em:{clé:{t,l,i,y,s,f,d}} } (a/y : secondes audio/vidéo, f : épisodes finis).
 * Rien ne quitte l'appareil : GA4 ne reçoit que stats_vues et bilan_partage,
 * sans aucun contenu.
 */
(function () {
  'use strict';
  if (window.MCStats) return;
  var d = document, CLE = 'mc-stats-v1';
  var MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];

  // Texte dessine dans l'image ou envoye au partage : hors du DOM, traduit ici.
  function T(s) { return window.MCLangue && window.MCLangue.langue === 'en' ? window.MCLangue.traduire(s) : s; }

  function lire() {
    try {
      var s = JSON.parse(localStorage.getItem(CLE) || 'null');
      if (s && s.v === 1 && s.jours && s.em) return s;
    } catch (e) {}
    return { v: 1, depuis: null, jours: {}, em: {} };
  }
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function el(tag, cls, txt) { var n = d.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function deux(n) { return (n < 10 ? '0' : '') + n; }
  function cle(x) { return x.getFullYear() + '-' + deux(x.getMonth() + 1) + '-' + deux(x.getDate()); }
  function jourIl(n) { var x = new Date(); x.setDate(x.getDate() - n); return cle(x); }
  function duree(s) {
    var m = Math.round(s / 60);
    if (m < 60) return m + ' min';
    return Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + deux(m % 60) : '');
  }
  function majuscule(t) { return t ? t.charAt(0).toUpperCase() + t.slice(1) : t; }

  /* ---------- calculs ---------- */
  function total(j) { return (j.a || 0) + (j.y || 0); }
  function periode(s, debut) {
    var r = { a: 0, y: 0, f: 0, jours: 0 };
    Object.keys(s.jours).forEach(function (k) {
      if (debut && k < debut) return;
      var j = s.jours[k];
      r.a += j.a || 0; r.y += j.y || 0; r.f += j.f || 0;
      if (total(j) >= 60) r.jours++;
    });
    return r;
  }
  // Série : jours consécutifs avec au moins une minute d'écoute, jusqu'à
  // aujourd'hui (ou hier : la série n'est pas perdue avant la fin du jour).
  function series(s) {
    function actif(k) { var j = s.jours[k]; return j && total(j) >= 60; }
    var n = 0, i = actif(jourIl(0)) ? 0 : 1;
    while (actif(jourIl(i))) { n++; i++; }
    var ks = Object.keys(s.jours).sort(), meil = 0, cours = 0, prec = null;
    ks.forEach(function (k) {
      if (!actif(k)) { cours = 0; prec = k; return; }
      var x = new Date(k + 'T12:00:00'); x.setDate(x.getDate() - 1);
      cours = prec === cle(x) && cours ? cours + 1 : 1;
      if (cours > meil) meil = cours;
      prec = k;
    });
    return { actuelle: n, meilleure: Math.max(meil, n) };
  }
  // Semaines (lundi → dimanche), de la plus ancienne à la courante.
  function semaines(s, n) {
    var lundi = new Date(); lundi.setHours(12, 0, 0, 0);
    lundi.setDate(lundi.getDate() - ((lundi.getDay() + 6) % 7));
    var r = [];
    for (var w = n - 1; w >= 0; w--) {
      var deb = new Date(lundi); deb.setDate(deb.getDate() - 7 * w);
      var t = 0;
      for (var k = 0; k < 7; k++) {
        var x = new Date(deb); x.setDate(x.getDate() + k);
        var j = s.jours[cle(x)]; if (j) t += total(j);
      }
      r.push({ debut: deb, s: t });
    }
    return r;
  }
  function emissions(s, debut) {
    // Par émission, sur toute la période gardée (le détail par jour et par
    // émission n'est pas conservé : il pèserait trop).
    return Object.keys(s.em).map(function (k) { var e = s.em[k]; return { k: k, t: e.t, l: e.l, i: e.i, y: e.y, s: e.s || 0, f: e.f || 0, d: e.d }; })
      .filter(function (e) { return e.s >= 60 && (!debut || (e.d || '') >= debut); })
      .sort(function (a, b) { return b.s - a.s; });
  }
  // Thèmes = les catégories du site (scripts/generate_categories.py, CATEGORIES).
  var THEMES = {
    'histoire': ['histoire', 'Histoire'], 'gaming': ['gaming', 'Gaming'], 'tech': ['tech', 'Tech'], 'numerique': ['tech', 'Tech'],
    'sport': ['sport', 'Sport'], 'football': ['sport', 'Sport'], 'basket': ['sport', 'Sport'], 'nba': ['sport', 'Sport'],
    'running': ['sport', 'Sport'], 'endurance': ['sport', 'Sport'], 'fitness': ['sport', 'Sport'],
    'cuisine': ['cuisine-gastronomie', 'Cuisine & gastronomie'], 'gastronomie': ['cuisine-gastronomie', 'Cuisine & gastronomie'],
    'true crime': ['true-crime', 'True crime'], 'sciences': ['sciences', 'Sciences'], 'vulgarisation': ['sciences', 'Sciences'],
    'business': ['business', 'Business'], 'entrepreneuriat': ['business', 'Business'], 'economie': ['business', 'Business'],
    'cinema': ['cinema-series', 'Cinéma & séries'], 'series': ['cinema-series', 'Cinéma & séries'],
    'culture': ['culture-societe', 'Culture & société'], 'societe': ['culture-societe', 'Culture & société'],
    'musique': ['musique', 'Musique'], 'humour': ['humour', 'Humour'], 'comedie': ['humour', 'Humour'], 'voyage': ['voyage', 'Voyage']
  };
  var cacheThemes = {};
  function themes(top) {
    // Thèmes des émissions les plus écoutées, pondérés par le temps.
    var res = {}, noms = {};
    return Promise.all(top.slice(0, 8).map(function (e) {
      var m = (e.l || '').match(/\/fiches\/([a-z0-9-]+)\.html/);
      if (!m) return null;
      var slug = m[1];
      var p = cacheThemes[slug] || (cacheThemes[slug] = fetch('/data/content/' + slug + '.json').then(function (r) {
        if (!r.ok) throw 0; return r.json();
      }).catch(function () {
        return fetch('/data/content_intl/' + slug + '.json').then(function (r) { return r.ok ? r.json() : {}; });
      }).then(function (j) { return (j && j.categories) || []; }, function () { return []; }));
      return p.then(function (cats) {
        var vus = {};
        cats.forEach(function (c) { var t = THEMES[String(c).toLowerCase()]; if (t && !vus[t[0]]) { vus[t[0]] = 1; res[t[0]] = (res[t[0]] || 0) + e.s; noms[t[0]] = t[1]; } });
      });
    })).then(function () {
      var t = Object.keys(res).reduce(function (a, k) { return a + res[k]; }, 0);
      return Object.keys(res).sort(function (a, b) { return res[b] - res[a]; }).slice(0, 5)
        .map(function (k) { return { page: k, nom: noms[k], part: t ? Math.round(100 * res[k] / t) : 0 }; });
    });
  }

  /* ---------- rendu ---------- */
  var zone = null, choix = 30, vu = false;
  function rendre() {
    if (!zone) return;
    var s = lire();
    zone.textContent = '';
    var h = el('h2', 'mc-st-h', 'Mon écoute'); h.id = 'mc-st-h';
    zone.appendChild(h);
    var vide = !Object.keys(s.jours).length;
    if (vide) {
      zone.appendChild(el('p', 'mc-st-vide', 'Écoute quelques épisodes avec la barre de lecture : ton temps d\'écoute, tes émissions et ta série de jours apparaîtront ici. Tout reste sur ton téléphone, rien n\'est envoyé.'));
      return;
    }
    var puces = el('div', 'mc-st-puces'); puces.setAttribute('role', 'group'); puces.setAttribute('aria-label', 'Période');
    [[7, '7 jours'], [30, '30 jours'], [0, 'Tout']].forEach(function (c) {
      var b = el('button', 'mc-st-puce', c[1]); b.type = 'button';
      b.setAttribute('aria-pressed', String(choix === c[0]));
      b.addEventListener('click', function () { choix = c[0]; rendre(); });
      puces.appendChild(b);
    });
    zone.appendChild(puces);

    var debut = choix ? jourIl(choix - 1) : null, p = periode(s, debut), sr = series(s), t = p.a + p.y;
    var chiffres = el('div', 'mc-st-chiffres');
    [[duree(t), 'écoutés'], [String(p.f), 'épisode' + (p.f > 1 ? 's' : '') + ' fini' + (p.f > 1 ? 's' : '')],
     [sr.actuelle + ' j', 'série en cours · record ' + sr.meilleure + ' j']].forEach(function (c) {
      var b = el('div', 'mc-st-chiffre'); b.appendChild(el('span', 'mc-st-num', c[0])); b.appendChild(el('span', 'mc-st-lib', c[1]));
      chiffres.appendChild(b);
    });
    zone.appendChild(chiffres);

    if (t) {
      var pa = Math.round(100 * p.a / t), rep = el('div', 'mc-st-rep');
      rep.appendChild(el('p', 'mc-st-t', 'Podcasts ' + pa + ' % · YouTube ' + (100 - pa) + ' %'));
      var barre = el('div', 'mc-st-repb'); barre.setAttribute('aria-hidden', 'true');
      var x = el('span', 'mc-st-repa'); x.style.width = pa + '%'; barre.appendChild(x);
      rep.appendChild(barre); zone.appendChild(rep);
    }

    var sem = semaines(s, 8), max = Math.max.apply(null, sem.map(function (w) { return w.s; })) || 1;
    var graph = el('div', 'mc-st-sem');
    graph.appendChild(el('p', 'mc-st-t', 'Par semaine'));
    var cols = el('div', 'mc-st-cols');
    cols.setAttribute('role', 'img');
    cols.setAttribute('aria-label', 'Temps d\'écoute des 8 dernières semaines : ' + sem.map(function (w) { return duree(w.s); }).join(', '));
    sem.forEach(function (w, i) {
      var c = el('div', 'mc-st-col' + (i === sem.length - 1 ? ' mc-st-col-ici' : ''));
      var b = el('span', 'mc-st-colb'); b.style.height = Math.max(2, Math.round(100 * w.s / max)) + '%';
      c.title = 'Semaine du ' + w.debut.getDate() + ' ' + MOIS[w.debut.getMonth()] + ' : ' + duree(w.s);
      c.appendChild(b);
      c.appendChild(el('span', 'mc-st-coll', i === sem.length - 1 ? 'cette sem.' : w.debut.getDate() + '/' + (w.debut.getMonth() + 1)));
      cols.appendChild(c);
    });
    graph.appendChild(cols); zone.appendChild(graph);

    var top = emissions(s, debut);
    if (top.length) {
      zone.appendChild(el('p', 'mc-st-t', 'Mes émissions'));
      var ol = el('ol', 'mc-st-em');
      top.slice(0, 5).forEach(function (e) {
        var li = el('li');
        if (e.i) { var im = el('img'); im.src = e.i; im.alt = ''; im.width = 40; im.height = 40; im.loading = 'lazy'; im.referrerPolicy = 'no-referrer'; li.appendChild(im); }
        var n = el(e.l ? 'a' : 'span', 'mc-st-em-n', e.t || 'Émission'); if (e.l) n.href = e.l;
        li.appendChild(n);
        li.appendChild(el('span', 'mc-st-em-s', duree(e.s) + (e.f ? ' · ' + e.f + ' fini' + (e.f > 1 ? 's' : '') : '') + (e.y ? ' · vidéo' : '')));
        ol.appendChild(li);
      });
      zone.appendChild(ol);
      var th = el('div', 'mc-st-themes'); zone.appendChild(th);
      themes(top).then(function (l) {
        if (!l.length || !th.isConnected) return;
        th.appendChild(el('p', 'mc-st-t', 'Mes thèmes'));
        var u = el('div', 'mc-st-puces');
        l.forEach(function (x) { var a = el('a', 'mc-st-theme', x.nom + ' · ' + x.part + ' %'); a.href = '/categories/' + x.page + '.html'; u.appendChild(a); });
        th.appendChild(u);
      });
    }

    // Bilan du mois : le mois en cours, et le précédent s'il a des écoutes.
    var bil = el('div', 'mc-st-bilan');
    bil.appendChild(el('p', 'mc-st-t', 'Mon bilan à partager'));
    var auj = new Date(), mois = [[auj.getFullYear(), auj.getMonth()]];
    var prec = new Date(auj.getFullYear(), auj.getMonth() - 1, 1);
    if (moisStats(s, prec.getFullYear(), prec.getMonth()).t >= 60) mois.push([prec.getFullYear(), prec.getMonth()]);
    var bts = el('div', 'mc-st-puces');
    mois.forEach(function (m) {
      var b = el('button', 'mc-st-bil-btn', 'Bilan de ' + MOIS[m[1]]); b.type = 'button';
      b.addEventListener('click', function () { bilan(m[0], m[1], bil); });
      bts.appendChild(b);
    });
    bil.appendChild(bts);
    zone.appendChild(bil);
    zone.appendChild(el('p', 'mc-st-note', 'Compté sur cet appareil depuis le ' + dateLisible(s.depuis) + '. Rien n\'est envoyé : la sauvegarde « Exporter (fichier) » l\'emporte avec tes listes.'));
  }
  function dateLisible(k) {
    if (!k) return '—';
    var x = new Date(k + 'T12:00:00');
    return x.getDate() + ' ' + MOIS[x.getMonth()] + ' ' + x.getFullYear();
  }

  /* ---------- bilan du mois (image) ---------- */
  function moisStats(s, an, m) {
    var pre = an + '-' + deux(m + 1), r = { a: 0, y: 0, f: 0, jours: 0, t: 0 };
    Object.keys(s.jours).forEach(function (k) {
      if (k.slice(0, 7) !== pre) return;
      var j = s.jours[k]; r.a += j.a || 0; r.y += j.y || 0; r.f += j.f || 0; if (total(j) >= 60) r.jours++;
    });
    r.t = r.a + r.y;
    return r;
  }
  function couper(ctx, texte, largeur) {
    if (ctx.measureText(texte).width <= largeur) return texte;
    while (texte.length > 1 && ctx.measureText(texte + '…').width > largeur) texte = texte.slice(0, -1);
    return texte + '…';
  }
  function dessiner(an, m) {
    var s = lire(), ms = moisStats(s, an, m), pre = an + '-' + deux(m + 1);
    var top = Object.keys(s.em).map(function (k) { var e = s.em[k]; return { t: e.t, s: (e.m && e.m[pre]) || 0 }; })
      .filter(function (e) { return e.s >= 60; }).sort(function (a, b) { return b.s - a.s; }).slice(0, 3);
    var W = 1080, H = 1350, c = d.createElement('canvas'); c.width = W; c.height = H;
    var x = c.getContext('2d');
    var MONO = '"JetBrains Mono", monospace', INTER = 'Inter, system-ui, sans-serif', DOTO = 'Doto, "JetBrains Mono", monospace';
    x.fillStyle = '#151515'; x.fillRect(0, 0, W, H);
    // trame de points, comme la Console
    x.fillStyle = 'rgba(255,255,255,.05)';
    for (var i = 20; i < W; i += 28) for (var j = 20; j < H; j += 28) x.fillRect(i, j, 2, 2);
    x.fillStyle = '#ff5a1f'; x.fillRect(0, 0, W, 14); x.fillRect(0, H - 14, W, 14);
    x.textBaseline = 'alphabetic';
    x.fillStyle = '#ff5a1f'; x.font = '700 34px ' + MONO; x.fillText('MEDIACRITIC', 80, 130);
    x.fillStyle = '#f3f1ec'; x.font = '800 64px ' + INTER; x.fillText(T('Mon mois d\'écoute'), 80, 230);
    x.fillStyle = '#a8a397'; x.font = '600 40px ' + INTER; x.fillText(majuscule(T(MOIS[m])) + ' ' + an, 80, 290);
    // grand chiffre
    x.fillStyle = '#ff7a45'; x.font = '900 170px ' + DOTO; x.fillText(duree(ms.t), 72, 500);
    x.fillStyle = '#f3f1ec'; x.font = '600 38px ' + INTER; x.fillText(T('d\'écoute'), 84, 560);
    // trois chiffres
    var pa = ms.t ? Math.round(100 * ms.a / ms.t) : 0;
    [[String(ms.f), 'épisodes finis'], [String(ms.jours), 'jours d\'écoute'], [pa + ' %', 'podcasts · ' + (100 - pa) + ' % YouTube']].forEach(function (v, k) {
      var y0 = 650 + k * 110;
      x.fillStyle = '#ff7a45'; x.font = '800 60px ' + MONO; x.fillText(v[0], 80, y0);
      var lg = x.measureText(v[0]).width;
      x.fillStyle = '#c9c5bc'; x.font = '600 34px ' + INTER; x.fillText(T(v[1]), 80 + Math.max(150, lg + 30), y0);
    });
    if (top.length) {
      x.fillStyle = '#ff5a1f'; x.font = '700 30px ' + MONO; x.fillText(T('MES ÉMISSIONS DU MOIS'), 80, 1010);
      top.forEach(function (e, k) {
        x.fillStyle = '#f3f1ec'; x.font = '700 42px ' + INTER;
        x.fillText((k + 1) + '. ' + couper(x, e.t || 'Émission', 880), 80, 1075 + k * 62);
      });
    }
    x.fillStyle = '#a8a397'; x.font = '600 30px ' + MONO; x.fillText('mediacritic.fr', 80, H - 60);
    x.textAlign = 'right'; x.fillText('podcasts + YouTube', W - 80, H - 60);
    return c;
  }
  function bilan(an, m, ou) {
    var polices = d.fonts && d.fonts.load ? Promise.all(['900 170px Doto', '700 34px "JetBrains Mono"', '800 64px Inter'].map(function (f) {
      return d.fonts.load(f).catch(function () {});
    })) : Promise.resolve();
    polices.then(function () {
      var c = dessiner(an, m), url = c.toDataURL('image/png'), nom = 'mediacritic-bilan-' + an + '-' + deux(m + 1) + '.png';
      var ap = ou.querySelector('.mc-st-apercu') || el('div', 'mc-st-apercu');
      ap.textContent = '';
      var img = el('img'); img.src = url; img.alt = 'Mon bilan d\'écoute de ' + MOIS[m] + ' ' + an + ' (image à partager)'; img.width = 270; img.height = 338;
      ap.appendChild(img);
      var acts = el('div', 'mc-st-puces');
      c.toBlob(function (blob) {
        var fichier = null;
        try { fichier = blob && new File([blob], nom, { type: 'image/png' }); } catch (e) {}
        if (fichier && navigator.canShare && navigator.canShare({ files: [fichier] })) {
          var p = el('button', 'mc-st-bil-btn mc-st-plein', 'Partager'); p.type = 'button';
          p.addEventListener('click', function () {
            navigator.share({ files: [fichier], title: T('Mon mois d\'écoute'), text: T('Mon mois d\'écoute de podcasts et de YouTube, sur mediacritic.fr') })
              .then(function () { ga('bilan_partage', { mode: 'partage' }); }, function () {});
          });
          acts.insertBefore(p, acts.firstChild);
        }
      });
      var a = el('a', 'mc-st-bil-btn', 'Enregistrer l\'image'); a.href = url; a.download = nom;
      a.addEventListener('click', function () { ga('bilan_partage', { mode: 'image' }); });
      acts.appendChild(a);
      ap.appendChild(acts);
      if (!ap.parentNode) ou.appendChild(ap);
    });
  }

  /* ---------- sauvegarde (export / import de Ma liste) ---------- */
  function mois(m) {
    var r = {};
    if (m && typeof m === 'object') Object.keys(m).forEach(function (k) { if (/^\d{4}-\d\d$/.test(k) && +m[k] > 0) r[k] = Math.round(+m[k]); });
    return r;
  }
  function exporter() { var s = lire(); return Object.keys(s.jours).length ? s : null; }
  // Fusion sans perte : par jour et par émission, on garde le plus grand.
  function importer(o) {
    if (!o || o.v !== 1 || typeof o.jours !== 'object' || typeof o.em !== 'object') return 0;
    var s = lire(), n = 0;
    Object.keys(o.jours).forEach(function (k) {
      if (!/^\d{4}-\d\d-\d\d$/.test(k)) return;
      var a = o.jours[k] || {}, b = s.jours[k] || { a: 0, y: 0, f: 0 };
      ['a', 'y', 'f'].forEach(function (c) { var v = +a[c] || 0; if (v > (b[c] || 0) && v < 864000) b[c] = Math.round(v); });
      s.jours[k] = b; n++;
    });
    Object.keys(o.em).slice(0, 300).forEach(function (k) {
      var a = o.em[k] || {}, b = s.em[k];
      if (!b) { s.em[k] = { t: String(a.t || '').slice(0, 200), l: /^\/fiches\/[a-z0-9-]+\.html$/.test(a.l || '') ? a.l : '',
        i: /^https:\/\//.test(a.i || '') ? String(a.i).slice(0, 500) : '', y: a.y ? 1 : 0, s: +a.s || 0, f: +a.f || 0, d: String(a.d || '').slice(0, 10), m: mois(a.m) }; return; }
      if ((+a.s || 0) > b.s) b.s = +a.s; if ((+a.f || 0) > b.f) b.f = +a.f;
      var am = mois(a.m); b.m = b.m || {};
      Object.keys(am).forEach(function (x) { if (am[x] > (b.m[x] || 0)) b.m[x] = am[x]; });
      if ((a.d || '') > (b.d || '')) b.d = String(a.d).slice(0, 10);
    });
    if (!s.depuis || (o.depuis && o.depuis < s.depuis)) s.depuis = o.depuis || s.depuis;
    try { localStorage.setItem(CLE, JSON.stringify(s)); } catch (e) {}
    rendre();
    return n;
  }

  function poser() {
    var main = d.getElementById('ecl');
    if (!main) return;
    zone = d.getElementById('mon-ecoute') || el('section', 'mc-st');
    zone.id = 'mon-ecoute'; zone.setAttribute('aria-labelledby', 'mc-st-h');
    if (!zone.parentNode) main.appendChild(zone);
    rendre();
    // Raccourci en tête de Ma liste.
    var h1 = main.querySelector('h1');
    if (h1 && !d.querySelector('.mc-st-lien')) {
      var a = el('a', 'mc-st-lien', 'Mon écoute ›'); a.href = '#mon-ecoute';
      h1.insertAdjacentElement('afterend', a);
    }
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (es, o) {
        if (es.some(function (e) { return e.isIntersecting; }) && !vu) { vu = true; o.disconnect(); ga('stats_vues', {}); }
      }).observe(zone);
    }
    window.addEventListener('storage', function (e) { if (e.key === CLE) rendre(); });
  }

  window.MCStats = { lire: lire, exporter: exporter, importer: importer, rendre: rendre };
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', poser); else poser();
})();
