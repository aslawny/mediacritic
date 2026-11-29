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
  function deplacer(b) {
    if (b.classList.contains('mc-ec-carte-ligne')) return;
    var a = b.parentElement && b.parentElement.closest('a');
    if (!a || (b.parentElement === a && a.classList.contains('cs-plus-bas'))) return;
    a.classList.add('cs-plus-bas');
    a.appendChild(b);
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

  function demarrer() { accueil(); plusSousImage(); }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
