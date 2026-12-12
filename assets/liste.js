/* Ma liste d'ecoute — boutons « ▶ / + » des pages du site.
 * Etape 1 (21/11/2026) : une liste. Etape 2 : plusieurs listes nommees ; la
 * liste ACTIVE recoit les ajouts. Stockage : localStorage « mc-liste-v1 »
 * (nom de cle conserve), format v2, protege par try/catch.
 * Le lecteur est /ecouter.html, ouvert dans UN onglet nomme « mc-lecteur » :
 * changer de page sur le site ne coupe donc pas le son.
 * Donnees des episodes : blocs <script type="application/json"
 * class="mc-ecoute-data"> (jamais de texte tiers dans un attribut). */

/* Interrupteur d'apparence (refonte, lot 1, 29/11/2026) — APERCU seulement.
 * ?apparence=console l'allume (retenu dans localStorage « mc-apparence »
 * pour naviguer de page en page), ?apparence=classique l'eteint. Sans lui :
 * rien n'est charge, rien ne change. Place ici parce que ce fichier est deja
 * charge sur toutes les pages (aucun gabarit touche). */
(function () {
  if (window.MCApparence) return;
  window.MCApparence = true;
  // Apres la bascule : la page porte console.css et un script de tete
  // (charte.CONSOLE_BLOC) qui a deja choisi l'apparence avant l'affichage.
  // Ici, seulement la disposition et la barre, si la Console est active.
  if (document.querySelector('link[href="/assets/console.css"]')) {
    // Page d'avant la consolidation (cache) : elle ne demande pas console.js elle-meme.
    if (document.documentElement.classList.contains('mc-console') && !document.querySelector('script[src="/assets/console.js"]')) {
      var sc = document.createElement('script'); sc.src = '/assets/console.js'; sc.defer = true; document.head.appendChild(sc);
    }
    return;
  }
  var CLE = 'mc-apparence', m = /[?&]apparence=(console|classique)\b/.exec(location.search), on = false;
  try {
    if (m) { if (m[1] === 'console') localStorage.setItem(CLE, 'console'); else localStorage.removeItem(CLE); }
    on = m ? m[1] === 'console' : localStorage.getItem(CLE) === 'console';
  } catch (e) { on = !!m && m[1] === 'console'; }
  if (!on) return;
  var d = document, h = d.documentElement;
  h.classList.add('mc-console');
  var l = d.createElement('link'); l.rel = 'stylesheet'; l.href = '/assets/console.css'; d.head.appendChild(l);
  var s = d.createElement('script'); s.src = '/assets/console.js'; s.defer = true; d.head.appendChild(s);
  function bandeau() {
    var b = d.createElement('div'); b.className = 'mc-apparence-bandeau'; b.setAttribute('role', 'note');
    var a = d.createElement('a'); a.href = location.pathname + '?apparence=classique' + location.hash; a.textContent = 'quitter';
    b.appendChild(d.createTextNode('Aperçu Console · ')); b.appendChild(a); d.body.appendChild(b);
  }
  if (d.body) bandeau(); else d.addEventListener('DOMContentLoaded', bandeau);
})();

(function () {
  'use strict';
  // Charge sur TOUTES les pages par l'en-tete commun (charte.py) et parfois
  // aussi par la page elle-meme : une seule execution.
  if (window.MCListe) return;
  var CLE = 'mc-liste-v1';
  var memoire = null;

  /* v1 {items,…} -> v2 {listes:[{id,nom,items}], active,…}. DOIT rester
   * identique a migrer() de assets/ecouter.js. */
  function migrer(l) {
    if (!l || typeof l !== 'object') l = {};
    if (l.v === 2 && Array.isArray(l.listes) && l.listes.length) return l;
    return { v: 2, listes: [{ id: 'l1', nom: 'Ma liste', items: Array.isArray(l.items) ? l.items : [] }],
             active: 'l1', courant: l.courant || null, positions: l.positions || {},
             vitesse: l.vitesse || 1, ecoutes: l.ecoutes || {}, aJouer: l.aJouer };
  }
  function lire() {
    try { var s = localStorage.getItem(CLE); if (s) return migrer(JSON.parse(s)); } catch (e) {}
    return memoire || migrer(null);
  }
  function ecrire(l) {
    memoire = l;
    try { localStorage.setItem(CLE, JSON.stringify(l)); return true; } catch (e) { return false; }
  }
  function active(l) {
    return l.listes.find(function (x) { return x.id === l.active; }) || l.listes[0];
  }
  function catalogue() {
    var tout = {};
    document.querySelectorAll('script.mc-ecoute-data').forEach(function (s) {
      try { var o = JSON.parse(s.textContent); for (var k in o) tout[k] = o[k]; } catch (e) {}
    });
    return tout;
  }

  // action (4b, 05/12/2026) : { label, fn } ajoute un bouton au message
  // (« Annuler », « Lire ensuite ») et le laisse affiché plus longtemps.
  function toast(texte, action) {
    var t = document.getElementById('mc-toast');
    if (!t) {
      t = document.createElement('div'); t.id = 'mc-toast'; t.className = 'mc-toast';
      t.setAttribute('role', 'status'); t.setAttribute('aria-live', 'polite');
      document.body.appendChild(t);
    }
    t.textContent = texte; t.classList.add('mc-toast-on');
    t.classList.toggle('mc-toast-action', !!(action && action.label));
    if (action && action.label) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'mc-toast-btn'; b.textContent = action.label;
      b.addEventListener('click', function () { t.classList.remove('mc-toast-on'); action.fn(); });
      t.appendChild(document.createTextNode(' ')); t.appendChild(b);
    }
    clearTimeout(t._h); t._h = setTimeout(function () { t.classList.remove('mc-toast-on'); }, action ? 5000 : 2200);
  }

  function pastille() {
    if (document.getElementById('ecl')) return;            // pas sur le lecteur lui-meme
    var l = lire(), a = active(l), n = a.items.length, p = document.getElementById('mc-liste-pill');
    if (!n) { if (p) p.hidden = true; return; }
    if (!p) {
      p = document.createElement('button'); p.type = 'button'; p.id = 'mc-liste-pill'; p.className = 'mc-liste-pill';
      p.addEventListener('click', function () { ouvrirLecteur(null); });
      document.body.appendChild(p);
    }
    p.hidden = false;
    p.textContent = '🎧 ' + a.nom + ' (' + n + ')';
    p.setAttribute('aria-label', 'Ouvrir la liste d\'écoute « ' + a.nom + ' », ' + n + ' élément' + (n > 1 ? 's' : ''));
  }

  function ajouter(item, enTete) {
    var l = lire(), a = active(l);
    // Meme episode sous deux identifiants (fiche / API Apple) : on compare aussi la source.
    var deja = a.items.findIndex(function (x) { return x.id === item.id || (x.src && x.src === item.src); });
    if (deja >= 0) {
      if (!enTete) return 'deja';
      a.items.splice(deja, 1);
    }
    // « Ecouter » : juste apres l'element en cours ; « + » : en fin de liste.
    if (enTete) {
      var i = a.items.findIndex(function (x) { return x.id === l.courant; });
      a.items.splice(i >= 0 ? i + 1 : 0, 0, item);
    } else a.items.push(item);
    ecrire(l);
    pastille();
    return 'ok';
  }

  function ouvrirLecteur(id) {
    // Apercu Console (lot 2) : la barre de lecture en bas de page lit sur place.
    if (window.MCBarre && window.MCBarre.dispo()) { window.MCBarre.jouer(id); return; }
    var l = lire();
    if (id) { l.aJouer = id; ecrire(l); }
    try { var c = new BroadcastChannel('mc-lecteur'); if (id) c.postMessage({ jouer: id }); c.close(); } catch (e) {}
    // window.open('', nom) retrouve l'onglet du lecteur s'il est deja ouvert
    // (sans le recharger : la lecture en cours n'est pas coupee).
    var w = null;
    try { w = window.open('', 'mc-lecteur'); } catch (e) {}
    if (!w) { location.href = '/ecouter.html'; return; }
    try {
      if (!w.location.href || w.location.href === 'about:blank') w.location.href = '/ecouter.html';
    } catch (e) { w.location.href = '/ecouter.html'; }
    try { w.focus(); } catch (e) {}
  }

  function nomActif() { return active(lire()).nom; }
  // « + » = plus tard (fin de liste) ; le message propose « Lire ensuite »
  // (juste après l'épisode en cours). Étape 4b, 05/12/2026.
  function toastAjout(item, r) {
    if (r === 'deja') { toast('Déjà dans « ' + nomActif() + ' »'); return; }
    toast('Ajouté à la fin de « ' + nomActif() + ' » 🎧', { label: 'Lire ensuite', fn: function () {
      ajouter(item, true);
      toast("Passe juste après l'épisode en cours.");
      try { if (window.gtag) window.gtag('event', 'file_reordonner', { mode: 'ensuite_message' }); } catch (x) {}
    } });
  }

  function clic(e) {
    var b = e.target.closest('[data-mc-ec]');
    if (!b) return;
    var item = catalogue()[b.getAttribute('data-mc-ec')];
    if (!item) return;
    if (b.classList.contains('mc-ec-play')) {
      ajouter(item, true);
      ouvrirLecteur(item.id);
      try { if (window.gtag) window.gtag('event', 'ecoute_lancer', { type: item.type }); } catch (x) {}
    } else {
      var r = ajouter(item, false);
      toastAjout(item, r);
      try { if (window.gtag) window.gtag('event', 'ecoute_ajouter', { type: item.type }); } catch (x) {}
    }
  }

  /* ---------- « + » sur TOUTE carte de contenu du site (22/11/2026) ----------
   * Lien vers une fiche (fiches/slug.html) ou vers une critique MediaCritic
   * (episodes/page.html) portant une image : on y greffe un bouton « + » qui
   * ajoute le DERNIER episode lisible. Resolution au clic seulement :
   *   critique MC -> /data/ecoute-mc.json (patch_ecoute_episodes.py) ;
   *   fiche -> /data/content/slug.json (episodes_recents, videos), sinon API
   *   publique d'Apple (trackId) ; rien de lisible -> message, pas d'ajout. */
  function cyrb(s) {
    var h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (var i = 0, c; i < s.length; i++) { c = s.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16);
  }
  var RE_FICHE = /(?:^|\/)fiches\/([a-z0-9][a-z0-9-]*)\.html(?:[?#].*)?$/;
  var RE_EP = /(?:^|\/)episodes\/([a-z0-9][a-z0-9-]*\.html)(?:[?#].*)?$/;
  var EXCLU = 'header,footer,nav,.mch,.mcf,.mcj,.ecl,#mys,.mc-ec,.ep-list,.ep-tous,.ep-nav,.bd-apercu,.rq,.sj';  // .sj : pages sujets, ▶ par épisode (11/12/2026)
  var cacheMC = null;
  function jsonDe(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function texte(s) { return typeof s === 'string' ? s : ''; }
  // Émissions sans rien à écouter (data/non-lisible.json, generate_fiches) :
  // pas de « + » non plus (09/12/2026), il ne ferait qu'afficher « Pas encore
  // d'épisode lisible ». Index absent : « + » partout, comme avant.
  var MUETTES = null, muettesPret = null;
  function chargerMuettes() {
    if (!muettesPret) muettesPret = jsonDe('/data/non-lisible.json').then(function (l) {
      MUETTES = {}; (Array.isArray(l) ? l : []).forEach(function (x) { MUETTES[x] = 1; });
      document.querySelectorAll('.mc-ec-carte[data-mc-fiche]').forEach(function (b) {
        if (MUETTES[b.getAttribute('data-mc-fiche')]) b.remove();
      });
      return MUETTES;
    }).catch(function () { MUETTES = {}; return MUETTES; });
    return muettesPret;
  }
  function muette(slug) { return !!(MUETTES && slug && MUETTES[slug]); }
  // Videos recentes des chaines actives, un seul fichier lu une fois par page.
  // Absent ou illisible : objet vide, on garde les videos de la fiche.
  var ytCache = null;
  function ytRecentes() {
    if (!ytCache) ytCache = jsonDe('/data/yt-recentes.json').then(function (j) {
      return j && typeof j === 'object' ? j : {};
    }, function () { return {}; });
    return ytCache;
  }
  // Tous les episodes lisibles d'une fiche, du plus recent au plus ancien
  // (meme ordre de preference qu'avant : episodes recents, puis videos, puis
  // a defaut l'API publique d'Apple).
  // frais (Suivre, 05/12/2026) : podcasts, l'API Apple est interrogée en plus
  // des épisodes gardés (mis à jour par le robot, parfois en retard).
  function episodesFiche(slug, frais) {
    // Fiche francaise, sinon catalogue international (data/content_intl, 23/11/2026).
    return jsonDe('/data/content/' + slug + '.json').catch(function () {
      return jsonDe('/data/content_intl/' + slug + '.json');
    }).then(function (d) {
      var base = { emission: texte(d.title), lien: '/fiches/' + slug + '.html',
                   image: /^https:\/\//.test(d.image || '') ? d.image : '' };
      function fait(type, src, titre, date, duree) {
        return { id: cyrb(src), type: type, src: src, titre: texte(titre), emission: base.emission,
                 lien: base.lien, image: base.image, date: texte(date), duree: typeof duree === 'number' ? duree : null };
      }
      var vus = {}, l = [];
      function garder(x) { if (x && !vus[x.src]) { vus[x.src] = 1; l.push(x); } }
      var eps = (d.episodes_recents || []).slice().sort(function (a, b) { return (a.date || '') < (b.date || '') ? 1 : -1; });
      eps.forEach(function (e) {
        if (/^https:\/\//.test(e.audio || '')) garder(fait('audio', e.audio, e.titre, e.date, e.duree));
        else if (/^[\w-]{11}$/.test(e.video || '')) garder(fait('youtube', e.video, e.titre, e.date, null));
      });
      // Chaine YouTube : les 15 dernieres videos prolongent la liste, et les
      // videos de la nuit (data/yt-recentes.json, robot du 05/12/2026) passent
      // devant : les videos gardees dans la fiche ont parfois des semaines.
      var chaine = l.every(function (x) { return x.type === 'youtube'; });
      return (chaine ? ytRecentes() : Promise.resolve(null)).then(function (r) {
        if (r) {
          var vids = (d.videos || []).slice();
          (r[slug] || []).forEach(function (v) { vids.push({ video: v[0], date: v[1], titre: v[2] }); });
          vids.sort(function (a, b) { return (a.date || '') < (b.date || '') ? 1 : -1; })
            .forEach(function (v) {
              if (/^[\w-]{11}$/.test(v.video || '')) garder(fait('youtube', v.video, v.titre, v.date, null));
            });
          l.sort(function (a, b) { return (a.date || '') < (b.date || '') ? 1 : -1; });
        }
        return apple();
      });
      function apple() {
      var tid = ((d.platforms || {}).apple || {}).trackId;
      if (!tid || (l.length && !frais)) return l;
      return jsonDe('https://itunes.apple.com/lookup?id=' + encodeURIComponent(tid) + '&country=fr&entity=podcastEpisode&limit=10').then(function (j) {
        (j.results || []).filter(function (x) { return x.wrapperType === 'podcastEpisode' && /^https:\/\//.test(x.episodeUrl || ''); })
          .sort(function (a, b) { return (a.releaseDate || '') < (b.releaseDate || '') ? 1 : -1; })
          .forEach(function (r) {
            garder(fait('audio', r.episodeUrl, r.trackName, (r.releaseDate || '').slice(0, 10),
                        r.trackTimeMillis ? Math.round(r.trackTimeMillis / 1000) : null));
          });
        if (frais) l.sort(function (a, b) { return (a.date || '') < (b.date || '') ? 1 : -1; });
        return l;
      }, function (e) { if (frais) return l; throw e; });
      }
    });
  }
  function depuisFiche(slug) {
    return episodesFiche(slug).then(function (l) { return l[0] || null; });
  }
  // Episode suivant DE LA MEME EMISSION (le precedent dans le temps), pour la
  // barre de lecture quand l'ecoute a ete lancee par ▶ (retour de
  // l'utilisateur, 30/11/2026). null : plus rien a lire pour cette emission.
  function suiteEmission(item) {
    var m = item && (item.lien || '').match(RE_FICHE);
    if (!m) return Promise.resolve(null);
    return episodesFiche(m[1]).then(function (l) {
      var i = l.findIndex(function (x) { return x.src === item.src; });
      return i >= 0 ? (l[i + 1] || null) : null;
    }).catch(function () { return null; });
  }
  function depuisCritique(page) {
    cacheMC = cacheMC || jsonDe('/data/ecoute-mc.json');
    return cacheMC.then(function (t) { return t[page] || null; });
  }
  /* ▶ et + lisent L'ÉMISSION, même sur une carte de critique (décision de
   * l'utilisateur, 05/12/2026) ; notre épisode se lance par « Notre critique ».
   * Page critique -> fiche de l'émission : data/mc_reviews.json (page, slug). */
  var critiques = null, critiquesPrets = null;
  function chargerCritiques() {
    if (!critiquesPrets) {
      critiquesPrets = jsonDe('/data/mc_reviews.json').then(function (t) {
        var m = {};
        Object.keys(t || {}).forEach(function (k) { var x = t[k]; if (x && x.page && x.slug && !x.hors_serie) m[x.page] = x.slug; });
        critiques = m; return m;
      }).catch(function () { critiquesPrets = null; return {}; });
    }
    return critiquesPrets;
  }
  function slugCritique(page) { return critiques && critiques[page] || null; }   // synchrone si déjà chargé
  function pageCritique(slug) {
    if (!critiques) return null;
    for (var p in critiques) if (critiques[p] === slug) return p;
    return null;
  }
  // Dernier épisode lisible de l'émission d'une critique ; à défaut, notre critique.
  function emissionDeCritique(page) {
    return chargerCritiques().then(function (m) {
      return m[page] ? depuisFiche(m[page]).catch(function () { return null; }) : null;
    }).then(function (it) { return it || depuisCritique(page); });
  }
  function resoudre(slug, page, notre) {
    if (notre) return depuisCritique(page);
    if (slug) return depuisFiche(slug).then(function (it) { return it || (page ? depuisCritique(page) : null); });
    return emissionDeCritique(page);
  }
  function nomCarte(a) {
    var t = a.querySelector('.card-title,.cl-titre,.top-titre,.sim-title,.c-title,h2,h3');
    var img = a.querySelector('img');
    return ((t && t.textContent) || (img && img.alt) || a.getAttribute('aria-label') || '').trim();
  }
  function equiperCarte(a) {
    if (a.hasAttribute('data-mc-plus')) return;
    a.setAttribute('data-mc-plus', '');
    // URL resolue : les fiches se lient entre elles en relatif (« autre.html »).
    var href = '';
    try { var u = new URL(a.href, location.href); if (u.origin === location.origin) href = u.pathname; } catch (x) {}
    var m = href.match(RE_FICHE), e = m ? null : href.match(RE_EP);
    if (!(m || e) || a.closest(EXCLU) || (m && muette(m[1]))) return;
    var img = a.querySelector('img,.card-cover-ph,.card-cover-placeholder');
    if (!img) return;
    var nom = nomCarte(a);
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'mc-ec-carte'; b.textContent = '+';
    b.setAttribute(m ? 'data-mc-fiche' : 'data-mc-critique', m ? m[1] : e[1]);
    if (!m) chargerCritiques();
    b.setAttribute('aria-label', 'Ajouter le dernier épisode de ' + (nom || 'ce contenu') + ' à ma liste d\'écoute');
    b.title = 'Ajouter le dernier épisode à ma liste';
    // Petite vignette (lignes de classement) : bouton a cote du lien ;
    // grande vignette (cartes) : bouton pose dans le coin de l'image.
    var hote = img.parentElement === a ? a : img.parentElement;
    var petit = (img.getBoundingClientRect().width || img.width || 0) < 90;
    if (petit) {
      // Ligne de classement : jamais en surimpression (elle masquerait la note,
      // palmares). Dans un <li> : apres le lien ; ligne en flex : en fin de ligne.
      b.classList.add('mc-ec-carte-ligne');
      var flex = /flex/.test(getComputedStyle(a).display);
      if (a.parentElement && a.parentElement.tagName === 'LI') a.insertAdjacentElement('afterend', b);
      else if (flex) a.appendChild(b);
      else a.insertAdjacentElement('afterend', b);
    } else {
      hote.classList.add('mc-ec-hote');
      // Image posee directement dans la carte : coin haut droit (le bas porte le texte).
      if (hote === a) b.classList.add('mc-ec-carte-coin');
      hote.appendChild(b);
    }
  }
  function balayer(racine) {
    if (document.getElementById('ecl')) return;            // lecteur : rien a greffer
    (racine.querySelectorAll ? racine : document).querySelectorAll('a[href]').forEach(equiperCarte);
  }
  function clicCarte(ev) {
    var b = ev.target.closest && ev.target.closest('.mc-ec-carte');
    if (!b) return;
    ev.preventDefault(); ev.stopPropagation();
    if (b.getAttribute('aria-busy') === 'true') return;
    b.setAttribute('aria-busy', 'true'); b.textContent = '…';
    var slug = b.getAttribute('data-mc-fiche'), page = b.getAttribute('data-mc-critique');
    resoudre(slug, page, false).then(function (item) {
      if (!item) { toast('Pas encore d\'épisode lisible ici : ouvre la fiche pour l\'écouter sur ta plateforme.'); b.textContent = '+'; return; }
      var r = ajouter(item, false);
      toast(r === 'deja' ? 'Déjà dans « ' + nomActif() + ' »' : 'Ajouté à « ' + nomActif() + ' » 🎧 ' + (item.titre ? '· ' + item.titre.slice(0, 60) : ''));
      b.textContent = '✓';
      setTimeout(function () { b.textContent = '+'; }, 2500);
      try { if (window.gtag) window.gtag('event', 'ecoute_ajouter', { type: item.type, depuis: 'carte' }); } catch (x) {}
    }, function () {
      toast('Impossible de récupérer l\'épisode. Vérifie ta connexion et réessaie.'); b.textContent = '+';
    }).then(function () { b.removeAttribute('aria-busy'); });
  }

  document.addEventListener('click', clicCarte, true);
  document.addEventListener('click', clic);
  window.addEventListener('storage', function (e) { if (e.key === CLE) pastille(); });
  function demarrer() {
    chargerMuettes();
    pastille();
    balayer(document);
    // Grilles construites en JS (accueil, annuaire, comparateur) et « afficher plus ».
    try {
      new MutationObserver(function (ms) {
        ms.forEach(function (m) { m.addedNodes.forEach(function (n) {
          if (n.nodeType !== 1) return;
          if (n.matches && n.matches('a[href]')) equiperCarte(n); else balayer(n);
        }); });
      }).observe(document.body, { childList: true, subtree: true });
    } catch (e) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', demarrer); else demarrer();
  // Pages qui construisent leurs boutons en JS (Mystere du Jour, tous les episodes).
  window.MCListe = {
    ajouter: function (item) { return ajouter(item, false); },
    ecouter: function (item) { ajouter(item, true); ouvrirLecteur(item.id); },
    // Barre de lecture (apercu Console) : dernier episode lisible d'une fiche
    // ou de notre critique, meme resolution que le « + ».
    resoudre: resoudre,
    chargerCritiques: chargerCritiques,
    slugCritique: slugCritique,
    pageCritique: pageCritique,
    suiteEmission: suiteEmission,
    episodes: episodesFiche,
    muette: muette,
    muettes: chargerMuettes,
    pastille: pastille,
    toast: toast,
    nomActif: nomActif
  };
})();

/* Réserve d'images du navigateur (sw.js, 01/12/2026) : vignettes et fichiers
 * fixes servis sans réseau dès la 2e vue. Jamais les pages. */
(function () {
  if (!('serviceWorker' in navigator)) return;
  if (location.protocol !== 'https:' && location.hostname !== 'localhost') return;
  try { navigator.serviceWorker.register('/sw.js').catch(function () {}); } catch (e) {}
})();

/* App installable (étape 1 de l'app mobile, 03/12/2026, skill mediacritic-mobile).
 *  - Invitation discrète, seulement sur téléphone, jamais au premier écran :
 *    après 2 minutes d'écoute cumulées dans le lecteur du site. Refusable
 *    (« Pas maintenant » : plus rien pendant 60 jours).
 *  - Android : bouton « Installer » (invite du navigateur). iPhone : pas
 *    d'invite possible, mode d'emploi en une ligne.
 *  - App ouverte depuis l'icône : classe html.mc-app ; sur iPhone, bouton
 *    retour dans l'en-tête (l'app n'a pas de bouton retour).
 *  - Mesure GA4 : app_ouverture, app_invite, app_invite_refus,
 *    app_installer_clic, app_installee. */
(function () {
  if (window.MCAppInstall) return;
  window.MCAppInstall = 1;
  var d = document, h = d.documentElement, CLE = 'mc-app', SEUIL = 120, PAUSE_J = 60;
  var mode = window.matchMedia && matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  var tel = window.matchMedia && matchMedia('(pointer: coarse)').matches;
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function etat() { try { return JSON.parse(localStorage.getItem(CLE)) || {}; } catch (e) { return {}; } }
  function garder(e) { try { localStorage.setItem(CLE, JSON.stringify(e)); } catch (x) {} }

  if (mode) {
    h.classList.add('mc-app');
    try { if (!sessionStorage.getItem(CLE)) { sessionStorage.setItem(CLE, '1'); ga('app_ouverture', { plateforme: ios ? 'ios' : 'autre' }); } } catch (e) {}
    if (ios) {
      h.classList.add('mc-app-ios');
      var poserRetour = function () {
        var hd = d.querySelector('.mch-in');
        if (!hd || hd.querySelector('.mc-app-retour') || location.pathname === '/' || location.pathname === '/index.html') return;
        var b = d.createElement('button'); b.type = 'button'; b.className = 'mc-app-retour';
        b.setAttribute('aria-label', 'Retour'); b.title = 'Retour'; b.textContent = '‹';
        b.addEventListener('click', function () { if (history.length > 1) history.back(); else location.href = '/'; });
        hd.insertBefore(b, hd.firstChild);
      };
      if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', poserRetour); else poserRetour();
    }
    return;
  }
  if (!tel) return;

  var invite = null;                     // Android : invite du navigateur, gardée pour le clic
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); invite = e; verifier(); });
  window.addEventListener('appinstalled', function () {
    var e = etat(); e.installee = 1; garder(e); fermer(); ga('app_installee');
  });

  function permis() {
    var e = etat();
    if (e.installee || (e.ecoute || 0) < SEUIL) return false;
    if (e.refus && Date.now() - e.refus < PAUSE_J * 864e5) return false;
    try { if (sessionStorage.getItem(CLE + '-vue')) return false; } catch (x) {}
    return ios || !!invite;
  }
  var bloc = null;
  function fermer() { if (bloc) { bloc.remove(); bloc = null; } }
  function verifier() {
    if (bloc || !permis() || !d.body) return;
    try { sessionStorage.setItem(CLE + '-vue', '1'); } catch (x) {}
    bloc = d.createElement('div'); bloc.className = 'mc-app-invite'; bloc.setAttribute('role', 'dialog');
    bloc.setAttribute('aria-label', 'Installer MediaCritic sur ton téléphone');
    var img = d.createElement('img'); img.src = '/assets/app/icone-192.png'; img.alt = ''; img.width = 40; img.height = 40;
    var txt = d.createElement('p');
    var fort = d.createElement('strong'); fort.textContent = 'MediaCritic sur ton écran d\u2019accueil';
    txt.appendChild(fort); txt.appendChild(d.createElement('br'));
    txt.appendChild(d.createTextNode(ios ? 'Touche Partager \u2191 puis \u00ab Sur l\u2019\u00e9cran d\u2019accueil \u00bb.'
                                         : 'Ouvre tes \u00e9coutes en un geste, en plein \u00e9cran.'));
    var bts = d.createElement('div'); bts.className = 'mc-app-invite-bts';
    var non = d.createElement('button'); non.type = 'button'; non.className = 'mc-app-non'; non.textContent = 'Pas maintenant';
    non.addEventListener('click', function () { var e = etat(); e.refus = Date.now(); garder(e); fermer(); ga('app_invite_refus', { plateforme: ios ? 'ios' : 'android' }); });
    bts.appendChild(non);
    if (!ios) {
      var oui = d.createElement('button'); oui.type = 'button'; oui.className = 'mc-app-oui'; oui.textContent = 'Installer';
      oui.addEventListener('click', function () {
        if (!invite) { fermer(); return; }
        invite.prompt();
        invite.userChoice.then(function (r) { ga('app_installer_clic', { resultat: r && r.outcome }); }, function () {});
        invite = null; fermer();
      });
      bts.appendChild(oui);
    }
    bloc.appendChild(img); bloc.appendChild(txt); bloc.appendChild(bts);
    d.body.appendChild(bloc);
    ga('app_invite', { plateforme: ios ? 'ios' : 'android' });
  }

  // Écoute cumulée : le lecteur audio du site (les vidéos YouTube ne comptent pas).
  var dernier = {};
  d.addEventListener('timeupdate', function (ev) {
    var a = ev.target;
    if (!a || a.tagName !== 'AUDIO' || a.paused) return;
    var t = a.currentTime, p = dernier[a.src];
    dernier[a.src] = t;
    if (p == null || t <= p || t - p > 5) return;           // saut ou retour en arrière
    var e = etat(); e.ecoute = Math.min((e.ecoute || 0) + (t - p), 36000); garder(e);
    if (e.ecoute >= SEUIL) verifier();
  }, true);
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', function () { setTimeout(verifier, 1500); });
  else setTimeout(verifier, 1500);
})();

