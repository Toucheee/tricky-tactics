// La page du simulateur : poser les unités, lancer le combat, le revoir en images.
// Les règles du combat ne sont pas ici : elles sont dans combat.py.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const PLEINES = "HREJX";               // cases où on ne peut rien poser
  const CHRONO = 30000;
  const POLICE = '"Lilita One", Verdana, sans-serif';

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
  const nombre = (n, chiffres = 1) => n.toFixed(chiffres).replace(".", ",");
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
      message("Le moteur de combat n'a pas pu se charger. Vérifie ta connexion, puis recharge la page.", true);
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

  function dessinerTerrain(b, lettre) {
    if (b.dataset.lettre === lettre) return;
    b.dataset.lettre = lettre;
    b.innerHTML = lettre === "." ? "" : `<svg class="terrain" aria-hidden="true"><use href="#t-${lettre}"/></svg>`;
  }

  function actualiser() {
    arreter();
    el("carte").value = carte;
    el("miroir").setAttribute("aria-pressed", String(miroir));
    plan().forEach((ligne, y) => [...ligne].forEach((lettre, x) => {
      const b = caseEn(x, y), e = uniteEn(x, y);
      dessinerTerrain(b, lettre);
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
    if (moteurPret) icone(el("lancer"), ...(!combat ? ["lire", "Lancer"] : joue ? ["pause", "Pause"] : t >= combat.duree ? ["relancer", "Revoir"] : ["lire", "Reprendre"]));
    el("lancer").disabled = !pret;
    el("chercher").disabled = !pret;
    el("retour").disabled = !combat;
    el("temps").disabled = !combat;
    el("annuler").disabled = !historique.length;
  }

  function montrerPortee() {
    const zones = choisie && !combat ? portees(choisie, lignes(), PAGE.stats[choisie.nom].portee, equipes) : [];
    montrerPortees(caseEn, el("legende-portees"), zones, choisie ? choisie.nom : "");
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
      if (b.dataset.gear) unite.gear = unite.gear === b.dataset.gear ? null : b.dataset.gear;
    });
    const memeBouton = el("choisie").querySelector(repere);
    if (memeBouton) memeBouton.focus();
  });

  function basculerTier(unite, n) {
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
    });
    viderRecherche();                           // l'unité cherchée est posée : toute la liste revient
  }

  function deplacer(unite, x, y) {
    if (PLEINES.includes(lignes()[y][x]) || (unite.x === x && unite.y === y)) return;
    changer(() => {
      const autre = uniteEn(x, y);
      if (autre) { autre.x = unite.x; autre.y = unite.y; autre.camp = campDe(autre.y); }
      unite.x = x; unite.y = y; unite.camp = campDe(y);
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
  });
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
    prise = glisse = null;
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
  function revenir() { actualiser(); }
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
    const e = { unites: new Map(), tirs: [], zones: [], miels: new Map(), textes: [], terrain: lignes().map((l) => [...l]), touche: {} };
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
          Object.assign(a, { x0: a.x, y0: a.y, x: l[3], y: l[4], t0: q, d0: l[5], saut: genre }); break;
        case "attaque": a.attaque = { t: q, x: l[3], y: l[4], elan: l[5] }; break;
        case "charge": a.charge = { t: q, d: l[3] }; break;
        case "pv": {
          const change = l[3] + l[5] - a.pv - a.bouclier, source = e.unites.get(l[7]);
          if (l[6] < 0) { a.recu -= Math.min(0, change); a.frappe = q; if (source) source.inflige -= Math.min(0, change); }
          else if (l[6] > 0 && source && l[4] === a.pv_max) source.soigne += Math.max(0, change);
          a.pv = l[3]; a.pv_max = l[4]; a.bouclier = l[5];
          if (l[6]) e.textes.push({ q, x: a.x, y: a.y, texte: String(Math.abs(l[6])), couleur: l[6] < 0 ? "#ffd94a" : "#7dff7a", taille: 0.24, decalage: (id * 7 % 5 - 2) * 0.09 });
          break;
        }
        case "mana": a.mana = l[3]; break;
        case "effet": a.effets[l[3]] = l[4]; break;
        case "fin_effet": delete a.effets[l[3]]; break;
        case "mot": e.textes.push({ q, x: a.x, y: a.y, texte: l[3], couleur: "#5fe0ff", taille: 0.27, decalage: 0, mot: true }); break;
        case "mort": a.mort = q; if (e.unites.get(l[3]) && e.unites.get(l[3]).camp !== a.camp) e.unites.get(l[3]).elim++; break;
        case "tir": e.tirs.push({ q, x0: l[3], y0: l[4], x1: l[5], y1: l[6], d: Math.max(1, l[7]), genre: l[8] }); break;
        case "zone": e.zones.push({ q, genre: l[2], cases: l[3], d: l[4] }); break;
        case "miel": e.miels.set(l[2], { cases: l[3], fin: l[4] }); break;
        case "terrain": if (l[4] <= 0) e.terrain[l[3]][l[2]] = "."; else e.touche[l[2] + "," + l[3]] = q; break;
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
      if (a.attaque) a.attaque = { ...a.attaque, x: 4 - a.attaque.x, y: 7 - a.attaque.y };
    }
    const cases = (l) => l.map(([x, y]) => [4 - x, 7 - y]);
    e.tirs.forEach((s) => Object.assign(s, { x0: 4 - s.x0, y0: 7 - s.y0, x1: 4 - s.x1, y1: 7 - s.y1 }));
    e.zones.forEach((z) => { z.cases = cases(z.cases); });
    e.miels.forEach((m) => { m.cases = cases(m.cases); });
    e.textes.forEach((n) => { n.x = 4 - n.x; n.y = 7 - n.y; });
    e.terrain = e.terrain.reverse().map((l) => l.reverse());
    e.touche = Object.fromEntries(Object.entries(e.touche).map(([c, q]) => { const [x, y] = c.split(","); return [`${4 - x},${7 - y}`, q]; }));
    return e;
  }

  // ---------------------------------------------------------------- Dessin
  const toile = el("dessin"), ctx = toile.getContext("2d");
  const images = {};
  function photo(src) {
    if (!src) return null;
    if (!images[src]) { images[src] = new Image(); images[src].onload = () => { if (!joue) dessiner(); }; images[src].src = src; }
    return images[src].complete && images[src].naturalWidth ? images[src] : null;
  }
  const ICONES = { vitesse: "speed", vitesse_attaque: "speed", defense: "defense", degats: "degats", invisible: "invisible", inarretable: "unstoppable",
    etourdi: "stun", enracine: "root", provoque: "taunt", desarme: "disarm", sans_soin: "anti_heal", lent: "slow", maudit: "hex", brulure: "burn" };
  const ZONES = { taunt: "220,50,60", bombe: "255,140,40", racines: "90,190,70", explosion: "255,110,30", secousse: "255,208,60", trou: "120,50,190" };
  const initiales = (nom) => nom.split(" ").map((m) => m[0]).join("");
  // Le petit Strawman n'a pas d'image à lui : celle de son Gear.
  const imageDe = (nom) => (nom === "Strawman" ? PAGE.gears.strawman.image : PAGE.unites[nom]?.image);
  const doux = (p) => 1 - (1 - p) * (1 - p);
  let C = 60;                                  // taille d'une case en pixels

  function taille() {
    C = el("plateau").clientWidth / 5;
    const r = Math.min(2, window.devicePixelRatio || 1);
    toile.width = Math.round(C * 5 * r); toile.height = Math.round(C * 8 * r);
    ctx.setTransform(r, 0, 0, r, 0, 0);
    dessiner();
  }

  function ecrire(texte, x, y, px, couleur) {
    ctx.font = `${px}px ${POLICE}`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
    ctx.lineWidth = px / 4.5; ctx.strokeStyle = "#0a0c10"; ctx.strokeText(texte, x, y);
    ctx.fillStyle = couleur; ctx.fillText(texte, x, y);
  }

  function dessinerUnite(a) {
    let x = a.x, y = a.y, haut = 0, alpha = a.pale ? 0.6 : 1, grand = 1;
    if (combat) {
      const p = Math.min(1, (t - a.t0) / a.d0);
      if (a.t0 >= 0 && p < 1) {
        const q = a.saut === "teleporte" ? 1 : doux(p);
        x = a.x0 + (a.x - a.x0) * q; y = a.y0 + (a.y - a.y0) * q;
        if (a.saut === "saut") haut = Math.sin(p * Math.PI) * 0.22;
        if (a.saut === "teleporte") alpha = p;
      }
      if (a.attaque) {             // petit recul, puis élan vers la cible
        const q = (t - a.attaque.t) / a.attaque.elan, dx = a.attaque.x - a.x, dy = a.attaque.y - a.y, n = Math.hypot(dx, dy) || 1;
        const force = q < 0.75 ? -0.08 * q : q < 1 ? -0.06 + (q - 0.75) * 4 * 0.3 : q < 1.5 ? 0.24 * (1.5 - q) * 2 : 0;
        x += dx / n * force; y += dy / n * force;
      }
      if (a.charge && t < a.charge.t + a.charge.d) x += Math.sin(t / 18) * 0.03;
      if (a.mort !== null) alpha *= Math.max(0, 1 - (t - a.mort) / 350);
      if (a.effets.invisible > t) alpha *= 0.4;
      grand = Math.min(1, 0.3 + (t - a.ne) / 300);
    }
    if (alpha <= 0) return;
    const cx = (x + 0.5) * C, cy = (y + 0.5) * C;
    ctx.globalAlpha = alpha;
    // Le socle : bleu pour toi, rouge pour l'adversaire. Façon jeu : une simple ombre.
    ctx.beginPath(); ctx.ellipse(cx, cy + C * 0.33, C * 0.36, C * 0.13, 0, 0, 7);
    ctx.fillStyle = jeu ? "rgba(20, 35, 45, .38)" : a.camp ? "#c22747" : "#2f7ee0"; ctx.fill();
    if (!jeu) { ctx.lineWidth = C * 0.03; ctx.strokeStyle = "#0a0c10"; ctx.stroke(); }
    const infos = PAGE.unites[a.nom], src = (jeu && infos && infos.rendu) || imageDe(a.nom), im = photo(src);
    const cote = C * (jeu ? 0.86 : 0.8) * grand, haute = cy - haut * C - cote / 2 + C * 0.04;
    if (im && a.nom === "Strawman") { const k = cote / Math.max(im.naturalWidth, im.naturalHeight), l = im.naturalWidth * k, h = im.naturalHeight * k; ctx.drawImage(im, cx - l / 2, haute + (cote - h) / 2, l, h); }
    else if (im) ctx.drawImage(im, cx - cote / 2, haute, cote, cote);
    else {
      ctx.fillStyle = a.nom === "Skeleton" ? "#d8dbe0" : "#2f8a45";
      ctx.fillRect(cx - cote * 0.3, haute + cote * 0.22, cote * 0.6, cote * 0.62);
      ecrire(initiales(a.nom), cx, haute + cote * 0.55, C * 0.24, "#fff");
    }
    if (combat && t - a.frappe < 110 && a.frappe > 0) {   // éclair blanc quand elle est touchée
      ctx.globalAlpha = alpha * 0.55; ctx.fillStyle = "#fff";
      ctx.beginPath(); ctx.arc(cx, haute + cote / 2, cote * 0.36, 0, 7); ctx.fill(); ctx.globalAlpha = alpha;
    }
    // Barre de vie, bouclier et mana.
    const l = C * 0.72, h = Math.max(5, C * 0.09), bx = cx - l / 2, by = (y + 0.03) * C - haut * C;
    const plein = Math.max(a.pv_max, a.pv + a.bouclier);
    ctx.fillStyle = "#0a0c10"; ctx.fillRect(bx - 1.5, by - 1.5, l + 3, h + 3 + (a.mana_max ? h * 0.7 : 0));
    ctx.fillStyle = (jeu && tourne ? !a.camp : a.camp) ? (jeu ? "#e0262d" : "#ff4a5e") : "#5fe04f"; ctx.fillRect(bx, by, l * a.pv / plein, h);
    ctx.fillStyle = "#fff"; ctx.fillRect(bx + l * a.pv / plein, by, l * a.bouclier / plein, h);
    if (a.mana_max) { ctx.fillStyle = "#26c9dc"; ctx.fillRect(bx, by + h + 1, l * a.mana / a.mana_max, h * 0.6); }
    // Symboles des améliorations en bas : T1 à gauche, T2 au milieu, T3 à droite. Gear à gauche, comme dans le jeu.
    if (jeu) {                     // un losange : gris sans amélioration, bleu avec une, doré avec deux
      const lx = bx - C * 0.05, ly = by + h / 2, r = C * 0.1;
      ctx.beginPath(); ctx.moveTo(lx, ly - r); ctx.lineTo(lx + r, ly); ctx.lineTo(lx, ly + r); ctx.lineTo(lx - r, ly); ctx.closePath();
      ctx.fillStyle = ["#4b5058", "#8fb4ff", "#ffc021"][a.tiers.length]; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = "#0a0c10"; ctx.stroke();
    } else a.tiers.forEach((n) => {
      const capacite = PAGE.unites[a.nom].capacites.find((c) => c.nom === "T" + n), im = photo(capacite && capacite.image);
      const ct = C * 0.28, tx = cx + (n - 2) * C * 0.33, ty = cy + C * 0.35;
      ctx.fillStyle = "#0a0c10"; ctx.fillRect(tx - ct / 2 - 1.5, ty - ct / 2 - 1.5, ct + 3, ct + 3);
      if (im) ctx.drawImage(im, tx - ct / 2, ty - ct / 2, ct, ct);
      else ecrire("T" + n, tx, ty, C * 0.18, "#ffd04a");
    });
    if (a.gear) {
      const g = photo(PAGE.gears[a.gear].image);
      if (g) { const cg = C * 0.34; ctx.drawImage(g, cx - C * 0.48, cy - C * (jeu ? 0.32 : 0.22), cg, cg * g.naturalHeight / g.naturalWidth); }
    }
    if (combat && a.mort === null) {
      const actifs = [...new Set(Object.keys(a.effets).filter((n) => a.effets[n] > t).map((n) => ICONES[n]))];
      const ci = C * 0.22;
      actifs.forEach((n, i) => {
        const ic = photo(PAGE.static + "img/effets-combat/" + n + ".svg");
        if (ic) ctx.drawImage(ic, cx + C * 0.26, cy - C * 0.28 + i * ci * 0.95, ci, ci);
      });
    }
    ctx.globalAlpha = 1;
  }

  function dessinerTir(s) {
    const p = (t - s.q) / s.d;
    if (p > 1) return;
    const x = (s.x0 + (s.x1 - s.x0) * p + 0.5) * C, y0 = (s.y0 + (s.y1 - s.y0) * p + 0.5) * C;
    const y = s.genre === "cloche" ? y0 - Math.sin(p * Math.PI) * C * 1.6 : y0;
    const angle = Math.atan2(s.y1 - s.y0, s.x1 - s.x0);
    const couleur = { cloche: "#ffffff", tir: "#fff3c4", chapeau: "#e23b3b", soin: "#7dff7a", feuille: "#64c93c", malediction: "#a35cff", fleche: "#fff" }[s.genre] || "#fff";
    ctx.fillStyle = couleur; ctx.strokeStyle = "#0a0c10"; ctx.lineWidth = 2;
    if (s.genre === "fleche") {
      ctx.save(); ctx.translate(x, y); ctx.rotate(angle);
      ctx.strokeStyle = "#0a0c10"; ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(-C * 0.5, 0); ctx.lineTo(0, 0); ctx.stroke();
      ctx.strokeStyle = couleur; ctx.lineWidth = 3; ctx.stroke(); ctx.restore();
      return;
    }
    if (s.genre === "cloche") { ctx.globalAlpha = 0.3; ctx.fillStyle = "#000"; ctx.beginPath(); ctx.ellipse(x, y0, C * 0.1, C * 0.05, 0, 0, 7); ctx.fill(); ctx.globalAlpha = 1; ctx.fillStyle = couleur; }
    ctx.beginPath(); ctx.arc(x, y, C * (s.genre === "tir" ? 0.07 : 0.12), 0, 7); ctx.fill(); ctx.stroke();
  }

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
  function dessinerArrivee(h) {
    const [x, y] = arriveeHaymaker(h);
    if (x === h.x && y === h.y) return;
    const x0 = (h.x + 0.5) * C, y0 = (h.y + 0.5) * C, x1 = (x + 0.5) * C, y1 = (y + 0.5) * C;
    const n = Math.hypot(x1 - x0, y1 - y0), ux = (x1 - x0) / n, uy = (y1 - y0) / n, f = C * 0.14;
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = h.camp ? "#c22747" : "#1f5fb5"; ctx.lineWidth = 3;
    ctx.globalAlpha = 0.22; ctx.fillRect(x * C + 4, y * C + 4, C - 8, C - 8); ctx.globalAlpha = 1;
    ctx.setLineDash([7, 5]); ctx.strokeRect(x * C + 4, y * C + 4, C - 8, C - 8);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1 - ux * f, y1 - uy * f); ctx.stroke();
    ctx.setLineDash([]); ctx.beginPath();
    ctx.moveTo(x1 + ux * f, y1 + uy * f); ctx.lineTo(x1 - ux * f - uy * f, y1 - uy * f + ux * f); ctx.lineTo(x1 - ux * f + uy * f, y1 - uy * f - ux * f); ctx.fill();
    ctx.restore();
  }

  // Entoure une unité qui arrive ou qui change, avec une flèche depuis son ancienne case.
  function dessinerChangement(avant, a) {
    const bouge = avant && (avant.x !== a.x || avant.y !== a.y);
    if (avant && !bouge && avant.gear === a.gear && avant.tiers.join() === a.tiers.join()) return;
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = "#ffd04a"; ctx.lineWidth = 3;
    ctx.strokeRect(a.x * C + 2, a.y * C + 2, C - 4, C - 4);
    if (bouge) {
      const x0 = (avant.x + 0.5) * C, y0 = (avant.y + 0.5) * C, x1 = (a.x + 0.5) * C, y1 = (a.y + 0.5) * C, n = Math.hypot(x1 - x0, y1 - y0), ux = (x1 - x0) / n, uy = (y1 - y0) / n, f = C * 0.13;
      const bx = x1 - ux * C * 0.4, by = y1 - uy * C * 0.4;
      ctx.setLineDash([7, 5]); ctx.strokeRect(avant.x * C + 4, avant.y * C + 4, C - 8, C - 8);
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(bx - ux * f, by - uy * f); ctx.stroke();
      ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(bx + ux * f, by + uy * f); ctx.lineTo(bx - ux * f - uy * f, by - uy * f + ux * f); ctx.lineTo(bx - ux * f + uy * f, by - uy * f - ux * f); ctx.fill();
    }
    ctx.restore();
  }

  // Le meilleur coup de Kregg, par-dessus ton équipe : des flèches, les unités à poser en transparence, les améliorations et les Gears à mettre.
  function dessinerConseil(debut) {
    const miennes = equipes.filter((a) => !a.camp);
    const vignette = (src, x, y, g) => {
      const image = photo(src);
      ctx.fillStyle = "#14181f"; ctx.fillRect(x, y, g, g); ctx.strokeStyle = "#ffd04a"; ctx.lineWidth = 2; ctx.strokeRect(x, y, g, g);
      if (image) ctx.drawImage(image, x + 1, y + 1, g - 2, g - 2);
    };
    for (const a of conseil) {
      const avant = miennes.find((b) => b.nom === a.nom);
      if (!avant && !miennes.some((b) => b.x === a.x && b.y === a.y)) dessinerUnite({ ...debut(a), pale: true });
      else if (!avant) vignette(imageDe(a.nom), a.x * C + 3, (a.y + 0.55) * C - 3, C * 0.45);      // celle qui est là doit d'abord partir
      dessinerChangement(avant, a);
      const neufs = avant ? a.tiers.filter((n) => !avant.tiers.includes(n)) : [];
      if (neufs.length) ecrire("+" + neufs.map((n) => "T" + n).join(" "), (avant.x + 0.5) * C, (avant.y + 0.2) * C, C * 0.25, "#ffd04a");
      if (avant && a.gear && a.gear !== avant.gear) {
        const g = C * 0.36;
        vignette(PAGE.gears[a.gear].image, (avant.x + 1) * C - g - 3, (avant.y + 1) * C - g - 3, g);
      }
    }
    for (const b of miennes) if (!conseil.some((a) => a.nom === b.nom)) {       // à revendre
      const [x, y] = [b.x * C, b.y * C], m = C * 0.2;
      ctx.strokeStyle = "#ff4d5e"; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(x + m, y + m); ctx.lineTo(x + C - m, y + C - m); ctx.moveTo(x + C - m, y + m); ctx.lineTo(x + m, y + C - m); ctx.stroke();
    }
  }

  function dessiner() {
    ctx.clearRect(0, 0, C * 5, C * 8);
    const e = combat ? (tourne ? demiTour(etatA(t)) : etatA(t)) : null, depart = plan();
    if (!e) {
      if (integre) return;
      const debut = (a) => {
        const s = PAGE.stats[a.nom], vie = s.vie + s.amelioration_vie * a.tiers.length;
        return { ...a, pv: vie, pv_max: vie, bouclier: 0, mana: s.mana_depart, mana_max: a.nom === "Herbalist" && a.tiers.includes(1) ? 4 : s.mana_max, effets: {} };
      };
      if (apercu) {              // un coup de Kregg : ce qui change est entouré
        const vues = [...equipes.filter((a) => a.camp), ...apercu];
        vues.sort((a, b) => a.y - b.y).forEach((a) => dessinerUnite(debut(a)));
        for (const a of apercu) dessinerChangement(equipes.find((b) => !b.camp && b.nom === a.nom), a);
        return;
      }
      equipes.filter((a) => a.nom === "Haymaker").forEach(dessinerArrivee);
      [...equipes].sort((a, b) => a.y - b.y).forEach((a) => dessinerUnite(debut(a)));
      if (choisie) { ctx.strokeStyle = "#ffd04a"; ctx.lineWidth = 3; ctx.strokeRect(choisie.x * C + 2, choisie.y * C + 2, C - 4, C - 4); }
      if (conseil) dessinerConseil(debut);
      return;
    }
    // Obstacles détruits, touchés, ou poussés sur une autre case.
    e.terrain.forEach((ligne, y) => ligne.forEach((lettre, x) => {
      dessinerTerrain(caseEn(x, y), lettre === "." ? depart[y][x] : lettre);
      caseEn(x, y).classList.toggle("detruit", lettre === "." && depart[y][x] !== ".");
      caseEn(x, y).classList.toggle("touchee", t - (e.touche[x + "," + y] ?? -999) < 120);
    }));
    for (const m of e.miels.values()) if (m.fin > t) {
      ctx.fillStyle = "rgba(255,190,40,.38)";
      m.cases.forEach(([x, y]) => ctx.fillRect(x * C, y * C, C, C));
    }
    for (const z of e.zones) {
      const p = (t - z.q) / z.d;
      if (p > 1) continue;
      ctx.fillStyle = `rgba(${ZONES[z.genre]},${0.5 * (1 - p)})`; ctx.strokeStyle = `rgba(${ZONES[z.genre]},${1 - p})`; ctx.lineWidth = 3;
      z.cases.forEach(([x, y]) => { ctx.fillRect(x * C, y * C, C, C); ctx.strokeRect(x * C + 2, y * C + 2, C - 4, C - 4); });
    }
    const unites = [...e.unites.values()];
    [...unites].sort((a, b) => a.y - b.y).forEach(dessinerUnite);
    e.tirs.forEach(dessinerTir);
    for (const n of e.textes) {
      const p = (t - n.q) / (n.mot ? 1100 : 750);
      if (p > 1) continue;
      ctx.globalAlpha = p < 0.7 ? 1 : (1 - p) / 0.3;
      const gonfle = n.mot ? Math.min(1, 0.5 + p * 5) * (p < 0.2 ? 1.15 : 1) : 1;
      ecrire(n.texte, Math.max(0.45, Math.min(4.55, n.x + 0.5 + n.decalage)) * C, Math.max(0.15, n.y + (n.mot ? 0.05 : 0.35) - p * 0.35) * C, n.taille * C * gonfle, n.couleur);
      ctx.globalAlpha = 1;
    }
    el("chrono").textContent = t < 1000 ? "GO!" : nombre(Math.max(0, (CHRONO - Math.min(t, combat.duree)) / 1000)) + " s";
    bilan(unites);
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
      // Les images d'abord (3 s au plus) : sinon les unités apparaissent un instant avec leurs initiales.
      const debut = Date.now(), adresses = equipes.flatMap((a) => [jeu && PAGE.unites[a.nom].rendu || PAGE.unites[a.nom].image, a.gear && PAGE.gears[a.gear].image]).filter(Boolean);
      const attendre = () => (moteurPret && (adresses.filter((x) => !photo(x)).length === 0 || Date.now() - debut > 3000) ? el("lancer").click() : setTimeout(attendre, 60));
      attendre();
    });
    window.addEventListener("load", () => prevenir("pret"));
  }

  // ---------------------------------------------------------------- Départ
  const premier = depuisLien(location.hash) || verifier(lireMemoire("dernier", null)) || verifier(EXEMPLES["Exemple : 5 contre 5"]);
  if (premier) ({ carte, miroir, equipes, match } = premier);
  listeGardes();
  actualiser();
  new ResizeObserver(taille).observe(el("plateau"));
  if (document.fonts) document.fonts.load(`20px ${POLICE}`).then(() => dessiner());
  window.addEventListener("hashchange", () => { const c = depuisLien(location.hash); if (c) charger(c); });
})();
