// Les pages « Unités » (tableau, classement, zones) et la fiche de chaque unité.
const filtresUnites = { vue: "tableau", mien: false, role: "", tag: "", texte: "" };

const tagsDe = (u) => [...Object.entries(u.capacites).map(([t, ou]) => el("span", { class: "tag", "data-aide": `${t}\n${G.capacites[t]}${ou ? `\nSeulement avec ${ou}` : ""}` }, t, ou ? el("sup", {}, " " + ou) : null)),
  ...u.comportement.map(([t, aide]) => el("span", { class: "tag", style: "border-color:var(--jaune)", "data-aide": `${t}\n${aide}\nTiré de ses matchs, pas des textes du jeu` }, t))];

// --- Ton classement : il est gardé dans ce navigateur, rien n'est envoyé -------------------------------
// { S: ["Hunter", ...], A: [...], ... } : les unités absentes sont encore à ranger.
const MON_CLASSEMENT = "mon-classement";
function lireMonClassement() {
  let garde = {};
  try { garde = JSON.parse(localStorage.getItem(MON_CLASSEMENT)) ?? {}; } catch { /* mémoire du navigateur bloquée ou abîmée */ }
  const vues = new Set();                                 // une unité n'est qu'à une seule place
  return Object.fromEntries(RANGS.map(([rang]) => [rang, (Array.isArray(garde[rang]) ? garde[rang] : []).filter((nom) => G.noms.includes(nom) && !vues.has(nom) && vues.add(nom))]));
}

function monClassement(unites, garder) {
  let mien = lireMonClassement(), choisie = null;
  const avant = [], boite = el("div"), A_RANGER = "";     // avant : pour annuler
  const rangKregg = (u) => RANGS.find(([, seuil]) => u.victoires - 0.5 >= seuil)[0];
  const changer = (nouveau) => { avant.push(mien); mien = nouveau; choisie = null; try { localStorage.setItem(MON_CLASSEMENT, JSON.stringify(mien)); } catch { /* tant pis : gardé jusqu'à la fermeture */ } dessiner(); };
  // Met l'unité dans un rang, juste avant une autre, ou à la fin.
  const ranger = (nom, rang, devant) => {
    if (nom === devant) return;
    const nouveau = Object.fromEntries(Object.entries(mien).map(([r, l]) => [r, l.filter((n) => n !== nom)]));
    if (rang !== A_RANGER) { const l = nouveau[rang], i = l.indexOf(devant); l.splice(i < 0 ? l.length : i, 0, nom); }
    if (JSON.stringify(nouveau) === JSON.stringify(mien)) { choisie = null; dessiner(); } else changer(nouveau);
  };
  const carte = (nom, rang) => {
    const u = unites.find((x) => x.nom === nom);
    const clic = (ev) => {
      ev.stopPropagation();
      if (choisie && choisie !== nom && rang !== A_RANGER) return ranger(choisie, rang, nom);
      choisie = choisie === nom ? null : nom;
      dessiner(nom);
    };
    return el("div", { class: "carte-u", role: "button", tabindex: 0, draggable: "true", "data-nom": nom, "aria-pressed": String(choisie === nom), onclick: clic, onkeydown: (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); clic(ev); } },
      ondragstart: (ev) => { ev.dataTransfer.setData("text/plain", nom); ev.dataTransfer.effectAllowed = "move"; } }, portrait(nom, ""), el("span", {}, nom), rang === A_RANGER ? null : el("small", {}, "Kregg : " + rangKregg(u)));
  };
  // Un rang reçoit une unité lâchée dessus, ou un clic quand une unité est choisie.
  const rangee = (rang, lettre, noms) => {
    const l = noms.filter((nom) => garder(unites.find((u) => u.nom === nom)));
    const recevoir = () => { if (choisie) ranger(choisie, rang); };
    const ligne = el("div", { class: "rang mien" + (choisie ? " attend" : ""), onclick: recevoir, ondragover: (ev) => { ev.preventDefault(); ligne.classList.add("dessus"); }, ondragleave: (ev) => { if (!ligne.contains(ev.relatedTarget)) ligne.classList.remove("dessus"); },
      ondrop: (ev) => { ev.preventDefault(); const nom = ev.dataTransfer.getData("text/plain"); ligne.classList.remove("dessus"); if (G.noms.includes(nom)) ranger(nom, rang, ev.target.closest("[data-nom]")?.dataset.nom); } }, lettre, el("div", {}, l.map((nom) => carte(nom, rang))));
    return ligne;
  };
  const dessiner = (viser) => {
    const poses = new Set(Object.values(mien).flat()), reste = G.noms.filter((nom) => !poses.has(nom));
    const bouton = (texte, clic, actif) => el("button", { type: "button", disabled: actif ? null : "", onclick: clic }, texte);
    boite.replaceChildren(
      el("p", { class: "aide" }, choisie ? `${choisie} : clique sur un rang pour l'y mettre, ou sur une unité pour la mettre juste avant.` : "Glisse les unités dans un rang, ou clique sur une unité puis sur un rang. Ton classement est gardé dans ce navigateur."),
      el("div", { class: "rangs" }, RANGS.map(([rang, , couleur]) => rangee(rang, el("b", { style: "--c:" + couleur, role: "button", tabindex: 0, "aria-label": "Rang " + rang, onkeydown: (ev) => { if (choisie && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); ranger(choisie, rang); } } }, rang), mien[rang])),
        reste.length || choisie ? rangee(A_RANGER, el("b", { class: "reste" }, "?"), reste) : null),
      el("div", { class: "filtres actions-rangs" }, bouton("Annuler", () => { mien = avant.pop(); const l = [...avant]; changer(mien); avant.splice(0, avant.length, ...l); dessiner(); }, avant.length),
        bouton("Partir de celui de Kregg", () => changer(Object.fromEntries(RANGS.map(([rang]) => [rang, unites.filter((u) => rangKregg(u) === rang).sort((a, b) => b.victoires - a.victoires).map((u) => u.nom)]))), true),
        bouton("Tout vider", () => changer(Object.fromEntries(RANGS.map(([rang]) => [rang, []]))), poses.size)));
    if (viser) boite.querySelector(`[data-nom="${viser}"]`)?.focus({ preventScroll: true });
  };
  dessiner();
  return boite;
}

PAGES.unites = async () => {
  const [unites, essais] = await Promise.all([charger("unites.json"), charger("essais-gears.json")]), zone = el("div"), f = filtresUnites;
  const max = Math.max(...unites.map((u) => Math.abs(u.victoires - 0.5)));
  const meilleur = (valeurs) => classer(valeurs)[0];
  const vues = {
    tableau: (l) => tableau([{ titre: "Unité", valeur: (u) => u.nom, case: (u) => lienUnite(u.nom) }, { titre: "Rôle", valeur: (u) => u.role, case: (u) => etiquetteRole(u.role), aide: "Un classement du site, pas du jeu" }, { titre: "Coût", n: true, valeur: (u) => u.cout },
      { titre: "Victoires", n: true, valeur: (u) => u.victoires, case: (u) => el("span", { "data-aide": `${u.nom}\n± ${virgule(u.marge * 100)}, ${cas(u.n)}` }, pourcent(u.victoires, 1)), aide: "Quand elle est dans le deck de Kregg et pas en face" }, { titre: "Écart", valeur: (u) => u.victoires, case: (u) => barreEcart(u.victoires - 0.5, max) },
      { titre: "Posée si vue", n: true, valeur: (u) => u.pose_si_proposee, case: (u) => pourcent(u.pose_si_proposee), aide: "Quand Kregg a la carte en main, peut la payer, et n'a pas déjà posé l'unité" },
      { titre: "Améliorée si vue", n: true, valeur: (u) => u.ameliore_si_proposee, case: (u) => pourcent(u.ameliore_si_proposee), aide: "Quand l'unité est déjà posée et que sa carte revient" },
      { titre: "Dégâts", n: true, valeur: (u) => u.part_degats, case: (u) => pourcent(u.part_degats), aide: "Sa part des dégâts de l'équipe" }, { titre: "Par énergie", n: true, valeur: (u) => u.degats_par_energie, case: (u) => virgule(u.degats_par_energie), aide: "Dégâts par combat et par énergie dépensée sur elle" },
      { titre: "Survie", n: true, valeur: (u) => u.vivante, case: (u) => pourcent(u.vivante), aide: "Part des combats qu'elle finit en vie" }, { titre: "Ligne", n: true, valeur: (u) => u.ligne, case: (u) => virgule(u.ligne), aide: "Place moyenne : 1 = devant, 4 = au fond" },
      { titre: "Mieux avec", case: (u) => { const g = meilleur(essais.unites[G.noms.indexOf(u.nom)].map((x) => x.effet)), t = meilleur(u.tiers_effet), d = meilleur(u.duos.map((v, i) => (G.noms[i] === u.nom ? null : v))); return [t ? el("span", { "data-aide": `T${t[0] + 1} en premier\n${points(t[1])} points` }, imageTier(u.nom, t[0] + 1)) : null, g ? el("span", { "data-aide": `${NOM_GEAR(G.gears[g[0]])}\n${points(g[1])} points` }, imageGear(G.gears[g[0]])) : null, d ? el("span", { "data-aide": `${G.noms[d[0]]}\n${points(d[1])} points ensemble` }, portrait(G.noms[d[0]])) : null]; }, aide: "Sa meilleure première amélioration, son meilleur Gear et sa meilleure partenaire" }], l, { tri: 3 }),
    cartes: (l) => [el("div", { class: "filtres" }, choix([["", "Celui de Kregg"], ["1", "Le mien"]], f.mien ? "1" : "", (v) => { f.mien = !!v; dessiner(); }, "Quel classement")), f.mien ? monClassement(unites, garder) : classement(l)],
    zones: () => zones({ points: unites.map((u) => ({ nom: u.nom, image: D.images[u.nom], lien: "unite/" + encodeURIComponent(u.nom), usage: u.usage, ecart: u.combat_ecart, officiel: D.officiel.unites?.[u.nom] })), visible: (p) => garder(unites.find((u) => u.nom === p.nom)) }),
  };
  const garder = (u) => (!f.role || u.role === f.role) && (!f.tag || f.tag in u.capacites || u.comportement.some(([t]) => t === f.tag) || u.portee === f.tag || "Coût " + u.cout === f.tag) && u.nom.toLowerCase().includes(f.texte.toLowerCase());
  const dessiner = () => {
    const l = unites.filter(garder);
    zone.replaceChildren(...[l.length || (f.vue === "cartes" && f.mien) ? vues[f.vue](l) : el("p", { class: "aide" }, "Aucune unité ne correspond.")].flat());
  };
  dessiner();
  const tags = [...new Set(unites.flatMap((u) => ["Coût " + u.cout, u.portee, ...Object.keys(u.capacites), ...u.comportement.map(([t]) => t)]))].sort((a, b) => a.localeCompare(b));
  return [titre("Unités", "Toutes les unités, avec leurs tags. Passe la souris sur un titre de colonne pour savoir ce qu'il mesure, clique dessus pour trier."),
    el("div", { class: "filtres" }, choix([["tableau", "Tableau"], ["cartes", "Classement"], ["zones", "Zones"]], f.vue, (v) => { f.vue = v; dessiner(); }, "Présentation"),
      liste([["", "Tous les rôles"], ...G.roles.map((r) => [r, r])], f.role, (v) => { f.role = v; dessiner(); }, "Rôle"), liste([["", "Tous les tags"], ...tags.map((t) => [t, t])], f.tag, (v) => { f.tag = v; dessiner(); }, "Tag"),
      el("input", { type: "search", placeholder: "Chercher une unité", "aria-label": "Chercher une unité", value: f.texte, oninput: (ev) => { f.texte = ev.target.value; dessiner(); } })), zone];
};

PAGES.unite = async (nom) => {
  const [unites, cartes, pensees, essais] = await Promise.all([charger("unites.json"), charger("cartes.json"), charger("pensees.json"), charger("essais-gears.json")]);
  const u = unites.find((x) => x.nom === nom);
  if (!u) return PAGES.unites();
  const moi = G.noms.indexOf(nom), rang = [...unites].sort((a, b) => b.victoires - a.victoires).indexOf(u) + 1;
  const extremes = (valeurs, k, tete, max, aide) => { const l = classer(valeurs.map((v, i) => (i === moi && valeurs.length === 24 ? null : v))); return [l.slice(0, k).map(([i, v]) => ligneEcart(tete(i), v, max, aide?.(i))), el("hr", { style: "border:0;border-top:1px solid var(--bord)" }), l.slice(-k).map(([i, v]) => ligneEcart(tete(i), v, max, aide?.(i)))]; };
  let mode = "cases";
  const zone = el("div"), legende = el("div"), dessiner = () => { const m = Math.max(...u.cases); legende.replaceChildren(mode === "cases" ? echelleQuantite("rarement", "souvent") : echelle(0.1)); zone.replaceChildren(demiPlateau({ couleur: (n) => (mode === "cases" ? intensite(u.cases[n] / m) : teinte(u.cases_effet[n], 0.1)), texte: (n) => (mode === "cases" ? (u.cases[n] >= 0.015 ? Math.round(u.cases[n] * 100) : "") : u.cases_effet[n] === null ? "" : points(u.cases_effet[n], 0)), aide: (n) => `Choisie ${pourcent(u.cases[n], 1)} des fois\nEffet : ${points(u.cases_effet[n])} points` })); };
  dessiner();
  const manches = [1, 2, 3, 4, 5], paires = ["T1 et T2", "T1 et T3", "T2 et T3"];
  const raisons = classer(pensees.contre_qui?.[moi] ?? []), peur = pensees.espoir_ennemis?.[moi], confort = pensees.espoir_allies?.[moi];
  return [el("p", {}, el("a", { href: "#unites" }, "Toutes les unités")),
    el("div", { class: "tete-unite" }, portrait(nom, ""), el("div", {}, el("h1", {}, nom), etiquetteRole(u.role), el("span", { class: "tag" }, "Coût " + u.cout), el("span", { class: "tag" }, u.portee), tagsDe(u), el("div", {}, el("a", { href: D.fiches[nom] }, "Ses capacités dans le jeu"), " · ", el("a", { href: "#labo/pourquoi/" + encodeURIComponent(nom) }, "Pourquoi elle gagne ou perd")))),
    el("div", { class: "tuiles" }, tuile(pourcent(u.victoires, 1), "de victoires", `± ${virgule(u.marge * 100)}, ${rang}ᵉ sur 24`, `Victoires\nQuand elle est dans le deck et pas en face, ${cas(u.n)}`), tuile(pourcent(u.pose_si_proposee), "posée quand Kregg la voit", `améliorée : ${pourcent(u.ameliore_si_proposee)}`),
      tuile(virgule(u.inflige), "dégâts par combat", `${pourcent(u.part_degats)} de l'équipe`), tuile(virgule(u.recu), "dégâts reçus", `soins donnés : ${virgule(u.soigne)}`), tuile(virgule(u.eliminations, 2), "éliminations", "par combat"), tuile(pourcent(u.vivante), "de survie", `sinon, tient ${pourcent(u.tient)} du combat`)),
    colonnes(bloc("Où Kregg la pose", "Son côté du plateau, toutes cartes mélangées : la première ligne est en haut.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode, (v) => { mode = v; dessiner(); }, "Quoi montrer")), zone, legende),
      bloc("Ses améliorations", "À gauche, à la fin du match, la part des fois où l'unité l'a. L'écart compare la première amélioration choisie aux deux autres, à la même manche.",
        [1, 2, 3].map((t) => el("div", { class: "ligne-barre", "data-aide": `T${t}\n${D.textes[nom][t - 1]}\n${cas(u.tiers_n[t - 1])} en premier` }, el("span", {}, imageTier(nom, t), ` T${t} · ${pourcent(u.tiers[t - 1])}`), barreEcart(u.tiers_effet[t - 1], 0.12), el("span", {}, points(u.tiers_effet[t - 1])))),
        u.paires_effet.every((v) => v === null) ? null : el("h3", { style: "margin-top:14px" }, "Quand elle en a deux"), u.paires_effet.every((v) => v === null) ? null : paires.map((p, i) => ligneEcart(p, u.paires_effet[i], 0.12, `${p}\n${cas(u.paires_n[i])}`))),
      bloc("Manche par manche", "La part des matchs où elle est sur le plateau, quand elle est dans le deck.", manches.map((m, i) => el("div", { class: "ligne-barre", "data-aide": `Manche ${m}\nPosée à cette manche : ${pourcent(u.arrivee[i])} des fois\n${pourcent(u.gagne_par_manche[i], 1)} de combats gagnés avec elle` }, "Manche " + m, barre(u.presence[i]), el("span", {}, pourcent(u.presence[i]))))),
      bloc("Ses Gears", "Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? Clique sur un Gear pour le détail.", classer(essais.unites[moi].map((x) => x.effet)).map(([i, v]) => ligneEcart(versEssai(moi, i, imageGear(G.gears[i]), NOM_GEAR(G.gears[i])), v, 0.25, `${NOM_GEAR(G.gears[i])}\n${aideEssai(essais.unites[moi][i])}\nKregg le lui donne dans ${pourcent(u.gears[i + 1], 1)} de ses combats`))),
      bloc("Avec qui la jouer", "En haut ses meilleures partenaires, en bas celles qui la gênent.", extremes(u.duos, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Avec ${G.noms[i]}\n${pourcent(u.duos_v[i], 1)} de victoires, ${cas(u.duos_n[i])}`)),
      bloc("Contre qui la jouer", "En haut ses proies, en bas ses pires adversaires.", extremes(u.duels, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Contre ${G.noms[i]}\n${pourcent(u.duels_v[i], 1)} de victoires, ${cas(u.duels_n[i])}`)),
      bloc("Pourquoi Kregg la pose", "On lui cache une unité adverse : a-t-il encore envie de poser la sienne ? +50 % = cette ennemie augmente son envie de moitié.", raisons.length ? [...raisons.slice(0, 5), ...raisons.slice(-3)].map(([i, v]) => el("div", { class: "ligne-barre" }, lienUnite(G.noms[i]), barreEcart(v, 0.8), el("span", {}, (v >= 0 ? "+" : "−") + Math.round(Math.abs(v) * 100) + " %"))) : el("p", { class: "aide" }, "Pas assez de cas notés."),
        el("p", { class: "aide" }, peur !== null && peur !== undefined ? `En face, cette unité change les chances que Kregg s'annonce de ${points(peur)} points. Dans son équipe, de ${points(confort)} points.` : "")),
      bloc("Sur quelles cartes", "Par rapport à sa valeur moyenne.", extremes(u.cartes.map((v) => (v === null ? null : v - u.victoires)), 6, (i) => el("a", { href: "#cartes/" + encodeURIComponent(cartes[i].nom) }, cartes[i].nom), 0.1, (i) => `${cartes[i].nom}\n${pourcent(u.cartes[i], 1)} de victoires, ${cas(u.cartes_n[i])}`)))];
};
