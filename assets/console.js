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
  if (window.MCConsole) return;
  window.MCConsole = true;
  var d = document;

  function el(cls) { var e = d.createElement('div'); e.className = cls; return e; }

  /* 1. « + » sous l'image */
  // ▶ jumeau du « + » (lot 2) : même cible, lu par assets/barre.js.
  // Émissions sans rien à écouter (data/non-lisible.json, écrit par
  // generate_fiches.py) : pas de ▶. Index absent ou illisible : ▶ partout,
  // et la barre retire le bouton au clic si rien n'est lisible.
  var MUETTES = {};
  function muette(slug) { return !!slug && MUETTES.hasOwnProperty(slug); }
  function lire(b) {
    if (!window.MCBarre || !MCBarre.dispo()) return;
    if (muette(b.getAttribute('data-mc-fiche'))) return;
    if (b.previousElementSibling && b.previousElementSibling.classList.contains('cs-lire')) return;
    if (b.parentElement && b.parentElement.classList.contains('cs-duo')) return;
    var p = d.createElement('button'); p.type = 'button'; p.className = 'cs-lire'; p.textContent = '▶';
    ['data-mc-fiche', 'data-mc-critique'].forEach(function (k) { if (b.hasAttribute(k)) p.setAttribute(k, b.getAttribute(k)); });
    var lab = (b.getAttribute('aria-label') || '').replace(/^Ajouter (le dernier épisode de |notre critique de )/, '').replace(/ à ma liste d'écoute$/, '');
    p.setAttribute('aria-label', (b.hasAttribute('data-mc-fiche') ? 'Écouter ' : 'Écouter notre critique de ') + (lab || 'ce contenu'));
    p.title = b.hasAttribute('data-mc-fiche') ? 'Écouter maintenant' : 'Écouter notre critique';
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
  // ▶ de l'en-tête : la fiche lit l'émission, la page critique notre épisode.
  function enTete() {
    if (!window.MCBarre || !MCBarre.dispo()) return;
    var m = /\/(fiches|episodes)\/([a-z0-9][a-z0-9-]*)\.html$/.exec(location.pathname);
    var h = d.querySelector(m && m[1] === 'fiches' ? '.fiche-header' : '.ep-header');
    if (!m || !h || h.querySelector('.cs-lire') || (m[1] === 'fiches' && muette(m[2]))) return;
    var p = d.createElement('button'); p.type = 'button'; p.className = 'cs-lire cs-lire-tete';
    p.setAttribute(m[1] === 'fiches' ? 'data-mc-fiche' : 'data-mc-critique', m[1] === 'fiches' ? m[2] : m[2] + '.html');
    p.textContent = m[1] === 'fiches' ? '▶ Écouter' : '▶ Écouter notre critique';
    // Dans la colonne de texte, sous les boutons de plateformes.
    var img = h.querySelector('.fiche-cover, .ep-cover-lg'), col = img && img.nextElementSibling;
    if (col) col.appendChild(p); else h.appendChild(p);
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

  /* 2. Accueil */
  function accueil() {
    var hero = d.querySelector('body > .hero'), gauche = d.querySelector('.hero-left'),
        notre = d.querySelector('.hero-right'), jour = d.querySelector('body > .mcj-zone'),
        oreille = d.querySelector('body > .mys-appel-zone'), grille = d.getElementById('grid'),
        grande = d.getElementById('search-input');
    if (!hero || !gauche || !jour || !grille || !grande) return;
    var haut = el('cs-haut'), cote = el('cs-cote'), bande = el('cs-bande-zone');
    hero.before(haut);
    haut.appendChild(gauche); haut.appendChild(cote);
    cote.appendChild(jour); if (oreille) cote.appendChild(oreille);
    if (notre) { notre.classList.add('cs-bande'); bande.appendChild(notre); haut.after(bande); }
    d.documentElement.classList.add('cs-accueil');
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

    // Mobile : après la 2e vignette (1re rangée). La grille est réécrite à chaque
    // recherche ou filtre : l'observateur remet les blocs en place.
    var mq = matchMedia('(max-width:560px)');
    function placer() {
      var cartes = grille.querySelectorAll('.c-card');
      if (mq.matches && cartes.length) {
        var ref = cartes[Math.min(1, cartes.length - 1)];
        if (ref.nextElementSibling !== cote) ref.after(cote);
        if (notre && cote.nextElementSibling !== bande) cote.after(bande);
        cote.classList.add('cs-dans-grille'); bande.classList.add('cs-dans-grille');
      } else {
        if (cote.parentNode !== haut) haut.appendChild(cote);
        if (notre && haut.nextElementSibling !== bande) haut.after(bande);
        cote.classList.remove('cs-dans-grille'); bande.classList.remove('cs-dans-grille');
      }
    }
    new MutationObserver(placer).observe(grille, { childList: true });
    if (mq.addEventListener) mq.addEventListener('change', placer); else mq.addListener(placer);
    placer();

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
      }, { rootMargin: '-64px 0px 0px 0px' }).observe(zone);
    }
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
    '.ep-tous-corps,.ecl-el-jouer,.fiche-header h1,.ep-header h1';      // contenu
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
   * s'affichent vers 190 px. On demande 400 px (net en écran haute densité).
   * Retour à l'adresse d'origine si la petite taille échoue. Couvertures
   * d'en-tête des fiches et critiques : inchangées. */
  function reduireUrl(u) {
    // Apple : 400 px au plus, en WebP (3 fois plus léger que le JPEG, 01/12/2026).
    if (/^https:\/\/is\d-ssl\.mzstatic\.com\//.test(u)) return u.replace(/\/(\d{2,4})x\1(bb|bf|sr|cc)?\.(jpg|jpeg|png|webp)$/, function (m, t, s) { var n = Math.min(+t, 400); return '/' + n + 'x' + n + (s || 'bb') + '.webp'; });
    if (/^https:\/\/yt3\.(googleusercontent|ggpht)\.com\//.test(u)) return u.replace(/=s(\d{3,4})(-|$)/, function (m, t, f) { return +t > 400 ? '=s400' + f : m; });
    return u;
  }
  function alleger(img) {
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
  var LUNE = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
  var SOLEIL = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4.5"/><path d="M12 1.5v3M12 19.5v3M1.5 12h3M19.5 12h3M4.6 4.6l2.1 2.1M17.3 17.3l2.1 2.1M4.6 19.4l2.1-2.1M17.3 6.7l2.1-2.1" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/></svg>';
  function theme() {
    var actions = d.querySelector('.mch-actions'), burger = d.querySelector('.mch-burger');
    if (!actions || d.querySelector('.cs-theme')) return;
    var h = d.documentElement, b = d.createElement('button');
    b.type = 'button'; b.className = 'cs-theme';
    function maj() {
      var s = h.classList.contains('cs-sombre');
      b.innerHTML = s ? SOLEIL : LUNE;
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
    if (burger) actions.insertBefore(b, burger); else actions.appendChild(b);
  }

  function demarrer() { accueil(); plusSousImage(); enTete(); icones(); vignettes(); theme(); }
  // Barre de lecture (lot 2) et index des émissions muettes : chargés avant
  // le reste pour que les ▶ les trouvent.
  var attente = 2;
  function pret() {
    if (--attente) return;
    if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
  }
  fetch('/data/non-lisible.json').then(function (r) { return r.ok ? r.json() : []; })
    .then(function (l) { if (Array.isArray(l)) l.forEach(function (s) { MUETTES[s] = 1; }); })
    .catch(function () {}).then(pret);
  var sb = d.createElement('script'); sb.src = '/assets/barre.js';
  sb.onload = sb.onerror = pret;
  d.head.appendChild(sb);
})();
