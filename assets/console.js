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

  function demarrer() { accueil(); plusSousImage(); enTete(); }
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
