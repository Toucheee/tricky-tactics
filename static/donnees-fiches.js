// Les fiches : une unité, un Gear, ou un Gear sur une unité.
// Des portraits d'unités, avec leur écart dans la bulle.
const petitsPortraits = (l, texte) => l.map(([i, v]) => el("a", { href: "#unite/" + encodeURIComponent(G.noms[i]), "data-aide": `${G.noms[i]}\n${texte(v)}` }, portrait(G.noms[i])));

// L'effet de chaque Gear sur chaque unité, mesuré en rejouant de vrais combats (voir ia/essais_gears.py).
const lienEssai = (u, g) => `essai/${encodeURIComponent(G.noms[u])}/${G.gears[g]}`;
const versEssai = (u, g, ...contenu) => el("a", { class: "unite-lien", href: "#" + lienEssai(u, g) }, contenu);
// Revenir au tableau, à la vue où on l'avait laissé.
const retourFiche = () => el("p", {}, el("a", { href: "#unites/" + ensemble.vue }, "Unités et Gears"));
const aideEssai = (x) => `${points(x.effet)} points de combats gagnés (± ${virgule(x.marge * 100)})\n${nombre(x.n)} essais`;
// Les 11 Gears d'une unité, ou les 24 unités d'un Gear, du meilleur au pire. etoile(u, g) : à mettre en évidence ?
const ligneEssai = (u, g, essais, unites, tete, etoile) => { const l = ligneEcart(versEssai(u, g, tete), essais.unites[u][g].effet, 0.25, `${NOM_GEAR(G.gears[g])} sur ${G.noms[u]}\n${aideEssai(essais.unites[u][g])}\nKregg le lui donne dans ${pourcent(unites[u].gears[g + 1], 1)} de ses combats`); l.classList.add("essai"); if (etoile?.(u, g)) l.classList.add("vedette"); return l; };
const gearsDe = (u, essais, unites, etoile) => classer(essais.unites[u].map((x) => x.effet)).map(([g]) => ligneEssai(u, g, essais, unites, [imageGear(G.gears[g]), NOM_GEAR(G.gears[g])], etoile));
const unitesDe = (g, essais, unites, etoile) => classer(essais.unites.map((l) => l[g].effet)).map(([u]) => ligneEssai(u, g, essais, unites, [portrait(G.noms[u]), G.noms[u]], etoile));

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
  return [retourFiche(),
    el("div", { class: "tete-unite" }, portrait(nom, ""), el("div", {}, el("h1", {}, nom), etiquetteRole(u.role), el("span", { class: "tag" }, "Coût " + u.cout), el("span", { class: "tag" }, u.portee), tagsDe(u), el("div", {}, el("a", { href: D.fiches[nom] }, "Ses capacités dans le jeu"), " · ", el("a", { href: "#labo/pourquoi/" + encodeURIComponent(nom) }, "Pourquoi elle gagne ou perd")))),
    el("div", { class: "tuiles" }, tuile(pourcent(u.victoires, 1), "de victoires", `± ${virgule(u.marge * 100)}, ${rang}ᵉ sur 24`, `Victoires\nQuand elle est dans le deck et pas en face, ${cas(u.n)}`), tuile(pourcent(u.pose_si_proposee), "posée quand Kregg la voit", `améliorée : ${pourcent(u.ameliore_si_proposee)}`),
      tuile(virgule(u.inflige), "dégâts par combat", `${pourcent(u.part_degats)} de l'équipe`), tuile(virgule(u.recu), "dégâts reçus", `soins donnés : ${virgule(u.soigne)}`), tuile(virgule(u.eliminations, 2), "éliminations", "par combat"), tuile(pourcent(u.vivante), "de survie", `sinon, tient ${pourcent(u.tient)} du combat`)),
    colonnes(bloc("Où Kregg la pose", "Son côté du plateau, toutes cartes mélangées : la première ligne est en haut.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode, (v) => { mode = v; dessiner(); }, "Quoi montrer")), zone, legende),
      bloc("Ses améliorations", "À gauche, à la fin du match, la part des fois où l'unité l'a. L'écart compare la première amélioration choisie aux deux autres, à la même manche.",
        [1, 2, 3].map((t) => el("div", { class: "ligne-barre", "data-aide": `T${t}\n${D.textes[nom][t - 1]}\n${cas(u.tiers_n[t - 1])} en premier` }, el("span", {}, imageTier(nom, t), ` T${t} · ${pourcent(u.tiers[t - 1])}`), barreEcart(u.tiers_effet[t - 1], 0.12), el("span", {}, points(u.tiers_effet[t - 1])))),
        u.paires_effet.every((v) => v === null) ? null : el("h3", { style: "margin-top:14px" }, "Quand elle en a deux"), u.paires_effet.every((v) => v === null) ? null : paires.map((p, i) => ligneEcart(p, u.paires_effet[i], 0.12, `${p}\n${cas(u.paires_n[i])}`))),
      bloc("Manche par manche", "La part des matchs où elle est sur le plateau, quand elle est dans le deck.", manches.map((m, i) => el("div", { class: "ligne-barre", "data-aide": `Manche ${m}\nPosée à cette manche : ${pourcent(u.arrivee[i])} des fois\n${pourcent(u.gagne_par_manche[i], 1)} de combats gagnés avec elle` }, "Manche " + m, barre(u.presence[i]), el("span", {}, pourcent(u.presence[i]))))),
      bloc("Ses Gears", "Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? Clique sur un Gear pour le détail.", gearsDe(moi, essais, unites)),
      bloc("Avec qui la jouer", "En haut ses meilleures partenaires, en bas celles qui la gênent.", extremes(u.duos, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Avec ${G.noms[i]}\n${pourcent(u.duos_v[i], 1)} de victoires, ${cas(u.duos_n[i])}`)),
      bloc("Contre qui la jouer", "En haut ses proies, en bas ses pires adversaires.", extremes(u.duels, 5, (i) => lienUnite(G.noms[i]), 0.05, (i) => `Contre ${G.noms[i]}\n${pourcent(u.duels_v[i], 1)} de victoires, ${cas(u.duels_n[i])}`)),
      bloc("Pourquoi Kregg la pose", "On lui cache une unité adverse : a-t-il encore envie de poser la sienne ? +50 % = cette ennemie augmente son envie de moitié.", raisons.length ? [...raisons.slice(0, 5), ...raisons.slice(-3)].map(([i, v]) => el("div", { class: "ligne-barre" }, lienUnite(G.noms[i]), barreEcart(v, 0.8), el("span", {}, (v >= 0 ? "+" : "−") + Math.round(Math.abs(v) * 100) + " %"))) : el("p", { class: "aide" }, "Pas assez de cas notés."),
        el("p", { class: "aide" }, peur !== null && peur !== undefined ? `En face, cette unité change les chances que Kregg s'annonce de ${points(peur)} points. Dans son équipe, de ${points(confort)} points.` : "")),
      bloc("Sur quelles cartes", "Par rapport à sa valeur moyenne.", extremes(u.cartes.map((v) => (v === null ? null : v - u.victoires)), 6, (i) => el("a", { href: "#cartes/" + encodeURIComponent(cartes[i].nom) }, cartes[i].nom), 0.1, (i) => `${cartes[i].nom}\n${pourcent(u.cartes[i], 1)} de victoires, ${cas(u.cartes_n[i])}`)))];
};

PAGES.gear = async (cle) => {
  const [gears, cartes, unites, essais] = await Promise.all([charger("gears.json"), charger("cartes.json"), charger("unites.json"), charger("essais-gears.json")]);
  const g = gears.find((x) => x.cle === cle);
  if (!g) return PAGES.unites();
  const moi = G.gears.indexOf(cle), rang = [...gears].sort((a, b) => b.victoires - a.victoires).indexOf(g) + 1;
  const extremes = (valeurs, k, tete, max, aide) => { const l = classer(valeurs), ligne = ([i, v]) => ligneEcart(tete(i), v, max, aide?.(i)); return l.length <= 2 * k ? l.map(ligne) : [l.slice(0, k).map(ligne), el("hr", { class: "trait-bloc" }), l.slice(-k).map(ligne)]; };
  let mode = "cases";
  const zone = el("div"), legende = el("div"), dessiner = () => {
    const m = Math.max(...g.cases);
    zone.replaceChildren(demiPlateau({ couleur: (n) => (mode === "cases" ? intensite(g.cases[n] / m) : teinte(g.cases_effet[n], 0.1)), texte: (n) => (mode === "cases" ? (g.cases[n] >= 0.015 ? Math.round(g.cases[n] * 100) : "") : g.cases_effet[n] === null ? "" : points(g.cases_effet[n], 0)), aide: (n) => `Son porteur y est ${pourcent(g.cases[n], 1)} des fois\nEffet : ${points(g.cases_effet[n])} points` }));
    legende.replaceChildren(mode === "cases" ? echelleQuantite("rarement", "souvent") : echelle(0.1));
  };
  dessiner();
  return [retourFiche(),
    el("div", { class: "tete-unite" }, imageGear(cle, ""), el("div", {}, el("h1", {}, NOM_GEAR(cle)), el("p", {}, D.effets_gears[cle]))),
    el("div", { class: "tuiles" }, tuile(pourcent(g.victoires, 1), "de victoires", `± ${virgule(g.marge * 100)}, ${rang}ᵉ sur 11`, `Victoires\nQuand il est dans le deck et pas en face, ${cas(g.n)}`), tuile(pourcent(g.usage, 1), "d'usage", "de tous les Gears portés"),
      tuile(pourcent(g.posee), "posé dans le match", "quand il est dans le deck"), tuile(virgule(g.inflige), "dégâts par combat", "infligés par son porteur"), tuile(virgule(g.recu), "dégâts reçus", "par son porteur"), tuile(pourcent(g.vivante), "de survie", "de son porteur")),
    colonnes(bloc("Sur qui le mettre", "Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? Clique sur une unité pour le détail.",
        unitesDe(moi, essais, unites)),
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
  if (u < 0 || g < 0) return PAGES.unites();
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
  return [el("p", {}, el("a", { href: "#gear/" + cle }, NOM_GEAR(cle)), " · ", el("a", { href: "#unite/" + encodeURIComponent(nom) }, nom), " · ", el("a", { href: "#unites/couples" }, "Toutes les unités et tous les Gears")),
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
