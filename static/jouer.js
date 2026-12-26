// Jouer un match contre Kregg. Les règles sont dans match.py : ici, seulement l'affichage et les clics.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  // Sans image officielle (Root Wizard), les initiales.
  const initiales = (nom) => nom.split(" ").map((mot) => mot[0]).join("");
  const image = (adresse, titre, classe = "") => (adresse ? creer("img", { src: adresse, alt: titre, title: titre, className: classe }) : creer("span", { className: "initiales " + classe, title: titre }, initiales(titre)));

  // ---------------------------------------------------------------- Moteur
  // Deux programmes à côté de la page : les règles du match, et Kregg, qui réfléchit pendant que tu joues.
  function ouvrir(fichier) {
    const ouvrier = new Worker(PAGE.static + fichier, { type: "module" }), attentes = {};
    let numero = 0;
    ouvrier.onmessage = ({ data }) => {
      const { ok, non } = attentes[data.numero];
      delete attentes[data.numero];
      data.erreur ? non(new Error(data.erreur)) : ok(data.resultat);
    };
    return (genre, contenu = {}) => new Promise((ok, non) => { attentes[++numero] = { ok, non }; ouvrier.postMessage({ genre, numero, ...contenu }); });
  }
  const demander = ouvrir("moteur-match.js"), demanderKregg = kreggs(ouvrir);

  let pensee = null;       // ce que Kregg prépare pour cette manche
  // Dans son bandeau : un rond qui tourne tant qu'il réfléchit, puis une coche. vide : rien.
  function tourDeKregg(genre) {
    const s = document.getElementById("tour-kregg"), texte = { reflechit: "réfléchit...", fini: "a fini son tour" }[genre];
    if (!s) return;
    s.hidden = !texte;
    s.className = genre || "";
    s.textContent = texte || "";
  }
  function penser(situation) {
    const moi = pensee = {}, fini = () => { if (pensee === moi) tourDeKregg("fini"); };
    tourDeKregg("reflechit");
    // D'abord une réponse rapide. Si l'appareil est assez puissant, il reprend ensuite plus longtemps, puis encore tant que tu fais tes achats.
    const utile = () => pensee === moi && !moi.joue;
    const plus = (genre) => demanderKregg("reflechir", { situation, reglages: PAGE.reflexion[genre], utile }).then((r) => { if (r && utile()) moi.plan = r; });
    const rapide = () => moi.plan.duree < PAGE.reflexion.limite && utile();
    moi.vite = demanderKregg("reflechir", { situation, reglages: PAGE.reflexion.vite });
    moi.vite.then((r) => { moi.plan = r; if (rapide()) return moi.longue = plus("longue"); })
      .then(() => { fini(); if (demanderKregg.combien > 1 && rapide()) return plus("encore"); }).catch((erreur) => { if (pensee === moi) tourDeKregg(); console.error(erreur); });
    return moi;
  }
  const attendre = (secondes) => new Promise((ok) => setTimeout(ok, secondes * 1000));

  let e = null;            // l'état du match, donné par partie.py
  let geste = null;        // ce que tu tiens : { genre: "carte", place } ou { genre: "gear", gear } ou { genre: "unite", nom }
  let occupe = true;
  let match = null;        // la carte et les deux decks de ce match, et tout ce qui s'y passe
  let mainDepart = [];     // tes trois cartes au début de la manche
  let gestes = [];         // tes actions de la manche, pour les revoir plus tard
  const notes = [];        // la note de chacune de tes manches, à afficher après le combat, tout à droite
  const rapports = [];     // ce que Kregg a fait à chaque manche finie
  let vue = 0;             // la manche dont on voit le rapport et la note
  const manches = [];      // les décisions de Kregg, montrées après chaque combat

  // Un bouton avec une icône : son nom est dans la bulle et pour les lecteurs d'écran. suite : un nombre, une image...
  const dessin = (nom) => { const s = creer("span", { className: "ico" }); s.innerHTML = `<svg aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s; };
  function boutonIcone(nom, texte, options, ...suite) {
    const b = creer("button", { type: "button", title: texte, className: "bouton-ico", ...options }, dessin(nom), ...suite);
    b.setAttribute("aria-label", texte);
    return b;
  }

  function message(texte, erreur) {
    el("message").textContent = texte;
    el("message").className = erreur ? "erreur" : "";
  }
  async function agir(...action) {
    if (occupe) return;
    occupe = true;
    // Après un déplacement, l'unité reste prise : on peut la bouger autant qu'on veut.
    const avant = [e.main, e.energie];
    try { e = await demander(window.manchesPerdues ? "agir_exercice" : "agir", { action }); gestes.push([...avant, action]); if (action[0] === "acheter") {
      geste = { genre: "unite", nom: e.unites[e.unites.length - 1].nom };      // on voit tout de suite ce qu'elle atteint
    } else if (action[0] === "ameliorer") geste = { genre: "unite", nom: avant[0][action[1]] };      // et ses nouvelles stats
    else if (action[0] !== "deplacer") geste = null; }
    catch (erreur) { message("Ce n'est pas possible.", true); console.error(erreur); occupe = false; return; }
    occupe = false;
    montrer();
  }

  // ---------------------------------------------------------------- Affichage
  const maUnite = (nom) => e.unites.find((u) => u.nom === nom);
  const prix = (n) => creer("span", { className: "cout" }, String(n));

  // L'arène en 3D, la même que dans le simulateur (voir arene/plateau.js). Elle charge à part : le match peut commencer sans l'attendre.
  let scene = null, arene = null, zonesVues = [], caseVue = null, matchVu = null, mancheVue = 0;
  const cadreVu = el("vu").parentNode;
  import(PAGE.arene).then((m) => {
    arene = m;
    scene = m.creerScene(cadreVu, el("vu"), { gear: (cle) => PAGE.gears[cle].image, symbole: (nom, n) => PAGE.tiers[nom][n - 1] });
    peindre();
  }).catch((erreur) => { console.error(erreur); message("Ton navigateur ne peut pas afficher l'arène en 3D. Essaie avec Chrome, Edge ou Firefox à jour.", true); });

  // Ce qu'on voit sur le plateau : les unités, ce que tu tiens, et les cases où tu peux le poser.
  function peindre() {
    if (!scene || !e || !match) return;
    const figurine = (u, camp, f) => ({ ...u, camp, cle: undefined, pv: f.pv, pv_max: f.pv, bouclier: 0, mana: f.mana ?? 0, mana_max: f.mana_max || 0 });
    const unites = [...e.unites.map((u, i) => figurine(u, 0, e.fiches[i])), ...e.adverses.map((u, i) => figurine(u, 1, e.fiches_adverses[i]))];
    const tenue = geste?.genre === "unite" ? maUnite(geste.nom) : null, carte = geste?.genre === "carte" && !maUnite(e.main[geste.place]) ? e.main[geste.place] : null;
    const marques = arene.marquesDe(zonesVues), entourer = (u, couleur) => marques.push({ x: u.x, y: u.y, couleur, alpha: 1, vide: true });
    if (carte || tenue?.neuve) {
      for (const [x, y] of e.libres) marques.push({ x, y, couleur: "#4dff8a", alpha: 0.38 });
      if (caseVue) {                            // la case visée, avec l'unité en transparence
        const s = PAGE.stats[carte || tenue.nom], modele = tenue || { nom: carte, tiers: [], gear: null };
        marques.push({ x: caseVue[0], y: caseVue[1], couleur: "#ffe23a", alpha: 0.95 });
        unites.push({ ...figurine(modele, 0, tenue ? e.fiches[e.unites.indexOf(tenue)] : { pv: s.vie, mana: s.mana_depart, mana_max: s.mana_max }), x: caseVue[0], y: caseVue[1], cle: "tenue", pale: true });
      }
    }
    for (const u of e.unites) {
      if (geste?.genre === "gear" ? !u.gear : u === tenue) entourer(u, arene.JAUNE);
      else if (u.neuve && !relecture) entourer(u, arene.VERT);            // elle peut encore changer de case
    }
    if (geste?.genre === "adverse") { const u = e.adverses.find((v) => v.nom === geste.nom); if (u) entourer(u, arene.JAUNE); }
    const autre = matchVu !== match;
    scene.montrer({ terrain: PAGE.cartes[match.carte], unites, marques }, autre);
    if (!relecture && !e.fini && !el("vu").hidden && (autre || mancheVue !== e.manche)) { mancheVue = e.manche; arene.annoncerManche(cadreVu, e.manche); }
    matchVu = match;
  }

  // La portée et les effets de ce que tu tiens. survol : la case où tu passes la souris.
  function voirPortees(survol) {
    const toutes = [...e.unites.map((u) => ({ ...u, camp: 0 })), ...e.adverses.map((u) => ({ ...u, camp: 1 }))];
    let u = null;
    if (geste && geste.genre === "unite") u = toutes.find((v) => v.camp === 0 && v.nom === geste.nom);
    if (geste && geste.genre === "adverse") u = toutes.find((v) => v.camp === 1 && v.nom === geste.nom);
    if (geste && geste.genre === "carte") {
      const nom = e.main[geste.place];
      u = toutes.find((v) => v.camp === 0 && v.nom === nom) || (survol && { nom, camp: 0, tiers: [], gear: null });
    }
    if (u && survol) u = { ...u, x: survol[0], y: survol[1] };
    const zones = u ? portees(u, PAGE.cartes[match.carte], PAGE.portees[u.nom], toutes.filter((v) => v.nom !== u.nom || v.camp !== u.camp)) : [];
    montrerPortees((x, y) => el("vu").rows[y].cells[x], el("legende-portees"), zones, u ? u.nom : "");
    zonesVues = zones; caseVue = survol || null;
    peindre();
  }

  function plateau() {
    const tenue = geste && geste.genre === "unite" ? maUnite(geste.nom) : null;
    const poser = geste && (geste.genre === "carte" ? !maUnite(e.main[geste.place]) : tenue && tenue.neuve);
    el("vu").tBodies[0].replaceChildren(...PAGE.cartes[match.carte].map((ligne, y) => creer("tr", {}, ...[...ligne].map((_, x) => {
      const td = creer("td");
      td.dataset.nom = nomCase(x, y);
      const b = creer("button", { type: "button", onclick: () => cliquer(x, y) });
      const mienne = e.unites.find((u) => u.x === x && u.y === y), adverse = e.adverses.find((u) => u.x === x && u.y === y);
      const libre = e.libres.some(([a, d]) => a === x && d === y);
      b.disabled = !mienne && !adverse && !(poser && libre);
      if (poser && libre) {
        b.onpointerenter = () => voirPortees([x, y]);
        b.onpointerleave = () => voirPortees();
      }
      b.setAttribute("aria-label", mienne ? mienne.nom : adverse ? `${adverse.nom} adverse` : nomCase(x, y));
      td.append(b);
      return td;
    }))));
    voirPortees();
  }

  function cliquer(x, y) {
    const u = e.unites.find((v) => v.x === x && v.y === y);
    if (u && geste && geste.genre === "gear") { u.gear ? message("Cette unité a déjà un Gear.", true) : agir("poser_gear", geste.gear, u.nom); return; }
    if (u) { geste = geste && geste.genre === "unite" && geste.nom === u.nom ? null : { genre: "unite", nom: u.nom }; montrer(); return; }
    const adverse = e.adverses.find((v) => v.x === x && v.y === y);
    if (adverse) { geste = geste && geste.genre === "adverse" && geste.nom === adverse.nom ? null : { genre: "adverse", nom: adverse.nom }; montrer(); return; }
    if (geste && geste.genre === "carte") agir("acheter", geste.place, x, y);
    if (geste && geste.genre === "unite") agir("deplacer", geste.nom, x, y);
  }

  function coeurs(boite, n) {
    const avant = Number(boite.dataset.reste ?? n);              // un cœur perdu depuis la dernière fois se brise
    boite.replaceChildren(...[0, 1, 2].map((i) => creer("i", { className: i < n ? "" : "perdu-coeur" + (i < avant ? " se-brise" : "") }, "♥")));
    boite.dataset.reste = n;
    boite.setAttribute("aria-label", `${Math.max(0, n)} cœurs`);
  }
  function bandeaux() {
    coeurs(el("coeurs-toi"), e.coeurs);
    coeurs(el("coeurs-adverse"), e.coeurs_adverses);
    el("energie-toi").textContent = e.energie;
    el("manches").replaceChildren(...[0, 1, 2, 3, 4].map((i) => {
      const jouee = i < e.resultats.length, g = e.resultats[i];
      const texte = jouee ? `${i + 1}. ${g === 0 ? "Gagnée" : g === 1 ? "Perdue" : "Égalité"}` : `Manche ${i + 1}`;
      const b = rapports[i] && creer("button", { type: "button", title: `Revenir à la manche ${i + 1}`, onclick: () => voirManche(i) }, texte);
      b?.setAttribute("aria-pressed", String(i === vue));
      return creer("li", { className: jouee ? (g === 0 ? "gagne" : "perdu") : !e.fini && i === e.manche - 1 ? "ici" : "" }, b || texte);
    }));
  }

  // Le rapport de Kregg et la note de cette manche. Tes choix en cours ne changent pas.
  function voirManche(n) {
    vue = n;
    el("historique").replaceChildren(rapports[n]);
    el("ta-note").replaceChildren(notes[n]);
    el("ta-note").hidden = !notes[n].childNodes.length;
    [...el("manches").children].forEach((li, i) => li.querySelector("button")?.setAttribute("aria-pressed", String(i === n)));
  }

  // Revoir le combat d'une manche finie, à la place du plateau. revu : { bouton, plateau: le plateau était affiché }
  let revu = null;
  const lancerFilm = (n) => { const { equipes, premier } = match.manches[n]; el("film").contentWindow.postMessage({ carte: match.carte, equipes, premier }, location.origin); };
  function finRevue() {
    if (!revu) return;
    revu.bouton.lastChild.textContent = "Revoir ce combat";
    revu = null;
  }
  function revoirCombat(n, bouton) {
    if (revu?.bouton === bouton) {
      const { plateau } = revu;
      finRevue();
      if (plateau) { montrer(); return; }
      lancerFilm(match.manches.length - 1);
      message(e.fini && !occupe ? "" : "Regarde le combat, puis continue.");
      return;
    }
    if (occupe && el("film").hidden) { message("Reviens d'abord au combat en cours."); return; }
    const plateau = revu ? revu.plateau : !el("vu").hidden;
    finRevue();
    revu = { bouton, plateau };
    bouton.lastChild.textContent = plateau ? "Revenir au plateau" : "Revenir au dernier combat";
    el("vu").hidden = true;
    el("film").hidden = false;
    arene?.retirerFin(el("scene"));              // la bannière de fin cacherait le combat
    lancerFilm(n);
    message(`Le combat de la manche ${n + 1}.`);
  }

  // Pendant le combat : revoir le plateau et tes cartes d'avant, sans rien pouvoir changer, puis revenir au film.
  let relecture = null;            // l'état d'après le combat, mis de côté pendant ce temps
  let avantCombat = null, filmLance = false;
  function revoirAvant(bouton) {
    if (revu) lancerFilm(match.manches.length - 1);
    finRevue();
    const lire = el("film").contentDocument.getElementById("lancer"), texte = relecture ? "Revoir la phase d'avant" : "Revenir au combat";
    if (relecture) {
      finRelecture();
      el("achats").hidden = el("vu").hidden = true;
      el("film").hidden = false;
      message("Regarde le combat, puis continue.");
      if (filmLance && lire.title !== "Pause") lire.click();
    } else {
      filmLance = lire.title === "Pause";
      if (filmLance) lire.click();
      [relecture, e, geste] = [e, avantCombat, null];
      montrer();
    }
    bouton.lastChild.textContent = texte;
    bouton.title = texte;
    bouton.setAttribute("aria-label", texte);
  }
  function finRelecture() {
    if (!relecture) return;
    [e, relecture, geste] = [relecture, null, null];
    bandeaux();
  }

  let cartesVues = [], relancesVues = 0, mancheCartes = 0;      // les cartes de la dernière fois
  function montrer() {
    finRevue();
    el("film").hidden = true;
    el("vu").hidden = false;
    el("achats").hidden = false;
    el("apres").hidden = !relecture;
    document.querySelector(".fin-manche").hidden = Boolean(relecture);
    bandeaux();
    el("info-toi").textContent = "";
    el("info-adverse").textContent = e.manche > 1 ? "dernier combat" : "troupes de départ";
    plateau();

    // Comme dans le jeu, une carte neuve arrive de dos et se retourne, l'une après l'autre. Une relance les change toutes.
    const relancees = e.relances < relancesVues && mancheCartes === e.manche, neuves = e.main.map((nom, i) => relancees || nom !== cartesVues[i]);
    [cartesVues, relancesVues, mancheCartes] = [e.main, e.relances, e.manche];
    el("main").replaceChildren(...e.main.map((nom, place) => {
      if (!nom) return creer("span", { className: "vide" }, creer("small", {}, "vide"));
      const posee = maUnite(nom), trop = PAGE.couts[nom] > e.energie, plein = posee && !e.possibles[nom].length;
      const b = creer("button", { type: "button", disabled: trop || plein, onclick: () => { geste = geste && geste.place === place ? null : { genre: "carte", place }; montrer(); } },
        image(PAGE.images[nom], PAGE.images[nom] ? "" : nom), prix(PAGE.couts[nom]), creer("small", {}, nom), creer("small", { className: "aide" }, plein ? (posee.tiers.length < 2 ? "rien de débloqué" : "au maximum") : trop ? "trop cher" : posee ? "améliorer" : "poser"));
      b.setAttribute("aria-pressed", String(Boolean(geste && geste.place === place)));
      if (neuves[place]) { b.classList.add("retournee"); b.style.setProperty("--rang", place); }
      return b;
    }));

    const carte = geste && geste.genre === "carte" ? e.main[geste.place] : null;
    el("ameliorer").replaceChildren(...(carte && maUnite(carte) ? e.possibles[carte].map((t) => creer("button", { type: "button", className: "choix-tier", onclick: () => agir("ameliorer", geste.place, t) },
      image(PAGE.tiers[carte][t - 1], ""), creer("span", {}, PAGE.textes[carte][t - 1] || "?"),
      creer("span", { className: "gain-pv" }, creer("b", { className: "bonus" }, `+${PAGE.stats[carte].amelioration_vie} PV`), ` total ${fiche(carte).pv + PAGE.stats[carte].amelioration_vie}`))) : []));

    el("tes-gears").replaceChildren(...(e.gears.length ? e.gears.map((g) => {
      const b = creer("button", { type: "button", className: "gear-choix", onclick: () => { geste = geste && geste.gear === g ? null : { genre: "gear", gear: g }; montrer(); } }, image(PAGE.gears[g].image, ""), PAGE.gears[g].nom);
      b.setAttribute("aria-pressed", String(Boolean(geste && geste.gear === g)));
      return b;
    }) : [creer("span", { className: "aide" }, "Tes deux Gears sont posés.")]));

    const u = geste && geste.genre === "unite" ? maUnite(geste.nom) : null;
    troupes(u);

    const relances = `Relancer les cartes : ${e.relances} restantes`;
    el("relancer").replaceChildren(dessin("relancer"), String(e.relances));
    el("relancer").title = relances;
    el("relancer").setAttribute("aria-label", relances);
    el("relancer").disabled = !e.relances;
    message(relecture ? "La phase d'avant : tu peux regarder, mais plus rien changer." : !geste ? `Choisis une carte, un Gear ou une de tes unités.` + (e.manche === 1 ? " Tu peux bouger tes deux unités de départ autant que tu veux avant le combat." : "")
      : geste.genre === "adverse" ? `Ce que le ${geste.nom} adverse peut atteindre, ${e.manche > 1 ? "comme au dernier combat" : "s'il ne bouge pas"}.`
      : geste.genre === "gear" ? "Clique sur l'unité qui le portera."
      : carte ? (maUnite(carte) ? "Choisis l'amélioration." : "Clique sur une case jaune pour la poser.")
      : u.neuve ? "Clique sur une case jaune pour la déplacer, autant de fois que tu veux avant le combat." : "Elle ne peut plus bouger : elle a déjà combattu.");
  }

  // ---------------------------------------------------------------- Les stats des troupes
  const fiche = (nom) => e.fiches[e.unites.findIndex((u) => u.nom === nom)];
  const nombre = (v) => String(Math.round(v * 100) / 100).replace(".", ",");
  // Les PV au total, et à côté ce que les améliorations ont ajouté.
  const lesPv = (f) => [creer("b", {}, String(f.pv)), ...(f.gagnes ? [creer("b", { className: "bonus" }, `+${f.gagnes}`)] : [])];
  function stat(icone, titre, ...contenu) {
    const s = creer("span", { className: "ico-stat" });
    s.innerHTML = `<svg aria-hidden="true"><use href="#i-${icone}"/></svg>`;
    return creer("li", { title: titre }, s, creer("span", {}, ...contenu, creer("small", {}, titre)));
  }

  // u : l'unité choisie. Sinon, l'adverse ou la carte choisie, ou la liste de tes troupes.
  function troupes(u) {
    const adverse = geste && geste.genre === "adverse" ? e.adverses.findIndex((v) => v.nom === geste.nom) : -1;
    const carte = geste && geste.genre === "carte" && !maUnite(e.main[geste.place]) ? e.main[geste.place] : null;
    const posee = geste && geste.genre === "carte" && !carte ? maUnite(e.main[geste.place]) : u;
    if (!posee && adverse < 0 && !carte) {
      el("troupes").replaceChildren(creer("h2", {}, "Tes troupes"), ...e.unites.map((v) =>
        creer("button", { type: "button", className: "troupe", title: `Les stats de ${v.nom}`, onclick: () => { geste = { genre: "unite", nom: v.nom }; montrer(); } },
          image(PAGE.images[v.nom], ""), creer("span", {}, v.nom), creer("span", { className: "tiers-troupe" }, ...v.tiers.map((t) => image(PAGE.tiers[v.nom][t - 1], `Amélioration ${t}`)),
            ...(v.gear ? [image(PAGE.gears[v.gear].image, PAGE.gears[v.gear].nom)] : [])), creer("span", { className: "pv-troupe" }, ...lesPv(fiche(v.nom)), " PV"))));
      return;
    }
    const v = posee || (adverse >= 0 ? e.adverses[adverse] : { nom: carte, tiers: [], gear: null }), s = PAGE.stats[v.nom];
    const f = posee ? fiche(v.nom) : adverse >= 0 ? e.fiches_adverses[adverse]
      : { pv: s.vie, gagnes: 0, degats: s.degats, attaque: s.intervalle_attaque, marche: s.intervalle_deplacement, portee: s.portee, mana: s.mana_depart, mana_max: s.mana_max };
    const ligne = (adresse, titre, texte) => creer("li", {}, image(adresse, titre), creer("span", {}, texte));
    const rendu = PAGE.couts[v.nom] * (1 + v.tiers.length), actions = [
      ...(u && u.neuve && !u.offerte ? [boutonIcone("corbeille", `Revendre : +${rendu} énergie`, { onclick: () => agir("revendre", u.nom) }, creer("span", { className: "energie" }, "+" + rendu))] : []),
      ...(u && u.gear_neuf ? [boutonIcone("annuler", "Reprendre le Gear", { onclick: () => agir("reprendre_gear", u.nom) }, image(PAGE.gears[u.gear].image, ""))] : [])];
    el("troupes").replaceChildren(
      creer("h2", { className: adverse >= 0 ? "adverse" : "" }, image(PAGE.images[v.nom], ""), v.nom,
        boutonIcone("croix", "Fermer", { className: "bouton-ico fermer", onclick: () => { geste = null; montrer(); } })),
      creer("ul", { className: "stats-troupe" },
        stat("pv", f.gagnes ? "PV, améliorations comprises" : "PV", ...lesPv(f)),
        stat("degats", "dégâts", creer("b", {}, nombre(f.degats))),
        stat("attaque", "par attaque", creer("b", {}, nombre(f.attaque) + " s")),
        stat("marche", "par case", creer("b", {}, nombre(f.marche) + " s")),
        stat("portee", "portée", creer("b", {}, f.portee >= 99 ? "∞" : nombre(f.portee))),
        ...(f.mana_max ? [stat("mana", "mana au départ", creer("b", {}, `${nombre(f.mana)}/${nombre(f.mana_max)}`))] : [])),
      creer("ul", { className: "effets-troupe" }, ...PAGE.passifs[v.nom].map((t) => creer("li", { className: "passif" }, t)),
        ...v.tiers.map((t) => ligne(PAGE.tiers[v.nom][t - 1], `Amélioration ${t}`, PAGE.textes[v.nom][t - 1] || "?")),
        ...(v.gear ? [ligne(PAGE.gears[v.gear].image, PAGE.gears[v.gear].nom, PAGE.effets_gears[v.gear])] : [])),
      ...(actions.length ? [creer("div", { className: "barre" }, ...actions)] : []));
  }

  // ---------------------------------------------------------------- Combat
  let filmPret = null;
  function preparerFilm() {
    filmPret = new Promise((ok) => window.addEventListener("message", (ev) => {
      if (ev.origin === location.origin && ev.source === el("film").contentWindow && ev.data === "pret") ok();
    }));
    el("film").src = PAGE.simulateur + "?match";
  }

  el("pret").onclick = async () => {
    if (occupe) return;
    finRevue();
    occupe = true;
    el("achats").hidden = true;
    message("Kregg finit de réfléchir...");
    let r;
    try {
      await pensee.vite;
      await Promise.race([pensee.longue, attendre(PAGE.reflexion.patience)]);
      pensee.joue = true;
      r = await demander("combattre", { plan: pensee.plan });
    }
    catch (erreur) { message("Le calcul a échoué. Recharge la page.", true); console.error(erreur); return; }
    [avantCombat, e] = [e, r.etat];
    manches.push(r);
    match.manches.push({ main: mainDepart, fin: avantCombat.main, gestes, equipes: r.combat.equipes, premier: r.combat.premier, gagnant: r.combat.gagnant, chances_kregg: r.pensee.plans[r.pensee.plans.length - 1].chances,
      coups_kregg: r.pensee.plans.flatMap((p) => p.phrases), compares: r.pensee.plans[r.pensee.plans.length - 1].compares });
    gestes = [];
    mainDepart = e.main;
    match.en_cours = !e.fini;
    match.gagnant = e.gagnant;
    garder();
    noterManche(match, match.manches.length - 1);
    if (e.fini) tourDeKregg();
    else penser(r.situation);                       // il prépare déjà la manche suivante
    el("vu").hidden = true;
    el("film").hidden = false;
    await filmPret;
    el("film").contentWindow.postMessage({ carte: match.carte, equipes: r.combat.equipes, premier: r.combat.premier }, location.origin);
    const suite = boutonIcone("suite", "Continuer", { id: "suite", onclick: apresCombat });
    el("apres").replaceChildren(creer("div", { className: "barre" }, suite, boutonIcone("annuler", "Revoir la phase d'avant", { onclick: (ev) => revoirAvant(ev.currentTarget) }, "Revoir la phase d'avant"), boutonIcone("drapeau", "Ce combat est bizarre ? Montre le moment", { onclick: () => remarques.noterMoment(creer, el("moments"), el("film"), match.manches[match.manches.length - 1], garder) }, "Remarque")), creer("div", { id: "moments" }));
    el("apres").hidden = false;
    message("Regarde le combat, puis continue.");
  };

  const garder = () => mesMatchs.garder(match);

  // Kregg note ta manche pendant que tu regardes le combat. Rien sur un appareil trop lent : il doit d'abord réfléchir à la suite.
  const noter = jugement.preparer(PAGE);
  function noterManche(m, n) {
    const titre = creer("h3", {}, `Ta manche ${n + 1}, notée par Kregg`), boite = manches[n].pensee.duree < PAGE.reflexion.limite ? creer("div", {}, titre, creer("p", { className: "aide" }, "Kregg note ta manche...")) : creer("div");
    notes[n] = boite;
    if (!boite.childNodes.length) return;
    const voir = (j) => boite.replaceChildren(titre, jugement.montrer(creer, j));
    noter(m, n, voir).then((j) => { mesMatchs.garder(m); voir(j); })
      .catch((erreur) => { boite.replaceChildren(); console.error(erreur); });
  }

  function apresCombat() {
    if (revu) lancerFilm(match.manches.length - 1);
    finRevue();
    finRelecture();
    const r = manches[manches.length - 1], n = manches.length, manche = match.manches[n - 1];
    const pourcent = (v) => Math.round(v * 100) + " %";
    const fin = r.combat.gagnant === 0 ? "gagnée" : r.combat.gagnant === 1 ? "perdue" : "à égalité";
    const { plans } = r.pensee, { compares } = plans[plans.length - 1];
    rapports[n - 1] = creer("div", {},
      creer("h2", {}, `Manche ${n} ${fin} : ce que Kregg a fait`),
      boutonIcone("lire", "Revoir ce combat", { onclick: (ev) => revoirCombat(n - 1, ev.currentTarget) }, "Revoir ce combat"),
      creer("p", {}, creer("b", {}, pourcent(plans[plans.length - 1].chances)), " de chances de gagner le match, d'après lui avant ce combat. ",
        creer("span", { className: "aide" }, `${r.pensee.combats.toLocaleString("fr")} combats essayés en ${r.pensee.duree.toFixed(1).replace(".", ",")} s.`)),
      creer("ol", {}, ...plans.flatMap((p) => p.phrases).map((texte, i) => remarques.coup(creer, dessin, manche, i, texte, garder, { PAGE, image, match }))), remarques.legende(creer),
      ...(compares.length > 1 ? [creer("p", { className: "aide" }, "Les achats qu'il a comparés avec ses dernières cartes :"),
        creer("table", { className: "liste compares" }, ...compares.map(([texte, c], i) => creer("tr", { className: i ? "" : "choisi" },
          creer("td", {}, texte), creer("td", {}, pourcent(c)))))] : []));
    voirManche(n - 1);
    occupe = false;
    if (!e.fini) { montrer(); return; }
    bandeaux();
    el("info-adverse").textContent = "";
    message("");
    arene?.annoncerFin(el("scene"), e.gagnant === 0 ? "Victory!" : e.gagnant === 1 ? "Defeat!" : "Draw", Math.max(0, e.coeurs));
    el("apres").replaceChildren(
      creer("p", { className: "issue " + (e.gagnant === 0 ? "bonus" : "adverse") }, e.gagnant === 0 ? "Tu gagnes le match !" : e.gagnant === 1 ? "Kregg gagne le match." : "Match nul."),
      creer("p", { className: "aide" }, "Son deck :"),
      creer("div", { className: "deck-fin" }, ...match.kregg.unites.map((nom) => image(PAGE.images[nom], nom)), ...match.kregg.gears.map((g) => image(PAGE.gears[g].image, PAGE.gears[g].nom, "gear-fin"))),
      ...(PAGE.publique ? [creer("p", {}, creer("a", { className: "bouton-lien", href: "mes-matchs" }, "Revoir ce match et envoyer mes avis"))] : []),
      boutonIcone("relancer", "Nouveau match", { id: "suite", onclick: () => { arene?.retirerFin(el("scene")); el("partie").hidden = true; preparer(); } }));
  }

  // choix : { carte, toi: { unites, gears }, kregg: { unites, gears }, cartes }, donné par avant-match.js
  async function commencer(choix) {
    occupe = true;
    manches.length = notes.length = rapports.length = 0;
    el("historique").replaceChildren();
    el("ta-note").replaceChildren();
    el("ta-note").hidden = true;
    el("partie").hidden = false;
    for (const id of ["achats", "apres"]) el(id).hidden = true;
    message("Kregg compose son deck...");
    try {
      await pret;
      const lettres = PAGE.cartes[choix.carte], numeros = (d) => [...d.unites.map((n) => PAGE.noms.indexOf(n)), ...d.gears.map((g) => PAGE.cles_gears.indexOf(g) + 1)];
      const ordre = await demanderKregg("nouveau", { carte: lettres.join(""), toi: numeros(choix.toi), kregg: numeros(choix.kregg), bloques: tiers.bloques(choix.kregg) });
      choix.kregg.unites = ordre.map((i) => choix.kregg.unites[i]);
      match = { date: new Date().toISOString(), version: PAGE.version, moteur: PAGE.version_moteur, ...choix, manches: [] };
      const r = await demander("nouvelle", { partie: { stats: PAGE.stats, couts: PAGE.couts, carte: lettres, decks: [choix.toi, choix.kregg],
        noms_gears: Object.fromEntries(PAGE.cles_gears.map((g) => [g, PAGE.gears[g].nom])), graine: Math.floor(Math.random() * 1e9) } });
      e = r.etat;
      penser(r.situation);
    } catch (erreur) { message("Kregg n'a pas pu se charger. Vérifie ta connexion, puis recharge la page.", true); console.error(erreur); return; }
    gestes = [];
    mainDepart = e.main;
    geste = null;
    occupe = false;
    montrer();
  }

  el("relancer").onclick = () => agir("relancer");
  const adresse = (a) => new URL(a, location.href).href;
  preparerFilm();
  const python = Object.fromEntries(Object.entries(PAGE.python).map(([n, a]) => [n, adresse(a)]));
  const pret = Promise.all([demander("charger", { python }), demanderKregg("charger", { cerveau: adresse(PAGE.cerveau), moteur: adresse(PAGE.moteur), regles: PAGE.regles })]);
  pret.catch((erreur) => console.error(erreur));      // dit au joueur quand il lance un match
  // L'exercice « Tes manches perdues » se sert du même plateau (voir manches-perdues.js). Sinon, un vrai match commence.
  if (window.manchesPerdues) {
    manchesPerdues({ PAGE, creer, image, dessin, boutonIcone, message, demander, demanderKregg, noter, pret, occupe: () => occupe,
      attendre(texte) { occupe = true; el("achats").hidden = true; message(texte); },
      montrer(etat, m) { [e, match, gestes, mainDepart, geste, occupe] = [etat, m, [], etat.main, null, false]; montrer(); },
      manche: () => ({ main: mainDepart, fin: e.main, gestes }),
      async filmer(carte, equipes, premier) { el("vu").hidden = true; el("film").hidden = false; await filmPret; el("film").contentWindow.postMessage({ carte, equipes, premier }, location.origin); },
    });
    return;
  }
  const preparer = avantMatch(PAGE, creer, image, commencer);
  preparer();
})();
