// Les pages « Gears » (tableau, classement, zones) et la fiche de chaque Gear.
const filtresGears = { vue: "tableau" };
// Des portraits d'unités, avec leur écart dans la bulle.
const petitsPortraits = (l, texte) => l.map(([i, v]) => el("a", { href: "#unite/" + encodeURIComponent(G.noms[i]), "data-aide": `${G.noms[i]}\n${texte(v)}` }, portrait(G.noms[i])));

PAGES.gears = async () => {
  const gears = await charger("gears.json"), zone = el("div"), f = filtresGears;
  const max = Math.max(...gears.map((g) => Math.abs(g.victoires - 0.5)), 0.02);
  const vues = {
    tableau: () => tableau([{ titre: "Gear", valeur: (g) => NOM_GEAR(g.cle), case: (g) => lienGear(g.cle) },
      { titre: "Victoires", n: true, valeur: (g) => g.victoires, case: (g) => pourcent(g.victoires, 1), aide: "La part des matchs gagnés quand il est dans le deck, et pas dans celui d'en face" }, { titre: "Marge", n: true, valeur: (g) => g.marge, case: (g) => "± " + virgule(g.marge * 100) },
      { titre: "Écart", valeur: (g) => g.victoires, case: (g) => barreEcart(g.victoires - 0.5, max), aide: "La différence avec 50 % de victoires. À droite, en bleu : il fait gagner. À gauche, en rouge : il fait perdre" },
      { titre: "Usage", n: true, valeur: (g) => g.usage, case: (g) => pourcent(g.usage, 1), aide: "Sa part de tous les Gears portés dans les combats" },
      { titre: "Posé", n: true, valeur: (g) => g.posee, case: (g) => pourcent(g.posee), aide: "La part des matchs où il finit sur une unité, quand il est dans le deck" },
      { titre: "Survie", n: true, valeur: (g) => g.vivante, case: (g) => pourcent(g.vivante), aide: "La part des combats que son porteur finit en vie" },
      { titre: "Ligne", n: true, valeur: (g) => g.ligne, case: (g) => virgule(g.ligne), aide: "La place moyenne de son porteur : 1 = tout devant, 4 = au fond" },
      { titre: "Ses porteurs", case: (g) => petitsPortraits(classer(g.porteurs).slice(0, 5), (v) => `${pourcent(v)} des fois`), aide: "À qui Kregg le donne le plus souvent" },
      { titre: "Mieux sur", case: (g) => petitsPortraits(classer(g.effets).filter(([, v]) => v > 0).slice(0, 4), (v) => `${points(v)} points par rapport à ses autres Gears`), aide: "Les unités sur qui il rend le mieux, par rapport à leurs autres Gears" }], gears, { tri: 1 }),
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
  const [gears, cartes, unites] = await Promise.all([charger("gears.json"), charger("cartes.json"), charger("unites.json")]);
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
  const essais = g.porteurs.map((v, i) => [i, unites[i].gears[moi + 1]]).filter(([, v]) => v < 0.01).length;
  return [el("p", {}, el("a", { href: "#gears" }, "Tous les Gears")),
    el("div", { class: "tete-unite" }, imageGear(cle, ""), el("div", {}, el("h1", {}, NOM_GEAR(cle)), el("p", {}, D.effets_gears[cle]))),
    el("div", { class: "tuiles" }, tuile(pourcent(g.victoires, 1), "de victoires", `± ${virgule(g.marge * 100)}, ${rang}ᵉ sur 11`, `Victoires\nQuand il est dans le deck et pas en face, ${cas(g.n)}`), tuile(pourcent(g.usage, 1), "d'usage", "de tous les Gears portés"),
      tuile(pourcent(g.posee), "posé dans le match", "quand il est dans le deck"), tuile(virgule(g.inflige), "dégâts par combat", "infligés par son porteur"), tuile(virgule(g.recu), "dégâts reçus", "par son porteur"), tuile(pourcent(g.vivante), "de survie", "de son porteur")),
    colonnes(bloc("Sur qui le mettre", "Par rapport aux autres Gears de la même unité, à la même manche. En bas, ceux à éviter.", extremes(g.effets, 6, (i) => lienUnite(G.noms[i]), 0.12, (i) => `${NOM_GEAR(cle)} sur ${G.noms[i]}\nPorté dans ${pourcent(unites[i].gears[moi + 1], 1)} de ses combats`),
        essais ? el("p", { class: "aide" }, `Kregg l'a mis moins d'une fois sur 100 sur ${essais} unités : pour elles, on ne sait pas encore. Une nuit d'essais est prévue.`) : null),
      bloc("À qui Kregg le donne", "La part de ses porteurs.", classer(g.porteurs).slice(0, 8).map(([i, v]) => el("div", { class: "ligne-barre" }, lienUnite(G.noms[i]), barre(v), el("span", {}, pourcent(v))))),
      bloc("Où est son porteur", "La première ligne est en haut. « Ce qui gagne » compare les cases entre elles, à la même manche.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode, (v) => { mode = v; dessiner(); }, "Quoi montrer")), zone, legende),
      bloc("Manche par manche", "Quand il est donné, et les combats gagnés avec lui à cette manche.", [0, 1, 2, 3, 4].map((i) => el("div", { class: "ligne-barre", "data-aide": `Manche ${i + 1}\n${pourcent(g.manches[i])} de ses combats\n${pourcent(g.gagne_par_manche[i], 1)} de combats gagnés` }, "Manche " + (i + 1), barreEcart((g.gagne_par_manche[i] ?? 0.5) - 0.5, 0.15), el("span", {}, pourcent(g.gagne_par_manche[i]))))),
      bloc("Contre quelles unités", "Quand l'unité est dans le deck d'en face, par rapport à ce qu'on attendrait.", extremes(g.contre, 5, (i) => lienUnite(G.noms[i]), 0.06)),
      bloc("Avec quel autre Gear", "Chaque deck a deux Gears. Bleu : les deux ensemble valent plus que prévu.", extremes(g.duos.map((v, i) => (i === moi ? null : v)), 10, (i) => lienGear(G.gears[i]), 0.05)),
      bloc("Contre quel Gear", "Quand ce Gear est dans le deck d'en face.", extremes(g.duels.map((v, i) => (i === moi ? null : v)), 10, (i) => lienGear(G.gears[i]), 0.05)),
      bloc("Sur quelles cartes", "Par rapport à sa valeur moyenne.", extremes(g.cartes.map((v) => (v === null ? null : v - g.victoires)), 6, (i) => el("a", { href: "#cartes/" + encodeURIComponent(cartes[i].nom) }, cartes[i].nom), 0.1, (i) => `${cartes[i].nom}\n${pourcent(g.cartes[i], 1)} de victoires, ${cas(g.cartes_n[i])}`)))];
};
