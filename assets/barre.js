/* Style « Console » — lot 2 (29/11/2026). APERÇU, chargé par assets/console.js.
 * Barre de lecture en bas de page : le lecteur UNIQUE du site.
 *  - Lit la liste active de « Ma liste » (localStorage « mc-liste-v1 », même
 *    format que assets/liste.js et assets/ecouter.js ; on relit le stockage
 *    avant chaque écriture pour ne jamais écraser un « + » fait entre-temps).
 *  - Au changement de page, se recharge sur l'épisode en cours, à la seconde
 *    près ; relance seule si le navigateur l'accepte, sinon attend un ▶.
 *  - Audio : fichier publié par le podcasteur. Vidéo : lecteur OFFICIEL
 *    YouTube (youtube-nocookie), en petite vidéo flottante ≥ 200×200,
 *    réductible, jamais cachée.
 *  - Ne fonctionne que si la CSP de la page autorise l'audio extérieur
 *    (media-src) ; sinon le site garde l'ancien comportement (onglet /ecouter).
 *  - ▶ sur les vignettes : reprend le dernier épisode commencé et non fini
 *    (< 95 %) de l'émission, sinon lit le dernier publié. */
(function () {
  'use strict';
  if (window.MCBarre) return;
  var d = document, CLE = 'mc-liste-v1';
  var csp = (d.querySelector('meta[http-equiv="Content-Security-Policy"]') || {}).content || '';
  var DISPO = !csp || /media-src[^;]*https:/.test(csp);
  var YT_OK = !csp || /frame-src[^;]*youtube-nocookie/.test(csp);
  window.MCBarre = { dispo: function () { return false; }, jouer: function () {} };
  if (!DISPO) return;

  var memoire = null, courant = null, yt = null, ytPret = false, ytCharge = false;
  var dernierSave = 0, glisse = false, canal = null, quitte = false;
  var audio, barre, video, q = {};

  /* ---------- stockage (relu à chaque écriture) ---------- */
  function migrer(l) {
    if (!l || typeof l !== 'object') l = {};
    if (l.v === 2 && Array.isArray(l.listes) && l.listes.length) return l;
    return { v: 2, listes: [{ id: 'l1', nom: 'Ma liste', items: Array.isArray(l.items) ? l.items : [] }],
             active: 'l1', courant: l.courant || null, positions: l.positions || {},
             vitesse: l.vitesse || 1, ecoutes: l.ecoutes || {}, aJouer: l.aJouer };
  }
  function lire() {
    try { var s = localStorage.getItem(CLE); if (s) return migrer(JSON.parse(s)); } catch (e) {}
    return memoire ? JSON.parse(JSON.stringify(memoire)) : migrer(null);
  }
  function maj(fn) {
    var l = lire(); l.positions = l.positions || {}; l.ecoutes = l.ecoutes || {};
    fn(l); memoire = l;
    try { localStorage.setItem(CLE, JSON.stringify(l)); } catch (e) {}
    return l;
  }
  function active(l) { return l.listes.find(function (x) { return x.id === l.active; }) || l.listes[0]; }
  function trouver(l, id) {
    for (var i = 0; i < l.listes.length; i++) {
      var it = l.listes[i].items.find(function (x) { return x.id === id; });
      if (it) return it;
    }
    return null;
  }

  /* ---------- outils ---------- */
  function el(tag, cls, txt) { var n = d.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function bouton(cls, txt, label) { var b = el('button', cls, txt); b.type = 'button'; b.setAttribute('aria-label', label); b.title = label; return b; }
  function hms(s) {
    s = Math.max(0, Math.floor(s || 0));
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0');
    return h ? h + ':' + String(m).padStart(2, '0') + ':' + x : m + ':' + x;
  }
  function ga(nom, p) { try { if (window.gtag) window.gtag('event', nom, p || {}); } catch (e) {} }
  function toast(t) { if (window.MCListe && window.MCListe.toast) window.MCListe.toast(t); }

  /* ---------- moteur ---------- */
  function estVideo() { return courant && courant.type === 'youtube'; }
  function position() {
    if (estVideo()) return (yt && ytPret && yt.getCurrentTime) ? yt.getCurrentTime() : 0;
    return audio.currentTime || 0;
  }
  function duree() {
    if (estVideo()) return (yt && ytPret && yt.getDuration && yt.getDuration()) || (courant.duree || 0);
    return isFinite(audio.duration) && audio.duration ? audio.duration : (courant ? courant.duree || 0 : 0);
  }
  function enLecture() {
    if (estVideo()) return !!(yt && ytPret && yt.getPlayerState && yt.getPlayerState() === 1);
    return !audio.paused && !audio.ended;
  }
  // Vidéo demandée mais pas encore partie (YouTube charge) : la pause s'affiche
  // et agit tout de suite (16/12/2026). Délai de garde si rien ne démarre.
  var attente = false, annule = false, garde = null;
  function attendre(oui) {
    attente = oui; clearTimeout(garde);
    if (oui) { annule = false; garde = setTimeout(function () { attente = false; majBouton(); }, 12000); }
  }
  function actif() { return enLecture() || (attente && estVideo()); }
  function etat(joue) {
    if (quitte) return;
    maj(function (l) { l.lecture = { id: courant ? courant.id : null, joue: !!joue, t: Date.now() }; });
    signaler();
  }
  function lecture() {
    if (!courant) return;
    if (canal) try { canal.postMessage({ joue: 1 }); } catch (e) {}
    if (estVideo()) { if (masquee()) masquer(false); if (yt && ytPret) yt.playVideo(); return; }
    var p = audio.play();
    if (p && p.catch) p.catch(function () { majBouton(); });
  }
  function pause() { attendre(false); annule = true; if (estVideo()) { if (yt && ytPret) yt.pauseVideo(); } else audio.pause(); etat(false); }
  // Vidéo masquée (01/12/2026, demande de l'utilisateur) : la fenêtre disparaît
  // entièrement, et la lecture se met en PAUSE — les conditions du lecteur
  // YouTube interdisent de jouer une vidéo invisible. Bouton « Vidéo » dans la
  // barre pour la rétablir ; état retenu d'une page à l'autre.
  function masquee() { return !!video && video.classList.contains('cs-masquee'); }
  function masquer(m) {
    if (!video) return;
    video.classList.toggle('cs-masquee', m);
    try { localStorage.setItem('mc-video-masquee', m ? '1' : '0'); } catch (e) {}
    if (m && estVideo() && actif()) pause();
    if (q.video) q.video.hidden = !(m && estVideo());
    if (ecran) majEcran();
  }
  function aller(s) {
    s = Math.max(0, Math.min(s, duree() || s));
    if (estVideo()) { if (yt && ytPret) yt.seekTo(s, true); } else audio.currentTime = s;
    memoriser(true);
  }
  var VITESSES = [1, 1.25, 1.5, 2];
  // Réglages par émission (étape 4b, 05/12/2026) : l.emissions[clé] = { v, intro }.
  // Clé : la fiche de l'émission, sinon son nom. La vitesse choisie devient
  // aussi celle par défaut des émissions sans réglage (comme avant).
  function cleEm(it) { return it ? (it.lien || (it.emission ? 'e:' + it.emission : '')) : ''; }
  function reglage(l, it) { var k = cleEm(it); return (k && l.emissions && l.emissions[k]) || {}; }
  function vitesseDe(l, it) { return reglage(l, it).v || l.vitesse || 1; }
  function appliquerVitesse(v) {
    audio.defaultPlaybackRate = v; audio.playbackRate = v;
    if (yt && ytPret && yt.setPlaybackRate) yt.setPlaybackRate(v);
    q.vit.textContent = String(v).replace('.', ',') + '×';
  }
  function vitesse(v) {
    var k = cleEm(courant);
    maj(function (l) {
      l.vitesse = v;
      if (k) { l.emissions = l.emissions || {}; (l.emissions[k] = l.emissions[k] || {}).v = v; }
    });
    appliquerVitesse(v);
  }
  /* ---------- Mon écoute (étape 4c, 05/12/2026) ----------
   * Temps réellement écouté (horloge, pas position), par jour et par
   * émission, dans localStorage « mc-stats-v1 ». Rien n'est envoyé.
   * Bornes : 400 jours, 300 émissions. Un écart de plus de 65 s entre deux
   * battements (onglet endormi) ne compte que 65 s. */
  var STATS = 'mc-stats-v1', aCompter = 0, dernierTic = 0;
  function deux(n) { return (n < 10 ? '0' : '') + n; }
  function jourLocal() { var x = new Date(); return x.getFullYear() + '-' + deux(x.getMonth() + 1) + '-' + deux(x.getDate()); }
  function compter() {
    var t = Date.now();
    if (courant && !deblocage && enLecture()) { if (dernierTic) aCompter += Math.min(65, (t - dernierTic) / 1000); dernierTic = t; }
    else dernierTic = 0;
  }
  function ecrireStats(fini) {
    var sec = Math.round(aCompter);
    if (!courant || (!sec && !fini)) return;
    aCompter = 0;
    try {
      var st = JSON.parse(localStorage.getItem(STATS) || 'null');
      if (!st || st.v !== 1 || typeof st.jours !== 'object' || typeof st.em !== 'object') st = { v: 1, depuis: jourLocal(), jours: {}, em: {} };
      var j = jourLocal(), dj = st.jours[j] = st.jours[j] || { a: 0, y: 0, f: 0 };
      if (estVideo()) dj.y += sec; else dj.a += sec;
      if (fini) dj.f++;
      var k = cleEm(courant) || 'e:?', em = st.em[k] = st.em[k] || { s: 0, f: 0 };
      em.t = courant.emission || em.t || ''; em.l = courant.lien || em.l || '';
      em.i = courant.image || em.i || ''; em.y = estVideo() ? 1 : 0; em.d = j;
      em.s += sec; if (fini) em.f++;
      // Temps par mois (bilan du mois), 13 mois gardés.
      var mo = j.slice(0, 7); em.m = em.m || {}; em.m[mo] = (em.m[mo] || 0) + sec;
      Object.keys(em.m).sort().slice(0, -13).forEach(function (x) { delete em.m[x]; });
      var js = Object.keys(st.jours).sort();
      while (js.length > 400) delete st.jours[js.shift()];
      var ks = Object.keys(st.em);
      if (ks.length > 300) {
        ks.sort(function (a, b) { return (st.em[a].d || '') < (st.em[b].d || '') ? -1 : 1; });
        ks.slice(0, ks.length - 300).forEach(function (x) { delete st.em[x]; });
      }
      localStorage.setItem(STATS, JSON.stringify(st));
    } catch (x) {}
  }
  var INTROS = [0, 15, 30, 60, 90];
  function intro(sec) {
    var k = cleEm(courant);
    if (!k) return;
    maj(function (l) { l.emissions = l.emissions || {}; (l.emissions[k] = l.emissions[k] || {}).intro = sec; });
    if (sec && position() < sec) aller(sec);
  }
  // Écran éteint (Ma liste) : en enchaînant, la barre saute les vidéos.
  function lisible(items, i, pas) {
    if (lire().ecranEteint) while (i >= 0 && i < items.length && items[i].type === 'youtube') i += pas;
    return i;
  }
  function memoriser(force) {
    if (!courant || quitte || deblocage) return;
    var t = Date.now();
    if (!force && t - dernierSave < 5000) return;
    dernierSave = t;
    // « joue » n'est changé que par une lecture ou une pause VOULUE (etat()) :
    // le navigateur coupe le son en quittant la page, sans prévenir à temps.
    var p = Math.floor(position()), id = courant.id;
    maj(function (l) {
      l.positions[id] = p;
      var j = l.lecture && l.lecture.id === id ? l.lecture.joue : enLecture();
      l.lecture = { id: id, joue: !!j, t: t };
    });
  }
  function chargerYouTube(pret) {
    if (window.YT && window.YT.Player) { pret(); return; }
    var prec = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = function () { if (prec) prec(); pret(); };
    if (!ytCharge) {
      ytCharge = true;
      var s = d.createElement('script'); s.src = 'https://www.youtube.com/iframe_api'; s.async = true;
      d.head.appendChild(s);
    }
  }

  /* iPhone (retour de l'utilisateur, 03/12/2026) : au premier ▶ d'une carte,
   * l'épisode est cherché sur le réseau AVANT de jouer ; trop lent, iOS
   * refusait le son et il fallait toucher deux fois. On joue donc, pendant le
   * toucher, un silence d'un quart de seconde (fichier du site) : le lecteur
   * est alors autorisé pour la suite. Ses événements sont ignorés. */
  var deblocage = false, debloque = false;
  function debloquer() {
    if (debloque || !audio || enLecture()) return;
    debloque = deblocage = true;
    try {
      audio.src = '/assets/app/silence.wav';
      var p = audio.play();
      if (p && p.then) p.then(function () { if (deblocage) audio.pause(); }, function () { deblocage = false; });
    } catch (x) { deblocage = false; }
  }
  function preparer(item, jouer) {
    if (courant && courant.id !== item.id) { memoriser(true); compter(); ecrireStats(false); dernierTic = 0; }   // ignoré pendant le déblocage : position déjà gardée
    deblocage = false;
    courant = item; annule = false; attendre(!!jouer && item.type === 'youtube');
    var l = maj(function (x) { x.courant = item.id; });
    var depart = l.positions[item.id] || 0;
    if (item.duree && depart > item.duree - 5) depart = 0;
    var sautIntro = reglage(l, item).intro || 0;
    if (!depart && sautIntro && (!item.duree || sautIntro < item.duree / 2)) depart = sautIntro;
    var vit = vitesseDe(l, item);
    montrer();
    q.titre.textContent = item.titre || 'Épisode';
    q.sous.textContent = item.emission || '';
    if (item.lien) q.sous.href = item.lien; else q.sous.removeAttribute('href');
    if (item.image) { q.img.src = item.image; q.img.hidden = false; } else q.img.hidden = true;
    q.msg.textContent = '';
    d.querySelectorAll('.cs-en-lecture').forEach(function (n) { n.classList.remove('cs-en-lecture'); });
    if (item.type === 'youtube') {
      audio.pause(); audio.removeAttribute('src'); audio.load();
      if (!YT_OK) { attendre(false); q.msg.textContent = 'Vidéo : ouvre « Ma liste » pour la regarder.'; return; }
      video.hidden = false; d.documentElement.classList.add('cs-avec-video');
      var pm = null; try { pm = localStorage.getItem('mc-video-masquee'); } catch (e) {}
      masquer(jouer ? false : pm === '1');
      chargerYouTube(function () {
        if (yt && ytPret) {
          if (jouer) yt.loadVideoById({ videoId: item.src, startSeconds: depart });
          else yt.cueVideoById({ videoId: item.src, startSeconds: depart });
          appliquerVitesse(vit);
          return;
        }
        yt = new YT.Player('cs-yt', {
          host: 'https://www.youtube-nocookie.com', videoId: item.src, width: '100%', height: '100%',
          playerVars: { start: Math.floor(depart), playsinline: 1, rel: 0 },
          events: {
            onReady: function () { ytPret = true; appliquerVitesse(vitesseDe(lire(), courant)); if (jouer && !annule) lecture(); },
            onStateChange: function (e) { if (e.data >= 0 && e.data < 3) attendre(false); if (e.data === 0) fin(); majBouton(); if (e.data === 1 || e.data === 2) etat(e.data === 1); },
            onError: function () { attendre(false); majBouton(); q.msg.textContent = 'Vidéo non lisible ici (intégration refusée par la chaîne).'; }
          }
        });
      });
    } else {
      if (yt && ytPret) yt.pauseVideo();
      video.hidden = true; d.documentElement.classList.remove('cs-avec-video');
      video.classList.remove('cs-masquee'); if (q.video) q.video.hidden = true;
      audio.src = item.src; audio.preload = 'metadata';
      appliquerVitesse(vit);
      var poser = function () { try { if (depart) audio.currentTime = depart; } catch (e) {} audio.removeEventListener('loadedmetadata', poser); majTemps(); };
      audio.addEventListener('loadedmetadata', poser);
      if (jouer) lecture();
    }
    medias(item); majTemps(); majBouton(); majCompte(); signaler(); majEcran();
  }
  function fin() {
    if (!courant) return;
    var id = courant.id;
    compter(); ecrireStats(true);
    ga('ecoute_finie', { type: courant.type });
    var l = maj(function (x) { x.positions[id] = 0; x.ecoutes[id] = 1; });
    signaler();
    var s = dodo();
    if (s && s.episode) {
      dodo(null); etat(false); majBouton(); majDodo();
      q.msg.textContent = 'Minuterie : lecture arrêtée en fin d\'épisode.'; ga('minuterie_fin', { mode: 'episode' });
      return;
    }
    if (direct() === id) {
      var fini = courant;
      etat(false); majBouton();
      if (window.MCListe && MCListe.suiteEmission) MCListe.suiteEmission(fini).then(function (s) {
        if (!s) { q.msg.textContent = 'Fin de ' + (fini.emission || 'cette émission') + '.'; return; }
        direct(s.id); MCListe.ecouter(s);
      });
      return;
    }
    var items = active(l).items, i = items.findIndex(function (x) { return x.id === id; });
    var j = lisible(items, i < 0 ? 0 : i + 1, 1);
    if (j < items.length && items.length) preparer(items[j], true);
    else { q.msg.textContent = 'Fin de la liste' + (l.ecranEteint ? ' (vidéos sautées : écran éteint).' : '.'); etat(false); majBouton(); }
  }
  function voisin(dx) {
    if (!courant) return;
    var items = active(lire()).items, i = lisible(items, items.findIndex(function (x) { return x.id === courant.id; }) + dx, dx);
    if (i >= 0 && i < items.length) preparer(items[i], true);
  }
  function medias(item) {
    if (!('mediaSession' in navigator)) return;
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: item.titre, artist: item.emission, album: 'MediaCritic',
        artwork: item.image ? [{ src: item.image, sizes: '512x512' }] : []
      });
      var a = navigator.mediaSession;
      a.setActionHandler('play', lecture);
      a.setActionHandler('pause', pause);
      a.setActionHandler('seekbackward', function () { aller(position() - 15); });
      a.setActionHandler('seekforward', function () { aller(position() + 30); });
      a.setActionHandler('previoustrack', function () { voisin(-1); });
      a.setActionHandler('nexttrack', function () { voisin(1); });
    } catch (e) {}
  }

  /* ---------- affichage ---------- */
  function majBouton() {
    var on = actif();
    q.play.textContent = on ? '❚❚' : '▶';
    q.play.setAttribute('aria-label', on ? 'Pause' : 'Lecture'); q.play.title = on ? 'Pause' : 'Lecture';
    barre.classList.toggle('cs-joue', on);
    majEcranBouton(); majPage();
  }
  /* ▶ de la page (en-tête de fiche, vignettes, épisodes) : celui de ce qui joue
   * devient ❚❚ et met en pause (16/12/2026). */
  function lienDe(b) {
    var slug = b.getAttribute('data-mc-fiche'), page = b.getAttribute('data-mc-critique'), notre = b.hasAttribute('data-mc-notre');
    // Carte de critique : on lit l'émission (05/12/2026) ; sa fiche, si déjà connue.
    if (!slug && page && !notre && window.MCListe && MCListe.slugCritique) slug = MCListe.slugCritique(page);
    return slug && !notre ? '/fiches/' + slug + '.html' : '/episodes/' + page;
  }
  function estCourant(b) {
    if (!courant) return false;
    if (b.classList.contains('cs-lire')) return !!courant.lien && lienDe(b) === courant.lien;
    var id = b.getAttribute('data-mc-ec') || b.getAttribute('data-mc-id');
    return !!id && id === courant.id;
  }
  function majPage() {
    var on = actif();
    d.querySelectorAll('.cs-lire, .mc-ec-play').forEach(function (b) {
      var oui = on && estCourant(b), deja = b.classList.contains('cs-pause');
      if (oui === deja) return;
      if (oui) {
        b.mcAvant = { t: b.textContent, a: b.getAttribute('aria-label'), i: b.title };
        if (b.classList.contains('cs-lire-tete')) { b.style.minWidth = b.offsetWidth + 'px'; b.textContent = '❚❚ Pause'; }
        else b.textContent = '❚❚';
        b.setAttribute('aria-label', 'Pause'); b.title = 'Pause';
      } else if (b.mcAvant) {
        b.textContent = b.mcAvant.t; b.title = b.mcAvant.i || ''; b.style.minWidth = '';
        if (b.mcAvant.a) b.setAttribute('aria-label', b.mcAvant.a); else b.removeAttribute('aria-label');
        b.mcAvant = null;
      }
      b.classList.toggle('cs-pause', oui);
    });
  }
  // Clic sur le bouton de ce qui est dans la barre : pause, ou reprise sur place.
  function basculer(b) {
    if (!estCourant(b)) return false;
    if (actif()) pause();
    else if (position() > 0 && !lire().ecoutes[courant.id]) { lecture(); ga('ecoute_lancer', { type: courant.type, depuis: 'page' }); }
    else return false;
    setTimeout(majBouton, 200);
    return true;
  }
  function majTemps() {
    if (glisse || !courant) return;
    var dd = duree(), p = position();
    q.ecoule.textContent = hms(p);
    // Temps restant plutôt que durée totale (05/12/2026) : remplace le bloc
    // « Continuer l'écoute » de l'accueil, retiré. La durée reste dans l'infobulle.
    q.total.textContent = dd ? '-' + hms(dd - p) : '--:--';
    q.total.title = dd ? 'Reste ' + hms(dd - p) + ' sur ' + hms(dd) : '';
    q.piste.value = dd ? Math.round(1000 * p / dd) : 0;
    q.piste.setAttribute('aria-valuetext', hms(p) + ' sur ' + (dd ? hms(dd) : 'durée inconnue'));
    majEcranTemps();
  }
  function majCompte() {
    var a = active(lire());
    q.n.textContent = a.items.length;
    q.liste.setAttribute('aria-label', 'Ouvrir « ' + a.nom + ' » (' + a.items.length + ')');
    q.liste.title = a.nom;
  }
  // /ecouter (et toute page intéressée) suit l'épisode en cours.
  function signaler() { try { d.dispatchEvent(new CustomEvent('mc-barre', { detail: { id: courant && courant.id } })); } catch (e) {} }
  function montrer() { barre.hidden = false; d.documentElement.classList.add('cs-avec-barre'); }

  /* ---------- Écran de lecture plein format (app mobile, étape 2, 03/12/2026) ----------
   * S'ouvre d'un appui sur la pochette ou le titre de la barre (ou ⤢). Pochette,
   * notre critique quand l'émission en a une, temps, −15/+30, vitesse,
   * minuterie de sommeil, suite de la liste. Vidéo : le lecteur officiel
   * YouTube vient se poser dans l'écran, toujours visible (jamais dessous). */
  var ecran = null, e = {}, avis = null, avisDemande = false, glisseE = false;
  function critique(item) {
    if (!avis || !item || !item.lien) return null;
    var m = /^\/(fiches|episodes)\/([^\/?#]+?)(?:\.html)?(?:[?#].*)?$/.exec(item.lien);
    if (!m) return null;
    for (var k in avis) {
      var r = avis[k];
      if (!r || r.hors_serie || r.note == null || !r.page) continue;
      if (m[1] === 'fiches' ? r.slug === m[2] : String(r.page).replace(/\.html$/, '') === m[2]) return r;
    }
    return null;
  }
  function construireEcran() {
    ecran = el('div', 'cs-ecran'); ecran.hidden = true;
    ecran.setAttribute('role', 'dialog'); ecran.setAttribute('aria-modal', 'true');
    ecran.setAttribute('aria-label', 'Lecteur MediaCritic');
    var haut = el('div', 'cs-e-haut');
    e.fermer = bouton('cs-e-fermer', '▾', 'Fermer le lecteur');
    var ml = el('a', 'cs-e-liste', 'Ma liste'); ml.href = '/ecouter.html';
    haut.appendChild(e.fermer); haut.appendChild(el('span', 'cs-e-etiq', 'En lecture')); haut.appendChild(ml);
    var corps = el('div', 'cs-e-corps');
    e.media = el('div', 'cs-e-media');
    e.img = el('img', 'cs-e-img'); e.img.alt = ''; e.img.referrerPolicy = 'no-referrer';
    e.place = el('div', 'cs-e-place');                // la vidéo YouTube se pose ici
    e.media.appendChild(e.img); e.media.appendChild(e.place);
    var tete = el('div', 'cs-e-tete');
    e.titre = el('h2', 'cs-e-titre'); e.sous = el('a', 'cs-e-sous');
    tete.appendChild(e.titre); tete.appendChild(e.sous);
    e.crit = el('a', 'cs-e-crit'); e.crit.hidden = true;
    e.critNote = el('span', 'cs-e-note'); e.critTxt = el('span', 'cs-e-verdict');
    e.crit.appendChild(el('span', 'cs-e-crit-t', 'Notre critique')); e.crit.appendChild(e.critNote);
    e.crit.appendChild(e.critTxt); e.crit.appendChild(el('span', 'cs-e-crit-lien', 'Lire la critique →'));
    var temps = el('div', 'cs-e-temps');
    e.ecoule = el('span', 'cs-t', '0:00'); e.total = el('span', 'cs-t', '--:--');
    e.piste = el('input', 'cs-piste'); e.piste.type = 'range'; e.piste.min = 0; e.piste.max = 1000; e.piste.value = 0;
    e.piste.setAttribute('aria-label', 'Position dans l\'épisode');
    temps.appendChild(e.ecoule); temps.appendChild(e.piste); temps.appendChild(e.total);
    var cmd = el('div', 'cs-e-cmd');
    e.prec = bouton('cs-e-prec', '⏮', 'Épisode précédent de la liste');
    e.moins = bouton('cs-e-moins', '−15', 'Reculer de 15 secondes');
    e.play = bouton('cs-e-play', '▶', 'Lecture');
    e.plus = bouton('cs-e-plus', '+30', 'Avancer de 30 secondes');
    e.suiv = bouton('cs-e-suiv', '⏭', 'Épisode suivant de la liste');
    [e.prec, e.moins, e.play, e.plus, e.suiv].forEach(function (b) { cmd.appendChild(b); });
    var opt = el('div', 'cs-e-opt');
    e.vit = bouton('cs-e-vit', 'Vitesse 1×', 'Vitesse de lecture');
    e.dodo = bouton('cs-e-dodo', 'Minuterie', 'Minuterie de sommeil : touche pour choisir la durée');
    e.intro = bouton('cs-e-intro', 'Intro : lue', 'Sauter le début de chaque épisode de cette émission');
    e.vid = bouton('cs-e-vid', 'Afficher la vidéo', 'Afficher la vidéo et reprendre la lecture'); e.vid.hidden = true;
    opt.appendChild(e.vit); opt.appendChild(e.intro); opt.appendChild(e.dodo); opt.appendChild(e.vid);
    e.file = el('div', 'cs-e-file');
    e.fileT = el('h3', 'cs-e-file-t'); e.fileL = el('ol', 'cs-e-file-l');
    e.file.appendChild(e.fileT); e.file.appendChild(e.fileL);
    [e.media, tete, e.crit, temps, cmd, opt, e.file].forEach(function (n) { corps.appendChild(n); });
    ecran.appendChild(haut); ecran.appendChild(corps);
    d.body.appendChild(ecran);

    e.fermer.addEventListener('click', function () { fermerEcran(false); });
    e.play.addEventListener('click', function () { q.play.click(); });
    e.moins.addEventListener('click', function () { aller(position() - 15); });
    e.plus.addEventListener('click', function () { aller(position() + 30); });
    e.prec.addEventListener('click', function () { voisin(-1); });
    e.suiv.addEventListener('click', function () { voisin(1); });
    e.vit.addEventListener('click', function () { q.vit.click(); majEcran(); });
    e.intro.addEventListener('click', function () {
      var s = reglage(lire(), courant).intro || 0, n = INTROS[(INTROS.indexOf(s) + 1) % INTROS.length];
      intro(n); majEcran(); ga('intro_choisir', { secondes: n });
    });
    e.vid.addEventListener('click', function () { masquer(false); lecture(); majEcran(); });
    e.dodo.addEventListener('click', function () {
      var s = dodo(), n = ((s && s.choix) || 0) + 1, m = DODO[n % DODO.length];
      dodo(m === 0 ? null : m > 0 ? { choix: n, fin: Date.now() + m * 60000 } : { choix: n, episode: 1 });
      majDodo(); ga('minuterie_choisir', { minutes: m });
    });
    e.piste.addEventListener('input', function () { glisseE = true; e.ecoule.textContent = hms(duree() * e.piste.value / 1000); });
    e.piste.addEventListener('change', function () { glisseE = false; aller(duree() * e.piste.value / 1000); });
    ecran.addEventListener('scroll', placerVideo, { passive: true });
    window.addEventListener('resize', placerVideo);
    ecran.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') { ev.preventDefault(); fermerEcran(false); return; }
      if (ev.key !== 'Tab') return;                   // le focus reste dans l'écran
      var f = [].filter.call(ecran.querySelectorAll('button,a[href],input'), function (n) { return !n.hidden && n.offsetParent; });
      if (!f.length) return;
      if (ev.shiftKey && d.activeElement === f[0]) { ev.preventDefault(); f[f.length - 1].focus(); }
      else if (!ev.shiftKey && d.activeElement === f[f.length - 1]) { ev.preventDefault(); f[0].focus(); }
    });
    window.addEventListener('popstate', function () { if (ecran && !ecran.hidden) fermerEcran(true); });
  }
  function ouvrirEcran() {
    if (!courant) return;
    if (!ecran) construireEcran();
    if (!avisDemande) {
      avisDemande = true;
      fetch('/data/mc_reviews.json').then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) { avis = j; majEcran(); }, function () {});
    }
    if (!ecran.hidden) return;
    ecran.hidden = false; d.documentElement.classList.add('cs-ecran-ouvert');
    // Le bouton retour du téléphone ferme l'écran au lieu de quitter la page.
    try { history.pushState({ csEcran: 1 }, ''); } catch (x) {}
    e.id = null; e.fileCle = null;
    if (estVideo() && masquee()) masquer(false);
    majEcran(); e.fermer.focus();
    ga('lecteur_ouvrir', { type: courant.type });
  }
  function fermerEcran(parHistorique) {
    if (!ecran || ecran.hidden) return;
    ecran.hidden = true; d.documentElement.classList.remove('cs-ecran-ouvert');
    libererVideo();
    if (!parHistorique && history.state && history.state.csEcran) { try { history.back(); } catch (x) {} }
    try { q.titre.focus({ preventScroll: true }); } catch (x) {}
  }
  function ouvert() { return !!ecran && !ecran.hidden; }
  function placerVideo() {
    if (!ouvert() || !estVideo() || !video || video.hidden || masquee()) { libererVideo(); return; }
    var r = e.place.getBoundingClientRect();
    video.classList.add('cs-dans-ecran');
    video.style.left = r.left + 'px'; video.style.top = r.top + 'px'; video.style.width = r.width + 'px';
    var hv = video.offsetHeight;
    if (hv && Math.abs(hv - e.place.offsetHeight) > 1) { e.place.style.height = hv + 'px'; requestAnimationFrame(placerVideo); }
  }
  function libererVideo() {
    if (!video || !video.classList.contains('cs-dans-ecran')) return;
    video.classList.remove('cs-dans-ecran');
    video.style.left = video.style.top = video.style.width = '';
  }
  function majEcran() {
    if (!ouvert() || !courant) return;
    var it = courant;
    if (e.id !== it.id) {
      e.id = it.id;
      e.titre.textContent = it.titre || 'Épisode';
      e.sous.textContent = it.emission || '';
      if (it.lien) e.sous.href = it.lien; else e.sous.removeAttribute('href');
      // Nouvelle image à chaque épisode : console.js l'allège (300 px) avec repli sur l'originale.
      var ni = el('img', 'cs-e-img'); ni.alt = ''; ni.referrerPolicy = 'no-referrer';
      if (it.image) ni.src = it.image; else ni.hidden = true;
      e.media.replaceChild(ni, e.img); e.img = ni;
    }
    var r = critique(it);
    e.crit.hidden = !r;
    if (r) {
      e.critNote.textContent = String(r.note).replace('.', ',') + '/10';
      e.critTxt.textContent = r.verdict || '';
      e.crit.href = '/episodes/' + r.page;
    }
    var vid = estVideo() && !masquee() && !video.hidden;
    e.media.classList.toggle('cs-e-avec-video', vid);
    e.vid.hidden = !(estVideo() && masquee());
    var lr = lire(), si = reglage(lr, courant).intro || 0;
    e.vit.textContent = 'Vitesse ' + String(vitesseDe(lr, courant)).replace('.', ',') + '×';
    e.vit.title = 'Vitesse de lecture, retenue pour ' + (courant.emission || 'cette émission');
    e.intro.textContent = si ? 'Intro : sautée (' + si + ' s)' : 'Intro : lue';
    e.intro.title = (si ? 'Chaque épisode de ' : 'Sauter le début de chaque épisode de ') + (courant.emission || 'cette émission') + (si ? ' démarre à ' + si + ' s' : '');
    majEcranTemps(); majEcranBouton(); majDodo(); majFile();
    if (vid) requestAnimationFrame(placerVideo); else libererVideo();
  }
  function majEcranTemps() {
    if (!ouvert() || glisseE || !courant) return;
    var dd = duree(), p = position();
    e.ecoule.textContent = hms(p);
    e.total.textContent = dd ? hms(dd) : '--:--';
    e.piste.value = dd ? Math.round(1000 * p / dd) : 0;
    e.piste.setAttribute('aria-valuetext', hms(p) + ' sur ' + (dd ? hms(dd) : 'durée inconnue'));
  }
  function majEcranBouton() {
    if (!ouvert()) return;
    var on = actif();
    e.play.textContent = on ? '❚❚' : '▶';
    e.play.setAttribute('aria-label', on ? 'Pause' : 'Lecture'); e.play.title = on ? 'Pause' : 'Lecture';
  }
  function majFile() {
    var a = active(lire()), i = a.items.findIndex(function (x) { return x.id === courant.id; });
    var suite = i < 0 ? [] : a.items.slice(i + 1, i + 21);
    var cle = a.id + a.nom + i + ':' + suite.map(function (x) { return x.id; }).join(',');
    if (e.fileCle === cle) return;
    e.fileCle = cle;
    e.fileT.textContent = 'À suivre dans « ' + a.nom + ' »';
    e.fileL.textContent = '';
    if (!suite.length) {
      e.fileL.appendChild(el('li', 'cs-e-vide', i < 0 ? 'Cet épisode n\'est pas dans ta liste active.'
        : 'Rien ensuite. Ajoute des épisodes avec « + Ma liste ».'));
      return;
    }
    suite.forEach(function (x) {
      var li = el('li'), b = el('button', 'cs-e-el'); b.type = 'button';
      b.appendChild(el('span', 'cs-e-el-t', x.titre || 'Épisode'));
      b.appendChild(el('span', 'cs-e-el-s', (x.emission || '') + (x.duree ? ' · ' + hms(x.duree) : '')));
      b.addEventListener('click', function () { direct(''); preparer(x, true); ga('ecoute_lancer', { type: x.type, depuis: 'lecteur' }); });
      li.appendChild(b); e.fileL.appendChild(li);
    });
  }

  /* Minuterie de sommeil : 15, 30, 45, 60 min ou fin de l'épisode. Retenue
   * d'une page à l'autre (localStorage « mc-sommeil ») ; vérifiée aussi
   * pendant la lecture écran verrouillé (timeupdate). */
  var CLE_DODO = 'mc-sommeil', DODO = [0, 15, 30, 45, 60, -1];
  function dodo(v) {
    try {
      if (v === undefined) return JSON.parse(localStorage.getItem(CLE_DODO) || 'null');
      if (v) localStorage.setItem(CLE_DODO, JSON.stringify(v)); else localStorage.removeItem(CLE_DODO);
    } catch (x) {}
    return null;
  }
  function dodoExpire() { var s = dodo(); return !!(s && s.fin && Date.now() >= s.fin); }
  function verifierDodo() {
    if (!dodoExpire()) return;
    dodo(null);
    if (enLecture()) pause();
    q.msg.textContent = 'Minuterie : lecture arrêtée.';
    majBouton(); majDodo(); ga('minuterie_fin', { mode: 'duree' });
  }
  function majDodo() {
    if (!e.dodo) return;
    var s = dodo(), t = 'Minuterie';
    if (s && s.fin) t = 'Arrêt dans ' + Math.max(1, Math.ceil((s.fin - Date.now()) / 60000)) + ' min';
    else if (s && s.episode) t = 'Arrêt en fin d\'épisode';
    if (e.dodo.textContent !== t) e.dodo.textContent = t;
    e.dodo.classList.toggle('cs-actif', !!s);
    e.dodo.setAttribute('aria-pressed', s ? 'true' : 'false');
  }

  function construire() {
    audio = el('audio'); audio.preload = 'none';
    barre = el('div', 'cs-barre'); barre.hidden = true;
    barre.setAttribute('role', 'region'); barre.setAttribute('aria-label', 'Lecteur MediaCritic');
    q.img = el('img', 'cs-barre-img'); q.img.alt = ''; q.img.width = 48; q.img.height = 48;
    q.img.referrerPolicy = 'no-referrer'; q.img.hidden = true;
    var txt = el('div', 'cs-barre-txt');
    q.titre = el('span', 'cs-barre-titre'); q.sous = el('a', 'cs-barre-sous');
    txt.appendChild(q.titre); txt.appendChild(q.sous);
    var cmd = el('div', 'cs-barre-cmd');
    q.prec = bouton('cs-b-prec', '⏮', 'Épisode précédent de la liste');
    q.moins = bouton('cs-b-moins', '−15', 'Reculer de 15 secondes');
    q.play = bouton('cs-b-play', '▶', 'Lecture');
    q.plus = bouton('cs-b-plus', '+30', 'Avancer de 30 secondes');
    q.suiv = bouton('cs-b-suiv', '⏭', 'Épisode suivant de la liste');
    [q.prec, q.moins, q.play, q.plus, q.suiv].forEach(function (b) { cmd.appendChild(b); });
    var temps = el('div', 'cs-barre-temps');
    q.ecoule = el('span', 'cs-t', '0:00'); q.total = el('span', 'cs-t', '--:--');
    q.piste = el('input', 'cs-piste'); q.piste.type = 'range'; q.piste.min = 0; q.piste.max = 1000; q.piste.value = 0;
    q.piste.setAttribute('aria-label', 'Position dans l\'épisode');
    temps.appendChild(q.ecoule); temps.appendChild(q.piste); temps.appendChild(q.total);
    q.vit = bouton('cs-b-vit', '1×', 'Vitesse de lecture');
    q.liste = el('a', 'cs-b-liste'); q.liste.href = '/ecouter.html';
    q.liste.appendChild(el('span', 'cs-b-liste-txt', 'Ma liste'));
    q.n = el('span', 'cs-n-liste', '0'); q.liste.appendChild(q.n);
    q.msg = el('span', 'cs-barre-msg'); q.msg.setAttribute('role', 'status');
    // Barre repliable (30/11/2026, demande de l'utilisateur) : une fine bande
    // (titre + lecture/pause) ; choix retenu d'une page à l'autre.
    q.replier = bouton('cs-b-replier', '▾', 'Réduire la barre de lecture');
    q.agrandir = bouton('cs-b-agrandir', '⤢', 'Ouvrir le lecteur en grand');
    q.agrandir.addEventListener('click', ouvrirEcran);
    [q.img, q.titre].forEach(function (n) { n.addEventListener('click', ouvrirEcran); });
    q.titre.tabIndex = 0; q.titre.setAttribute('role', 'button'); q.titre.title = 'Ouvrir le lecteur en grand';
    q.titre.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ouvrirEcran(); } });
    q.video = bouton('cs-b-video', 'Vidéo', 'Afficher la vidéo et reprendre la lecture'); q.video.hidden = true;
    q.video.addEventListener('click', function () { masquer(false); lecture(); });
    [q.img, txt, cmd, q.video, temps, q.vit, q.liste, q.agrandir, q.replier, q.msg].forEach(function (n) { barre.appendChild(n); });
    function replier(r, garder) {
      barre.classList.toggle('cs-barre-mini', r);
      d.documentElement.classList.toggle('cs-barre-reduite', r);
      q.replier.textContent = r ? '▴' : '▾';
      q.replier.setAttribute('aria-label', r ? 'Agrandir la barre de lecture' : 'Réduire la barre de lecture');
      q.replier.title = q.replier.getAttribute('aria-label');
      q.replier.setAttribute('aria-expanded', r ? 'false' : 'true');
      if (garder) try { localStorage.setItem('mc-barre-reduite', r ? '1' : '0'); } catch (e) {}
    }
    var prefB = null; try { prefB = localStorage.getItem('mc-barre-reduite'); } catch (e) {}
    replier(prefB === '1', false);
    q.replier.addEventListener('click', function () { replier(!barre.classList.contains('cs-barre-mini'), true); });

    video = el('div', 'cs-video'); video.hidden = true;
    var cadre = el('div', 'cs-video-cadre'); var cible = el('div'); cible.id = 'cs-yt'; cadre.appendChild(cible);
    var taille = bouton('cs-video-taille', '▾', 'Masquer la vidéo (la lecture se met en pause)');
    // Petite taille automatique sur téléphone ; le bouton masque la vidéo (01/12).
    video.classList.toggle('cs-reduite', matchMedia('(max-width:760px)').matches);
    taille.addEventListener('click', function () { masquer(true); });
    // Bandeau au-dessus de la vidéo : rien ne recouvre le lecteur YouTube.
    var haut = el('div', 'cs-video-haut'); haut.appendChild(el('span', '', 'Vidéo · YouTube')); haut.appendChild(taille);
    video.appendChild(haut); video.appendChild(cadre);
    d.body.appendChild(audio); d.body.appendChild(video); d.body.appendChild(barre);

    q.play.addEventListener('click', function () {
      if (actif()) pause();
      else { attendre(estVideo()); lecture(); ga('ecoute_lancer', { type: courant && courant.type, depuis: 'barre' }); }
      setTimeout(majBouton, 200);
    });
    q.moins.addEventListener('click', function () { aller(position() - 15); });
    q.plus.addEventListener('click', function () { aller(position() + 30); });
    q.prec.addEventListener('click', function () { voisin(-1); });
    q.suiv.addEventListener('click', function () { voisin(1); });
    q.vit.addEventListener('click', function () {
      var v = vitesseDe(lire(), courant), i = VITESSES.indexOf(v);
      vitesse(VITESSES[(i + 1) % VITESSES.length]);
      ga('vitesse_emission', { vitesse: VITESSES[(i + 1) % VITESSES.length] });
    });
    q.piste.addEventListener('input', function () { glisse = true; q.ecoule.textContent = hms(duree() * q.piste.value / 1000); });
    q.piste.addEventListener('change', function () { glisse = false; aller(duree() * q.piste.value / 1000); });

    audio.addEventListener('timeupdate', function () { if (deblocage) return; majTemps(); memoriser(false); verifierDodo(); });
    audio.addEventListener('play', function () { if (deblocage) return; majBouton(); etat(true); });
    audio.addEventListener('pause', function () { if (deblocage) return; majBouton(); if (!audio.ended) memoriser(true); dernierTic = 0; ecrireStats(false); });
    audio.addEventListener('ended', function () { if (!deblocage) fin(); });
    audio.addEventListener('loadedmetadata', function () { if (!deblocage) majTemps(); });
    audio.addEventListener('error', function () {
      if (deblocage) { deblocage = false; return; }
      if (!courant || estVideo() || !audio.getAttribute('src')) return;
      q.msg.textContent = navigator.onLine === false ? 'Pas de réseau : l\'écoute reprendra quand tu seras connecté.'
        : 'Épisode indisponible chez son hébergeur.';
    });
    var tics = 0;
    setInterval(function () {
      compter(); if (++tics % 15 === 0) ecrireStats(false);
      if (estVideo()) { majTemps(); memoriser(false); majBouton(); }
      majPage(); verifierDodo(); if (ouvert()) { majDodo(); majFile(); }
    }, 1000);
    // En quittant la page, le navigateur coupe le son : cette pause-là ne
    // doit pas être retenue, sinon la page suivante ne reprendrait pas.
    window.addEventListener('pagehide', function () { memoriser(true); compter(); ecrireStats(false); quitte = true; });
    window.addEventListener('pageshow', function (e) { if (e.persisted) quitte = false; });
    window.addEventListener('storage', function (ev) { if (ev.key === CLE) { majCompte(); if (ouvert()) majFile(); } });
    // Deux onglets : un seul joue à la fois.
    try { canal = new BroadcastChannel('mc-barre'); canal.onmessage = function (m) { if (m.data && m.data.joue && enLecture()) { if (estVideo()) yt.pauseVideo(); else audio.pause(); } }; } catch (e) {}
  }

  /* ---------- ▶ demandé par le site ---------- */
  function jouerId(id) {
    var l = lire(), it = id ? trouver(l, id) : null;
    if (!it) { var a = active(l).items; it = trouver(l, l.courant) || a[0]; }
    if (!it) { location.href = '/ecouter.html'; return; }
    preparer(it, true);
  }
  // Épisode commencé et pas fini de cette émission (toutes listes confondues).
  function enCours(lien) {
    var l = lire(), best = null;
    l.listes.forEach(function (li) {
      li.items.forEach(function (x) {
        var p = l.positions[x.id] || 0;
        if (x.lien !== lien || !p || l.ecoutes[x.id]) return;
        if (x.duree && p >= 0.95 * x.duree) return;
        if (!best || x.id === l.courant) best = x;
      });
    });
    return best;
  }
  // Ecoute lancee par ▶ (et non depuis la liste) : a la fin, on reste sur la
  // MEME emission (episode precedent), sinon on s'arrete — retour de
  // l'utilisateur du 30/11/2026. Cle a part pour survivre aux changements de
  // page sans toucher au format de « mc-liste-v1 ».
  var CLE_DIRECT = 'mc-barre-direct';
  function direct(id) {
    try { if (id === undefined) return localStorage.getItem(CLE_DIRECT); localStorage.setItem(CLE_DIRECT, id); } catch (e) {}
    return null;
  }
  function lireCarte(b) {
    var slug = b.getAttribute('data-mc-fiche'), page = b.getAttribute('data-mc-critique'), notre = b.hasAttribute('data-mc-notre');
    if (!slug && page && !notre && MCListe.slugCritique) slug = MCListe.slugCritique(page);
    var lien = lienDe(b);
    var reprise = enCours(lien);
    if (reprise) { direct(reprise.id); MCListe.ecouter(reprise); ga('ecoute_lancer', { type: reprise.type, depuis: 'carte' }); return; }
    if (b.getAttribute('aria-busy') === 'true') return;
    b.setAttribute('aria-busy', 'true');
    debloquer();
    MCListe.resoudre(slug, page, notre).then(function (item) {
      if (!item) {
        rendre();
        toast('Rien à écouter ici pour l\'instant : ouvre la fiche pour l\'écouter sur ta plateforme.');
        b.remove(); return;
      }
      if (!notre && page && /^\/episodes\//.test(item.lien || '')) toast('Rien à écouter de l\'émission ici : voici notre critique.');
      direct(item.id);
      MCListe.ecouter(item);
      var hote = b.closest('a, li, .fiche-header, .ep-header'); if (hote) hote.classList.add('cs-en-lecture');
      ga('ecoute_lancer', { type: item.type, depuis: 'carte' });
    }, function () { rendre(); toast('Impossible de récupérer l\'épisode. Vérifie ta connexion et réessaie.'); })
      .then(function () { b.removeAttribute('aria-busy'); });
  }
  // Déblocage sans suite : l'épisode qui était dans la barre retrouve sa source.
  function rendre() { if (deblocage || audio.getAttribute('src') === '/assets/app/silence.wav') { deblocage = false; if (courant) preparer(courant, false); else audio.removeAttribute('src'); } }
  d.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.cs-lire, .mc-ec-play');
    if (!b) return;
    if (basculer(b)) { e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (!b.classList.contains('cs-lire')) return;       // ▶ d'épisode : liste.js, episodes.js
    e.preventDefault(); e.stopPropagation();
    if (window.MCListe && MCListe.resoudre) lireCarte(b);
  }, true);

  function demarrer() {
    construire();
    window.MCBarre = { dispo: function () { return true; }, jouer: jouerId, ecran: ouvrirEcran,
      etat: function () { return { id: courant ? courant.id : null, joue: enLecture() }; } };
    var l = lire(), it = l.courant ? trouver(l, l.courant) : null;
    if (it) {
      var rel = l.lecture && l.lecture.id === it.id && l.lecture.joue && Date.now() - l.lecture.t < 120000;
      if (rel && dodoExpire()) { dodo(null); rel = false; }
      preparer(it, false);
      if (rel) {
        // Reprise après un changement de page : le navigateur peut refuser la
        // lecture sans geste ; la barre reste alors en pause à la bonne seconde.
        if (it.type === 'youtube') { /* onReady lancera si accepté */ setTimeout(function () { if (ytPret) lecture(); }, 1500); }
        else { var p = audio.play(); if (p && p.catch) p.catch(function () { q.msg.textContent = 'Touche ▶ pour reprendre.'; majBouton(); }); }
      }
    }
  }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
