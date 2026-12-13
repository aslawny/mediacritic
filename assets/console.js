/* Style « Console » — disposition (lot 1 de la refonte, 29/11/2026). APERÇU.
 * Chargé par l'interrupteur de assets/liste.js, seulement avec ?apparence=console.
 * Ne fait que DÉPLACER des éléments existants à l'affichage : le HTML publié
 * (écrit par les robots) ne change pas, aucun identifiant ni texte n'est touché.
 *  1. Partout : le « + » des vignettes passe sous l'image, en bas à droite de la carte.
 *  2. Accueil : rangée 1 = titre + chiffres | podcast du jour (+ L'Oreille) ;
 *     rangée 2 = notre podcast en bandeau ; puis la recherche pleine largeur.
 *     La recherche monte dans l'en-tête quand elle sort de l'écran.
 *     Mobile : podcast du jour et notre podcast après la 1re rangée de vignettes. */
(function () {
  if (window.MCConsole || !document.documentElement.classList.contains('mc-console')) return;
  window.MCConsole = true;
  var d = document;

  function el(cls) { var e = d.createElement('div'); e.className = cls; return e; }

  /* 1. « + » sous l'image */
  // ▶ jumeau du « + » (lot 2) : même cible, lu par assets/barre.js.
  // Émissions sans rien à écouter (data/non-lisible.json, écrit par
  // generate_fiches.py) : pas de ▶. Index absent ou illisible : ▶ partout,
  // et la barre retire le bouton au clic si rien n'est lisible.
  var MUETTES = {}, PRET = false;
  function muette(slug) { return !!slug && MUETTES.hasOwnProperty(slug); }
  function lire(b) {
    if (!PRET || !window.MCBarre || !MCBarre.dispo()) return;   // index des muettes pas encore lu
    if (muette(b.getAttribute('data-mc-fiche'))) return;
    if (b.previousElementSibling && b.previousElementSibling.classList.contains('cs-lire')) return;
    if (b.parentElement && b.parentElement.classList.contains('cs-duo')) return;
    var p = d.createElement('button'); p.type = 'button'; p.className = 'cs-lire'; p.textContent = '▶';
    ['data-mc-fiche', 'data-mc-critique'].forEach(function (k) { if (b.hasAttribute(k)) p.setAttribute(k, b.getAttribute(k)); });
    var lab = (b.getAttribute('aria-label') || '').replace(/^Ajouter (le dernier épisode de |notre critique de )/, '').replace(/ à ma liste d'écoute$/, '');
    // ▶ lit toujours l'émission, carte de critique comprise (05/12/2026).
    p.setAttribute('aria-label', 'Écouter ' + (lab || 'ce contenu'));
    p.title = 'Écouter maintenant';
    if (b.classList.contains('mc-ec-carte-ligne')) {
      // Ligne de classement : ▶ et + groupés (empilés sur téléphone).
      p.classList.add('cs-lire-ligne');
      var duo = d.createElement('span'); duo.className = 'cs-duo';
      b.before(duo); duo.appendChild(p); duo.appendChild(b);
      // Podium du palmarès : la paire allait occuper une case de la grille,
      // entre les cartes (30/11). On la range DANS la carte, sous le verdict.
      var carte = duo.previousElementSibling;
      if (carte && carte.matches('a.podium-card')) { carte.appendChild(duo); duo.classList.add('cs-duo-podium'); }
      return;
    }
    b.before(p);
  }
  function deplacer(b) {
    lire(b);
    if (b.classList.contains('mc-ec-carte-ligne')) return;
    var a = b.parentElement && b.parentElement.closest('a');
    if (!a || (b.parentElement === a && a.classList.contains('cs-plus-bas'))) return;
    a.classList.add('cs-plus-bas');
    var p = b.previousElementSibling && b.previousElementSibling.classList.contains('cs-lire') ? b.previousElementSibling : null;
    if (p) a.appendChild(p);
    a.appendChild(b);
  }
  // En-tête de fiche et de page critique (05/12/2026) : « ▶ L'émission » lit
  // le dernier épisode de l'émission analysée ; « ▶ Notre critique » notre
  // épisode, quand il existe. Les deux côte à côte. Sur les fiches, le ▶ écrit
  // dans la page par generate_fiches.py est repris et renommé.
  function enTete() {
    if (!window.MCBarre || !MCBarre.dispo()) return;
    var m = /\/(fiches|episodes)\/([a-z0-9][a-z0-9-]*)\.html$/.exec(location.pathname);
    var h = d.querySelector(m && m[1] === 'fiches' ? '.fiche-header' : '.ep-header');
    if (!m || !h || h.querySelector('.cs-lire-tetes')) return;
    var deja = h.querySelector('.cs-lire-tete');
    var img = h.querySelector('.fiche-cover, .ep-cover-lg'), col = img && img.nextElementSibling;
    var duo = d.createElement('span'); duo.className = 'cs-lire-tetes';
    function bouton(p, txt, attrs, titre) {
      p = p || d.createElement('button');
      p.type = 'button'; p.className = 'cs-lire cs-lire-tete'; p.textContent = txt;
      Object.keys(attrs).forEach(function (k) { p.setAttribute(k, attrs[k]); });
      p.title = titre; p.setAttribute('aria-label', titre);
      duo.appendChild(p);
    }
    function poser(slug, page) {
      if (h.querySelector('.cs-lire-tetes')) return;
      if (deja) deja.before(duo); else if (col) col.appendChild(duo); else h.appendChild(duo);
      if (deja || (slug && !muette(slug))) bouton(deja, '▶ L\'émission', { 'data-mc-fiche': slug || deja.getAttribute('data-mc-fiche') }, 'Écouter le dernier épisode de l\'émission');
      if (page) {
        bouton(null, '▶ Notre critique', { 'data-mc-critique': page, 'data-mc-notre': '' }, 'Écouter notre critique (MediaCritic)');
        sansDoublon(page);
      }
      if (!duo.children.length) duo.remove();
    }
    // « ▶ Notre critique » de l'en-tête suffit (utilisateur, 05/12/2026) : le ▶
    // du bloc de la critique (même épisode, même identifiant) est masqué ;
    // son « + Ma liste » reste. Rien ne change ailleurs : seuls les boutons
    // qui lisent NOTRE épisode sont visés, jamais ceux de l'émission.
    function sansDoublon(page) {
      if (!h.closest || !d.documentElement.classList.contains('mc-console') || !window.MCListe) return;
      MCListe.resoudre(null, page, true).then(function (it) {
        if (!it || !it.id) return;
        d.querySelectorAll('.mc-ec-play[data-mc-ec]').forEach(function (b) {
          if (b.getAttribute('data-mc-ec') === it.id) b.classList.add('cs-doublon');
        });
      }).catch(function () {});
    }
    var L = window.MCListe;
    if (!L || !L.chargerCritiques) { if (m[1] === 'fiches') poser(m[2], null); else poser(null, m[2] + '.html'); return; }
    L.chargerCritiques().then(function () {
      if (m[1] === 'fiches') poser(m[2], L.pageCritique(m[2]));
      else poser(L.slugCritique(m[2] + '.html'), m[2] + '.html');
    });
  }
  function plusSousImage() {
    d.querySelectorAll('.mc-ec-carte').forEach(deplacer);
    new MutationObserver(function (ms) {
      ms.forEach(function (m) {
        m.addedNodes.forEach(function (n) {
          if (n.nodeType !== 1) return;
          if (n.classList.contains('mc-ec-carte')) deplacer(n);
          else n.querySelectorAll('.mc-ec-carte').forEach(deplacer);
        });
      });
    }).observe(d.body, { childList: true, subtree: true });
  }

  /* 2. Accueil : la disposition elle-même (blocs du haut, place sur mobile) est
   * posée avant l'affichage par le script « mc-disposition » de index.html. */
  function accueil() {
    var haut = d.querySelector('.cs-haut'), jour = d.querySelector('.cs-cote .mcj-zone'),
        grande = d.getElementById('search-input');
    if (!haut || !jour || !grande) return;
    // Podcast du jour révélé : il reste à droite du bloc titre (décision du
    // 30/11) ; « Pourquoi ce choix » se replie et s'ouvre au clic, sinon le
    // bloc montait à ~900 px et étirait le bloc titre.
    var raisons = jour.querySelector('.mcj-raisons'), rt = raisons && raisons.querySelector('.mcj-raisons-t');
    if (raisons && rt && !raisons.querySelector('.cs-raisons-btn')) {
      var bt = d.createElement('button'); bt.type = 'button'; bt.className = 'cs-raisons-btn';
      bt.setAttribute('aria-expanded', 'false');
      while (rt.firstChild) bt.appendChild(rt.firstChild);
      rt.appendChild(bt);
      bt.addEventListener('click', function () {
        var o = raisons.classList.toggle('cs-raisons-ouvertes');
        bt.setAttribute('aria-expanded', o ? 'true' : 'false');
        haut.classList.toggle('cs-raisons-vues', o);   // le bloc titre garde sa hauteur
      });
    }

    // Recherche dans l'en-tête : même texte que la grande, qui reste la seule à chercher.
    var brand = d.querySelector('.mch-brand');
    if (!brand) return;
    var mini = d.createElement('label'); mini.className = 'cs-mini';
    var ico = d.createElement('span'); ico.setAttribute('aria-hidden', 'true'); ico.textContent = '⌕';
    var petite = d.createElement('input'); petite.type = 'search'; petite.placeholder = grande.placeholder || '';
    petite.setAttribute('aria-label', grande.getAttribute('aria-label') || 'Rechercher dans l\'annuaire');
    mini.appendChild(ico); mini.appendChild(petite); brand.after(mini);
    grande.addEventListener('input', function () { if (petite.value !== grande.value) petite.value = grande.value; });
    petite.addEventListener('input', function () {
      grande.value = petite.value;
      grande.dispatchEvent(new Event('input', { bubbles: true }));
    });
    var zone = grande.closest('.search-wrap') || grande;
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (e) {
        var sortie = !e[0].isIntersecting && e[0].boundingClientRect.top < 0;
        d.documentElement.classList.toggle('cs-recherche-haut', sortie);
        if (!sortie && d.activeElement === petite) grande.focus();
      }, { rootMargin: '-' + ((d.querySelector('.mch') || {}).offsetHeight || 64) + 'px 0px 0px 0px' }).observe(zone);
    }
  }

  // Loupe de l'en-tête : sur une page qui a déjà un champ de recherche, on y va
  // au lieu de recharger l'annuaire.
  function loupe() {
    var a = d.querySelector('.mch-actions a.mch-ic'), champ = d.getElementById('search-input');
    if (!a || !champ) return;
    a.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); champ.scrollIntoView({ block: 'center', behavior: 'instant' }); champ.focus({ preventScroll: true });
    });
  }

  // En-tête « Tuner » (ordinateur, 13/12/2026) : l'aiguille du cadran se pose
  // sur la rubrique active et suit le survol ; « / » ouvre la recherche.
  function tuner() {
    var mq = window.matchMedia('(min-width:1040px)');
    var nav = d.getElementById('mch-menu');
    if (!nav) return;
    // Menu Partager du cadran : position fixe, calée sous le bouton (le cadran coupe ce qui dépasse).
    function placerPartage() {
      var b = nav.querySelector('#mc-partage-slot .mc-part-btn'), m = nav.querySelector('#mc-partage-slot .mc-part-menu');
      if (!b || !m || !mq.matches) return;
      var r = b.getBoundingClientRect(), l = Math.max(8, r.right - Math.max(m.offsetWidth, 200));
      m.style.setProperty('--part-haut', Math.round(r.bottom + 8) + 'px');
      m.style.setProperty('--part-gauche', Math.round(l) + 'px');
    }
    nav.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('.mc-part-btn')) setTimeout(placerPartage, 0); }, true);
    window.addEventListener('resize', placerPartage);
    window.addEventListener('scroll', placerPartage, { passive: true });
    function poser(a) {
      if (!mq.matches) return;
      var cible = a || nav.querySelector(':scope > a[aria-current="page"]');
      if (!cible) { nav.style.setProperty('--aiguille', '6px'); return; }
      var n = nav.getBoundingClientRect(), r = cible.getBoundingClientRect();
      nav.style.setProperty('--aiguille', (r.left - n.left + r.width / 2) + 'px');
      nav.classList.add('cs-cadran-pret');
    }
    [].forEach.call(nav.querySelectorAll(':scope > a'), function (a) {
      a.addEventListener('mouseenter', function () { poser(a); });
      a.addEventListener('focus', function () { poser(a); });
    });
    nav.addEventListener('mouseleave', function () { poser(); });
    window.addEventListener('resize', function () { poser(); });
    // Au chargement : l'aiguille part de la gauche et balaie jusqu'à la
    // station, les libellés grésillent le temps de l'accord.
    function balayer() {
      if (!mq.matches) return;
      nav.classList.add('cs-cadran-pret', 'cs-accord');
      setTimeout(function () { poser(); }, 60);
      setTimeout(function () { nav.classList.remove('cs-accord'); }, 1000);
    }
    if (d.fonts && d.fonts.ready) d.fonts.ready.then(balayer); else balayer();
    d.addEventListener('keydown', function (e) {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || !mq.matches) return;
      var t = e.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      var champ = d.getElementById('search-input'), lien = d.querySelector('.mch-actions a.mch-ic');
      e.preventDefault();
      if (champ) { champ.scrollIntoView({ block: 'center', behavior: 'instant' }); champ.focus({ preventScroll: true }); }
      else if (lien) location.href = lien.href;
    });
  }

  /* 3. Icônes (décision de l'utilisateur, 30/11/2026) : la Console n'affiche
   * plus les icônes décoratives. Restent : réseaux sociaux, plateformes,
   * drapeaux, logo (images/SVG, non touchés), étoiles Apple, et les commandes
   * (▶ ⏮ ⏭ ✕ ↺ ↻). Les étoiles de NOTRE note partent. Le contenu (noms
   * d'émissions, titres d'épisodes, avis, descriptions) n'est jamais modifié.
   * Seules les icônes en début ou fin de texte sont retirées. */
  var EMO = '(?:(?![©®™▶◀⏮⏭⏸✕↺↻])\\p{Extended_Pictographic}|[★☆])[\\uFE0F\\u200D\\u20E3]*';
  var RE_DEBUT = new RegExp('^(\\s*)(?:' + EMO + '\\s*)+', 'u');
  var RE_FIN = new RegExp('(?:\\s*' + EMO + ')+(\\s*)$', 'u');
  var INTACT = 'script,style,textarea,noscript,svg,' +
    '.stars,.av-note,.card-rating,' +                                   // étoiles Apple
    '.cs-barre,.cs-video,.cs-lire,.ecl-btn,.mc-ec-carte,' +              // commandes
    '.card-title,.c-title,.sim-title,.rank-title,.podium-title,.cl-titre,.top-titre,' +
    '.ep-titre,.mcj-titre,.mcj-l-quoi,.mcj-pourquoi,.av-titre,.av-texte,.ep-list,' +
    '.ep-tous-corps,.ecl-el-jouer,.fiche-header h1,.ep-header h1,.rq';      // contenu
  function epurerNoeud(n) {
    var p = n.parentElement, v = n.nodeValue;
    if (!p || !v || !/[^\s\w]/.test(v) || p.closest(INTACT)) return;
    if (p.tagName === 'P' && v.length > 120) return;                    // prose
    // Médailles du podium : elles PORTENT le rang, on garde le chiffre.
    if (/^\s*[🥇🥈🥉]\s*$/u.test(v)) { n.nodeValue = { '🥇': '1', '🥈': '2', '🥉': '3' }[v.trim()]; return; }
    var w = v.replace(RE_DEBUT, '$1').replace(RE_FIN, '$1');
    // Messages éphémères (« Ajouté à Ma liste 🎧 · … ») : toutes les icônes.
    if (p.closest('.mc-toast')) w = w.replace(new RegExp('\\s*' + EMO, 'gu'), '');
    if (w === v) return;
    var bouton = p.closest('a,button');
    if (bouton && !w.trim() && !(bouton.textContent.replace(v, '').trim())) return;  // bouton-icône seul
    n.nodeValue = w;
    if (!w.trim() && !p.textContent.trim() && !p.children.length && !/^(A|BUTTON)$/.test(p.tagName))
      p.classList.add('cs-icone-vide');
  }
  function epurer(racine) {
    if (racine.nodeType === 3) { epurerNoeud(racine); return; }
    if (racine.nodeType !== 1) return;
    var w = d.createTreeWalker(racine, NodeFilter.SHOW_TEXT), n, l = [];
    while ((n = w.nextNode())) l.push(n);
    l.forEach(epurerNoeud);
  }
  function icones() {
    epurer(d.body);
    new MutationObserver(function (ms) {
      ms.forEach(function (m) {
        if (m.type === 'characterData') epurerNoeud(m.target);
        else m.addedNodes.forEach(epurer);
      });
    }).observe(d.body, { childList: true, subtree: true, characterData: true });
  }

  /* 4. Vignettes plus légères (retour des visiteurs, 30/11/2026 : « les images
   * mettent du temps ») : les couvertures Apple (600 px) et YouTube (800 px)
   * s'affichent vers 190 px. On demande 300 px (décision du 02/12/2026 ; 400 avant), YouTube en JPEG qualité 75.
   * Retour à l'adresse d'origine si la petite taille échoue. Couvertures
   * d'en-tête des fiches et critiques : inchangées. */
  function reduireUrl(u) {
    // Apple : 300 px au plus, en WebP (3 fois plus léger que le JPEG, 01/12/2026).
    if (/^https:\/\/is\d-ssl\.mzstatic\.com\//.test(u)) return u.replace(/\/(\d{2,4})x\1(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$/, function (m, t, s) { var n = Math.min(+t, 300); return '/' + n + 'x' + n + (s || 'bb') + '.webp'; });
    if (/^https:\/\/yt3\.(googleusercontent|ggpht)\.com\//.test(u)) return u.replace(/=s(\d{3,4})(-.*?)?(-rj)?$/, function (m, t, f, j) { return +t > 300 ? '=s300' + (f || '') + (j ? '-rj-l75' : '') : m; });
    return u;
  }
  // Attente des vignettes (03/12/2026) : fond neutre pendant le chargement,
  // léger fondu à l'arrivée. Images des hébergeurs seulement.
  var HOTES_IMG = /^https:\/\/(is\d-ssl\.mzstatic\.com|yt3\.(ggpht|googleusercontent)\.com|i\.ytimg\.com|image-cdn-(ak|fa)\.spotifycdn\.com|i\.scdn\.co)\//;
  function attendre(img) {
    if (img.dataset.csAtt || !HOTES_IMG.test(img.getAttribute('src') || '')) return;
    img.dataset.csAtt = '1';
    img.classList.add('cs-vign');
    if (img.complete && img.naturalWidth) return;
    img.classList.add('cs-att');
    var fini = function () { img.classList.remove('cs-att'); img.classList.add('cs-vu'); img.removeEventListener('load', fini); };
    img.addEventListener('load', fini);
  }
  function alleger(img) {
    attendre(img);
    if (img.dataset.csLeger || img.closest('.fiche-header,.ep-header')) return;
    img.dataset.csLeger = '1';
    var o = img.getAttribute('src') || '', n = reduireUrl(o);
    if (n === o) return;
    img.addEventListener('error', function retour() { img.removeEventListener('error', retour); img.src = o; });
    if (/\/\/yt3\./.test(n)) img.referrerPolicy = 'no-referrer';   // comme les fiches
    img.src = n;
  }
  function vignettes() {
    d.querySelectorAll('img').forEach(alleger);
    new MutationObserver(function (ms) {
      ms.forEach(function (m) {
        m.addedNodes.forEach(function (n) {
          if (n.nodeType !== 1) return;
          if (n.tagName === 'IMG') alleger(n); else n.querySelectorAll('img').forEach(alleger);
        });
      });
    }).observe(d.body, { childList: true, subtree: true });
  }

  /* 5. Mode sombre (demande des visiteurs, 30/11/2026) : bouton lune / soleil
   * dans l'en-tête ; choix retenu dans localStorage « mc-theme ». La classe
   * html.cs-sombre est posée AVANT l'affichage par le script de tête
   * (charte.CONSOLE_BLOC) ; ici seulement le bouton. */
  function theme() {
    var b = d.querySelector('.cs-theme'), h = d.documentElement;   // écrit par charte.BOUTON_THEME
    if (!b) return;
    function maj() {
      var s = h.classList.contains('cs-sombre');
      b.setAttribute('aria-label', s ? 'Passer en mode clair' : 'Passer en mode sombre');
      b.title = b.getAttribute('aria-label');
      b.setAttribute('aria-pressed', s ? 'true' : 'false');
    }
    b.addEventListener('click', function () {
      var s = h.classList.toggle('cs-sombre');
      try { localStorage.setItem('mc-theme', s ? 'sombre' : 'clair'); } catch (e) {}
      maj();
      if (window.gtag) try { gtag('event', 'theme_choisir', { theme: s ? 'sombre' : 'clair' }); } catch (e) {}
    });
    maj();
  }

  // Sans attendre le réseau : disposition, « + », icônes, vignettes, thème.
  function quandPret(f) { if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', f); else f(); }
  quandPret(function () { theme(); loupe(); tuner(); accueil(); plusSousImage(); vignettes();
    // En anglais, les clés de traduction portent les icônes : traduire d'abord.
    var h = d.documentElement;
    if (!h.classList.contains('mc-i18n')) { icones(); return; }
    var mo = new MutationObserver(function () {
      if (!h.classList.contains('mc-i18n')) { mo.disconnect(); icones(); }
    });
    mo.observe(h, { attributes: true, attributeFilter: ['class'] });
  });
  // Les ▶ attendent la barre de lecture (lot 2) et l'index des émissions muettes.
  var attente = 2;
  function pret() {
    if (--attente) return;
    PRET = true;
    quandPret(function () { d.querySelectorAll('.mc-ec-carte').forEach(deplacer); enTete(); });
  }
  fetch('/data/non-lisible.json').then(function (r) { return r.ok ? r.json() : []; })
    .then(function (l) { if (Array.isArray(l)) l.forEach(function (s) { MUETTES[s] = 1; }); })
    .catch(function () {}).then(pret);
  var sb = d.createElement('script'); sb.src = '/assets/barre.js';
  sb.onload = sb.onerror = pret;
  d.head.appendChild(sb);
  // App mobile, étape 2 : navigation du bas, « Continuer l'écoute » (03/12/2026).
  var sa = d.createElement('script'); sa.src = '/assets/app.js';
  d.head.appendChild(sa);
  // App mobile, étape 2a : vue recherche du téléphone (07/12/2026).
  var sr = d.createElement('script'); sr.src = '/assets/recherche.js';
  d.head.appendChild(sr);
})();
