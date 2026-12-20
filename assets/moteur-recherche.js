/* Moteur de recherche commun (10/12/2026) : accueil, annuaire, vue de recherche
 * (téléphone et ordinateur). Une seule façon de classer les émissions.
 *
 * Pourquoi : Fuse seul classait sur la seule ressemblance de texte, parcourait
 * les descriptions de 10 500 émissions à chaque frappe (≈ 0,4 s sur ordinateur)
 * et, sur un thème (« true crime », « histoire »), sortait des émissions
 * inconnues au titre proche avant les grandes émissions du genre.
 *
 * Classement = niveau de correspondance (titre exact > début de titre > tous les
 * mots du titre > animateur > thème > description > approchant) + popularité
 * (avis Apple pour un podcast, abonnés pour une chaîne, en logarithme) + un
 * bonus pour nos critiques. Fuse ne sert plus qu'aux fautes de frappe, sur les
 * titres et les animateurs seulement.
 *
 * Banc d'essai : node scripts/banc_recherche.mjs apres (scripts/banc_recherche.json).
 * Utilisable dans le navigateur (window.MCMoteur) et dans Node (module.exports).
 */
(function (racine) {
  'use strict';

  function norm(s) {
    return String(s || '').toLowerCase()
      .replace(/œ/g, 'oe').replace(/æ/g, 'ae')
      .normalize('NFD').replace(/[̀-ͯ]/g, '')
      .replace(/[^a-z0-9]+/g, ' ').trim();
  }
  function compact(s) { return s.replace(/ /g, ''); }
  // Mots vides ignorés pour « tous les mots présents » (pas pour l'exact).
  var VIDES = { le: 1, la: 1, les: 1, l: 1, de: 1, du: 1, des: 1, d: 1, et: 1, un: 1, une: 1, a: 1, au: 1, aux: 1, en: 1, the: 1, of: 1 };
  function mots(q) {
    var m = q.split(' ').filter(function (x) { return x && !VIDES[x]; });
    return m.length ? m : q.split(' ').filter(Boolean);
  }
  // Tous les mots de la requête commencent un mot du texte (« pieds terre »).
  function debutsDeMots(texte, ms) {
    var t = ' ' + texte;
    for (var k = 0; k < ms.length; k++) if (t.indexOf(' ' + ms[k]) < 0) return false;
    return true;
  }
  function tousDedans(texte, ms) {
    for (var k = 0; k < ms.length; k++) if (texte.indexOf(ms[k]) < 0) return false;
    return true;
  }
  // Sigle du titre sans les mots vides : « Le Joueur du Grenier » -> « jg »,
  // et avec : « jdg » (on garde les deux formes, séparées par un espace).
  function sigle(t) {
    var m = t.split(' ').filter(Boolean);
    if (m.length < 2) return '';
    var avec = m.map(function (x) { return x[0]; }).join('');
    var sans = m.filter(function (x) { return !VIDES[x]; }).map(function (x) { return x[0]; }).join('');
    var sansArt = m.slice(VIDES[m[0]] ? 1 : 0).map(function (x) { return x[0]; }).join('');
    return ' ' + avec + ' ' + sans + ' ' + sansArt + ' ';
  }
  function popularite(i) {
    var p = i.type === 'youtube'
      ? (i.subscribers ? Math.log10(i.subscribers) - 2.6 : 0)
      : (i.ratingCount ? Math.log10(i.ratingCount + 1) : 0);
    return Math.max(0, Math.min(4.5, p));
  }

  function creer(catalogue) {
    var idx = catalogue.map(function (i) {
      var t = norm(i.title), a = norm(i.author);
      return {
        item: i, t: t, tc: compact(t), a: a, ac: compact(a), sig: sigle(t),
        c: ' ' + (i.categories || []).map(norm).join(' | ') + ' ',
        d: norm(i.description),
        pop: popularite(i), mc: i.mcNote != null ? 1 : 0
      };
    });
    // Thèmes = catégories portées par au moins 15 émissions.
    var themes = {}, compte = {};
    catalogue.forEach(function (i) { (i.categories || []).forEach(function (c) { c = norm(c); compte[c] = (compte[c] || 0) + 1; }); });
    Object.keys(compte).forEach(function (c) { if (compte[c] >= 15) themes[c] = 1; });
    var fuse = null;
    function flou() {
      if (fuse || typeof Fuse === 'undefined') return fuse;
      fuse = new Fuse(idx, { keys: [{ name: 't', weight: .75 }, { name: 'a', weight: .25 }],
        threshold: .34, includeScore: true, ignoreLocation: true, minMatchCharLength: 2 });
      return fuse;
    }

    // Descriptions complètes d'une section (data/desc/<clé>.json, 20/12/2026) :
    // le catalogue n'en garde que 80 caractères. Utilisées seulement quand la
    // recherche le demande ({ complet: true }), pour ne pas changer le
    // classement de la recherche dans tout l'annuaire.
    var parSlug = null;
    function completer(textes) {
      if (!parSlug) { parSlug = {}; idx.forEach(function (e) { parSlug[e.item.slug] = e; }); }
      Object.keys(textes || {}).forEach(function (sl) {
        var e = parSlug[sl]; if (e) e.dl = norm(textes[sl]);
      });
    }

    function chercher(brut, o) {
      var q = norm(brut), complet = !!(o && o.complet);
      function desc(e) { return complet && e.dl ? e.dl : e.d; }
      if (q.length < 2) return [];
      var qc = compact(q), ms = mots(q), score = new Map(), k, e, fort = false;
      // Thème (« true crime », « histoire ») : la popularité classe, car celui
      // qui tape un genre veut ses grandes émissions, pas un titre ressemblant.
      if (themes[q]) {
        for (k = 0; k < idx.length; k++) {
          e = idx[k];
          var base = e.t === q ? 70 : (e.c.indexOf(' ' + q + ' ') >= 0 || debutsDeMots(e.t, ms)) ? 60
            : (' ' + desc(e) + ' ').indexOf(' ' + q + ' ') >= 0 ? 50 : 0;
          if (base) score.set(e, base + e.pop * 10 + e.mc * 5);
        }
        return trier(score, 0);
      }
      for (k = 0; k < idx.length; k++) {
        e = idx[k]; var s = 0;
        if (e.t === q || e.tc === qc) s = 100;
        else if (e.t.indexOf(q) === 0 || (qc.length >= 4 && e.tc.indexOf(qc) === 0)) s = 85;
        else if (debutsDeMots(e.t, ms)) s = 75;
        else if (e.t.indexOf(q) >= 0 || (qc.length >= 5 && e.tc.indexOf(qc) >= 0)) s = 68;
        else if (e.a === q || e.ac === qc) s = 72;
        else if (debutsDeMots(e.a, ms)) s = 64;
        else if (e.c.indexOf(' ' + q + ' ') >= 0) s = 58;          // thème exact (« true crime »)
        else if (tousDedans(e.t + ' ' + e.a, ms)) s = 55;
        else if (qc.length >= 2 && qc.length <= 5 && q === qc && e.sig.indexOf(' ' + qc + ' ') >= 0) s = 52;
        else if (q.length >= 4 && debutsDeMots(desc(e), ms)) s = 30;
        if (s) { score.set(e, s); if (s >= 64) fort = true; }
      }
      // Fautes de frappe : seulement si rien ne correspond bien au titre ou à
      // l'animateur (c'est la passe la plus lente), sur ces deux champs-là.
      var f = !fort && q.length >= 4 ? flou() : null;
      if (f) {
        // Score Fuse ≤ 0,4 seulement : au-delà, « hondelate » ramenait
        // « honnête » et « Pannacophone » (mesuré le 10/12/2026).
        f.search(q, { limit: 60 }).filter(function (r) { return r.score <= .4; }).forEach(function (r) {
          var s = Math.round(62 * (1 - r.score));
          if (s > (score.get(r.item) || 0)) score.set(r.item, s);
        });
      }
      return trier(score, 1);
    }
    function trier(score, avecBonus) {
      var res = [];
      score.forEach(function (s, e) { res.push({ e: e, s: avecBonus ? s + e.pop * 4 + e.mc * 5 : s }); });
      res.sort(function (x, y) { return y.s - x.s; });
      return res.map(function (r) { return r.e.item; });
    }
    // Même interface que Fuse (search(q, {limit}) -> [{item, score}]), pour
    // les pages qui l'utilisaient : score croissant = rang dans le classement.
    function search(q, o) {
      var r = chercher(q), n = Math.min(r.length, (o && o.limit) || r.length), out = [];
      for (var k = 0; k < n; k++) out.push({ item: r[k], score: (k + 1) / (n + 1), refIndex: k });
      return out;
    }
    return { chercher: chercher, search: search, completer: completer };
  }

  // Nom du fichier de descriptions d'une clé de section (même règle que
  // generate_fiches.ecrire_descriptions) : « true crime » -> « true-crime ».
  function fichierDesc(cle) { return norm(cle).replace(/ /g, '-'); }
  var M = { creer: creer, norm: norm, fichierDesc: fichierDesc };
  if (typeof module !== 'undefined' && module.exports) module.exports = M;
  else racine.MCMoteur = M;
})(this);
