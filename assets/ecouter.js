/* Lecteur du site — page /ecouter.html.
 * Etape 1 (21/11/2026) : lecteur, file, enchainement, reprise, vitesse.
 * Etape 2 : plusieurs listes nommees + partage d'une liste par lien.
 * Stockage : localStorage « mc-liste-v1 », format v2 (partage avec
 * assets/liste.js) : {v:2, listes:[{id,nom,items}], active, courant,
 * positions, vitesse, ecoutes}. Positions, vitesse et « ecoute » sont
 * communes a toutes les listes.
 * Audio : fichier publie par le podcasteur (lu chez son hebergeur).
 * Video : lecteur OFFICIEL YouTube, pilote par son API publique.
 * Jamais de lecture automatique a l'ouverture : la premiere lecture part d'un
 * geste du visiteur ; ensuite la liste s'enchaine.
 * Lien de partage : /ecouter.html#l=<liste compressee> — tout est dans le
 * fragment (jamais envoye au serveur) ; a l'arrivee, chaque element est
 * VERIFIE (audio https, id YouTube, textes bornes, liens internes) et la
 * liste est montree avant d'etre ajoutee. */
(function () {
  'use strict';
  var CLE = 'mc-liste-v1';
  var MAX_PARTAGE = 100;
  var $ = function (id) { return document.getElementById(id); };
  var memoire = null, stockageOk = true;
  var liste, courant = null, yt = null, ytPret = false, ytCharge = false;
  var audio = $('ecl-audio');
  var dernierSave = 0, glisse = false;
  // Apercu Console (lot 2, 29/11/2026) : la page ne garde que la gestion des
  // listes ; la lecture passe par la barre du bas (assets/barre.js), lecteur
  // unique du site. Le lecteur de la page est alors masque et muet.
  var BARRE = document.documentElement.classList.contains('mc-console');
  function barrePrete(fn) {
    if (window.MCBarre && window.MCBarre.dispo()) { fn(); return; }
    var n = 0, t = setInterval(function () {
      if ((window.MCBarre && window.MCBarre.dispo()) || ++n > 50) { clearInterval(t); if (window.MCBarre && window.MCBarre.dispo()) fn(); }
    }, 100);
  }

  /* ---------- stockage protege ---------- */
  // DOIT rester identique a migrer() de assets/liste.js.
  function migrer(l) {
    if (!l || typeof l !== 'object') l = {};
    if (l.v === 2 && Array.isArray(l.listes) && l.listes.length) return l;
    return { v: 2, listes: [{ id: 'l1', nom: 'Ma liste', items: Array.isArray(l.items) ? l.items : [] }],
             active: 'l1', courant: l.courant || null, positions: l.positions || {},
             vitesse: l.vitesse || 1, ecoutes: l.ecoutes || {}, aJouer: l.aJouer };
  }
  function listeActive(r) {
    return r.listes.find(function (x) { return x.id === r.active; }) || r.listes[0];
  }
  // `items` = elements de la liste ACTIVE (propriete non enumerable : elle
  // n'est pas ecrite dans le stockage). Le moteur de lecture n'a pas change.
  function equiper(r) {
    Object.defineProperty(r, 'items', {
      configurable: true, enumerable: false,
      get: function () { return listeActive(r).items; },
      set: function (v) { listeActive(r).items = v; }
    });
    r.positions = r.positions || {};
    return r;
  }
  function lire() {
    try { var s = localStorage.getItem(CLE); if (s) return equiper(migrer(JSON.parse(s))); }
    catch (e) { stockageOk = false; }
    return memoire ? equiper(JSON.parse(JSON.stringify(memoire))) : equiper(migrer(null));
  }
  function sauver() {
    if (BARRE) {
      // La barre ecrit positions, courant, vitesse, ecoutes, lecture : on
      // reprend les siennes avant d'ecrire les listes.
      try {
        var f = JSON.parse(localStorage.getItem(CLE) || 'null');
        if (f) ['positions', 'ecoutes', 'courant', 'vitesse', 'lecture', 'emissions'].forEach(function (k) { if (k in f) liste[k] = f[k]; });
      } catch (e) {}
    }
    memoire = JSON.parse(JSON.stringify(liste));
    try { localStorage.setItem(CLE, JSON.stringify(liste)); } catch (e) { stockageOk = false; }
    $('ecl-stockage').hidden = stockageOk;
  }
  function el(tag, attrs, enfants) {
    var n = document.createElement(tag);
    for (var k in (attrs || {})) {
      if (k === 'texte') n.textContent = attrs[k];
      else if (k === 'classe') n.className = attrs[k];
      else n.setAttribute(k, attrs[k]);
    }
    (enfants || []).forEach(function (e) { if (e) n.appendChild(e); });
    return n;
  }
  function hms(s) {
    s = Math.max(0, Math.floor(s || 0));
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0');
    return h ? h + ':' + String(m).padStart(2, '0') + ':' + x : m + ':' + x;
  }
  function index(id) { return liste.items.findIndex(function (x) { return x.id === id; }); }
  function message(t) { $('ecl-message').textContent = t || ''; }

  /* ---------- moteur : audio ou YouTube ---------- */
  function estVideo() { return courant && courant.type === 'youtube'; }
  function position() {
    if (estVideo()) return (yt && ytPret && yt.getCurrentTime) ? yt.getCurrentTime() : 0;
    return audio.currentTime || 0;
  }
  function duree() {
    if (estVideo()) return (yt && ytPret && yt.getDuration) ? yt.getDuration() : (courant.duree || 0);
    return isFinite(audio.duration) && audio.duration ? audio.duration : (courant ? courant.duree || 0 : 0);
  }
  function enLecture() {
    if (estVideo()) return !!(yt && ytPret && yt.getPlayerState && yt.getPlayerState() === 1);
    return !audio.paused && !audio.ended;
  }
  function lecture() {
    message('');
    if (estVideo()) { if (yt && ytPret) yt.playVideo(); return; }
    var p = audio.play();
    if (p && p.catch) p.catch(function (e) {
      if (e && e.name === 'NotAllowedError') message('Appuie sur ▶ pour lancer la lecture.');
    });
  }
  function pause() { if (estVideo()) { if (yt && ytPret) yt.pauseVideo(); } else audio.pause(); }
  function aller(s) {
    s = Math.max(0, Math.min(s, duree() || s));
    if (estVideo()) { if (yt && ytPret) yt.seekTo(s, true); } else audio.currentTime = s;
    memoriser(true);
  }
  function vitesse(v) {
    liste.vitesse = v; sauver();
    audio.playbackRate = v;
    if (yt && ytPret && yt.setPlaybackRate) yt.setPlaybackRate(v);
  }
  function memoriser(force) {
    if (!courant) return;
    var t = Date.now();
    if (!force && t - dernierSave < 5000) return;
    dernierSave = t;
    liste.positions[courant.id] = Math.floor(position());
    sauver();
  }

  function chargerYouTube(pret) {
    if (window.YT && window.YT.Player) { pret(); return; }
    var prec = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = function () { if (prec) prec(); pret(); };
    if (!ytCharge) {
      ytCharge = true;
      var s = document.createElement('script'); s.src = 'https://www.youtube.com/iframe_api'; s.async = true;
      document.head.appendChild(s);
    }
  }

  function preparer(item, jouer) {
    if (BARRE) {
      if (jouer) {
        courant = item; liste.courant = item.id; sauver(); rendreListe();
        barrePrete(function () { window.MCBarre.jouer(item.id); });
      } else rendreListe();
      return;
    }
    if (courant && courant.id !== item.id) memoriser(true);
    courant = item; liste.courant = item.id; sauver();
    var depart = liste.positions[item.id] || 0;
    if (item.duree && depart > item.duree - 5) depart = 0;
    $('ecl-lecteur').hidden = false;
    $('ecl-titre').textContent = item.titre;
    $('ecl-emission').textContent = item.emission;
    var img = $('ecl-image');
    if (item.image) { img.src = item.image; img.hidden = false; } else img.hidden = true;
    $('ecl-lien').href = item.lien || '#';
    $('ecl-lien').hidden = !item.lien;
    document.title = item.titre + ' — Ma liste d\'écoute | MediaCritic';
    message('');
    if (item.type === 'youtube') {
      audio.pause(); audio.removeAttribute('src'); audio.load();
      $('ecl-video').hidden = false;
      chargerYouTube(function () {
        if (yt && ytPret) {
          if (jouer) yt.loadVideoById({ videoId: item.src, startSeconds: depart });
          else yt.cueVideoById({ videoId: item.src, startSeconds: depart });
          vitesse(liste.vitesse || 1);
          return;
        }
        yt = new YT.Player('ecl-yt', {
          host: 'https://www.youtube-nocookie.com', videoId: item.src,
          playerVars: { start: Math.floor(depart), playsinline: 1, rel: 0 },
          events: {
            onReady: function () { ytPret = true; vitesse(liste.vitesse || 1); if (jouer) yt.playVideo(); },
            onStateChange: function (e) { if (e.data === 0) fin(); majBouton(); },
            onError: function () { message('Cette vidéo ne peut pas être lue ici (intégration refusée par la chaîne).'); }
          }
        });
      });
    } else {
      if (yt && ytPret) yt.pauseVideo();
      $('ecl-video').hidden = true;
      audio.src = item.src;
      audio.preload = 'metadata';
      audio.playbackRate = liste.vitesse || 1;
      var poser = function () { try { if (depart) audio.currentTime = depart; } catch (e) {} audio.removeEventListener('loadedmetadata', poser); };
      audio.addEventListener('loadedmetadata', poser);
      if (jouer) lecture();
    }
    medias(item);
    rendreListe();
  }

  function fin() {
    if (!courant) return;
    liste.positions[courant.id] = 0;
    liste.ecoutes = liste.ecoutes || {};
    liste.ecoutes[courant.id] = 1;
    sauver();
    var i = index(courant.id);
    // Element en cours hors de la liste active (on a change de liste pendant
    // la lecture) : on enchaine sur le debut de la liste active.
    if (i < 0 && liste.items.length) preparer(liste.items[0], true);
    else if (i >= 0 && i < liste.items.length - 1) preparer(liste.items[i + 1], true);
    else { message('Fin de la liste. Ajoute d\'autres épisodes depuis l\'annuaire !'); rendreListe(); majBouton(); }
  }
  function voisin(d) {
    if (!courant) return;
    var i = index(courant.id) + d;
    if (i >= 0 && i < liste.items.length) preparer(liste.items[i], true);
  }

  /* ---------- ecran verrouille / casque ---------- */
  function medias(item) {
    if (!('mediaSession' in navigator)) return;
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: item.titre, artist: item.emission, album: 'Ma liste d\'écoute — MediaCritic',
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

  /* ---------- rendu ---------- */
  function majBouton() {
    var b = $('ecl-play'), on = enLecture();
    b.textContent = on ? '⏸' : '▶';
    b.setAttribute('aria-label', on ? 'Pause' : 'Lecture');
  }
  function majTemps() {
    if (glisse) return;
    var d = duree(), p = position();
    $('ecl-ecoule').textContent = hms(p);
    $('ecl-total').textContent = d ? hms(d) : '--:--';
    $('ecl-barre').value = d ? Math.round(1000 * p / d) : 0;
    $('ecl-barre').setAttribute('aria-valuetext', hms(p) + ' sur ' + (d ? hms(d) : 'durée inconnue'));
  }
  function rendreListes() {
    var sel = $('ecl-choix'); sel.textContent = '';
    liste.listes.forEach(function (l) {
      var o = el('option', { value: l.id, texte: l.nom + ' (' + l.items.length + ')' });
      if (l.id === liste.active) o.selected = true;
      sel.appendChild(o);
    });
    $('ecl-supprimer').disabled = liste.listes.length < 2;
    $('ecl-partager').disabled = liste.items.length === 0;
  }
  function rendreListe() {
    if (tire) return;                       // pas de rendu pendant un glisser-déposer
    rendreListes();
    var ol = $('ecl-liste'); ol.textContent = '';
    var n = liste.items.length;
    $('ecl-nombre').textContent = n ? '(' + n + ')' : '';
    $('ecl-vide').hidden = n > 0;
    $('ecl-ecoutes').hidden = $('ecl-vider').hidden = n === 0;
    if (!n && !courant) { $('ecl-lecteur').hidden = true; }
    var ecoutes = liste.ecoutes || {};
    var sel = selection();
    liste.items.forEach(function (it, i) {
      var pos = liste.positions[it.id];
      var meta = it.emission + (it.duree ? ' · ' + hms(it.duree) : '') +
        (it.type === 'youtube' ? ' · vidéo' : '') +
        (ecoutes[it.id] ? ' · ✓ écouté' : (pos ? ' · reprise à ' + hms(pos) : ''));
      var jouer = el('button', { type: 'button', classe: 'ecl-el-jouer' }, [
        el('span', { classe: 'ecl-el-titre', texte: it.titre }), el('span', { classe: 'ecl-el-meta', texte: meta })]);
      jouer.addEventListener('click', function () { preparer(it, true); });
      var suppr = el('button', { type: 'button', classe: 'ecl-btn', texte: '✕', 'aria-label': 'Retirer « ' + it.titre + ' » de la liste' });
      suppr.addEventListener('click', function () { retirerAvecAnnuler(it); });
      var etat = '';
      if (sel) etat = sel.ids.indexOf(it.id) >= 0 ? ' ecl-choisi' : ' ecl-hors';
      else if (liste.ecranEteint && it.type === 'youtube') etat = ' ecl-hors';
      var li = el('li', { classe: 'ecl-el' + (courant && courant.id === it.id ? ' ecl-courant' : '') + etat,
        'aria-current': courant && courant.id === it.id ? 'true' : 'false' }, [
        it.image ? el('img', { src: it.image, alt: '', width: '48', height: '48', loading: 'lazy', referrerpolicy: 'no-referrer' }) : null,
        jouer, el('div', { classe: 'ecl-el-actions' }, [poignee(it, i), suppr])]);
      balayer(li, it);
      ol.appendChild(li);
    });
    majFiltres(sel);
  }
  function deplacer(i, d) {
    var j = i + d; if (j < 0 || j >= liste.items.length) return;
    var x = liste.items.splice(i, 1)[0]; liste.items.splice(j, 0, x); sauver(); rendreListe();
  }
  function retirer(id) {
    var i = index(id); if (i < 0) return;
    var enCours = courant && courant.id === id;
    liste.items.splice(i, 1); delete liste.positions[id];
    if (enCours) {
      pause(); courant = null; liste.courant = null;
      if (liste.items.length) preparer(liste.items[Math.min(i, liste.items.length - 1)], false);
    }
    sauver(); rendreListe();
  }

  /* ---------- 4b : la file, au pouce (05/12/2026) ----------
   * Balayer un élément : gauche = retirer (annulable), droite = lire ensuite.
   * Poignée ⠿ : glisser pour réordonner (flèches haut/bas au clavier).
   * « J'ai 10/20/45 min » : ce qui tient dans ce temps, dans l'ordre de la
   * file ; « Écran éteint » : audio seul (règle YouTube : jamais de vidéo
   * cachée), respecté aussi par la barre de lecture en fin d'épisode. */
  var FILTRES = [0, 10, 20, 45], filtre = 0, tire = false, SEUIL = 80;
  function ga(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) {} }
  function court(t) { t = t || 'Épisode'; return t.length > 40 ? t.slice(0, 38) + '…' : t; }
  function annonce(t, action) {
    if (window.MCListe && MCListe.toast) MCListe.toast(t, action); else message(t);
  }
  function courantId() {
    if (BARRE) { try { var f = JSON.parse(localStorage.getItem(CLE) || 'null'); if (f && f.courant) return f.courant; } catch (e) {} }
    return courant ? courant.id : liste.courant;
  }
  function reste(it) {
    var p = liste.positions[it.id] || 0;
    return it.duree ? Math.max(0, it.duree - p) : null;
  }
  function selection() {
    if (!filtre) return null;
    var budget = filtre * 60, total = 0, ids = [], ec = liste.ecoutes || {};
    liste.items.forEach(function (it) {
      if (ec[it.id] || (liste.ecranEteint && it.type === 'youtube')) return;
      var r = reste(it);
      if (r == null || r < 30) return;
      if (total + r <= budget) { total += r; ids.push(it.id); }
    });
    return { ids: ids, total: total };
  }
  function minutes(s) { var m = Math.round(s / 60); return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h ' + String(m % 60).padStart(2, '0'); }
  var zoneF = null, resumeF = null;
  function poserFiltres() {
    var ol = $('ecl-liste');
    if (!ol || zoneF) return;
    zoneF = el('div', { classe: 'ecl-filtres', role: 'group', 'aria-label': 'Composer selon le temps disponible' });
    zoneF.appendChild(el('span', { classe: 'ecl-filtres-lib', texte: 'J\'ai…' }));
    FILTRES.forEach(function (m) {
      var b = el('button', { type: 'button', classe: 'ecl-puce', 'data-min': String(m), texte: m ? m + ' min' : 'Tout' });
      b.addEventListener('click', function () {
        filtre = filtre === m ? 0 : m; rendreListe();
        if (filtre) ga('file_filtre', { minutes: filtre, nombre: selection().ids.length });
      });
      zoneF.appendChild(b);
    });
    var eteint = el('button', { type: 'button', classe: 'ecl-puce ecl-eteint', texte: '🔒 Écran éteint',
      title: 'Audio seulement : les vidéos YouTube sont sautées (elles ne se lisent jamais écran éteint).' });
    eteint.addEventListener('click', function () {
      liste.ecranEteint = !liste.ecranEteint; sauver(); rendreListe();
      ga('file_filtre', { ecran_eteint: liste.ecranEteint ? 1 : 0 });
      annonce(liste.ecranEteint ? 'Écran éteint : la lecture saute les vidéos.' : 'Vidéos de nouveau dans la file.');
    });
    zoneF.appendChild(eteint);
    resumeF = el('div', { classe: 'ecl-selection', role: 'status', 'aria-live': 'polite' });
    ol.parentNode.insertBefore(zoneF, ol);
    ol.parentNode.insertBefore(resumeF, ol);
  }
  function majFiltres(sel) {
    if (!zoneF) return;
    zoneF.hidden = liste.items.length === 0;
    zoneF.querySelectorAll('[data-min]').forEach(function (b) { b.setAttribute('aria-pressed', String(+b.getAttribute('data-min') === filtre)); });
    zoneF.querySelector('.ecl-eteint').setAttribute('aria-pressed', String(!!liste.ecranEteint));
    resumeF.textContent = '';
    resumeF.hidden = !sel;
    if (!sel) return;
    if (!sel.ids.length) {
      resumeF.appendChild(el('span', { texte: 'Rien ne tient en ' + filtre + ' min (épisodes non écoutés, durée connue' + (liste.ecranEteint ? ', audio seul' : '') + ').' }));
      return;
    }
    resumeF.appendChild(el('span', { texte: sel.ids.length + ' épisode' + (sel.ids.length > 1 ? 's' : '') + ' · ' + minutes(sel.total) }));
    var go = el('button', { type: 'button', classe: 'ecl-btn ecl-btn-plein', texte: '▶ Lire cette sélection' });
    go.addEventListener('click', lireSelection);
    resumeF.appendChild(go);
  }
  function lireSelection() {
    var s = selection();
    if (!s || !s.ids.length) return;
    var pris = s.ids.map(function (id) { return liste.items[index(id)]; });
    liste.items = pris.concat(liste.items.filter(function (x) { return s.ids.indexOf(x.id) < 0; }));
    var m = filtre; filtre = 0;
    sauver(); rendreListe(); preparer(pris[0], true);
    ga('file_filtre', { minutes: m, nombre: pris.length, lancer: 1 });
  }
  function lireEnsuite(it) {
    var cur = courantId(), i = index(it.id);
    if (i < 0) return;
    if (it.id === cur) { annonce('Déjà en cours d\'écoute.'); return; }
    var x = liste.items.splice(i, 1)[0], j = index(cur);
    liste.items.splice(j >= 0 ? j + 1 : 0, 0, x);
    sauver(); rendreListe();
    annonce('« ' + court(x.titre) + ' » passe juste après' + (j >= 0 ? ' l\'épisode en cours.' : ', en tête.'));
    ga('file_reordonner', { mode: 'ensuite' });
  }
  function retirerAvecAnnuler(it) {
    var i = index(it.id), pos = liste.positions[it.id];
    if (i < 0) return;
    retirer(it.id);
    ga('file_retirer', {});
    annonce('« ' + court(it.titre) + ' » retiré.', { label: 'Annuler', fn: function () {
      if (index(it.id) >= 0) return;
      liste.items.splice(Math.min(i, liste.items.length), 0, it);
      if (pos) liste.positions[it.id] = pos;
      sauver(); rendreListe();
    } });
  }
  function balayer(li, it) {
    var g = null;
    li.addEventListener('touchstart', function (e) {
      g = null;
      if (e.touches.length !== 1 || (e.target.closest && e.target.closest('.ecl-poignee'))) return;
      g = { x: e.touches[0].clientX, y: e.touches[0].clientY, ok: null, dx: 0 };
    }, { passive: true });
    li.addEventListener('touchmove', function (e) {
      if (!g) return;
      var dx = e.touches[0].clientX - g.x, dy = e.touches[0].clientY - g.y;
      if (g.ok === null && (Math.abs(dx) > 10 || Math.abs(dy) > 10)) g.ok = Math.abs(dx) > 1.5 * Math.abs(dy);
      if (!g.ok) return;
      if (e.cancelable) e.preventDefault();
      g.dx = dx;
      li.classList.add('ecl-balaye');
      li.style.transform = 'translateX(' + dx + 'px)';
      li.setAttribute('data-geste', dx < 0 ? 'Retirer ✕' : 'Lire ensuite ↑');
      li.classList.toggle('ecl-g-retirer', dx < 0);
      li.classList.toggle('ecl-g-pret', Math.abs(dx) > SEUIL);
    }, { passive: false });
    function fin() {
      if (!g) return;
      var dx = g.dx; g = null;
      li.style.transform = ''; li.removeAttribute('data-geste');
      li.classList.remove('ecl-balaye', 'ecl-g-retirer', 'ecl-g-pret');
      if (dx < -SEUIL) retirerAvecAnnuler(it);
      else if (dx > SEUIL) lireEnsuite(it);
    }
    li.addEventListener('touchend', fin);
    li.addEventListener('touchcancel', function () { g = { dx: 0 }; fin(); });
  }
  function poignee(it, i) {
    var b = el('button', { type: 'button', classe: 'ecl-btn ecl-poignee', texte: '⠿',
      'aria-label': 'Déplacer « ' + it.titre + ' » : glisser, ou flèches haut et bas', title: 'Glisser pour réordonner' });
    b.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0;
      if (!d) return;
      e.preventDefault();
      var j = i + d;
      if (j < 0 || j >= liste.items.length) return;
      deplacer(i, d); ga('file_reordonner', { mode: 'clavier' });
      var p = $('ecl-liste').querySelectorAll('.ecl-poignee')[j]; if (p) p.focus();
    });
    b.addEventListener('pointerdown', function (e) {
      if (e.button) return;
      e.preventDefault();
      var li = b.closest('li'), lis = Array.prototype.slice.call($('ecl-liste').children);
      var pas = lis.length > 1 ? lis[1].getBoundingClientRect().top - lis[0].getBoundingClientRect().top : li.offsetHeight;
      var y0 = e.clientY, cible = i;
      try { b.setPointerCapture(e.pointerId); } catch (x) {}
      tire = true; li.classList.add('ecl-tire');
      function bouge(ev) {
        var dy = ev.clientY - y0;
        li.style.transform = 'translateY(' + dy + 'px)';
        cible = Math.max(0, Math.min(lis.length - 1, i + Math.round(dy / pas)));
        lis.forEach(function (n, k) {
          if (n === li) return;
          n.style.transform = k > i && k <= cible ? 'translateY(' + (-pas) + 'px)' : k < i && k >= cible ? 'translateY(' + pas + 'px)' : '';
        });
      }
      function lache() {
        b.removeEventListener('pointermove', bouge);
        b.removeEventListener('pointerup', lache); b.removeEventListener('pointercancel', lache);
        lis.forEach(function (n) { n.style.transform = ''; });
        li.classList.remove('ecl-tire'); tire = false;
        if (cible !== i) {
          var x = liste.items.splice(i, 1)[0]; liste.items.splice(cible, 0, x);
          sauver(); ga('file_reordonner', { mode: 'glisser' });
        }
        rendreListe();
      }
      b.addEventListener('pointermove', bouge);
      b.addEventListener('pointerup', lache); b.addEventListener('pointercancel', lache);
    });
    return b;
  }

  /* ---------- plusieurs listes ---------- */
  function nomLibre(nom) {
    var base = String(nom || 'Ma liste').trim().slice(0, 60) || 'Ma liste', n = base, k = 2;
    while (liste.listes.some(function (l) { return l.nom === n; })) n = base + ' (' + (k++) + ')';
    return n;
  }
  function nouvelleListe(nom, items) {
    var l = { id: 'l' + Date.now().toString(36) + Math.floor(Math.random() * 1e4).toString(36),
              nom: nomLibre(nom), items: items || [] };
    liste.listes.push(l); liste.active = l.id; sauver(); rendreListe();
    return l;
  }

  // Listes de la rédaction (étape 4d, assets/boussole.js) : création par la page.
  window.MCEcouter = { nouvelleListe: function (nom, items) { var l = nouvelleListe(nom, items); return l && l.id; } };

  /* ---------- partage par lien ---------- */
  function b64url(octets) {
    var s = '', pas = 0x8000;
    for (var i = 0; i < octets.length; i += pas) s += String.fromCharCode.apply(null, octets.subarray(i, i + pas));
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function deb64url(s) {
    s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '=';
    var b = atob(s), o = new Uint8Array(b.length);
    for (var i = 0; i < b.length; i++) o[i] = b.charCodeAt(i);
    return o;
  }
  function flux(octets, transfo) {
    return new Response(new Blob([octets]).stream().pipeThrough(transfo)).arrayBuffer()
      .then(function (b) { return new Uint8Array(b); });
  }
  function encoder(l) {
    var p = { n: l.nom, i: l.items.slice(0, MAX_PARTAGE).map(function (x) {
      return [x.type === 'youtube' ? 'y' : 'a', x.src, x.titre, x.emission, x.lien || '', x.image || '', x.duree || 0, x.id];
    }) };
    var octets = new TextEncoder().encode(JSON.stringify(p));
    if (window.CompressionStream) {
      return flux(octets, new CompressionStream('deflate-raw')).then(function (c) { return '1' + b64url(c); });
    }
    return Promise.resolve('0' + b64url(octets));
  }
  function decoder(code) {
    var brut = deb64url(code.slice(1));
    var p = code[0] === '1'
      ? (window.DecompressionStream ? flux(brut, new DecompressionStream('deflate-raw'))
                                    : Promise.reject(new Error('navigateur')))
      : Promise.resolve(brut);
    return p.then(function (o) { return JSON.parse(new TextDecoder('utf-8').decode(o)); });
  }
  // Un lien peut avoir ete fabrique par n'importe qui : on ne garde que ce
  // qui est sain, et on le montre avant de l'ajouter.
  function texte(v, max) { return typeof v === 'string' ? v.replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max) : ''; }
  function valider(p) {
    if (!p || !Array.isArray(p.i)) return null;
    var items = [], vus = {};
    p.i.slice(0, MAX_PARTAGE).forEach(function (x) {
      if (!Array.isArray(x)) return;
      var type = x[0] === 'y' ? 'youtube' : x[0] === 'a' ? 'audio' : null;
      var src = typeof x[1] === 'string' ? x[1].trim() : '';
      if (type === 'audio' && !(/^https:\/\/[^\s"'<>]+$/.test(src) && src.length <= 1000)) return;
      if (type === 'youtube' && !/^[\w-]{11}$/.test(src)) return;
      if (!type) return;
      var id = typeof x[7] === 'string' && /^[0-9a-z]{6,16}$/.test(x[7]) ? x[7] : null;
      if (!id || vus[id]) return;
      vus[id] = 1;
      var lien = typeof x[4] === 'string' && /^\/(fiches|episodes)\/[\w.-]+\.html$/.test(x[4]) ? x[4] : '';
      var image = typeof x[5] === 'string' && /^https:\/\/[^\s"'<>]+$/.test(x[5]) && x[5].length <= 500 ? x[5] : '';
      var d = parseInt(x[6], 10);
      items.push({ id: id, type: type, src: src, titre: texte(x[2], 200) || 'Épisode sans titre',
                   emission: texte(x[3], 120), lien: lien, image: image, date: '',
                   duree: d > 0 && d < 86400 ? d : null });
    });
    return items.length ? { nom: texte(p.n, 60) || 'Liste partagée', items: items } : null;
  }
  function partager() {
    var l = listeActive(liste), retour = $('ecl-partage-retour');
    if (!l.items.length) return;
    encoder(l).then(function (code) {
      var url = location.origin + '/ecouter.html#l=' + code;
      var txt = '🎧 « ' + l.nom + ' » : ' + l.items.length + ' épisode' + (l.items.length > 1 ? 's' : '') +
        ' à écouter sur MediaCritic';
      if (window.MCLangue && window.MCLangue.langue === 'en') txt = window.MCLangue.traduire(txt);
      var mobile = window.matchMedia && window.matchMedia('(pointer:coarse)').matches;
      if (navigator.share && mobile) {
        navigator.share({ title: l.nom, text: txt, url: url }).catch(function () {});
      } else if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt + '\n' + url).then(function () {
          retour.textContent = 'Lien copié ! Colle-le où tu veux.';
        }, function () { retour.textContent = url; });
      } else retour.textContent = url;
      if (l.items.length > MAX_PARTAGE) retour.textContent += ' (les ' + MAX_PARTAGE + ' premiers épisodes)';
      try { if (window.gtag) window.gtag('event', 'liste_partager', { nombre: l.items.length }); } catch (e) {}
    }, function () { retour.textContent = 'Partage impossible depuis ce navigateur.'; });
  }
  function importer() {
    var m = /^#l=([01][\w-]+)$/.exec(location.hash || '');
    var zone = $('ecl-import');
    if (!m) { zone.hidden = true; return; }
    decoder(m[1]).then(valider).then(function (l) {
      zone.textContent = '';
      if (!l) { zone.appendChild(el('p', { texte: 'Ce lien de liste est vide ou abîmé.' })); zone.hidden = false; return; }
      zone.appendChild(el('h2', { id: 'ecl-import-titre', texte: '📥 Une liste t\'a été partagée' }));
      zone.appendChild(el('p', { classe: 'ecl-import-nom', texte: '« ' + l.nom + ' » · ' + l.items.length + ' épisode' + (l.items.length > 1 ? 's' : '') }));
      var ul = el('ul', { classe: 'ecl-import-liste' });
      l.items.slice(0, 6).forEach(function (x) { ul.appendChild(el('li', { texte: x.titre + (x.emission ? ' — ' + x.emission : '') })); });
      if (l.items.length > 6) ul.appendChild(el('li', { texte: '… et ' + (l.items.length - 6) + ' autre(s)' }));
      zone.appendChild(ul);
      var oui = el('button', { type: 'button', classe: 'ecl-btn ecl-btn-plein ecl-btn-txt', texte: 'Ajouter à mes listes' });
      var non = el('button', { type: 'button', classe: 'ecl-btn ecl-btn-txt', texte: 'Ignorer' });
      function fermer() { zone.hidden = true; try { history.replaceState(null, '', location.pathname); } catch (e) {} }
      oui.addEventListener('click', function () {
        var nl = nouvelleListe(l.nom, l.items);
        fermer();
        message('Liste « ' + nl.nom + ' » ajoutée. Appuie sur ▶ pour l\'écouter.');
        if (!courant && liste.items.length) preparer(liste.items[0], false);
        try { if (window.gtag) window.gtag('event', 'liste_importer', { nombre: l.items.length }); } catch (e) {}
      });
      non.addEventListener('click', fermer);
      zone.appendChild(el('div', { classe: 'ecl-import-actions' }, [oui, non]));
      zone.appendChild(el('p', { classe: 'ecl-note', texte: 'Les podcasts sont lus depuis le fichier publié par leur auteur, les vidéos dans le lecteur officiel de YouTube.' }));
      zone.hidden = false;
      oui.focus();
    }, function (e) {
      zone.textContent = '';
      zone.appendChild(el('p', { texte: e && e.message === 'navigateur'
        ? 'Ton navigateur est trop ancien pour ouvrir ce lien de liste.' : 'Ce lien de liste est abîmé.' }));
      zone.hidden = false;
    });
  }

  /* ---------- sauvegarde dans un fichier (app mobile, étape 3, 03/12/2026) ----------
   * Sans compte : toutes les listes, positions et « écouté » dans un fichier
   * JSON, à garder ou à rouvrir sur un autre appareil. À l'import, chaque
   * élément passe par valider() (mêmes contrôles qu'un lien partagé) et le
   * contenu est montré avant d'être ajouté (jamais de remplacement). */
  var FORMAT = 'mediacritic-listes';
  function exporter() {
    var f = null;
    try { f = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch (e) {}
    var pos = (f && f.positions) || liste.positions || {}, ec = (f && f.ecoutes) || liste.ecoutes || {};
    var ids = {}, data = { format: FORMAT, version: 1, exporte: new Date().toISOString(), listes: [], positions: {}, ecoutes: {} };
    liste.listes.forEach(function (l) {
      data.listes.push({ n: l.nom, i: l.items.slice(0, 500).map(function (x) {
        ids[x.id] = 1;
        return [x.type === 'youtube' ? 'y' : 'a', x.src, x.titre, x.emission, x.lien || '', x.image || '', x.duree || 0, x.id];
      }) });
    });
    Object.keys(ids).forEach(function (id) {
      if (pos[id]) data.positions[id] = Math.floor(pos[id]);
      if (ec[id]) data.ecoutes[id] = 1;
    });
    // Suivis (étape 4a, 05/12/2026) : voyagent avec la sauvegarde.
    if (window.MCSuivis) data.suivis = MCSuivis.exporter();
    // Mon écoute (étape 4c) : les chiffres voyagent aussi.
    if (window.MCStats) { var st = MCStats.exporter(); if (st) data.stats = st; }
    var n = data.listes.reduce(function (s, l) { return s + l.i.length; }, 0);
    var blob = new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'mediacritic-ma-liste-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
    $('ecl-partage-retour').textContent = 'Fichier enregistré : ' + data.listes.length + ' liste' + (data.listes.length > 1 ? 's' : '') +
      ', ' + n + ' épisode' + (n > 1 ? 's' : '') + '. Rouvre-le ici avec « Importer un fichier ».';
    try { if (window.gtag) window.gtag('event', 'liste_exporter', { nombre: n }); } catch (e) {}
  }
  function lireFichier(fichier) {
    var zone = $('ecl-import');
    function erreur(t) { zone.textContent = ''; zone.appendChild(el('p', { texte: t })); zone.hidden = false; }
    if (!fichier) return;
    if (fichier.size > 2e6) { erreur('Ce fichier est trop gros pour être une sauvegarde de Ma liste.'); return; }
    fichier.text().then(function (t) {
      var d = null;
      try { d = JSON.parse(t); } catch (e) {}
      if (!d || d.format !== FORMAT || !Array.isArray(d.listes)) { erreur('Ce fichier n\'est pas une sauvegarde de Ma liste MediaCritic.'); return; }
      var listes = d.listes.slice(0, 50).map(function (l) { return l && valider({ n: l.n, i: Array.isArray(l.i) ? l.i.slice(0, 500) : [] }); })
        .filter(Boolean);
      var nSuivis = d.suivis && typeof d.suivis === 'object' ? Object.keys(d.suivis).length : 0;
      var aStats = !!(d.stats && typeof d.stats === 'object' && d.stats.jours);
      if (!listes.length && !nSuivis && !aStats) { erreur('Ce fichier ne contient aucun épisode lisible.'); return; }
      var n = listes.reduce(function (s, l) { return s + l.items.length; }, 0);
      zone.textContent = '';
      zone.appendChild(el('h2', { id: 'ecl-import-titre', texte: 'Sauvegarde à importer' }));
      zone.appendChild(el('p', { classe: 'ecl-import-nom', texte: listes.length + ' liste' + (listes.length > 1 ? 's' : '') + ' · ' + n + ' épisode' + (n > 1 ? 's' : '') +
        (nSuivis ? ' · ' + nSuivis + ' émission' + (nSuivis > 1 ? 's' : '') + ' suivie' + (nSuivis > 1 ? 's' : '') : '') + (aStats ? ' · chiffres de Mon écoute' : '') }));
      var ul = el('ul', { classe: 'ecl-import-liste' });
      listes.slice(0, 8).forEach(function (l) { ul.appendChild(el('li', { texte: '« ' + l.nom + ' » · ' + l.items.length + ' épisode' + (l.items.length > 1 ? 's' : '') })); });
      if (listes.length > 8) ul.appendChild(el('li', { texte: '… et ' + (listes.length - 8) + ' autre(s)' }));
      zone.appendChild(ul);
      var oui = el('button', { type: 'button', classe: 'ecl-btn ecl-btn-plein ecl-btn-txt', texte: 'Ajouter à mes listes' });
      var non = el('button', { type: 'button', classe: 'ecl-btn ecl-btn-txt', texte: 'Ignorer' });
      oui.addEventListener('click', function () {
        // Positions et « écouté » : seulement là où on n'a rien (jamais écrasés).
        var ids = {};
        listes.forEach(function (l) { l.items.forEach(function (x) { ids[x.id] = 1; }); });
        var pos = {}, ec = {};
        Object.keys(ids).forEach(function (id) {
          var p = d.positions && parseInt(d.positions[id], 10);
          if (p > 0 && p < 86400) pos[id] = p;
          if (d.ecoutes && d.ecoutes[id] === 1) ec[id] = 1;
        });
        try {
          var f = JSON.parse(localStorage.getItem(CLE) || 'null');
          if (f) {
            f.positions = f.positions || {}; f.ecoutes = f.ecoutes || {};
            Object.keys(pos).forEach(function (id) { if (!(id in f.positions)) f.positions[id] = pos[id]; });
            Object.keys(ec).forEach(function (id) { if (!(id in f.ecoutes)) f.ecoutes[id] = 1; });
            localStorage.setItem(CLE, JSON.stringify(f));
          }
        } catch (e) {}
        liste.positions = liste.positions || {}; liste.ecoutes = liste.ecoutes || {};
        Object.keys(pos).forEach(function (id) { if (!(id in liste.positions)) liste.positions[id] = pos[id]; });
        Object.keys(ec).forEach(function (id) { if (!(id in liste.ecoutes)) liste.ecoutes[id] = 1; });
        var premiere = null;
        listes.forEach(function (l) { var nl = nouvelleListe(l.nom, l.items); if (!premiere) premiere = nl; });
        if (premiere) liste.active = premiere.id;
        sauver(); rendreListe();
        var ns = nSuivis && window.MCSuivis ? MCSuivis.importer(d.suivis) : 0;   // jamais de remplacement
        if (aStats && window.MCStats) MCStats.importer(d.stats);                 // fusion, jamais de perte
        zone.hidden = true;
        message(listes.length + ' liste' + (listes.length > 1 ? 's' : '') + ' ajoutée' + (listes.length > 1 ? 's' : '') +
          (ns ? ', ' + ns + ' suivi' + (ns > 1 ? 's' : '') : '') + ' depuis le fichier.');
        try { if (window.gtag) window.gtag('event', 'liste_importer_fichier', { nombre: n }); } catch (e) {}
      });
      non.addEventListener('click', function () { zone.hidden = true; });
      zone.appendChild(el('div', { classe: 'ecl-import-actions' }, [oui, non]));
      zone.hidden = false;
      oui.focus();
    }, function () { erreur('Lecture du fichier impossible.'); });
  }

  /* ---------- synchronisation avec les autres onglets ---------- */
  function trouverPartout(id) {
    for (var i = 0; i < liste.listes.length; i++) {
      var x = liste.listes[i].items.find(function (y) { return y.id === id; });
      if (x) return x;
    }
    return null;
  }
  // Mode barre : on relit tout (la barre tient l'etat de lecture) et on
  // redessine, sans jamais lancer de son ici.
  function relireBarre() {
    liste = lire(); delete liste.aJouer;
    courant = liste.courant ? trouverPartout(liste.courant) : null;
    rendreListe();
  }
  function relire() {
    if (BARRE) { relireBarre(); return; }
    var nouv = lire();
    var pos = Object.assign({}, nouv.positions, liste.positions);
    liste.listes = nouv.listes; liste.active = nouv.active; liste.positions = pos;
    liste.ecoutes = Object.assign({}, nouv.ecoutes, liste.ecoutes);
    var a = nouv.aJouer;
    if (a) { delete liste.aJouer; sauver(); }
    rendreListe();
    if (a) { var i = index(a); if (i >= 0) preparer(liste.items[i], !!courant); }
    else if (!courant && liste.items.length) preparer(liste.items[0], false);
  }

  function init() {
    liste = lire();
    $('ecl-stockage').hidden = stockageOk;
    poserFiltres();
    // Mon écoute (étape 4c, 05/12/2026) : assets/stats.js.
    if (!window.MCStats && !document.querySelector('script[src="/assets/stats.js"]')) {
      var st = document.createElement('script'); st.src = '/assets/stats.js'; st.async = true; document.head.appendChild(st);
    }
    var aJouer = liste.aJouer; delete liste.aJouer; sauver();
    var depart = (aJouer && liste.items[index(aJouer)]) || liste.items[index(liste.courant)] || liste.items[0];
    rendreListe();
    if (BARRE) {
      // Le message de la page reste visible hors du lecteur masque.
      var lec = $('ecl-lecteur'), msg = $('ecl-message');
      lec.parentNode.insertBefore(msg, lec); lec.hidden = true;
      document.documentElement.classList.add('ecl-avec-barre');
      var intro = document.querySelector('.ecl-intro');
      if (intro) intro.textContent = "Les épisodes que tu ajoutes avec ▶ ou +, partout sur le site, s'enchaînent dans la barre de lecture en bas de page. Elle te suit d'une page à l'autre : ici, tu ranges tes listes.";
      if (aJouer && depart) barrePrete(function () { window.MCBarre.jouer(depart.id); });
      document.addEventListener('mc-barre', relireBarre);
      relireBarre();
    } else if (depart) preparer(depart, false);
    $('ecl-vitesse').value = String(liste.vitesse || 1);

    $('ecl-play').addEventListener('click', function () { enLecture() ? pause() : lecture(); setTimeout(majBouton, 200); });
    $('ecl-moins').addEventListener('click', function () { aller(position() - 15); });
    $('ecl-plus').addEventListener('click', function () { aller(position() + 30); });
    $('ecl-prec').addEventListener('click', function () { voisin(-1); });
    $('ecl-suiv').addEventListener('click', function () { voisin(1); });
    $('ecl-vitesse').addEventListener('change', function () { vitesse(parseFloat(this.value) || 1); });
    var barre = $('ecl-barre');
    barre.addEventListener('input', function () { glisse = true; $('ecl-ecoule').textContent = hms(duree() * barre.value / 1000); });
    barre.addEventListener('change', function () { glisse = false; aller(duree() * barre.value / 1000); });
    $('ecl-vider').addEventListener('click', function () {
      if (!confirm('Vider la liste « ' + listeActive(liste).nom + ' » ?')) return;
      if (courant && index(courant.id) >= 0) { pause(); courant = null; liste.courant = null; }
      liste.items = []; sauver(); rendreListe();
    });
    $('ecl-ecoutes').addEventListener('click', function () {
      var e = liste.ecoutes || {};
      liste.items = liste.items.filter(function (x) { return !e[x.id] || (courant && x.id === courant.id); });
      sauver(); rendreListe();
    });
    $('ecl-choix').addEventListener('change', function () { liste.active = this.value; sauver(); rendreListe(); });
    $('ecl-nouvelle').addEventListener('click', function () {
      var nom = prompt('Nom de la nouvelle liste :', 'Liste ' + (liste.listes.length + 1));
      if (nom === null) return;
      nouvelleListe(nom, []);
      message('Nouvelle liste active : les ▶ et + du site l\'alimentent désormais.');
    });
    $('ecl-renommer').addEventListener('click', function () {
      var l = listeActive(liste), nom = prompt('Nouveau nom de la liste :', l.nom);
      if (nom === null || !nom.trim()) return;
      l.nom = nom.trim().slice(0, 60); sauver(); rendreListe();
    });
    $('ecl-supprimer').addEventListener('click', function () {
      if (liste.listes.length < 2) return;
      var l = listeActive(liste);
      if (!confirm('Supprimer la liste « ' + l.nom + ' » ? Cette action est définitive.')) return;
      if (courant && l.items.some(function (x) { return x.id === courant.id; })) { pause(); courant = null; liste.courant = null; }
      liste.listes = liste.listes.filter(function (x) { return x.id !== l.id; });
      liste.active = liste.listes[0].id; sauver(); rendreListe();
    });
    $('ecl-partager').addEventListener('click', partager);
    if ($('ecl-exporter')) {
      $('ecl-exporter').addEventListener('click', exporter);
      $('ecl-importer').addEventListener('click', function () { $('ecl-fichier').value = ''; $('ecl-fichier').click(); });
      $('ecl-fichier').addEventListener('change', function () { lireFichier(this.files && this.files[0]); });
    }

    audio.addEventListener('timeupdate', function () { majTemps(); memoriser(false); });
    audio.addEventListener('play', majBouton);
    audio.addEventListener('pause', function () { majBouton(); memoriser(true); });
    audio.addEventListener('ended', fin);
    audio.addEventListener('loadedmetadata', majTemps);
    audio.addEventListener('error', function () {
      if (!courant || estVideo() || !audio.getAttribute('src')) return;
      message('Épisode indisponible chez son hébergeur. Passe au suivant avec ⏭.');
    });
    setInterval(function () { if (estVideo()) { majTemps(); memoriser(false); majBouton(); } }, 1000);
    window.addEventListener('pagehide', function () { memoriser(true); });
    window.addEventListener('storage', function (e) { if (e.key === CLE) relire(); });
    window.addEventListener('hashchange', importer);
    try {
      var c = new BroadcastChannel('mc-lecteur');
      c.onmessage = function (m) { if (m.data && m.data.jouer) setTimeout(relire, 50); };
    } catch (e) {}
    importer();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
