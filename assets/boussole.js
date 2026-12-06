/* MediaCritic — la critique comme boussole (app mobile, étape 4d, 05/12/2026).
 *
 * 1. « Parce que tu suis X » (accueil, et Ma liste) : des émissions de notre
 *    annuaire, podcasts ET chaînes, tirées du bloc « À découvrir aussi » des
 *    fiches que l'utilisateur suit ou écoute le plus (même thème, même
 *    langue, notes ; calcul de generate_fiches.py). Rien n'est inventé ici :
 *    on rassemble, on classe (cité par plusieurs de ses émissions, puis
 *    critiqué par MediaCritic), on retire ce qu'il suit, écoute ou a écarté.
 * 2. « Listes de la rédaction » (Ma liste) : data/listes-redaction.json,
 *    contenu ÉDITORIAL choisi par l'équipe, jamais généré. Un geste les
 *    importe comme nouvelle liste (dernier épisode de chaque émission).
 *
 * Tout reste sur l'appareil : écartés dans localStorage « mc-boussole-v1 »,
 * calcul gardé 6 h dans sessionStorage. GA4 : reco_vues, reco_lire,
 * reco_suivre, reco_ecarter, liste_redaction_importer.
 */
(function () {
  'use strict';
  if (window.MCBoussole) return;
  var d = document, CLE = 'mc-boussole-v1', CACHE = 'mc-boussole-cache', LISTE = 'mc-liste-v1', STATS = 'mc-stats-v1';
  var SLUG = /^[a-z0-9][a-z0-9-]*$/, MAX = 6, GRAINES = 5;

  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function el(tag, cls, txt) { var n = d.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function json(cle, def) { try { var v = JSON.parse(localStorage.getItem(cle) || 'null'); return v || def; } catch (e) { return def; } }
  function toast(t) { if (window.MCListe && MCListe.toast) MCListe.toast(t); }
  function slugDe(lien) { var m = (lien || '').match(/\/fiches\/([a-z0-9-]+)\.html/); return m ? m[1] : ''; }

  function ecartes() { var b = json(CLE, {}); return b.ecartes || {}; }
  function ecarter(slug) {
    var b = json(CLE, {}); b.ecartes = b.ecartes || {}; b.ecartes[slug] = new Date().toISOString().slice(0, 10);
    var ks = Object.keys(b.ecartes); if (ks.length > 300) delete b.ecartes[ks[0]];
    try { localStorage.setItem(CLE, JSON.stringify(b)); sessionStorage.removeItem(CACHE); } catch (e) {}
  }

  /* ---------- graines : suivis, puis émissions les plus écoutées ---------- */
  function graines() {
    var r = [], vus = {};
    function ajouter(slug, titre, pourquoi) {
      if (!SLUG.test(slug || '') || vus[slug] || r.length >= GRAINES) return;
      vus[slug] = 1; r.push({ slug: slug, titre: titre || slug, pourquoi: pourquoi });
    }
    var sv = json('mc-suivis-v1', {}).suivis || {};
    Object.keys(sv).sort(function (a, b) { return (sv[b].depuis || '') < (sv[a].depuis || '') ? -1 : 1; })
      .forEach(function (s) { ajouter(s, sv[s].titre, 'suis'); });
    var em = json(STATS, {}).em || {};
    Object.keys(em).sort(function (a, b) { return (em[b].s || 0) - (em[a].s || 0); })
      .forEach(function (k) { if ((em[k].s || 0) >= 600) ajouter(slugDe(em[k].l), em[k].t, 'ecoutes'); });
    return r;
  }
  // Émissions déjà présentes : suivies ou dans une liste.
  function connus() {
    var c = {}, sv = json('mc-suivis-v1', {}).suivis || {};
    Object.keys(sv).forEach(function (s) { c[s] = 1; });
    (json(LISTE, {}).listes || []).forEach(function (l) { (l.items || []).forEach(function (x) { var s = slugDe(x.lien); if (s) c[s] = 1; }); });
    return c;
  }
  // Le bloc « À découvrir aussi » d'une fiche (HTML du site, même origine).
  function voisins(slug) {
    return fetch('/fiches/' + slug + '.html').then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (h) {
      var doc = new DOMParser().parseFromString(h, 'text/html');
      return Array.prototype.slice.call(doc.querySelectorAll('.sim-grid a.sim-item')).map(function (a) {
        var s = (a.getAttribute('href') || '').replace(/^.*\//, '').replace(/\.html.*$/, ''), img = a.querySelector('img');
        return { slug: s, titre: (a.querySelector('.sim-title') || {}).textContent || s, auteur: (a.querySelector('.sim-author') || {}).textContent || '',
                 image: img ? (img.getAttribute('data-o') || img.getAttribute('src') || '') : '', mc: !!a.querySelector('.sim-mc') };
      }).filter(function (x) { return SLUG.test(x.slug); });
    }).catch(function () { return []; });
  }
  function calculer() {
    try {
      var c = JSON.parse(sessionStorage.getItem(CACHE) || 'null');
      if (c && Date.now() - c.t < 6 * 3600e3 && c.cle === cleGraines()) return Promise.resolve(c.l);
    } catch (e) {}
    var g = graines();
    if (!g.length) return Promise.resolve([]);
    return Promise.all(g.map(function (x) { return voisins(x.slug); })).then(function (lots) {
      var deja = connus(), ec = ecartes(), tab = {};
      g.forEach(function (x) { deja[x.slug] = 1; });
      lots.forEach(function (lot, i) {
        lot.forEach(function (v, rang) {
          if (deja[v.slug] || ec[v.slug]) return;
          var t = tab[v.slug] || (tab[v.slug] = { slug: v.slug, titre: v.titre, auteur: v.auteur, image: v.image, mc: v.mc, score: 0, par: [] });
          t.score += 10 - rang;                       // l'ordre de la fiche compte
          if (t.par.length < 2) t.par.push({ titre: g[i].titre, pourquoi: g[i].pourquoi });
        });
      });
      var l = Object.keys(tab).map(function (k) { var t = tab[k]; t.score += 15 * (t.par.length - 1) + (t.mc ? 6 : 0); return t; })
        .sort(function (a, b) { return b.score - a.score; }).slice(0, MAX);
      try { sessionStorage.setItem(CACHE, JSON.stringify({ t: Date.now(), cle: cleGraines(), l: l })); } catch (e) {}
      return l;
    });
  }
  function cleGraines() { return graines().map(function (x) { return x.slug; }).join(',') + '|' + Object.keys(ecartes()).length; }

  /* ---------- affichage ---------- */
  function raison(t) {
    var p = t.par[0];
    if (!p) return '';
    var s = (p.pourquoi === 'suis' ? 'Parce que tu suis ' : 'Parce que tu écoutes ') + p.titre;
    if (t.par[1]) s += ' et ' + t.par[1].titre;
    return s;
  }
  function lire(t, b) {
    if (!window.MCListe || !MCListe.resoudre) { location.href = '/fiches/' + t.slug + '.html'; return; }
    b.disabled = true; b.textContent = '…';
    MCListe.resoudre(t.slug).then(function (it) {
      b.disabled = false; b.textContent = '▶';
      if (!it) { toast('Rien à écouter ici pour l\'instant : ouvre la fiche.'); return; }
      ga('reco_lire', { type: it.type });
      MCListe.ecouter(it);
    }, function () { b.disabled = false; b.textContent = '▶'; toast('Épisode introuvable : vérifie ta connexion.'); });
  }
  function bloc(l, titre) {
    var sec = el('section', 'mc-nv mc-bou'); sec.setAttribute('aria-label', titre);
    var tete = el('div', 'mc-nv-tete'); tete.appendChild(el('h2', 'mc-nv-h', titre)); sec.appendChild(tete);
    var ul = el('ul', 'mc-nv-liste');
    l.forEach(function (t) {
      var li = el('li', 'mc-nv-l');
      if (t.image) { var im = el('img', 'mc-nv-img'); im.src = t.image; im.alt = ''; im.width = 48; im.height = 48; im.loading = 'lazy'; im.referrerPolicy = 'no-referrer'; im.onerror = function () { im.style.visibility = 'hidden'; }; li.appendChild(im); }
      var tx = el('div', 'mc-nv-txt');
      var a = el('a', 'mc-nv-em', t.titre); a.href = '/fiches/' + t.slug + '.html';
      a.addEventListener('click', function () { ga('reco_ouvrir', {}); });
      tx.appendChild(a);
      tx.appendChild(el('p', 'mc-nv-ti mc-bou-pq', raison(t)));
      tx.appendChild(el('p', 'mc-nv-q', (t.mc ? '★ Critiqué par MediaCritic' : '') + (t.mc && t.auteur ? ' · ' : '') + (t.auteur || '')));
      li.appendChild(tx);
      var bl = el('button', 'mc-nv-b mc-nv-lire', '▶'); bl.type = 'button';
      bl.setAttribute('aria-label', 'Écouter le dernier épisode de « ' + t.titre + ' »');
      bl.addEventListener('click', function () { lire(t, bl); });
      var bs = el('button', 'mc-nv-b mc-bou-suivre', window.MCSuivis && MCSuivis.suit(t.slug) ? '✓' : 'Suivre'); bs.type = 'button';
      bs.setAttribute('aria-label', 'Suivre « ' + t.titre + ' »');
      bs.addEventListener('click', function () {
        if (!window.MCSuivis) return;
        var oui = MCSuivis.basculer(t.slug, { titre: t.titre, image: t.image });
        bs.textContent = oui ? '✓' : 'Suivre';
        if (oui) ga('reco_suivre', {});
      });
      var bx = el('button', 'mc-nv-b mc-nv-vu', '✕'); bx.type = 'button';
      bx.setAttribute('aria-label', 'Pas pour moi : ne plus proposer « ' + t.titre + ' »');
      bx.title = 'Pas pour moi';
      bx.addEventListener('click', function () {
        ecarter(t.slug); li.remove(); ga('reco_ecarter', {});
        if (!ul.children.length) sec.remove();
      });
      [bl, bs, bx].forEach(function (b) { li.appendChild(b); });
      ul.appendChild(li);
    });
    sec.appendChild(ul);
    sec.appendChild(el('p', 'mc-bou-note', 'Tiré de « À découvrir aussi » de tes émissions, dans notre annuaire. Calculé sur ton appareil.'));
    return sec;
  }
  var vu = false;
  function observer(sec) {
    if (vu || !('IntersectionObserver' in window)) return;
    new IntersectionObserver(function (es, o) {
      if (es.some(function (e) { return e.isIntersecting; })) { vu = true; o.disconnect(); ga('reco_vues', {}); }
    }).observe(sec);
  }
  function accueil() {
    var ref = d.querySelector('.cs-haut') || d.querySelector('body > .hero');
    if (!ref) return;
    calculer().then(function (l) {
      if (!l.length || d.querySelector('.mc-bou')) return;
      var sec = bloc(l.slice(0, 4), 'Pour toi');
      // Après « Nouveautés de tes suivis » s'il est là, sinon en tête.
      var nv = d.querySelector('.mc-nv:not(.mc-bou)');
      if (nv && nv.parentNode) nv.after(sec); else ref.before(sec);
      observer(sec);
    });
  }

  /* ---------- listes de la rédaction (Ma liste) ---------- */
  function listesRedaction(zone) {
    fetch('/data/listes-redaction.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var ls = (j && Array.isArray(j.listes) ? j.listes : []).filter(function (x) {
        return x && x.titre && Array.isArray(x.emissions) && x.emissions.some(function (s) { return SLUG.test(s); });
      });
      if (!ls.length) return;
      var sec = el('section', 'mc-red'); sec.id = 'listes-redaction'; sec.setAttribute('aria-labelledby', 'mc-red-h');
      var h = el('h2', 'mc-red-h', 'Listes de la rédaction'); h.id = 'mc-red-h'; sec.appendChild(h);
      sec.appendChild(el('p', 'mc-red-intro', 'Choisies par l\'équipe MediaCritic. Un geste les ajoute à tes listes, avec le dernier épisode de chaque émission.'));
      var ul = el('ul', 'mc-red-l');
      ls.forEach(function (x) {
        var li = el('li', 'mc-red-i');
        var tx = el('div', 'mc-red-txt');
        tx.appendChild(el('p', 'mc-red-t', x.titre));
        if (x.description) tx.appendChild(el('p', 'mc-red-d', x.description));
        tx.appendChild(el('p', 'mc-red-n', x.emissions.length + ' émission' + (x.emissions.length > 1 ? 's' : '')));
        li.appendChild(tx);
        var b = el('button', 'mc-suivis-btn mc-red-b', 'Importer'); b.type = 'button';
        b.addEventListener('click', function () { importer(x, b); });
        li.appendChild(b);
        ul.appendChild(li);
      });
      sec.appendChild(ul);
      zone.appendChild(sec);
    }).catch(function () {});
  }
  function importer(x, b) {
    if (!window.MCListe || !MCListe.episodes || !window.MCEcouter) return;
    var slugs = x.emissions.filter(function (s) { return SLUG.test(s); }).slice(0, 30), fait = 0;
    b.disabled = true; b.textContent = '0/' + slugs.length;
    Promise.all(slugs.map(function (s) {
      return MCListe.episodes(s).then(function (l) { return l[0] || null; }, function () { return null; })
        .then(function (it) { fait++; b.textContent = fait + '/' + slugs.length; return it; });
    })).then(function (its) {
      var items = its.filter(Boolean);
      b.disabled = false; b.textContent = 'Importer';
      if (!items.length) { toast('Aucun épisode lisible pour l\'instant : réessaie plus tard.'); return; }
      MCEcouter.nouvelleListe(x.titre, items);
      toast('« ' + x.titre + ' » ajoutée à tes listes (' + items.length + ' épisode' + (items.length > 1 ? 's' : '') + ').');
      ga('liste_redaction_importer', { liste: String(x.id || '').slice(0, 40), nombre: items.length });
      var f = d.querySelector('.ecl-file-tete'); if (f) f.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }
  function maListe() {
    var main = d.getElementById('ecl'), file = main && main.querySelector('.ecl-file');
    if (!file) return;
    var zone = el('div', 'mc-bou-zone');
    file.before(zone);
    calculer().then(function (l) {
      if (!l.length) return;
      var sec = bloc(l, 'Pour toi'); zone.insertBefore(sec, zone.firstChild); observer(sec);
    });
    listesRedaction(zone);
  }

  function demarrer() {
    if (/^\/(index\.html)?$/.test(location.pathname)) {
      // Laisser « Nouveautés de tes suivis » se poser d'abord.
      setTimeout(accueil, 1200);
    } else if (/^\/ecouter\.html$/.test(location.pathname)) maListe();
  }
  window.MCBoussole = { calculer: calculer, graines: graines };
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
