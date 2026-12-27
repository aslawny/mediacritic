/* App mobile, étape 2a (07/12/2026, skill mediacritic-mobile) : vue recherche.
 * Ordinateur (10/12/2026) : la même vue, en fenêtre centrée au-dessus de la
 * page, ouverte par la loupe, le champ de l'accueil, « / », Ctrl+K ou
 * simplement en tapant (hors champ de saisie) ; flèches
 * ↑ ↓ + Entrée, Échap ferme ; « Voir tous les résultats » mène à l'annuaire.
 * Classement : assets/moteur-recherche.js (commun à l'accueil et à l'annuaire).
 * Chargé par console.js. Toucher la loupe, le champ de recherche de l'accueil
 * ou arriver avec ?q= ouvre une vue plein écran qui ne montre QUE des
 * émissions : une ligne compacte par émission, « + » (Ma liste) et ▶ (lit
 * l'émission, jamais notre épisode par défaut). Toucher la ligne ouvre la fiche.
 *  - Le « + » est un .mc-ec-carte (géré par liste.js) ; le ▶ est posé par
 *    console.js à côté de lui (mêmes règles : barre prête, émissions muettes
 *    de data/non-lisible.json sans ▶) et lu par barre.js.
 *  - Même recherche que l'accueil : Fuse.js, mêmes poids, catalogue complet
 *    chargé à l'ouverture de la vue seulement.
 *  - 30 résultats, puis « Plus de résultats » : jamais de chargement au
 *    défilement (décision du 28/11).
 *  - Retour du téléphone ou ← : la vue se ferme, la page reste telle quelle.
 *  - Recherches récentes : localStorage « mc-recherches-v1 » (5 au plus).
 *  - Section en cours (19/12/2026, demande de l'utilisateur) : ouverte depuis
 *    une page catégorie (<meta name="mc-section">), ou depuis l'accueil /
 *    l'annuaire avec un filtre actif, la recherche ne montre QUE cette
 *    section. Une puce « Dans : Sport », active par défaut, permet d'élargir
 *    à tout l'annuaire. Chaînes YouTube / Indépendants : puce correspondante
 *    présélectionnée. */
(function () {
  'use strict';
  if (window.MCRecherche) return;
  window.MCRecherche = true;
  var d = document, h = d.documentElement, CLE = 'mc-recherches-v1', PAS = 30;
  var mobile = window.matchMedia ? matchMedia('(max-width: 760px)') : { matches: false };
  function telephone() { return mobile.matches || h.classList.contains('mc-app'); }
  function actif() { return true; }
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  var EN = (function () {   // meme regle que lireChoix d'i18n.js : adresse, puis choix memorise
    try { var m = location.search.match(/[?&]lang=(fr|en)\b/); return (m ? m[1] : localStorage.getItem('mc-langue-site')) === 'en'; } catch (e) { return false; }
  })();
  function T(fr, en) { return EN ? en : fr; }
  function el(t, c, x) { var n = d.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; }

  /* ---------- données ---------- */
  var catalogue = null, fuse = null, chargement = null;
  function script(src, deja) {
    return new Promise(function (ok, ko) {
      if (deja()) return ok();
      var s = d.createElement('script'); s.src = src; s.onload = ok; s.onerror = ko; d.head.appendChild(s);
    });
  }
  function charger() {
    if (chargement) return chargement;
    chargement = Promise.all([
      fetch('/data/catalog.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }),
      script('/assets/vendor/fuse-7.2.0.min.js', function () { return window.Fuse; }),
      script('/assets/moteur-recherche.js', function () { return window.MCMoteur; }),
      window.MCListe && MCListe.muettes ? MCListe.muettes() : null
    ]).then(function (x) {
      catalogue = Array.isArray(x[0]) ? x[0] : [];
      fuse = MCMoteur.creer(catalogue);
    }).catch(function () { chargement = null; throw 0; });
    return chargement;
  }
  // Les plus populaires : podcasts par nombre d'avis Apple, chaînes par
  // abonnés, classés chacun dans leur type puis alternés (mêmes raisons que
  // la popularité de l'accueil : les deux signaux ne se comparent pas).
  function populaires() {
    var p = catalogue.filter(function (i) { return i.type !== 'youtube' && i.ratingCount && enSection(i); })
      .sort(function (a, b) { return b.ratingCount - a.ratingCount; }).slice(0, 4);
    var y = catalogue.filter(function (i) { return i.type === 'youtube' && i.subscribers && enSection(i); })
      .sort(function (a, b) { return b.subscribers - a.subscribers; }).slice(0, 3);
    var r = [];
    for (var k = 0; k < 4; k++) { if (p[k]) r.push(p[k]); if (y[k]) r.push(y[k]); }
    return r;
  }

  // Toute la section : podcasts par avis Apple et chaînes par abonnés,
  // alternés comme ci-dessus, puis le reste par ordre alphabétique.
  function toutLaSection(f) {
    var l = catalogue.filter(function (i) { return enSection(i) && f(i); });
    var p = l.filter(function (i) { return i.type !== 'youtube' && i.ratingCount; })
      .sort(function (a, b) { return b.ratingCount - a.ratingCount; });
    var y = l.filter(function (i) { return i.type === 'youtube' && i.subscribers; })
      .sort(function (a, b) { return b.subscribers - a.subscribers; });
    var reste = l.filter(function (i) { return i.type === 'youtube' ? !i.subscribers : !i.ratingCount; })
      .sort(function (a, b) { return (a.title || '').localeCompare(b.title || ''); });
    var r = [];
    for (var k = 0; k < Math.max(p.length, y.length); k++) { if (p[k]) r.push(p[k]); if (y[k]) r.push(y[k]); }
    return r.concat(reste);
  }

  /* ---------- recherches récentes ---------- */
  function recentes() {
    try { var l = JSON.parse(localStorage.getItem(CLE) || '[]'); return Array.isArray(l) ? l.filter(function (x) { return typeof x === 'string'; }).slice(0, 5) : []; }
    catch (e) { return []; }
  }
  function memoriser(q) {
    q = (q || '').trim(); if (q.length < 2) return;
    var l = recentes().filter(function (x) { return x.toLowerCase() !== q.toLowerCase(); });
    l.unshift(q.slice(0, 60));
    try { localStorage.setItem(CLE, JSON.stringify(l.slice(0, 5))); } catch (e) {}
  }

  /* ---------- affichage ---------- */
  var FILTRES = [
    ['tous', T('Tous', 'All'), function () { return true; }],
    ['pod', T('Podcasts', 'Podcasts'), function (i) { return i.type !== 'youtube'; }],
    ['yt', 'YouTube', function (i) { return i.type === 'youtube'; }],
    ['mc', T('Notés MC', 'Rated by MC'), function (i) { return i.mcNote != null; }],
    ['indep', T('Indés', 'Indie'), function (i) { return !!i.independant; }]
  ];
  /* ---------- section en cours ---------- */
  function testCle(k) {
    if (k === 'mc') return function (i) { return i.mcNote != null; };
    if (k === 'indep') return function (i) { return !!i.independant; };
    if (k === 'twitch') return function (i) { return !!i.twitch; };
    if (k === 'desirs' || k === '@desirs') return function (i) { return !!i.desirs; };
    if (k.indexOf('type:') === 0) { var t = k.slice(5); return function (i) { return t === 'youtube' ? i.type === 'youtube' : i.type !== 'youtube'; }; }
    return function (i) { return (i.categories || []).indexOf(k) >= 0; };
  }
  function contexte() {
    var m = d.querySelector('meta[name="mc-section"]');
    if (m && m.content) {
      var ks = m.content.split(',').filter(Boolean), tests = ks.map(testCle);
      return { nom: m.getAttribute('data-nom') || '', cle: ks.length === 1 && ks[0][0] !== '@' ? ks[0] : null, cles: ks,
               test: function (i) { return tests.some(function (f) { return f(i); }); } };
    }
    var ct = d.getElementById('filters-container');
    if (!ct) return null;
    var bs = [].slice.call(ct.querySelectorAll('.filter-btn.active[data-cat]')).filter(function (b) { return b.dataset.cat !== 'all'; });
    if (!bs.length) return null;
    var noms = bs.map(function (b) { return (b.textContent || b.dataset.cat).trim(); });
    var ft = bs.map(function (b) { return testCle(b.dataset.cat); });
    return { nom: noms.slice(0, 2).join(', ') + (noms.length > 2 ? ' +' + (noms.length - 2) : ''),
             cle: bs.length === 1 ? bs[0].dataset.cat : null, cles: bs.map(function (b) { return b.dataset.cat; }),
             test: function (i) { return ft.some(function (f) { return f(i); }); } };
  }
  var section = null, dansSection = false;
  function enSection(i) { return !dansSection || !section || section.test(i); }
  // Descriptions complètes de la section (data/desc/<clé>.json, écrit par
  // generate_fiches.py) : la recherche dans une section lit tout le texte,
  // pas seulement les 80 caractères du catalogue (20/12/2026). Indépendants,
  // Twitch et les types n'ont pas de fichier : recherche habituelle.
  var descCharge = {}, descPret = false;
  function chargerDesc() {
    if (!section || !fuse || !fuse.completer) return null;
    var ks = (section.cles || []).map(function (k) { return k === '@desirs' ? 'desirs' : k; })
      .filter(function (k) { return k && k !== 'indep' && k !== 'twitch' && k !== 'all' && k.indexOf('type:') !== 0; })
      .map(MCMoteur.fichierDesc).filter(function (k) { return k && !descCharge[k]; });
    if (!ks.length) { descPret = true; return null; }
    return Promise.all(ks.map(function (k) {
      descCharge[k] = 1;
      return fetch('/data/desc/' + k + '.json').then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (t) { fuse.completer(t); }, function () { descCharge[k] = 0; });
    })).then(function () { descPret = true; });
  }

  var fond, vue, champ, puces, puceSec, corps, filtre = 'tous', resultats = [], montres = 0, ouvert = false, pousse = false, minuterie;

  function nombre(n) { return String(n).replace('.', ','); }
  function abonnes(n) {
    if (n >= 1e6) return nombre(Math.round(n / 1e5) / 10) + ' M ' + T('abonnés', 'subscribers');
    if (n >= 1e3) return nombre(Math.round(n / 100) / 10) + ' k ' + T('abonnés', 'subscribers');
    return n + ' ' + T('abonnés', 'subscribers');
  }
  // Vignette réduite (~100 px) : mêmes hôtes que mcVignette() de l'accueil.
  function petite(u) {
    u = String(u || '');
    if (/^https:\/\/is\d-ssl\.mzstatic\.com\//.test(u)) return u.replace(/\/(\d{2,4})x\1(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$/, '/100x100$2.webp');
    if (/^https:\/\/yt3\.(googleusercontent|ggpht)\.com\//.test(u)) return u.replace(/=s\d{2,4}(-.*?)?$/, '=s88$1');
    return u;
  }
  function ligne(i) {
    var li = el('li', 'rq-li');
    var a = el('a', 'rq-l'); a.href = '/fiches/' + i.slug + '.html';
    var im = el('img', 'rq-img'); im.alt = ''; im.width = 44; im.height = 44; im.loading = 'lazy'; im.decoding = 'async';
    var src = petite(i.image);
    if (src) {
      im.src = src;
      if (src !== i.image) { im.setAttribute('data-o', i.image); im.onerror = function () { this.onerror = null; this.src = this.getAttribute('data-o'); }; }
      if (/\/\/yt3\./.test(src)) im.referrerPolicy = 'no-referrer';
    }
    var tx = el('span', 'rq-tx');
    tx.appendChild(el('span', 'rq-t1', i.title || i.slug));
    var t2 = el('span', 'rq-t2');
    t2.appendChild(d.createTextNode(i.type === 'youtube' ? 'YouTube' : 'Podcast'));
    if (i.author && i.author !== i.title) t2.appendChild(d.createTextNode(' · ' + i.author));
    var note = null;
    if (i.mcNote != null) { note = el('span', 'rq-mc', 'MC ' + nombre(i.mcNote)); }
    else if (i.type === 'youtube' && i.subscribers) note = d.createTextNode(' · ' + abonnes(i.subscribers));
    else if (i.rating) note = d.createTextNode(' · ★ ' + nombre(i.rating));
    if (note) { if (note.nodeType === 1) t2.appendChild(d.createTextNode(' · ')); t2.appendChild(note); }
    tx.appendChild(t2);
    a.appendChild(im); a.appendChild(tx); li.appendChild(a);
    // « + » de liste.js ; console.js lui adjoint le ▶ (ou pas, émission muette).
    // Émission sans rien à écouter : ni + ni ▶ (09/12/2026).
    if (window.MCListe && MCListe.muette && MCListe.muette(i.slug)) return li;
    var b = el('button', 'mc-ec-carte rq-plus', '+'); b.type = 'button';
    b.setAttribute('data-mc-fiche', i.slug);
    b.setAttribute('aria-label', 'Ajouter le dernier épisode de ' + (i.title || i.slug) + ' à ma liste d\'écoute');
    b.title = T('Ajouter à Ma liste', 'Add to my list');
    li.appendChild(b);
    return li;
  }
  // ✓ durable : émissions déjà dans la liste active (« mc-liste-v1 », lu seulement).
  function dansListe() {
    var l = null, r = {};
    try { l = JSON.parse(localStorage.getItem('mc-liste-v1') || 'null'); } catch (e) {}
    if (!l) return r;
    var items = Array.isArray(l.listes) ? ((l.listes.filter(function (x) { return x.id === l.active; })[0] || l.listes[0] || {}).items || []) : (l.items || []);
    items.forEach(function (it) { var m = /\/fiches\/([a-z0-9-]+)\.html/.exec((it && it.lien) || ''); if (m) r[m[1]] = 1; });
    return r;
  }
  function coches() {
    if (!corps) return;
    var l = dansListe();
    corps.querySelectorAll('.rq-plus').forEach(function (b) {
      if (b.getAttribute('aria-busy') === 'true') return;
      var oui = !!l[b.getAttribute('data-mc-fiche')];
      b.textContent = oui ? '✓' : '+'; b.classList.toggle('rq-deja', oui);
    });
  }
  function intertitre(titre) { var p = el('p', 'rq-lbl', titre); corps.appendChild(p); }
  function accueilVue() {
    corps.textContent = '';
    var r = champ.value.trim() ? [] : recentes();
    if (r.length) {
      var tete = el('div', 'rq-lbl-ligne'); tete.appendChild(el('p', 'rq-lbl', T('Recherches récentes', 'Recent searches')));
      var eff = el('button', 'rq-effacer', T('Effacer', 'Clear')); eff.type = 'button';
      eff.addEventListener('click', function () { try { localStorage.removeItem(CLE); } catch (e) {} accueilVue(); champ.focus(); });
      tete.appendChild(eff); corps.appendChild(tete);
      var ul = el('ul', 'rq-recentes');
      r.forEach(function (q) {
        var li = el('li'), bt = el('button', 'rq-recente', q); bt.type = 'button';
        bt.addEventListener('click', function () { champ.value = q; chercher(); });
        li.appendChild(bt); ul.appendChild(li);
      });
      corps.appendChild(ul);
    }
    if (!catalogue) { corps.appendChild(el('p', 'rq-info', T('Chargement de l\'annuaire…', 'Loading the directory…'))); return; }
    // Dans une section, sans mot tapé : toute la section, par popularité,
    // 30 par 30 (20/12/2026). La vitrine de 4 titres laissait croire que la
    // section n'avait que 4 contenus.
    // Une puce de filtre (YouTube, Podcasts…) ou une seule lettre tapée
    // s'appliquent aussi sans recherche (20/12/2026) : avant, il fallait deux
    // lettres pour que la liste en tienne compte.
    var fx = FILTRES.filter(function (x) { return x[0] === filtre; })[0];
    var lettre = champ.value.trim().length === 1 ? MCMoteur.norm(champ.value) : '';
    if ((dansSection && section) || filtre !== 'tous' || lettre) {
      var f = fx[2];
      if (lettre) {
        var f0 = f;
        f = function (i) {
          var t = MCMoteur.norm(i.title).replace(/^(?:les|le|la|l|the) /, '');
          return f0(i) && t.charAt(0) === lettre;
        };
      }
      resultats = toutLaSection(f);
      var nomL = dansSection && section ? section.nom + (filtre !== 'tous' ? ' · ' + fx[1] : '') : (filtre !== 'tous' ? fx[1] : T('Tout l\'annuaire', 'Whole directory'));
      intertitre(nomL + (lettre ? ' · « ' + lettre.toUpperCase() + ' »' : '') + ' · ' + resultats.length + ' ' + (resultats.length > 1 ? T('contenus', 'shows') : T('contenu', 'show')));
      if (!resultats.length) { corps.appendChild(el('p', 'rq-info', T('Aucune émission avec ce filtre.', 'No show with this filter.'))); return; }
      var ul3 = el('ul', 'rq-liste'); corps.appendChild(ul3);
      montres = 0; plus(ul3); coches();
      return;
    }
    intertitre(T('Les plus populaires', 'Most popular'));
    var ul2 = el('ul', 'rq-liste'); populaires().forEach(function (i) { ul2.appendChild(ligne(i)); }); corps.appendChild(ul2);
    coches();
  }
  function majPuces() {
    puceSec.hidden = !section;
    if (section) {
      puceSec.setAttribute('aria-pressed', dansSection ? 'true' : 'false');
      puceSec.textContent = T('Dans : ', 'In: ') + section.nom + (dansSection && champ.value.trim().length >= 2 && catalogue ? ' · ' + resultats.length : '');
    }
    puces.querySelectorAll('button[data-f]').forEach(function (b) {
      var k = b.getAttribute('data-f'), on = k === filtre;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      var f = FILTRES.filter(function (x) { return x[0] === k; })[0];
      b.textContent = f[1] + (on && champ.value.trim().length >= 2 && catalogue ? ' · ' + resultats.length : '');
    });
  }
  function afficher() {
    corps.textContent = '';
    if (!resultats.length) {
      corps.appendChild(el('p', 'rq-info', T('Aucune émission trouvée. Essaie un autre mot ou un autre filtre.', 'No show found. Try another word or filter.')));
      if (dansSection && section) {
        var el2 = el('button', 'rq-plus-res', T('Chercher dans tout l\'annuaire', 'Search the whole directory')); el2.type = 'button';
        el2.addEventListener('click', function () { dansSection = false; chercher(); });
        corps.appendChild(el2);
      }
      return;
    }
    var ul = el('ul', 'rq-liste'); corps.appendChild(ul);
    montres = 0; plus(ul);
  }
  function plus(ul) {
    var fin = Math.min(resultats.length, montres + PAS);
    for (var k = montres; k < fin; k++) ul.appendChild(ligne(resultats[k]));
    montres = fin;
    var ancien = corps.querySelector('.rq-plus-res'); if (ancien) ancien.remove();
    if (montres < resultats.length) {
      var b = el('button', 'rq-plus-res', T('Plus de résultats', 'More results') + ' (' + (resultats.length - montres) + ')'); b.type = 'button';
      b.addEventListener('click', function () { plus(ul); coches(); });
      corps.appendChild(b);
    }
  }
  // Ordinateur : lien vers l'annuaire, qui garde filtres et tris.
  function tous(q) {
    if (telephone() || !resultats.length) return;
    var a = el('a', 'rq-tous', T('Voir tous les résultats dans l\'annuaire', 'See all results in the directory') + ' →');
    a.href = '/catalogue.html?q=' + encodeURIComponent(q) + (dansSection && section && section.cle ? '&cat=' + encodeURIComponent(section.cle) : '');
    a.addEventListener('click', function () { memoriser(q); });
    corps.appendChild(a);
  }
  // Flèches ↑ ↓ : parcourent les résultats (ou les recherches récentes).
  var actifK = -1;
  function cibles() { return corps ? [].slice.call(corps.querySelectorAll('a.rq-l, .rq-recente, a.rq-tous')) : []; }
  function surligner(k) {
    var c = cibles(); if (!c.length) { actifK = -1; return; }
    actifK = (k + c.length) % c.length;
    c.forEach(function (x, j) { x.classList.toggle('rq-actif', j === actifK); });
    c[actifK].scrollIntoView({ block: 'nearest' });
  }
  // Les émissions trouvées plus loin dans les descriptions arrivent après coup,
  // en fin de liste : on ne réaffiche que si elles ajoutent quelque chose.
  function completerListe(q) {
    var avant = resultats.length, k = actifK, haut = corps.scrollTop, vus = montres;
    var f = FILTRES.filter(function (x) { return x[0] === filtre; })[0][2];
    var r = fuse.chercher(q, { complet: dansSection && !!section, large: true }).filter(function (i) { return f(i) && enSection(i); });
    if (r.length === avant) return;
    resultats = r; majPuces(); afficher();
    var ul = corps.querySelector('.rq-liste');
    while (ul && montres < vus && montres < resultats.length) plus(ul);
    coches(); tous(q);
    corps.scrollTop = haut; if (k >= 0) surligner(k);
  }
  function chercher() {
    actifK = -1;
    var q = champ.value.trim();
    vue.classList.toggle('rq-saisie', !!champ.value);
    if (q.length < 2) { resultats = []; majPuces(); accueilVue(); return; }
    if (!fuse) { corps.textContent = ''; corps.appendChild(el('p', 'rq-info', T('Chargement de l\'annuaire…', 'Loading the directory…'))); return; }
    var f = FILTRES.filter(function (x) { return x[0] === filtre; })[0][2];
    var avecDesc = dansSection && !!section;
    if (avecDesc && !descPret) { var att = chargerDesc(); if (att) att.then(function () { if (champ.value.trim() === q) chercher(); }); }
    // Tout l'annuaire : index des mots des descriptions (21/12/2026), chargé par petits fichiers.
    var am = MCMoteur.chargerMots ? MCMoteur.chargerMots(q) : null;
    if (am) am.then(function (ok) { if (ok && champ.value.trim() === q) completerListe(q); });
    resultats = fuse.chercher(q, { complet: avecDesc, large: true }).filter(function (i) { return f(i) && enSection(i); });
    majPuces(); afficher(); coches();
    tous(q);
  }

  function construire() {
    vue = el('div', 'rq'); vue.hidden = true;
    vue.setAttribute('role', 'dialog'); vue.setAttribute('aria-modal', 'true');
    vue.setAttribute('aria-label', T('Rechercher une émission', 'Search for a show'));
    var haut = el('div', 'rq-haut');
    var ret = el('button', 'rq-retour'); ret.type = 'button'; ret.setAttribute('aria-label', T('Fermer la recherche', 'Close search'));
    ret.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    ret.addEventListener('click', fermer);
    var zone = el('label', 'rq-champ');
    zone.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/><path d="m20 20-3.5-3.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    champ = el('input'); champ.type = 'search'; champ.enterKeyHint = 'search'; champ.autocomplete = 'off';
    champ.placeholder = T('Podcast, chaîne, animateur…', 'Podcast, channel, host…');
    champ.setAttribute('aria-label', T('Rechercher dans l\'annuaire', 'Search the directory'));
    zone.appendChild(champ);
    var vider = el('button', 'rq-vider'); vider.type = 'button'; vider.setAttribute('aria-label', T('Effacer la recherche', 'Clear search')); vider.textContent = '✕';
    vider.addEventListener('click', function () { champ.value = ''; chercher(); champ.focus(); });
    zone.appendChild(vider);
    haut.appendChild(ret); haut.appendChild(zone);
    puces = el('div', 'rq-puces'); puces.setAttribute('role', 'group'); puces.setAttribute('aria-label', T('Filtrer', 'Filter'));
    puceSec = el('button', 'rq-puce rq-sec'); puceSec.type = 'button'; puceSec.hidden = true;
    puceSec.addEventListener('click', function () { dansSection = !dansSection; chercher(); });
    puces.appendChild(puceSec);
    FILTRES.forEach(function (f) {
      var b = el('button', 'rq-puce', f[1]); b.type = 'button'; b.setAttribute('data-f', f[0]);
      b.addEventListener('click', function () { filtre = f[0]; chercher(); });
      puces.appendChild(b);
    });
    corps = el('div', 'rq-corps'); corps.setAttribute('aria-live', 'polite');
    vue.appendChild(haut); vue.appendChild(puces); vue.appendChild(corps);
    // Ordinateur : voile derrière la fenêtre, un clic dessus la ferme.
    fond = el('div', 'rq-fond'); fond.hidden = true; fond.addEventListener('click', fermer);
    d.body.appendChild(fond); d.body.appendChild(vue);
    champ.addEventListener('input', function () { clearTimeout(minuterie); minuterie = setTimeout(chercher, 120); });
    champ.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); surligner(actifK + (e.key === 'ArrowDown' ? 1 : -1)); }
      else if (e.key === 'Enter') {
        e.preventDefault(); memoriser(champ.value);
        var c = cibles()[actifK];
        if (!c && !telephone() && resultats.length) c = corps.querySelector('a.rq-l');
        if (c) c.click(); else champ.blur();
      }
      else if (e.key === 'Escape') fermer();
    });
    // Mesure + recherche gardée en mémoire dès qu'on agit sur un résultat.
    // Sur window, en capture : liste.js et barre.js arrêtent le clic sur document.
    window.addEventListener('click', function (e) {
      if (!ouvert || !e.target.closest || !vue.contains(e.target)) return;
      var q = champ.value.trim();
      if (e.target.closest('.cs-lire')) { memoriser(q); ga('recherche_ecoute', { requete: q.slice(0, 60) }); }
      else if (e.target.closest('.mc-ec-carte')) { memoriser(q); ga('recherche_ajout', { requete: q.slice(0, 60) }); setTimeout(coches, 2700); }
      else if (e.target.closest('a.rq-l')) memoriser(q);
    }, true);
  }

  // Clavier ouvert : la barre de lecture et la navigation du bas se cachent.
  function clavier() {
    var vv = window.visualViewport;
    h.classList.toggle('rq-clavier', !!(ouvert && vv && window.innerHeight - vv.height > 150));
  }
  if (window.visualViewport) visualViewport.addEventListener('resize', clavier);

  function ouvrir(q, depuis) {
    if (!vue) construire();
    if (!ouvert) {
      section = contexte(); dansSection = !!section; descPret = false;
      if (/\/chaines-youtube\.html$/.test(location.pathname)) filtre = 'yt';
      else if (/\/podcasts-independants\.html$/.test(location.pathname)) filtre = 'indep';
      ouvert = true; vue.hidden = false; fond.hidden = false; h.classList.add('rq-ouvert');
      try { history.pushState({ rq: 1 }, ''); pousse = true; } catch (e) { pousse = false; }
      ga(telephone() ? 'recherche_mobile' : 'recherche_ordi', { depuis: depuis || 'loupe' });
    }
    if (q != null) champ.value = q;
    champ.focus({ preventScroll: true });
    chercher();
    charger().then(function () { if (ouvert) chercher(); },
      function () { if (ouvert) { corps.textContent = ''; corps.appendChild(el('p', 'rq-info', T('Impossible de charger l\'annuaire. Vérifie ta connexion et réessaie.', 'Could not load the directory. Check your connection and try again.'))); } });
  }
  function cacher() {
    if (!ouvert) return;
    ouvert = false; vue.hidden = true; fond.hidden = true; h.classList.remove('rq-ouvert', 'rq-clavier');
    if (champ) champ.blur();
  }
  function fermer() { if (pousse) { pousse = false; history.back(); } else cacher(); }
  window.addEventListener('popstate', function () { if (ouvert) { pousse = false; cacher(); } });

  /* ---------- déclencheurs ---------- */
  // Loupe de l'en-tête (toutes les pages) : avant console.js, qui ferait défiler.
  window.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('.mch-actions a.mch-ic');
    if (!a || !actif() || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); e.stopPropagation();
    ouvrir(null, 'loupe');
  }, true);
  // Champ de recherche de la page (accueil, annuaire) et mini-champ de l'en-tête.
  d.addEventListener('focusin', function (e) {
    var t = e.target;
    if (ouvert || !t || !t.matches || !t.matches(telephone() ? '#search-input, .cs-mini input'
      : '.cs-accueil #search-input, .cs-mini input')) return;
    var v = t.value; t.blur();
    ouvrir(v || null, 'champ');
  });
  // Lien partagé : /?q=… ouvre la vue préremplie (accueil).
  function auDemarrage() {
    var m = /[?&]q=([^&#]*)/.exec(location.search);
    if (!m || !d.getElementById('search-input') || (!telephone() && !h.classList.contains('cs-accueil'))) return;
    var q = ''; try { q = decodeURIComponent(m[1].replace(/\+/g, ' ')); } catch (e) { q = m[1]; }
    if (q.trim()) ouvrir(q, 'lien');
  }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', auDemarrage); else auDemarrage();
  // « / » ou Ctrl+K (⌘K) : ouvre la recherche depuis n'importe quelle page,
  // sauf pendant une saisie.
  d.addEventListener('keydown', function (e) {
    var t = e.target, saisie = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
    if (ouvert) { if (e.key === 'Escape') fermer(); else if (!saisie && frappe(e)) champ.focus({ preventScroll: true }); return; }
    if ((e.key === '/' && !saisie && !e.ctrlKey && !e.metaKey && !e.altKey) ||
        ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === 'k' || e.key === 'K'))) {
      e.preventDefault(); ouvrir(saisie && t.value ? t.value : null, 'clavier');
      return;
    }
    // Taper une lettre ou un chiffre sans rien viser = chercher (16/12/2026).
    // Le champ prend le focus pendant l'appui : le navigateur y écrit lui-même
    // le caractère, accents compris.
    if (saisie || !frappe(e) || occupe()) return;
    var page = d.getElementById('search-input');
    if (page && !telephone() && !h.classList.contains('cs-accueil')) {   // annuaire : son champ, avec ses filtres
      page.scrollIntoView({ block: 'center', behavior: 'instant' }); page.focus({ preventScroll: true }); page.select();
    } else ouvrir('', 'frappe');
  });
  function frappe(e) {
    return !e.defaultPrevented && !e.ctrlKey && !e.metaKey && !e.altKey && !e.repeat &&
      (e.key === 'Dead' || /^[\p{L}\p{N}]$/u.test(e.key));
  }
  // Une vraie fenêtre (le bandeau cookies et l'invitation n'en sont pas) est ouverte, ou la page a son propre jeu de saisie (Mystère).
  function occupe() {
    return !!d.getElementById('mys-form') || [].some.call(d.querySelectorAll('[aria-modal="true"],dialog[open]'),
      function (x) { return x !== vue && x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden'; });
  }
})();
