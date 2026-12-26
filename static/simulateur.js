// La page du simulateur : poser les unités, lancer le combat, le revoir en images.
// Les règles du combat ne sont pas ici : elles sont dans combat.py.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const PLEINES = "HREJX";               // cases où on ne peut rien poser
  const CHRONO = 30000;

  // Combats proposés à la première visite. Les trois « filmés » viennent des vidéos.
  const u = (nom, camp, x, y, tiers = [], gear = null) => ({ nom, camp, x, y, tiers, gear });
  const EXEMPLES = {
    "Exemple : 5 contre 5": { carte: "Classic", equipes: [
      u("Bucketeer", 0, 2, 4, [1]), u("Farmer", 0, 1, 4, [2], "honey_band_aid"), u("Archer", 0, 1, 7, [1, 3]),
      u("Herbalist", 0, 2, 6), u("Garden Gnome", 0, 3, 5, [2]),
      u("Juggernut", 1, 2, 3), u("Batter", 1, 3, 3, [2]), u("Lobber", 1, 0, 0, [2]),
      u("Frog Witch", 1, 2, 1, [1]), u("Slinger", 1, 4, 1, [1], "acorn_bomb")] },
    "Filmé : Farmer contre 3": { carte: "Training Field", equipes: [
      u("Farmer", 0, 2, 5), u("Batter", 1, 1, 2), u("Farmer", 1, 2, 1), u("Batter", 1, 3, 0)] },
    "Filmé : Hunter contre Bucketeer": { carte: "Training Field", equipes: [
      u("Hunter", 0, 2, 7), u("Bucketeer", 1, 2, 1)] },
    "Filmé : Batter contre Lobber": { carte: "Training Field", equipes: [
      u("Batter", 0, 4, 7), u("Lobber", 1, 0, 0, [1])] },
  };

  // Vrai quand cette page est montrée dans la page « Jouer contre Kregg » (voir tout en bas).
  const integre = window.parent !== window && location.search === "?match";

  // ---------------------------------------------------------------- État
  let equipes = [], carte = Object.keys(PAGE.cartes)[0];
  let miroir = false;      // la carte est retournée de gauche à droite
  let armee = null;        // nom de l'unité prise dans la réserve
  let choisie = null;      // unité sélectionnée sur le plateau
  let historique = [];     // pour le bouton Annuler
  let combat = null;       // le combat calculé, ou null quand on place les unités
  let t = 0, joue = false, avant = 0;
  // Le match en cours : decks, cœurs, énergie, main (voir etat-match.js). prete : la carte de la main sur laquelle on vient de cliquer.
  let match = position.vide(), prete = null, apercu = null, conseil = null, panneau = null;

  const lettres = (nom, retournee) => { const l = PAGE.cartes[nom] || Array(8).fill("....."); return retournee ? l.map((ligne) => [...ligne].reverse().join("")) : l; };
  const lignes = () => lettres(carte, miroir);
  // Dans les matchs commentés : « tourne » montre le combat depuis le côté rouge, « jeu » dessine les unités comme dans le jeu.
  // Le combat calculé reste le même : seul le dessin change.
  let tourne = false, jeu = false;
  const plan = () => (tourne ? [...lignes()].reverse().map((l) => [...l].reverse().join("")) : lignes());
  const uniteEn = (x, y) => equipes.find((e) => e.x === x && e.y === y);
  const campDe = (y) => (y < 4 ? 1 : 0);
  const libre = (x, y) => !PLEINES.includes(lignes()[y][x]) && !uniteEn(x, y);
  const cout = (e) => PAGE.unites[e.nom].cout * (1 + e.tiers.length);
  const total = (camp) => equipes.filter((e) => e.camp === camp).reduce((s, e) => s + cout(e), 0);
  const copie = () => ({ carte, miroir, equipes: equipes.map((e) => ({ ...e, tiers: [...e.tiers] })), match: structuredClone(match) });
  const nombre = (n, chiffres = 1) => (document.documentElement.lang === "en" ? n.toFixed(chiffres) : n.toFixed(chiffres).replace(".", ","));
  const melange = (liste) => { const l = [...liste]; for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; } return l; };

  // N'accepte que des combats corrects (ils peuvent venir d'un lien).
  function verifier(c) {
    if (!c || !PAGE.cartes[c.carte] || !Array.isArray(c.equipes)) return null;
    const prises = new Set(), bonnes = [], sol = lettres(c.carte, c.miroir === true);
    for (const e of c.equipes) {
      const x = Number(e.x), y = Number(e.y);
      if (!PAGE.unites[e.nom] || !(Number.isInteger(x) && x >= 0 && x < 5 && Number.isInteger(y) && y >= 0 && y < 8)) continue;
      if (prises.has(x + "," + y) || PLEINES.includes(sol[y][x])) continue;
      prises.add(x + "," + y);
      const tiers = [1, 2, 3].filter((n) => (e.tiers || []).includes(n)).slice(0, 2);
      bonnes.push({ nom: e.nom, camp: campDe(y), x, y, tiers, gear: PAGE.gears[e.gear] ? e.gear : null, neuve: Boolean(e.neuve), gearNeuf: Boolean(e.gearNeuf) });
    }
    return { carte: c.carte, miroir: c.miroir === true, equipes: bonnes, match: position.verifier(c.match, PAGE.kregg) };
  }

  // Le combat dans l'adresse de la page : #Classic~Archer.0.7.13.piranha~... Carte retournée : #Classic.m~... Avec un deck, l'état du match suit (voir etat-match.js),
  // et une unité arrivée dans la manche finit par .n (.g si c'est seulement son Gear).
  const enMatch = () => Boolean(match.decks[0] || match.decks[1]);
  const versLien = () => "#" + [carte + (miroir ? ".m" : ""), ...equipes.map((e) => [e.nom, e.x, e.y, e.tiers.join(""), e.gear || "", ...(enMatch() && (e.neuve || e.gearNeuf) ? [(e.neuve ? "n" : "") + (e.gearNeuf ? "g" : "")] : [])].join(".")), ...(enMatch() ? [position.ecrire(match, PAGE.kregg)] : [])]
    .map(encodeURIComponent).join("~");
  function depuisLien(texte) {
    try {
      const [nomCarte, ...reste] = texte.slice(1).split("~").map(decodeURIComponent), etat = reste.find((r) => r[0] === "=");
      return verifier({ carte: nomCarte.replace(/\.m$/, ""), miroir: nomCarte.endsWith(".m"), match: etat && position.lire(etat, PAGE.kregg), equipes: reste.filter((r) => r !== etat).map((r) => {
        const [nom, x, y, tiers, gear, arrivee] = r.split(".");
        return { nom, x, y, tiers: [...(tiers || "")].map(Number), gear, neuve: arrivee?.includes("n"), gearNeuf: arrivee?.includes("g") };
      }) });
    } catch { return null; }
  }

  // Ce que le navigateur retient d'une visite à l'autre.
  function lireMemoire(cle, defaut) {
    try { return JSON.parse(localStorage.getItem("tt-" + cle)) ?? defaut; } catch { return defaut; }
  }
  function ecrireMemoire(cle, valeur) {
    try { localStorage.setItem("tt-" + cle, JSON.stringify(valeur)); } catch { /* navigation privée */ }
  }

  // Toute modification du placement passe par ici.
  function changer(action) {
    const ancien = copie();
    action();
    historique.push(ancien);
    if (historique.length > 50) historique.shift();
    actualiser();
  }
  function charger(c) {
    const bon = verifier(c);
    if (!bon) return;
    changer(() => { ({ carte, miroir, equipes, match } = bon); choisie = prete = null; });
  }

  // ---------------------------------------------------------------- Moteur
  let moteurPret = false, numero = 0;
  const attentes = {};
  const ouvrier = new Worker(PAGE.static + "moteur.js", { type: "module" });
  function demander(genre, contenu) {
    return new Promise((ok, non) => {
      attentes[++numero] = { ok, non };
      ouvrier.postMessage({ genre, numero, ...contenu });
    });
  }
  ouvrier.onmessage = ({ data }) => {
    if (data.genre === "avance") {
      message(`${data.essais} placements essayés, encore ${Math.max(0, Math.ceil(data.reste / 1000))} s`);
      return;
    }
    const { ok, non } = attentes[data.numero];
    delete attentes[data.numero];
    data.erreur ? non(new Error(data.erreur)) : ok(data.resultat);
  };
  ouvrier.onerror = () => {
    for (const cle of Object.keys(attentes)) { attentes[cle].non(new Error("moteur arrêté")); delete attentes[cle]; }
  };
  demander("charger", { moteur: new URL(PAGE.moteur, location.href).href, stats: PAGE.stats })
    .then(() => { moteurPret = true; boutons(); })
    .catch((e) => {
      el("lancer").textContent = "Moteur indisponible";
      message(integre ? "The fight couldn't load. Check your connection, then reload the page." : "Le moteur de combat n'a pas pu se charger. Vérifie ta connexion, puis recharge la page.", true);
      console.error(e);
    });

  function message(texte, erreur) {
    el("message").textContent = texte;
    el("message").className = erreur ? "erreur" : "aide";
  }

  // ---------------------------------------------------------------- Placement
  const boutonsCases = [...document.querySelectorAll("#plateau button")];
  const caseEn = (x, y) => boutonsCases[y * 5 + x];
  boutonsCases.forEach((b) => { b.dataset.nom = nomCase(+b.dataset.x, +b.dataset.y); });

  function actualiser() {
    arreter();
    el("carte").value = carte;
    el("miroir").setAttribute("aria-pressed", String(miroir));
    plan().forEach((ligne, y) => [...ligne].forEach((lettre, x) => {
      const b = caseEn(x, y), e = uniteEn(x, y);
      b.className = e ? "prise" : "";
      b.setAttribute("aria-label", `${nomCase(x, y)} : ` +
        (e ? `${e.nom} ${e.camp ? "adverse" : "à toi"}` : lettre === "." ? "vide" : PAGE.terrains[lettre]));
      b.setAttribute("aria-selected", String(Boolean(e && e === choisie)));
    }));
    for (const camp of [0, 1]) {
      const n = equipes.filter((e) => e.camp === camp).length;
      el("total-" + camp).textContent = `${n} unité${n > 1 ? "s" : ""}, coût ${total(camp)}`;
    }
    document.querySelectorAll("#palette button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.nom === armee)));
    fiche();
    montrerPortee();
    boutons();
    panneau?.actualiser();
    history.replaceState(null, "", versLien());
    if (!integre) ecrireMemoire("dernier", copie());
    dessiner();
  }

  // Un bouton avec une icône : son nom reste écrit dans la bulle et pour les lecteurs d'écran.
  function icone(bouton, dessin, nom) {
    if (bouton.title === nom) return;
    bouton.innerHTML = `<svg class="ico" aria-hidden="true"><use href="#b-${dessin}"/></svg>`;
    bouton.title = nom;
    bouton.setAttribute("aria-label", nom);
  }

  function boutons() {
    const pret = moteurPret && equipes.some((e) => e.camp === 0) && equipes.some((e) => e.camp === 1);
    if (moteurPret) icone(el("lancer"), ...(!combat ? ["lire", integre ? "Play" : "Lancer"] : joue ? ["pause", "Pause"] : t >= combat.duree ? ["relancer", integre ? "Replay" : "Revoir"] : ["lire", integre ? "Resume" : "Reprendre"]));
    el("lancer").disabled = !pret;
    el("chercher").disabled = !pret;
    el("retour").disabled = !combat;
    el("temps").disabled = !combat;
    el("annuler").disabled = !historique.length;
  }

  function montrerPortee() {
    const vue = enMain?.visee || choisie;        // celle qu'on tient au-dessus d'une case, sinon celle qu'on a choisie
    zonesVues = vue && !combat ? portees(vue, lignes(), PAGE.stats[vue.nom].portee, equipes.filter((e) => e !== enMain?.unite)) : [];
    montrerPortees(caseEn, el("legende-portees"), zonesVues, vue ? vue.nom : "");
  }

  // La fiche de l'unité choisie : améliorations et Gear.
  function fiche() {
    const boite = el("choisie");
    const nom = choisie ? choisie.nom : armee;
    if (!nom) {
      boite.innerHTML = '<p class="aide">Choisis une unité, puis une case. En bas : ton équipe. En haut : l\'adversaire.</p>';
      return;
    }
    const f = PAGE.unites[nom], s = PAGE.stats[nom];
    const image = (src) => (src ? `<img src="${src}" alt="">` : '<span class="sans-image"></span>');
    const plein = choisie && choisie.tiers.length >= 2;
    boite.innerHTML = `<h3><a href="${f.lien}">${nom}</a> ${choisie ? `<span class="aide">coût ${cout(choisie)}</span> <button type="button" id="retirer" class="bouton-ico" title="Retirer" aria-label="Retirer"><svg class="ico" aria-hidden="true"><use href="#b-corbeille"/></svg></button>` : ""}</h3>
      <p class="aide">${s.vie} PV (+${s.amelioration_vie} par amélioration), ${s.degats} dégâts, ${nombre(s.intervalle_attaque)} s, portée ${s.portee}</p>` +
      f.capacites.map((c) => {
        const tier = Number(c.nom[1]);
        const mis = choisie && choisie.tiers.includes(tier);
        // Le symbole d'une amélioration est aussi son bouton. Celui du passif est une simple image.
        const symbole = c.nom[0] !== "T" ? `<span class="symbole-passif" title="${c.nom}">${image(c.image)}</span>`
          : `<button type="button" class="tier" data-tier="${tier}" aria-pressed="${Boolean(mis)}" ${!choisie || (plein && !mis) ? "disabled" : ""} aria-label="Amélioration ${tier}" title="Amélioration ${tier} (touche ${tier})">${image(c.image)}</button>`;
        return `<div class="ligne-capacite">${symbole}<span>${c.texte}</span></div>`;
      }).join("") +
      (choisie ? `<div id="choix-gear">${Object.entries(PAGE.gears).map(([cle, g]) =>
        `<button type="button" data-gear="${cle}" aria-pressed="${choisie.gear === cle}" aria-label="${g.nom}" title="${g.nom}">${image(g.image)}</button>`).join("")}</div>
        ${match.decks[0] && !choisie.camp && position.manche(match) > 1 ? `<button type="button" id="arrivee" class="bascule" aria-pressed="${Boolean(choisie.neuve)}" title="Seule une unité arrivée dans la manche peut encore changer de case">Arrivée cette manche</button>` : ""}
        <p class="aide">${choisie.gear ? `<b>${PAGE.gears[choisie.gear].nom}</b> : ${PAGE.gears[choisie.gear].texte}` : "Un Gear au maximum."}</p>`
        : '<p class="aide">Clique sur une case pour la poser.</p>');
  }

  el("choisie").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !choisie) return;
    const unite = choisie, repere = b.id === "arrivee" ? "#arrivee" : b.dataset.tier ? `[data-tier="${b.dataset.tier}"]` : `[data-gear="${b.dataset.gear}"]`;
    changer(() => {
      if (b.id === "retirer") return retirer(unite);
      if (b.id === "arrivee") unite.neuve = !unite.neuve;
      if (b.dataset.tier) basculerTier(unite, Number(b.dataset.tier));
      if (b.dataset.gear) { unite.gear = unite.gear === b.dataset.gear ? null : b.dataset.gear; vieDe(unite).change = performance.now(); }
    });
    const memeBouton = el("choisie").querySelector(repere);
    if (memeBouton) memeBouton.focus();
  });

  function basculerTier(unite, n) {
    vieDe(unite).change = performance.now();
    if (!unite.tiers.includes(n) && prete !== null && match.main[prete] === unite.nom && !unite.camp) { match.main[prete] = null; prete = null; }   // la carte est utilisée
    unite.tiers = unite.tiers.includes(n) ? unite.tiers.filter((m) => m !== n) : [...unite.tiers, n].sort();
  }

  // Raccourcis : 1, 2, 3 (ou & é ") pour les améliorations de l'unité choisie. Sans unité choisie, 1 à 6 mettent une carte de ton
  // deck dans ta main. Échap : plus rien n'est choisi.
  // e.code désigne la touche du clavier, quel que soit le caractère écrit dessus.
  document.addEventListener("keydown", (e) => {
    const touche = /^(?:Digit|Numpad)([1-6])$/.exec(e.code);
    if (combat || e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.target.closest("input, select, textarea")) return;
    if (e.key === "Escape" && (choisie || armee)) { choisie = armee = prete = null; actualiser(); }
    if (!touche) return;
    const n = Number(touche[1]);
    if (!choisie || n > 3) { if (match.decks[0]) { e.preventDefault(); panneau?.mettreEnMain(n - 1); } return; }
    e.preventDefault();
    if (choisie.tiers.length >= 2 && !choisie.tiers.includes(n)) {
      message(`Deux améliorations au maximum : enlève T${choisie.tiers[0]} ou T${choisie.tiers[1]} d'abord.`);
      return;
    }
    message("");
    changer(() => basculerTier(choisie, n));
  });

  function retirer(unite) {
    equipes = equipes.filter((e) => e !== unite);
    if (choisie === unite) choisie = null;
  }

  function poser(nom, x, y, neuve = false) {
    if (!libre(x, y)) return;
    changer(() => {
      choisie = u(nom, campDe(y), x, y);
      if (neuve) choisie.neuve = true;          // glissée depuis le deck : achetée dans cette manche
      if (prete !== null && match.main[prete] === nom && !choisie.camp) { choisie.neuve = true; match.main[prete] = null; armee = null; }   // achetée depuis la main
      prete = null;
      equipes.push(choisie);
      vieDe(choisie).pose = performance.now();
    });
    viderRecherche();                           // l'unité cherchée est posée : toute la liste revient
  }

  function deplacer(unite, x, y) {
    if (PLEINES.includes(lignes()[y][x]) || (unite.x === x && unite.y === y)) return;
    changer(() => {
      const autre = uniteEn(x, y);
      if (autre) { autre.x = unite.x; autre.y = unite.y; autre.camp = campDe(autre.y); }
      unite.x = x; unite.y = y; unite.camp = campDe(y);
      vieDe(unite).pose = performance.now(); if (autre) vieDe(autre).pose = performance.now();
      choisie = unite;
    });
  }

  function cliquerCase(x, y) {
    if (combat) { revenir(); return; }
    const e = uniteEn(x, y);
    if (e) { choisie = e === choisie ? null : e; armee = null; actualiser(); }
    else if (armee) poser(armee, x, y);
    else if (choisie) deplacer(choisie, x, y);
  }

  el("palette").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    armee = armee === b.dataset.nom ? null : b.dataset.nom;
    choisie = prete = null;
    actualiser();
  });

  // La recherche : le nom, les initiales ou les abréviations habituelles. Entrée prend la première unité trouvée.
  const ABREGES = { Woodcarver: "wc", Scarecrow: "sc", Bucketeer: "bt" }, chercheur = el("trouver-unite");
  const trouvees = () => [...document.querySelectorAll("#palette button:not([hidden])")];
  function filtrer() {
    const mot = chercheur.value.trim().toLowerCase();
    document.querySelectorAll("#palette button").forEach((b) => {
      const nom = b.dataset.nom.toLowerCase(), court = [nom.split(" ").map((m) => m[0]).join(""), ABREGES[b.dataset.nom]];
      b.hidden = Boolean(mot) && !nom.includes(mot) && !(mot.length > 1 && court.includes(mot));
    });
  }
  function viderRecherche() { if (chercheur.value) { chercheur.value = ""; filtrer(); } }
  chercheur.addEventListener("input", filtrer);
  chercheur.addEventListener("keydown", (e) => {
    if (e.key === "Escape") viderRecherche();
    if (e.key === "Enter" && chercheur.value.trim() && trouvees()[0]) { armee = trouvees()[0].dataset.nom; choisie = prete = null; actualiser(); }
  });

  // Une carte de ton deck ou de ta main, lâchée sur une case. place : sa place dans la main, ou null.
  function poserCarte({ nom, camp, place }, x, y) {
    if (campDe(y) !== camp) return message(camp ? "Ses unités se posent en haut." : "Tes unités se posent en bas.");
    const la = equipes.find((e) => e.camp === camp && e.nom === nom);
    if (la && place === null) return deplacer(la, x, y);
    if (la) { prete = place; choisie = la; armee = null; actualiser(); return message(`${nom} est déjà là : choisis T1, T2 ou T3.`); }
    if (!libre(x, y)) return;
    const main = camp ? -1 : place ?? match.main.indexOf(nom);
    prete = main < 0 ? null : main;
    message("");
    poser(nom, x, y, !camp);
  }

  // Glisser une unité, depuis le plateau, la réserve ou ton deck (à la souris).
  let prise = null, glisse = null, ignorerClic = false;
  document.addEventListener("pointerdown", (e) => {
    ignorerClic = false;
    if (e.button || combat) return;
    const c = e.target.closest("#plateau button"), r = e.target.closest("#palette button"), d = e.target.closest("[data-unite]");
    if (c && uniteEn(+c.dataset.x, +c.dataset.y)) prise = { unite: uniteEn(+c.dataset.x, +c.dataset.y), x: e.clientX, y: e.clientY };
    else if (r && e.pointerType === "mouse") { prise = { nom: r.dataset.nom, x: e.clientX, y: e.clientY }; }
    else if (d && e.pointerType === "mouse") prise = { nom: d.dataset.unite, carte: { nom: d.dataset.unite, camp: Number(d.dataset.camp), place: d.dataset.place ? Number(d.dataset.place) : null }, x: e.clientX, y: e.clientY };
  });
  document.addEventListener("pointermove", (e) => {
    if (!prise) return;
    if (!glisse && Math.hypot(e.clientX - prise.x, e.clientY - prise.y) < 7) return;
    if (!glisse) {
      glisse = document.createElement("div");
      glisse.id = "glisse";
      const nom = prise.nom || prise.unite.nom, src = PAGE.unites[nom].image;
      glisse.innerHTML = src ? `<img src="${src}" alt="">` : initiales(nom);
      document.body.append(glisse);
    }
    glisse.style.transform = `translate(${e.clientX}px, ${e.clientY}px)`;
    tenir(e.clientX, e.clientY);
  });
  // Au-dessus de l'arène, on tient la figurine elle-même : la case visée s'allume, avec ce que l'unité pourra atteindre de là.
  let enMain = null;
  function tenir(cx, cy) {
    const p = P?.sous(cx, cy), dedans = Boolean(p), avant = enMain?.visee, modele = prise.unite || { nom: prise.nom, tiers: [], gear: null };
    const x = dedans ? Math.floor(p[0]) : -1, y = dedans ? Math.floor(p[1]) : -1;
    const bonne = x >= 0 && x < 5 && y >= 0 && y < 8 && !PLEINES.includes(lignes()[y][x]) && (prise.carte ? campDe(y) === prise.carte.camp : true) && (prise.unite || !uniteEn(x, y));
    enMain = dedans ? { unite: prise.unite, nom: modele.nom, tiers: modele.tiers, gear: modele.gear, x: p[0] - 0.5, y: p[1] - 0.5, visee: bonne ? { ...modele, x, y, camp: campDe(y) } : null } : null;
    glisse.style.visibility = dedans ? "hidden" : "";
    if (avant?.x !== enMain?.visee?.x || avant?.y !== enMain?.visee?.y) montrerPortee();
    if (P?.calme) dessiner();
  }
  function lacher(e) {
    if (glisse) {
      ignorerClic = true;
      glisse.remove();
      const dessous = document.elementFromPoint(e.clientX, e.clientY);
      const c = dessous && dessous.closest("#plateau button");
      if (c && e.type === "pointerup") {
        const x = +c.dataset.x, y = +c.dataset.y;
        prise.carte ? poserCarte(prise.carte, x, y) : prise.nom ? poser(prise.nom, x, y) : deplacer(prise.unite, x, y);
      }
    }
    const tenait = enMain;
    prise = glisse = enMain = null;
    if (tenait) { montrerPortee(); dessiner(); }
  }
  document.addEventListener("pointerup", lacher);
  document.addEventListener("pointercancel", lacher);
  document.addEventListener("dragstart", (e) => { if (e.target.closest("#simu img")) e.preventDefault(); });
  document.addEventListener("click", (e) => { if (ignorerClic) { ignorerClic = false; e.stopPropagation(); e.preventDefault(); } }, true);

  el("plateau").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) cliquerCase(+b.dataset.x, +b.dataset.y);
  });
  el("plateau").addEventListener("contextmenu", (e) => {
    const b = e.target.closest("button"), unite = b && uniteEn(+b.dataset.x, +b.dataset.y);
    if (!unite || combat) return;
    e.preventDefault();
    if (e.pointerType !== "touch") changer(() => retirer(unite));
  });
  el("plateau").addEventListener("keydown", (e) => {
    const b = e.target.closest("button"), pas = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[e.key];
    const x = +b.dataset.x, y = +b.dataset.y;
    if (pas) {
      const suivante = x + pas[0] >= 0 && x + pas[0] < 5 && y + pas[1] >= 0 && y + pas[1] < 8 && caseEn(x + pas[0], y + pas[1]);
      e.preventDefault();
      if (suivante) { b.tabIndex = -1; suivante.tabIndex = 0; suivante.focus(); }
    } else if ((e.key === "Delete" || e.key === "Backspace") && uniteEn(x, y) && !combat) changer(() => retirer(uniteEn(x, y)));
  });

  el("carte").addEventListener("change", (e) => changer(() => {
    carte = e.target.value; miroir = false;
    equipes = equipes.filter((a) => !PLEINES.includes(lignes()[a.y][a.x]));
    if (!equipes.includes(choisie)) choisie = null;
  }));
  // Avec un deck, on revient au début du match.
  el("vider").addEventListener("click", () => (panneau && enMatch() ? modifier(panneau.debutDeMatch) : changer(() => { equipes = []; choisie = null; })));
  el("echanger").addEventListener("click", () => {
    // Demi-tour du plateau. Sur une carte non symétrique, une unité peut tomber sur un obstacle.
    const perdues = equipes.filter((e) => PLEINES.includes(lignes()[7 - e.y][4 - e.x])).length;
    changer(() => {
      equipes.forEach((e) => { e.x = 4 - e.x; e.y = 7 - e.y; e.camp = campDe(e.y); });
      equipes = equipes.filter((e) => !PLEINES.includes(lignes()[e.y][e.x]));
      if (!equipes.includes(choisie)) choisie = null;
      Object.assign(match, { decks: match.decks.reverse(), coeurs: match.coeurs.reverse(), energie: 0, relances: 0, main: [null, null, null], ferme: false });
    });
    if (perdues) message(`${perdues} unité(s) retirée(s) : un obstacle occupe leur nouvelle case.`);
  });
  // De gauche à droite : les obstacles et les unités changent de colonne ensemble, donc personne ne tombe sur un obstacle.
  el("miroir").addEventListener("click", () => changer(() => { miroir = !miroir; for (const e of equipes) e.x = 4 - e.x; }));
  el("annuler").addEventListener("click", () => {
    const ancien = historique.pop();
    if (!ancien) return;
    ({ carte, miroir, equipes, match } = ancien);
    choisie = prete = null;
    actualiser();
  });

  // ---------------------------------------------------------------- S'entraîner
  el("hasard").addEventListener("click", () => {
    const budget = total(0) || 14;
    changer(() => {
      equipes = equipes.filter((e) => e.camp === 0);
      const cases = melange(boutonsCases.filter((b) => b.dataset.y < 4 && libre(+b.dataset.x, +b.dataset.y)));
      let reste = budget;
      const adverses = [];
      for (let essai = 0; essai < 200 && reste > 0; essai++) {
        const vieille = adverses.length && Math.random() < 0.35 && melange(adverses)[0];
        if (vieille && vieille.tiers.length < 2 && PAGE.unites[vieille.nom].cout <= reste) {
          vieille.tiers = [...vieille.tiers, melange([1, 2, 3].filter((n) => !vieille.tiers.includes(n)))[0]].sort();
          reste -= PAGE.unites[vieille.nom].cout;
        } else {
          const nom = melange(Object.keys(PAGE.unites).filter((n) => PAGE.unites[n].cout <= reste && !adverses.some((a) => a.nom === n)))[0];
          const b = nom && cases.pop();
          if (!b) continue;
          adverses.push(u(nom, 1, +b.dataset.x, +b.dataset.y));
          reste -= PAGE.unites[nom].cout;
        }
      }
      // Les courtes portées devant, les longues derrière.
      const places = adverses.map((a) => [a.x, a.y]).sort((a, b) => b[1] - a[1]);
      adverses.sort((a, b) => PAGE.stats[a.nom].portee - PAGE.stats[b.nom].portee).forEach((a, i) => { [a.x, a.y] = places[i]; });
      equipes.push(...adverses);
      choisie = null;
    });
  });

  el("chercher").addEventListener("click", async () => {
    arreter();
    const lien = versLien();
    el("chercher").disabled = el("lancer").disabled = true;
    try {
      const r = await demander("chercher", { demande: copieMoteur(), duree: 10000 });
      if (versLien() !== lien) return message("Recherche abandonnée : le placement a changé entre-temps.");
      if (r.note <= r.depart) message(`${r.essais} placements essayés : aucun n'est meilleur que le tien.`);
      else {
        changer(() => { equipes = r.equipes; choisie = null; });
        message(`Meilleur placement trouvé sur ${r.essais} essais : ${noteEnMots(r.depart)} → ${noteEnMots(r.note)}. « Annuler » remet le tien.`);
      }
    } catch (e) { message("La recherche a échoué : " + e.message, true); }
    finally { boutons(); }
  });
  // La note va de -2 (défaite nette) à +2 (victoire avec tous ses PV) : voir noter_equipe.
  const noteEnMots = (n) => n >= 1 ? `victoire, ${Math.round((n - 1) * 100)} % des PV restants`
    : n <= -1 ? `défaite, ${Math.round((-n - 1) * 100)} % des PV restants à l'adversaire` : "combat serré";

  // ---------------------------------------------------------------- Mes combats
  function listeGardes() {
    const gardes = lireMemoire("combats", {});
    const boite = el("gardes");
    boite.textContent = "";
    for (const [nom, c] of [...Object.entries(gardes), ...Object.entries(EXEMPLES)]) {
      const li = document.createElement("li"), ouvrir = document.createElement("button");
      ouvrir.type = "button"; ouvrir.textContent = nom;
      ouvrir.onclick = () => charger(c);
      li.append(ouvrir);
      if (gardes[nom] === c) {
        const enlever = document.createElement("button");
        enlever.type = "button"; enlever.textContent = "×"; enlever.setAttribute("aria-label", "Supprimer " + nom);
        enlever.onclick = () => { delete gardes[nom]; ecrireMemoire("combats", gardes); listeGardes(); };
        li.append(enlever);
      }
      boite.append(li);
    }
  }
  el("garder").addEventListener("click", () => {
    const gardes = lireMemoire("combats", {});
    const nom = el("nom-combat").value.trim() || `Combat ${Object.keys(gardes).length + 1}`;
    gardes[nom] = copie();
    ecrireMemoire("combats", gardes);
    el("nom-combat").value = "";
    listeGardes();
    message(`« ${nom} » est gardé dans ce navigateur.`);
  });
  el("lien").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(location.href); message("Lien copié : il contient tout le placement."); }
    catch { message("Copie impossible : prends l'adresse de la page, elle contient tout le placement."); }
  });

  // ---------------------------------------------------------------- Lecture du combat
  const copieMoteur = () => ({ carte: lignes(), equipes: copie().equipes, premier: premierCamp });
  let premierCamp = 0;     // le camp qui agit en premier au même instant (choisi par la page du match)

  el("lancer").addEventListener("click", async () => {
    if (combat) {
      if (!joue && t >= combat.duree) t = 0;
      joue = !joue;
      avant = performance.now();
      boutons();
      if (joue) requestAnimationFrame(image);
      return;
    }
    el("lancer").disabled = true;
    const lien = versLien();
    try {
      const resultat = await demander("simuler", { demande: copieMoteur() });
      if (versLien() !== lien) return;
      combat = resultat;
      combat.fin = combat.duree + 1200;     // on laisse finir la dernière animation
      message("");
      t = 0; joue = true; avant = performance.now();
      armee = null; choisie = null;
      enCombat(true);
      montrerPortee(); fiche(); remplirJournal();
      el("temps").max = combat.duree;
      requestAnimationFrame(image);
    } catch (e) { message("Le calcul a échoué : " + e.message, true); console.error(e); }
    finally { boutons(); }
  });

  function arreter() {
    combat = null; joue = false; t = 0;
    enCombat(false);
    el("temps").value = 0;
    el("chrono").textContent = "";
    el("bilan-combat").hidden = true;
    el("verdict").innerHTML = '<p class="aide">Lance le combat pour voir qui gagne.</p>';
    el("journal").querySelector("ol").textContent = "";
  }
  function revenir() { (combat && t >= combat.duree ? tirerRideau : (f) => f())(actualiser); }
  el("retour").addEventListener("click", revenir);
  el("temps").addEventListener("input", (e) => {
    if (!combat) return;
    t = +e.target.value; joue = false;
    if (t >= combat.duree) t = combat.fin;
    boutons(); dessiner();
  });

  function image(maintenant) {
    if (!combat || !joue) return;
    t += Math.min(100, maintenant - avant) * Number(el("vitesse").value);
    avant = maintenant;
    if (t >= combat.fin) { t = combat.fin; joue = false; boutons(); if (integre) window.parent.postMessage("fini", location.origin); }
    el("temps").value = Math.min(t, combat.duree);
    dessiner();
    if (joue) requestAnimationFrame(image);
  }

  // Rejoue le journal depuis le début jusqu'à l'instant « quand ».
  // C'est rapide, et ça permet d'avancer ou de reculer sans rien casser.
  function etatA(quand) {
    const e = { unites: new Map(), tirs: [], zones: [], miels: new Map(), textes: [], terrain: lignes().map((l) => [...l]), touche: {}, casses: [] };
    const tourner = (a, dx, dy, q) => { if (dx || dy) a.regard = { avant: a.regard ? a.regard.vers : null, vers: [dx, dy], q }; };
    const ajouter = (f, ne) => e.unites.set(f.id, { ...f, bouclier: 0, x0: f.x, y0: f.y, t0: -1, d0: 1, ne, mort: null, effets: {}, attaque: null,
      inflige: 0, recu: 0, soigne: 0, elim: 0, frappe: -9999 });
    combat.unites.forEach((f) => ajouter(f, -9999));
    for (const l of combat.journal) {
      if (l[0] > quand) break;
      const [q, genre, id] = l, a = e.unites.get(id);
      switch (genre) {
        case "invoque": ajouter(id, q); break;
        case "saut": case "roule": case "recule": case "teleporte":
          // Arrêté en pleine roulade : il repart d'où il en était, pas de l'arrivée prévue.
          if (a.saut === "roule" && q < a.t0 + a.d0) { const fait = (q - a.t0) / a.d0; Object.assign(a, { x: a.x0 + (a.x - a.x0) * fait, y: a.y0 + (a.y - a.y0) * fait }); }
          if (genre !== "recule") tourner(a, l[3] - a.x, l[4] - a.y, genre === "saut" ? q + Math.max(0, l[5] - 480) : q);
          Object.assign(a, { x0: a.x, y0: a.y, x: l[3], y: l[4], t0: q, d0: l[5], saut: genre }); break;
        case "attaque": tourner(a, l[3] - a.x, l[4] - a.y, q); a.attaque = { t: q, x: l[3], y: l[4], elan: l[5] }; break;
        case "charge": a.charge = { t: q, d: l[3] }; break;
        case "pv": {
          const change = l[3] + l[5] - a.pv - a.bouclier, source = e.unites.get(l[7]);
          if (l[6] < 0) { a.recu -= Math.min(0, change); a.frappe = q; a.couleurCoup = COUPS[source?.nom]; if (source) source.inflige -= Math.min(0, change); }
          else if (l[6] > 0 && source && l[4] === a.pv_max) source.soigne += Math.max(0, change);
          if (l[6] > 0) a.soin = q;
          a.pv = l[3]; a.pv_max = l[4]; a.bouclier = l[5];
          if (l[6]) e.textes.push({ q, x: a.x, y: a.y, texte: (l[6] > 0 ? "+" : "") + Math.abs(l[6]), couleur: l[6] < 0 ? "#ffd21e" : "#6dff5a", taille: 0.27 + Math.min(0.17, Math.abs(l[6]) / 90), decalage: (id * 7 % 5 - 2) * 0.09 });
          break;
        }
        case "mana": a.mana = l[3]; break;
        case "effet": a.effets[l[3]] = l[4]; break;
        case "fin_effet": delete a.effets[l[3]]; break;
        case "mot": e.textes.push({ q, x: a.x, y: a.y, texte: l[3], couleur: "#5fe0ff", taille: 0.27, decalage: 0, mot: true }); break;
        case "mort": { const k = e.unites.get(l[3]), dx = k ? a.x - k.x : 0, dy = k ? a.y - k.y : 0, n = Math.hypot(dx, dy); a.mort = q; a.envol = n ? [dx / n, dy / n] : null; } if (e.unites.get(l[3]) && e.unites.get(l[3]).camp !== a.camp) e.unites.get(l[3]).elim++; break;
        case "tir": e.tirs.push({ q, x0: l[3], y0: l[4], x1: l[5], y1: l[6], d: Math.max(1, l[7]), genre: l[8], nom: [...e.unites.values()].find((v) => v.x === l[3] && v.y === l[4] && v.mort === null)?.nom }); break;
        case "zone": e.zones.push({ q, genre: l[2], cases: l[3], d: l[4] }); break;
        case "miel": e.miels.set(l[2], { cases: l[3], fin: l[4] }); break;
        case "terrain": if (l[4] <= 0) { e.casses.push({ q, x: l[2], y: l[3], couleur: DEBRIS[e.terrain[l[3]][l[2]]] || "#9aa5b5" }); e.terrain[l[3]][l[2]] = "."; } else e.touche[l[2] + "," + l[3]] = q; break;
        case "obstacle": e.terrain[l[5]][l[4]] = e.terrain[l[3]][l[2]]; e.terrain[l[3]][l[2]] = "."; break;
        case "fin_du_temps": e.finTemps = q; break;
      }
    }
    // Après le chrono, tout le monde perd 1 PV toutes les 50 ms.
    if (e.finTemps) for (const a of e.unites.values()) if (!a.mort) a.pv = Math.max(1, a.pv);
    return e;
  }

  // Fait faire un demi-tour à tout ce qui se dessine (pas au combat lui-même).
  function demiTour(e) {
    for (const a of e.unites.values()) {
      Object.assign(a, { x: 4 - a.x, y: 7 - a.y, x0: 4 - a.x0, y0: 7 - a.y0 });
      a.demi = true;
      if (a.attaque) a.attaque = { ...a.attaque, x: 4 - a.attaque.x, y: 7 - a.attaque.y };
      if (a.regard) a.regard = { ...a.regard, avant: a.regard.avant && a.regard.avant.map((n) => -n), vers: a.regard.vers.map((n) => -n) };
      if (a.envol) a.envol = a.envol.map((n) => -n);
    }
    const cases = (l) => l.map(([x, y]) => [4 - x, 7 - y]);
    e.tirs.forEach((s) => Object.assign(s, { x0: 4 - s.x0, y0: 7 - s.y0, x1: 4 - s.x1, y1: 7 - s.y1 }));
    e.casses.forEach((c) => { c.x = 4 - c.x; c.y = 7 - c.y; });
    e.zones.forEach((z) => { z.cases = cases(z.cases); });
    e.miels.forEach((m) => { m.cases = cases(m.cases); });
    e.textes.forEach((n) => { n.x = 4 - n.x; n.y = 7 - n.y; });
    e.terrain = e.terrain.reverse().map((l) => l.reverse());
    e.touche = Object.fromEntries(Object.entries(e.touche).map(([c, q]) => { const [x, y] = c.split(","); return [`${4 - x},${7 - y}`, q]; }));
    return e;
  }

  // ---------------------------------------------------------------- Dessin
  // L'arène, les personnages, leurs gestes et les barres de vie : voir le dossier arene. Ici, on dit seulement ce qu'il faut montrer.
  let P;                                        // le plateau : undefined tant qu'il charge, null si l'appareil ne sait pas faire de 3D
  let marquesDe, JAUNE, ctx, ecran, largeur, ecrire, fleche, vignette;
  let zonesVues = [];                           // ce que l'unité choisie peut atteindre (portees.js)
  const initiales = (nom) => nom.split(" ").map((m) => m[0]).join("");
  // Le petit Strawman n'a pas d'image à lui : celle de son Gear.
  const imageDe = (nom) => (nom === "Strawman" ? PAGE.gears.strawman.image : PAGE.unites[nom]?.image);
  import(PAGE.arene).then((m) => {
    P = m.creerPlateau(el("cadre"), el("plateau"), {
      gear: (cle) => PAGE.gears[cle].image, symbole: (nom, n) => PAGE.unites[nom].capacites.find((c) => c.nom === "T" + n)?.image,
      effet: (nom) => PAGE.static + "img/effets-combat/" + nom + ".svg", visage: imageDe, redessiner: () => { if (!joue) dessiner(); },
    });
    ({ marquesDe, JAUNE } = m); ({ ctx, ecran, largeur, ecrire, fleche, vignette } = P);
    P.vivre(dessiner, () => joue || (combat && !rideau));
    P.taille();
  }).catch((e) => {
    P = null; console.error(e);
    message("Ton navigateur ne peut pas afficher l'arène. Essaie avec Chrome, Edge ou Firefox à jour.", true);
  });

  // Ce qu'on retient de chaque unité posée, juste pour l'animer : quand elle est arrivée, quand elle a changé.
  const vies = new WeakMap();
  let numeroVie = 0;
  function vieDe(unite) { if (!vies.has(unite)) vies.set(unite, { cle: "p" + ++numeroVie }); return vies.get(unite); }

  const ICONES = { vitesse: "speed", vitesse_attaque: "speed", defense: "defense", degats: "degats", invisible: "invisible", inarretable: "unstoppable",
    etourdi: "stun", enracine: "root", provoque: "taunt", desarme: "disarm", sans_soin: "anti_heal", lent: "slow", maudit: "hex", brulure: "burn" };
  const DEBRIS = { H: "#2f8a5c", R: "#5f86d8", J: "#f0a522", X: "#e0203a", P: "#8a5a2c" };
  // La couleur qui reste un instant sur l'unité touchée, selon qui l'a touchée (relevé sur les films).
  const COUPS = { Leafblower: [0.5, 1, 0.4], Farmer: [0.5, 1, 0.4], "Frog Witch": [1, 0.55, 0.2], "Dart Thrower": [0.7, 0.5, 1], Hexcaster: [0.7, 0.4, 1], Lobber: [0.8, 0.7, 1] };

  // Où le Haymaker finira sa roulade. Même règle que « roulades » et « arriver » dans combat.py.
  function arriveeHaymaker(h) {
    const devant = h.camp ? 1 : -1, x = h.x;
    if (lignes()[h.y][x] === "P" && !h.tiers.includes(3)) return [x, h.y];     // enraciné par les ronces
    const libreIci = ([cx, cy]) => cx >= 0 && cx < 5 && cy >= 0 && cy < 8 && !PLEINES.includes(lignes()[cy][cx]) && [undefined, h].includes(uniteEn(cx, cy));
    for (let y = Math.max(0, Math.min(7, h.y + 3 * devant)); y !== h.y; y -= devant) {
      if (libreIci([x, y])) return [x, y];
      const droite = -devant;                                                  // sa droite à lui
      const place = [[0, 1], [droite, 1], [-droite, 1], [droite, 0], [-droite, 0]].map(([a, b]) => [x + a, y + b * devant]).find(libreIci);
      // Quelqu'un : il le pousse et prend sa place. De l'eau ou un obstacle : c'est lui qui rebondit.
      if (place) return uniteEn(x, y) ? [x, y] : place;
    }
    return [x, h.y];
  }
  // Ce qui change entre ton équipe et un coup de Kregg : la case entourée, et une flèche depuis l'ancienne case.
  function changement(avant, a) {
    const bouge = Boolean(avant) && (avant.x !== a.x || avant.y !== a.y);
    return { bouge, neuf: !avant || bouge || avant.gear !== a.gear || avant.tiers.join() !== a.tiers.join() };
  }

  // Une unité au début du combat, avec tous ses PV.
  function debut(a) {
    const s = PAGE.stats[a.nom], vie = s.vie + s.amelioration_vie * a.tiers.length;
    return { ...a, pv: vie, pv_max: vie, bouclier: 0, mana: s.mana_depart, mana_max: a.nom === "Herbalist" && a.tiers.includes(1) ? 4 : s.mana_max, effets: {} };
  }

  // Pendant le placement.
  function dessinerPlacement(maintenant) {
    const marques = [], miennes = equipes.filter((a) => !a.camp), figurer = (a) => ({ ...debut(a), ...(P.calme ? { cle: vieDe(a).cle } : vieDe(a)) });
    const marquer = (x, y, couleur, alpha, vide) => marques.push({ x, y, couleur, alpha, vide });
    let unites = (apercu ? [...equipes.filter((a) => a.camp), ...apercu] : equipes).map(figurer);
    const plats = [];                            // ce qui se dessine par-dessus, une fois l'arène peinte
    if (apercu) for (const a of apercu) {
      const avant = miennes.find((b) => b.nom === a.nom), c = changement(avant, a);
      if (c.neuf) marquer(a.x, a.y, JAUNE, 1, true);
      if (c.bouge) { marquer(avant.x, avant.y, JAUNE, 0.6, true); plats.push(() => fleche(avant.x, avant.y, a.x, a.y, JAUNE, 0.4)); }
    } else {
      for (const h of equipes) if (h.nom === "Haymaker" && h !== enMain?.unite) {
        const [x, y] = arriveeHaymaker(h), couleur = h.camp ? "#e0405a" : "#2f7ee0";
        if (x !== h.x || y !== h.y) { marquer(x, y, couleur, 0.55); plats.push(() => fleche(h.x, h.y, x, y, couleur)); }
      }
      marques.push(...marquesDe(zonesVues));
      if (enMain) {                              // l'unité tenue : ses cases en vert, la case visée en jaune, sa silhouette à l'ancienne place
        if (enMain.visee) { const { x, y } = enMain.visee; marquer(x, y, "#ffe23a", 0.95); }
        if (enMain.unite) unites = unites.map((a, i) => (equipes[i] === enMain.unite ? { ...a, pale: true } : a));
        unites.push({ ...debut({ camp: 0, ...enMain, ...(enMain.visee || {}), x: enMain.x, y: enMain.y }), cle: "main", porte: true });
      } else if (choisie) marquer(choisie.x, choisie.y, "#3dff8a", 1, true);
      if (conseil) {
        for (const a of conseil) {
          const avant = miennes.find((b) => b.nom === a.nom), c = changement(avant, a), occupee = miennes.some((b) => b.x === a.x && b.y === a.y);
          if (!avant && !occupee) unites.push({ ...debut(a), cle: "k" + a.nom, pale: true });
          if (c.neuf) marquer(a.x, a.y, JAUNE, 1, true);
          if (c.bouge) { marquer(avant.x, avant.y, JAUNE, 0.6, true); plats.push(() => fleche(avant.x, avant.y, a.x, a.y, JAUNE, 0.4)); }
          if (!avant && occupee) plats.push(() => vignette(imageDe(a.nom), a.x + 0.28, a.y + 0.6, 0.42));     // celle qui est là doit d'abord partir
          const neufs = avant ? a.tiers.filter((n) => !avant.tiers.includes(n)) : [];
          if (neufs.length) plats.push(() => { const [x, y] = ecran(avant.x + 0.5, avant.y + 0.5, 0.75); ecrire("+" + neufs.map((n) => "T" + n).join(" "), x, y, largeur(avant.x, avant.y) * 0.27, JAUNE); });
          if (avant && a.gear && a.gear !== avant.gear) plats.push(() => vignette(PAGE.gears[a.gear].image, avant.x + 0.8, avant.y + 0.75, 0.34));
        }
        for (const b of miennes) if (!conseil.some((a) => a.nom === b.nom)) plats.push(() => {       // à revendre
          const [x, y] = ecran(b.x + 0.5, b.y + 0.5, 0.4), m = largeur(b.x, b.y) * 0.3;
          ctx.strokeStyle = "#ff4d5e"; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(x - m, y - m); ctx.lineTo(x + m, y + m); ctx.moveTo(x + m, y - m); ctx.lineTo(x - m, y + m); ctx.stroke();
        });
      }
    }
    P.placement({ terrain: plan(), unites, marques, plats }, maintenant);
  }

  // Pendant le combat.
  function dessinerCombat() {
    const { L, H } = P;
    const e = tourne ? demiTour(etatA(t)) : etatA(t), unites = [...e.unites.values()];
    for (const a of unites) { a.cle = "c" + a.id; a.gearImage = a.gear ? PAGE.gears[a.gear].image : null; }
    ctx.clearRect(0, 0, P.L, P.H);
    const lieux = P.arene.dessiner({ combat: true, terrain: e.terrain.map((l) => l.join("")), touche: e.touche, casses: e.casses, unites, tirs: e.tirs, zones: e.zones, miels: [...e.miels.values()] }, t, t);
    [...unites].sort((a, b) => a.y - b.y).forEach((a) => { if (a.mort === null && lieux.has(a.cle)) P.barre(a, lieux.get(a.cle), { t, rouge: Boolean(tourne ? !a.camp : a.camp), icones: !jeu, effets: ICONES }); });
    for (const n of e.textes) {
      const p = (t - n.q) / (n.mot ? 1100 : 900);
      if (p > 1) continue;
      const cx = Math.max(0.4, Math.min(4.6, n.x + 0.5 + n.decalage)), [x, y] = ecran(cx, n.y + 0.5, n.mot ? 1.15 + p * 0.3 : 0.72 + p * 0.25), C = largeur(cx, n.y + 0.5);
      ctx.globalAlpha = p < 0.75 ? 1 : (1 - p) / 0.25;
      ecrire(n.texte, x, y, n.taille * C * (p < 0.1 ? 0.5 + p * 8 : p < 0.18 ? 1.3 - (p - 0.1) * 3.75 : 1), n.couleur);
      ctx.globalAlpha = 1;
    }
    // « GO! » : arrive en grand et transparent, se réduit d'un coup, puis reste un instant.
    if (t < 1350) { const p = Math.min(1, t / 110); ctx.globalAlpha = (0.2 + 0.8 * p) * Math.min(1, (1350 - t) / 150); ecrire("GO!", L / 2, H * 0.47, L * (0.2 + 0.28 * (1 - p)), "#5fe52a"); ctx.globalAlpha = 1; }
    if (t >= combat.duree && !jeu) dessinerFin((t - combat.duree) / 1200);
    el("chrono").textContent = t < 1000 ? "GO!" : nombre(Math.max(0, (CHRONO - Math.min(t, combat.duree)) / 1000)) + " s";
    bilan(unites);
  }

  // La bannière de fin. Elle s'efface ensuite, pour laisser voir le plateau.
  function dessinerFin(p) {
    const vu = Math.min(1, p / 0.12) * (p > 0.86 ? Math.max(0, (1 - p) / 0.14) : 1);
    if (vu <= 0) return;
    const { L, H } = P;
    const texte = combat.gagnant === 0 ? "Victory!" : combat.gagnant === 1 ? "Defeat!" : "Draw", { TROPHEE, RUBAN } = P.fin, w = L * 0.72, h = w * 170 / 640;
    const chute = Math.min(1, p / 0.16), ouvre = Math.max(0, Math.min(1, (p - 0.16) / 0.12)), t = L * 0.4 * (1.7 - 0.7 * chute);
    ctx.save(); ctx.globalAlpha = vu * 0.62; ctx.fillStyle = "#0a0c10"; ctx.fillRect(0, 0, L, H); ctx.globalAlpha = vu;
    ctx.translate(L / 2, H * 0.47);
    ctx.drawImage(TROPHEE, -t / 2, -t * 1.0, t, t * 260 / 240);
    ctx.rotate(-0.05); ctx.scale(ouvre, 1);                     // le ruban se déplie depuis le milieu
    if (ouvre) { ctx.drawImage(RUBAN, -w / 2, -h * 0.42, w, h); ecrire(texte, 0, h * 0.02, h * 0.44, "#fff"); }
    ctx.restore();
  }

  // Le rideau rond du jeu : il se ferme, on change ce qu'il y a derrière, il se rouvre. Sans action : il s'ouvre seulement.
  let rideau = null;
  function tirerRideau(action) {
    if (!P || P.calme) return action?.();
    if (rideau) return;
    rideau = { debut: performance.now(), action };
  }
  function dessinerRideau(maintenant) {
    let p = (maintenant - rideau.debut) / 300;
    if (rideau.action && p >= 1) { const { action } = rideau; rideau = { debut: maintenant }; action(); p = 0; }
    const ouvert = Math.max(0, Math.min(1, rideau.action ? 1 - p : p));
    const { L, H } = P;
    ctx.fillStyle = "#000"; ctx.beginPath(); ctx.rect(0, 0, L, H); ctx.arc(L / 2, H / 2, Math.hypot(L, H) / 2 * ouvert, 0, 7, true); ctx.fill();
    if (!rideau.action && p >= 1) rideau = null;
  }

  function dessiner() {
    if (!P?.L) return;
    const maintenant = performance.now();
    if (combat) dessinerCombat(); else if (!integre) dessinerPlacement(maintenant);
    if (rideau) dessinerRideau(maintenant);
  }

  // ---------------------------------------------------------------- Résultat
  function bilan(unites) {
    const mini = (a) => { const src = imageDe(a.nom); return src ? `<img class="mini" src="${src}" alt="">` : `<span class="mini sans-image">${initiales(a.nom)}</span>`; };
    const tableau = el("bilan-combat");
    tableau.hidden = false;
    tableau.querySelector("tbody").innerHTML = [...unites].filter((a) => a.ne < 0 || a.inflige || a.elim).sort((a, b) => a.camp - b.camp || b.inflige - a.inflige).map((a) =>
      `<tr class="${a.camp ? "adverse" : "toi"}${a.mort !== null ? " tombee" : ""}"><td><div>${mini(a)}${a.nom}</div></td><td class="n">${a.mort !== null ? 0 : a.pv}/${a.pv_max}</td><td class="n">${a.inflige}</td><td class="n">${a.recu}</td><td class="n">${a.soigne}</td><td class="n">${a.elim}</td></tr>`).join("");
    const boite = el("verdict"), cle = t >= combat.duree ? "fini" : "encours";
    if (boite.dataset.etat === cle && boite.firstChild && boite.dataset.pour === String(combat.duree)) return;
    boite.dataset.etat = cle; boite.dataset.pour = combat.duree;
    if (cle === "encours") { boite.innerHTML = '<p class="aide">Combat en cours...</p>'; return; }
    const solide = combat.gagnants.every((g) => g === combat.gagnant);
    const titre = combat.gagnant === 0 ? "Tu gagnes" : combat.gagnant === 1 ? "L'adversaire gagne" : "Égalité";
    boite.innerHTML = `<p class="titre ${combat.gagnant === 0 ? "toi" : combat.gagnant === 1 ? "adverse" : ""}">${titre} en ${nombre(combat.duree / 1000)} s</p>` +
      (solide ? '<p><b class="bonus">Solide</b> : même gagnant, quelle que soit l\'équipe qui agit en premier au même instant.</p>'
        : '<p><b class="fragile">Fragile</b> : le gagnant change selon l\'équipe qui agit en premier à égalité parfaite. On ne sait pas encore laquelle (page Doutes).</p>');
  }

  function remplirJournal() {
    const noms = {}, liste = el("journal").querySelector("ol");
    const nom = (f) => `<b class="${f.camp ? "adverse" : "toi"}">${f.nom}</b>`;
    combat.unites.forEach((f) => { noms[f.id] = nom(f); });
    liste.innerHTML = combat.journal.map((l) => {
      const [q, genre, id] = l;
      let texte = null;
      if (genre === "invoque") { noms[id.id] = nom(id); texte = `${noms[id.id]} apparaît`; }
      if (genre === "mot") texte = `${noms[id]} <span class="motcle" data-mot="${l[3].toLowerCase().replace("!", "")}">${l[3]}</span>`;
      if (genre === "mort") texte = `${noms[id]} tombe${noms[l[3]] ? ` (${noms[l[3]]})` : ""}`;
      if (genre === "fin_du_temps") texte = "Fin du temps : tout le monde perd ses PV";
      return texte && `<li><button type="button" data-t="${q}">${nombre(Math.max(0, (CHRONO - q) / 1000))}</button> ${texte}</li>`;
    }).filter(Boolean).join("");
  }
  el("journal").addEventListener("click", (e) => {
    const b = e.target.closest("[data-t]");
    if (!b || !combat) return;
    t = +b.dataset.t; joue = false;
    el("temps").value = t;
    boutons(); dessiner();
  });

  // ---------------------------------------------------------------- L'état du match et l'analyse (etat-match.js)
  function enCombat(oui) {
    document.body.classList.toggle("en-combat", oui);
    if (oui) panneau?.analyser();        // il s'arrête pendant le combat
  }
  // Comme « changer », mais l'action reçoit un état { carte, equipes, match } qu'elle peut modifier.
  function modifier(action) {
    changer(() => { const e = { carte, equipes, match }; action(e); ({ equipes, match } = e); armee = choisie = prete = null; });
  }
  if (PAGE.kregg && !integre) panneau = panneauDuMatch(PAGE, {
    etat: () => ({ carte, equipes, match, prete }), lettres: lignes, cout, changer: modifier, enCombat: () => Boolean(combat),
    // Prend une unité du deck. place : sa place dans la main, ou null.
    armer(nom, place) {
      const la = place !== null && equipes.find((e) => !e.camp && e.nom === nom), deja = place !== null && prete === place;
      prete = deja ? null : place; choisie = deja ? null : la || null; armee = la || deja || (place === null && armee === nom) ? null : nom;
      actualiser();
    },
    // La première case libre en partant du fond, comme au début d'un match.
    poserAuFond(e, camp, nom) {
      const prises = new Set(e.equipes.map((a) => a.x + "," + a.y));
      for (const y of camp ? [0, 1, 2, 3] : [7, 6, 5, 4]) for (const x of [2, 1, 3, 0, 4]) if (!PLEINES.includes(lignes()[y][x]) && !prises.has(x + "," + y)) { e.equipes.push(u(nom, camp, x, y)); return; }
    },
    // apercu : le coup montré en entier, à la place de ton équipe. conseil : le meilleur coup, dessiné par-dessus.
    apercevoir(vu, meilleur) { if (apercu === vu && conseil === meilleur) return; apercu = vu; conseil = meilleur; if (!combat) dessiner(); },
  });

  // ---------------------------------------------------------------- Dans la page « Jouer contre Kregg »
  // Cette page montre ses combats ici, dans un cadre : elle envoie les équipes, on lance tout de suite.
  if (integre) {
    document.body.classList.add("integre");
    const prevenir = (quoi) => window.parent.postMessage(quoi, location.origin);
    window.addEventListener("message", (ev) => {
      if (ev.origin !== location.origin || ev.source !== window.parent || !ev.data.equipes) return;
      tourne = Boolean(ev.data.tourne); jeu = Boolean(ev.data.jeu);
      document.body.classList.toggle("facon-jeu", jeu);
      charger({ carte: ev.data.carte, equipes: ev.data.equipes });
      premierCamp = ev.data.premier;
      // L'arène et les images d'abord (3 s au plus).
      const debut = Date.now(), adresses = equipes.map((a) => a.gear && PAGE.gears[a.gear].image).filter(Boolean);
      const attendre = () => (moteurPret && ((P !== undefined && adresses.filter((x) => P && !P.photo(x)).length === 0) || Date.now() - debut > 3000) ? el("lancer").click() : setTimeout(attendre, 60));
      attendre();
    });
    window.addEventListener("load", () => prevenir("pret"));
  }

  // ---------------------------------------------------------------- Départ
  const premier = depuisLien(location.hash) || verifier(lireMemoire("dernier", null)) || verifier(EXEMPLES["Exemple : 5 contre 5"]);
  if (premier) ({ carte, miroir, equipes, match } = premier);
  listeGardes();
  actualiser();
  window.addEventListener("hashchange", () => { const c = depuisLien(location.hash); if (c) charger(c); });
})();
