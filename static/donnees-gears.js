// Les pages « Gears » (tableau, classement, zones) et la fiche de chaque Gear.
const filtresGears = { vue: "tableau" };
// Des portraits d'unités, avec leur écart dans la bulle.
const petitsPortraits = (l, texte) => l.map(([i, v]) => el("a", { href: "#unite/" + encodeURIComponent(G.noms[i]), "data-aide": `${G.noms[i]}\n${texte(v)}` }, portrait(G.noms[i])));

// L'effet de chaque Gear sur chaque unité, mesuré en rejouant de vrais combats (voir ia/essais_gears.py).
const lienEssai = (u, g) => `essai/${encodeURIComponent(G.noms[u])}/${G.gears[g]}`;
const versEssai = (u, g, ...contenu) => el("a", { class: "unite-lien", href: "#" + lienEssai(u, g) }, contenu);
const aideEssai = (x) => `${points(x.effet)} points de combats gagnés (± ${virgule(x.marge * 100)})\n${nombre(x.n)} essais`;

PAGES.gears = async () => {
  const [gears, essais] = await Promise.all([charger("gears.json"), charger("essais-gears.json")]), zone = el("div"), f = filtresGears;
  const effets = (g) => essais.unites.map((l) => l[G.gears.indexOf(g.cle)].effet), moyen = (g) => effets(g).reduce((a, b) => a + b, 0) / effets(g).length;
  const max = Math.max(...gears.map((g) => Math.abs(g.victoires - 0.5)), 0.02);
  const vues = {
    tableau: () => tableau([{ titre: "Gear", valeur: (g) => NOM_GEAR(g.cle), case: (g) => lienGear(g.cle) },
      { titre: "Victoires", n: true, valeur: (g) => g.victoires, case: (g) => pourcent(g.victoires, 1), aide: "La part des matchs gagnés quand il est dans le deck, et pas dans celui d'en face" }, { titre: "Marge", n: true, valeur: (g) => g.marge, case: (g) => "± " + virgule(g.marge * 100) },
      { titre: "Écart", valeur: (g) => g.victoires, case: (g) => barreEcart(g.victoires - 0.5, max), aide: "La différence avec 50 % de victoires. À droite, du bleu au vert : il fait gagner. À gauche, en rouge : il fait perdre" },
      { titre: "Usage", n: true, valeur: (g) => g.usage, case: (g) => pourcent(g.usage, 1), aide: "Sa part de tous les Gears portés dans les combats" },
      { titre: "Posé", n: true, valeur: (g) => g.posee, case: (g) => pourcent(g.posee), aide: "La part des matchs où il finit sur une unité, quand il est dans le deck" },
      { titre: "Survie", n: true, valeur: (g) => g.vivante, case: (g) => pourcent(g.vivante), aide: "La part des combats que son porteur finit en vie" },
      { titre: "Ligne", n: true, valeur: (g) => g.ligne, case: (g) => virgule(g.ligne), aide: "La place moyenne de son porteur : 1 = tout devant, 4 = au fond" },
      { titre: "Ses porteurs", case: (g) => petitsPortraits(classer(g.porteurs).slice(0, 5), (v) => `${pourcent(v)} des fois`), aide: "À qui Kregg le donne le plus souvent" },
      { titre: "Effet moyen", n: true, valeur: moyen, case: (g) => points(moyen(g)), aide: "Les combats gagnés en plus grâce à lui, sur 100, en moyenne sur les 24 unités" },
      { titre: "Mieux sur", case: (g) => petitsPortraits(classer(effets(g)).slice(0, 4), (v) => `${points(v)} points de combats gagnés`), aide: "Les unités à qui il fait gagner le plus de combats" },
      { titre: "À éviter sur", case: (g) => petitsPortraits(classer(effets(g)).slice(-4).reverse(), (v) => `${points(v)} points de combats gagnés`), aide: "Les unités à qui il apporte le moins, ou qu'il fait perdre" }], gears, { tri: 1 }),
    classement: () => el("div", { class: "rangs" }, RANGS.map(([nom, seuil, c], i) => { const l = gears.filter((g) => g.victoires - 0.5 >= seuil && (i === 0 || g.victoires - 0.5 < RANGS[i - 1][1])).sort((a, b) => b.victoires - a.victoires);
      return el("div", { class: "rang" }, el("b", { style: "--c:" + c }, nom), el("div", {}, l.map((g) => el("a", { class: "carte-u", href: "#gear/" + g.cle, "data-aide": `${NOM_GEAR(g.cle)}\n${pourcent(g.victoires, 1)} de victoires (± ${virgule(g.marge * 100)}), ${cas(g.n)}` }, imageGear(g.cle, ""), el("span", {}, NOM_GEAR(g.cle)), el("small", {}, pourcent(g.victoires)))))); })),
    zones: () => zones({ quoi: "Gear", points: gears.map((g) => ({ nom: NOM_GEAR(g.cle), image: D.gears[g.cle].image, lien: "gear/" + g.cle, usage: g.usage, ecart: g.combat_ecart, officiel: D.officiel.gears?.[g.cle] })) }),
  };
  const dessiner = () => zone.replaceChildren(...[vues[f.vue]()].flat());
  dessiner();
  return [titre("Gears", "Ce que vaut chaque Gear entre les mains de Kregg. Clique sur l'un d'eux pour sa fiche."),
    el("div", { class: "filtres" }, choix([["tableau", "Tableau"], ["classement", "Classement"], ["zones", "Zones"]], f.vue, (v) => { f.vue = v; dessiner(); }, "Présentation")), zone];
};

PAGES.gear = async (cle) => {
  const [gears, cartes, unites, essais] = await Promise.all([charger("gears.json"), charger("cartes.json"), charger("unites.json"), charger("essais-gears.json")]);
  const g = gears.find((x) => x.cle === cle);
  if (!g) return PAGES.gears();
  const moi = G.gears.indexOf(cle), rang = [...gears].sort((a, b) => b.victoires - a.victoires).indexOf(g) + 1;
  const extremes = (valeurs, k, tete, max, aide) => { const l = classer(valeurs), ligne = ([i, v]) => ligneEcart(tete(i), v, max, aide?.(i)); return l.length <= 2 * k ? l.map(ligne) : [l.slice(0, k).map(ligne), el("hr", { class: "trait-bloc" }), l.slice(-k).map(ligne)]; };
  let mode = "cases";
  const zone = el("div"), legende = el("div"), dessiner = () => {
    const m = Math.max(...g.cases);
    zone.replaceChildren(demiPlateau({ couleur: (n) => (mode === "cases" ? intensite(g.cases[n] / m) : teinte(g.cases_effet[n], 0.1)), texte: (n) => (mode === "cases" ? (g.cases[n] >= 0.015 ? Math.round(g.cases[n] * 100) : "") : g.cases_effet[n] === null ? "" : points(g.cases_effet[n], 0)), aide: (n) => `Son porteur y est ${pourcent(g.cases[n], 1)} des fois\nEffet : ${points(g.cases_effet[n])} points` }));
    legende.replaceChildren(mode === "cases" ? echelleQuantite("rarement", "souvent") : echelle(0.1));
  };
  dessiner();
  return [el("p", {}, el("a", { href: "#gears" }, "Tous les Gears")),
    el("div", { class: "tete-unite" }, imageGear(cle, ""), el("div", {}, el("h1", {}, NOM_GEAR(cle)), el("p", {}, D.effets_gears[cle]))),
    el("div", { class: "tuiles" }, tuile(pourcent(g.victoires, 1), "de victoires", `± ${virgule(g.marge * 100)}, ${rang}ᵉ sur 11`, `Victoires\nQuand il est dans le deck et pas en face, ${cas(g.n)}`), tuile(pourcent(g.usage, 1), "d'usage", "de tous les Gears portés"),
      tuile(pourcent(g.posee), "posé dans le match", "quand il est dans le deck"), tuile(virgule(g.inflige), "dégâts par combat", "infligés par son porteur"), tuile(virgule(g.recu), "dégâts reçus", "par son porteur"), tuile(pourcent(g.vivante), "de survie", "de son porteur")),
    colonnes(bloc("Sur qui le mettre", "Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? Clique sur une unité pour le détail.",
        classer(essais.unites.map((l) => l[moi].effet)).map(([i, v]) => ligneEcart(versEssai(i, moi, portrait(G.noms[i]), G.noms[i]), v, 0.25, `${NOM_GEAR(cle)} sur ${G.noms[i]}\n${aideEssai(essais.unites[i][moi])}\nKregg le lui donne dans ${pourcent(unites[i].gears[moi + 1], 1)} de ses combats`))),
      bloc("À qui Kregg le donne", "La part de ses porteurs.", classer(g.porteurs).slice(0, 8).map(([i, v]) => el("div", { class: "ligne-barre" }, lienUnite(G.noms[i]), barre(v), el("span", {}, pourcent(v))))),
      bloc("Où est son porteur", "La première ligne est en haut. « Ce qui gagne » compare les cases entre elles, à la même manche.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode, (v) => { mode = v; dessiner(); }, "Quoi montrer")), zone, legende),
      bloc("Manche par manche", "Quand il est donné, et les combats gagnés avec lui à cette manche.", [0, 1, 2, 3, 4].map((i) => el("div", { class: "ligne-barre", "data-aide": `Manche ${i + 1}\n${pourcent(g.manches[i])} de ses combats\n${pourcent(g.gagne_par_manche[i], 1)} de combats gagnés` }, "Manche " + (i + 1), barreEcart((g.gagne_par_manche[i] ?? 0.5) - 0.5, 0.15), el("span", {}, pourcent(g.gagne_par_manche[i]))))),
      bloc("Contre quelles unités", "Quand l'unité est dans le deck d'en face, par rapport à ce qu'on attendrait.", extremes(g.contre, 5, (i) => lienUnite(G.noms[i]), 0.06)),
      bloc("Avec quel autre Gear", "Chaque deck a deux Gears. À droite : les deux ensemble valent plus que prévu.", extremes(g.duos.map((v, i) => (i === moi ? null : v)), 10, (i) => lienGear(G.gears[i]), 0.05)),
      bloc("Contre quel Gear", "Quand ce Gear est dans le deck d'en face.", extremes(g.duels.map((v, i) => (i === moi ? null : v)), 10, (i) => lienGear(G.gears[i]), 0.05)),
      bloc("Sur quelles cartes", "Par rapport à sa valeur moyenne.", extremes(g.cartes.map((v) => (v === null ? null : v - g.victoires)), 6, (i) => el("a", { href: "#cartes/" + encodeURIComponent(cartes[i].nom) }, cartes[i].nom), 0.1, (i) => `${cartes[i].nom}\n${pourcent(g.cartes[i], 1)} de victoires, ${cas(g.cartes_n[i])}`)))];
};

// Un Gear sur une unité, en détail : selon la manche, les améliorations, la place, la carte, les ennemis...
PAGES.essai = async (nom, cle) => {
  const u = G.noms.indexOf(nom), g = G.gears.indexOf(cle);
  if (u < 0 || g < 0) return PAGES.gears();
  const [essais, details] = await Promise.all([charger("essais-gears.json"), charger("essais-details.json")]);
  const x = essais.unites[u][g], d = details[u][g], rang = [...essais.unites[u]].sort((a, b) => b.effet - a.effet).indexOf(x) + 1;
  const signe = (v, n = 1) => (Math.abs(v) < 0.5 / 10 ** n ? "0" : (v > 0 ? "+" : "−") + virgule(Math.abs(v), n));
  // Une ligne par choix. Un choix trop rare (null) n'est pas montré.
  const ligne = (tete, v, titre) => ligneEcart(tete, v[0] / 1000, 0.25, `${titre}\n${points(v[0] / 1000)} points de combats gagnés (± ${virgule(v[1] / 10)})`);
  const dansLOrdre = (l, tete) => l.map((v, i) => (v ? ligne(tete(i), v, tete(i)) : null));
  const duMeilleur = (l, tete, titre, combien = 5) => {
    const tri = l.map((v, i) => [i, v]).filter(([, v]) => v).sort((a, b) => b[1][0] - a[1][0]), montrer = ([i, v]) => ligne(tete(i), v, titre(i));
    return tri.length <= 2 * combien ? tri.map(montrer) : [tri.slice(0, combien).map(montrer), el("hr", { class: "trait-bloc" }), tri.slice(-combien).map(montrer)];
  };
  const choixTiers = (i) => (i ? [1, 2, 3].filter((t) => i >> (t - 1) & 1).map((t) => "T" + t).join(" et ") : "Sans amélioration"), unite = (i) => lienUnite(G.noms[i]), nomUnite = (i) => G.noms[i];
  return [el("p", {}, el("a", { href: "#gear/" + cle }, NOM_GEAR(cle)), " · ", el("a", { href: "#unite/" + encodeURIComponent(nom) }, nom), " · ", el("a", { href: "#combos/gears" }, "Toutes les unités et tous les Gears")),
    el("div", { class: "tete-unite" }, portrait(nom, ""), imageGear(cle, ""), el("div", {}, el("h1", {}, `${NOM_GEAR(cle)} sur ${nom}`), el("p", {}, D.effets_gears[cle]))),
    el("div", { class: "tuiles" }, tuile(points(x.effet), "points de combats gagnés", `± ${virgule(x.marge * 100)}, ${rang}${rang === 1 ? "er" : "ᵉ"} de ses 11 Gears`, "Combats gagnés en plus, sur 100\nLe même combat rejoué sans Gear, puis avec"),
      tuile(pourcent(x.sauves, 1), "de combats sauvés", "perdus sans lui, gagnés avec"), tuile(pourcent(x.gaches, 1), "de combats gâchés", "gagnés sans lui, perdus avec"), tuile(nombre(x.n), "essais", "dans de vrais combats de Kregg"),
      tuile(signe(x.inflige), "dégâts infligés", "par elle, en plus par combat"), tuile(signe(x.recu), "dégâts reçus", "par elle, en plus par combat"), tuile(signe(x.vivante * 100), "points de survie", "elle finit plus ou moins souvent en vie"), tuile(signe(x.duree) + " s", "durée du combat")),
    colonnes(bloc("Selon la manche", null, dansLOrdre(d.manche, (i) => "Manche " + i)),
      bloc("Selon ses améliorations", null, dansLOrdre(d.tiers, choixTiers)),
      bloc("Selon sa place", "La ligne 1 est devant, la ligne 4 au fond.", dansLOrdre(d.ligne, (i) => "Ligne " + (i + 1))),
      bloc("Contre quelles unités", "Quand l'unité est en face. En haut, là où il aide le plus.", duMeilleur(d.ennemi, unite, (i) => "Contre " + nomUnite(i))),
      bloc("Avec quelles unités", "Quand l'unité est dans la même équipe.", duMeilleur(d.allie, unite, (i) => "Avec " + nomUnite(i))),
      bloc("Contre quels Gears", "Quand une unité d'en face le porte.", duMeilleur(d.gear_adverse, (i) => lienGear(G.gears[i - 1]), (i) => "Contre " + NOM_GEAR(G.gears[i - 1]), 11)),
      bloc("Sur quelles cartes", null, duMeilleur(d.carte, (i) => el("a", { href: "#cartes/" + encodeURIComponent(G.cartes[i]) }, G.cartes[i]), (i) => G.cartes[i])))];
};
