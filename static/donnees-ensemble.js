// Ce qui marche ensemble, dans la page « Unités et Gears » : unité + Gear, duos, trios et duels.
// Chaque vue reçoit les données et garder(unité) : les filtres de la page s'y appliquent aussi.
const COURT = 30;                 // en dessous, on montre toute la liste au lieu des meilleurs et des pires

// Les meilleurs d'un côté, les pires de l'autre. l : trié du meilleur au pire.
function meilleursEtPires(l, valeur, table, noms, combien) {
  if (!l.length) return el("p", { class: "aide" }, "Rien ne correspond à ces filtres.");
  if (l.length <= COURT) return bloc(noms[2], null, table(l, -1));
  const bien = l.filter((x) => valeur(x) > 0).slice(0, combien), mal = l.filter((x) => valeur(x) < 0).slice(-combien).reverse();
  return colonnes(bien.length ? bloc(noms[0], null, table(bien, -1)) : null, mal.length ? bloc(noms[1], null, table(mal, 1)) : null);
}
const enTeteUnite = (i) => el("a", { href: "#unite/" + encodeURIComponent(G.noms[i]), "data-aide": G.noms[i] }, portrait(G.noms[i], ""));
// Les unités, de la meilleure à la moins bonne ; en lignes, seulement celles qui passent les filtres.
function rangees(unites, garder) {
  const colonnes = [...unites].map((u, i) => [u.victoires, i]).sort((a, b) => b[0] - a[0]).map(([, i]) => i);
  return { colonnes, lignes: colonnes.filter((i) => garder(unites[i])) };
}

// Les combos à regarder en premier, avec la raison, ou null. Il y en a toujours au moins un par unité.
const PROCHE = 0.02, A_PART = 0.05;       // 2 et 5 combats gagnés sur 100
function chercherVedettes(essais) {
  const moyennes = G.gears.map((_, g) => essais.unites.reduce((s, l) => s + l[g].effet, 0) / essais.unites.length);
  const raisons = essais.unites.map((l) => {
    const premier = Math.max(...l.map((x) => x.effet));
    return l.map(({ effet }, g) => (effet === premier ? "Son meilleur Gear" : premier - effet <= PROCHE ? "Presque aussi bon que son meilleur Gear" : effet >= A_PART && effet - moyennes[g] >= A_PART ? "Ce Gear marche bien mieux sur elle que sur les autres" : null));
  });
  return (u, g) => raisons[u][g];
}

// Un Gear puis les unités avec qui il va, ou une unité puis ses Gears. unites, gears : ceux qui passent les filtres.
const NET = 0.01;     // un effet compte à partir de 1 combat gagné ou perdu sur 100
function compatibilites(essais, unites, gears, raison) {
  const boite = el("div");
  const dessiner = () => {
    const parGear = ensemble.par === "gear", max = parGear ? 8 : 5;     // 24 unités possibles, mais 11 Gears
    const groupes = (parGear ? gears : unites).map((a) => {
      const l = (parGear ? unites : gears).map((b) => { const [u, g] = parGear ? [b, a] : [a, b]; return { ...essais.unites[u][g], u, g }; }).sort((x, y) => y.effet - x.effet);
      return { a, bien: l.filter((x) => x.effet >= NET).slice(0, max), mal: l.filter((x) => x.effet <= -NET).slice(-max).reverse(), moyenne: l.reduce((s, x) => s + x.effet, 0) / l.length };
    });
    if (parGear) groupes.sort((x, y) => y.moyenne - x.moyenne);     // les unités restent dans l'ordre du tableau de gauche
    // Une image et son effet dessous ; un clic ouvre le détail du combo.
    const puce = (x) => el("a", { href: "#" + lienEssai(x.u, x.g), class: raison(x.u, x.g) ? "vedette" : null, "aria-label": `${NOM_GEAR(G.gears[x.g])} sur ${G.noms[x.u]}, ${points(x.effet)}`, "data-aide": `${NOM_GEAR(G.gears[x.g])} sur ${G.noms[x.u]}\n${aideEssai(x)}` },
      parGear ? portrait(G.noms[x.u], "") : imageGear(G.gears[x.g], ""), el("b", { style: peindre(teinte(x.effet, 0.2)) }, points(x.effet, 0)));
    const puces = (l, titre) => el("td", { "data-titre": titre }, l.length ? el("div", { class: "puces-combo" }, l.map(puce)) : el("span", { class: "aide" }, "aucun"));
    boite.replaceChildren(el("h2", {}, "Qui va avec quoi"),
      el("div", { class: "filtres" }, choix([["gear", "Par Gear"], ["unite", "Par unité"]], ensemble.par, (v) => { ensemble.par = v; dessiner(); }, "Regrouper")),
      el("div", { class: "defile" }, el("table", { class: "liste compatibles" }, el("thead", {}, el("tr", {}, [parGear ? "Gear" : "Unité", "Va bien avec", "À éviter"].map((t) => el("th", {}, t)))),
        el("tbody", {}, groupes.map(({ a, bien, mal }) => el("tr", {}, el("td", {}, parGear ? lienGear(G.gears[a]) : lienUnite(G.noms[a])), puces(bien, "Va bien avec"), puces(mal, "À éviter")))))));
  };
  dessiner();
  return boite;
}

const ENSEMBLE = {
  couples: ({ unites, essais, garder }) => {
    const { lignes } = rangees(unites, garder), gears = G.gears.map((_, g) => g).filter((g) => ensemble.gear === "" || g === +ensemble.gear), cles = gears.map((g) => G.gears[g]);
    if (!lignes.length) return el("p", { class: "aide" }, "Rien ne correspond à ces filtres.");
    const raison = chercherVedettes(essais), panneau = el("section", { class: "bloc" }), page = el("div", { class: "cote-a-cote" }), boutons = [];
    // À droite : qui va avec quoi, ou la liste complète de l'unité (ou du Gear) choisie à gauche.
    const dessiner = () => {
      const c = ensemble.choisi, visible = c && (c.sorte === "unite" ? lignes : gears).includes(c.n), unite = visible && c.sorte === "unite";
      boutons.forEach(({ sorte, n, bouton }) => { const ici = visible && c.sorte === sorte && c.n === n; bouton.setAttribute("aria-pressed", ici); if (sorte === "unite") bouton.closest("tr").classList.toggle("choisie", ici); });
      panneau.classList.toggle("suit", unite);
      panneau.replaceChildren(...(!visible ? [compatibilites(essais, lignes, gears, raison)] : [
        el("div", { class: "tete-choix" }, el("h2", {}, unite ? lienUnite(G.noms[c.n]) : lienGear(G.gears[c.n])), el("button", { type: "button", onclick: () => { ensemble.choisi = null; dessiner(); } }, "← Vue d'ensemble")),
        el("p", { class: "aide" }, unite ? "Ses Gears, du meilleur au pire. Clique sur un Gear pour le détail." : "Ses unités, de la meilleure à la pire. Clique sur une unité pour le détail."),
        ...(unite ? gearsDe : unitesDe)(c.n, essais, unites, raison)]));
    };
    const choisir = (sorte, n) => {
      ensemble.choisi = ensemble.choisi?.sorte === sorte && ensemble.choisi.n === n ? null : { sorte, n };
      dessiner();
      // Sur téléphone, la liste est sous le tableau : on y descend.
      const haut = panneau.getBoundingClientRect().top;
      if (ensemble.choisi && (haut > innerHeight * 0.7 || haut < -50)) panneau.scrollIntoView({ behavior: "smooth" });
    };
    const enTete = (x) => {
      const unite = typeof x === "number", n = unite ? x : G.gears.indexOf(x), nom = unite ? G.noms[x] : NOM_GEAR(x);
      const bouton = el("button", { type: "button", class: "appel", "aria-label": unite ? `${nom} : classer ses Gears` : `${nom} : classer ses unités`, "data-aide": unite ? null : `${nom}\nClique : ses unités, de la meilleure à la pire`, onclick: () => choisir(unite ? "unite" : "gear", n) },
        unite ? portrait(nom, "") : imageGear(x, ""), unite ? el("span", { class: "invite", "aria-hidden": "true" }, `${nom} : ses Gears ›`) : null);
      boutons.push({ sorte: unite ? "unite" : "gear", n, bouton });
      return bouton;
    };
    const table = matrice({ tout: true, titre: "Chaque Gear sur chaque unité", lignes, colonnes: cles, enTete, max: 0.2, valeur: (i, j) => essais.unites[lignes[i]][gears[j]].effet, clic: (i, j) => { location.hash = lienEssai(lignes[i], gears[j]); }, vedette: (i, j) => raison(lignes[i], gears[j]),
      aide: (i, j) => { const r = raison(lignes[i], gears[j]); return `${NOM_GEAR(cles[j])} sur ${G.noms[lignes[i]]}\n${aideEssai(essais.unites[lignes[i]][gears[j]])}${r ? "\n★ " + r : ""}`; } });
    const option = el("button", { type: "button", class: "option-vedettes", "aria-pressed": ensemble.vedettes, "data-aide": "Le meilleur Gear de chaque unité, ceux à 2 points ou moins du meilleur, et ceux qui marchent bien mieux sur elle que sur les autres",
      onclick: () => { ensemble.vedettes = !ensemble.vedettes; option.setAttribute("aria-pressed", ensemble.vedettes); page.classList.toggle("vedettes", ensemble.vedettes); } }, "★ Les plus intéressants");
    page.classList.toggle("vedettes", ensemble.vedettes);
    page.append(el("div", {}, el("div", { class: "filtres" }, option), table, echelle(0.2)), panneau);
    dessiner();
    return [el("p", { class: "aide" }, `Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? ${nombre(essais.essais)} essais, faits exprès sur toutes les unités. Clique sur une case pour le détail, sur une image pour son classement complet.`), page];
  },
  duos: ({ unites, combos, garder }) => {
    const { lignes, colonnes: toutes } = rangees(unites, garder), noms = G.noms;
    const l = combos.duos.filter((d) => d.bonus !== null && d.unites.some((i) => lignes.includes(i))).sort((a, b) => b.bonus - a.bonus);
    const table = (l, sens) => tableau([{ titre: "Duo", case: (d) => d.unites.map((i) => lienUnite(noms[i], " ")) }, { titre: "Bonus", n: true, valeur: (d) => d.bonus, case: (d) => points(d.bonus) },
      { titre: "Victoires", aide: "La part des matchs gagnés avec ces deux unités dans le deck", n: true, valeur: (d) => d.victoires, case: (d) => pourcent(d.victoires, 1) }, { titre: "Marge", n: true, valeur: (d) => -d.n, case: (d) => "± " + virgule(erreurType(d.victoires, d.n) * 100) }], l, { tri: 1, sens });
    return [el("p", { class: "aide" }, "Le bonus d'un duo : ses victoires, moins ce qu'on attendrait en additionnant la valeur de chacune. Du bleu au vert : elles s'entraident. Rouge : elles se gênent. Une case sans chiffre vaut presque zéro."),
      l.length ? el("div", { class: "cote-a-cote" }, el("div", {}, matrice({ titre: "Bonus de chaque duo", lignes, colonnes: toutes, enTete: enTeteUnite, max: 0.05, valeur: (i, j) => (lignes[i] === toutes[j] ? null : unites[lignes[i]].duos[toutes[j]]),
        aide: (i, j) => { const a = lignes[i], b = toutes[j]; return a === b ? noms[a] : `${noms[a]} et ${noms[b]}\nBonus : ${points(unites[a].duos[b])} points\n${pourcent(unites[a].duos_v[b], 1)} de victoires, ${cas(unites[a].duos_n[b])}`; } }), echelle(0.05)),
      meilleursEtPires(l, (d) => d.bonus, table, ["Les meilleurs duos", "Les duos à éviter", "Tous ces duos"], 12)) : el("p", { class: "aide" }, "Rien ne correspond à ces filtres.")];
  },
  trios: ({ unites, combos, garder }) => {
    const l = combos.trios.filter((t) => t.unites.some((i) => garder(unites[i]))).sort((a, b) => b.bonus - a.bonus);
    const table = (l, sens) => tableau([{ titre: "Trio", case: (d) => d.unites.map((i) => lienUnite(G.noms[i], " ")) }, { titre: "Victoires", n: true, valeur: (d) => d.victoires, case: (d) => pourcent(d.victoires, 1) },
      { titre: "Bonus", aide: "Ce que le trio ajoute, en plus de ses trois duos", n: true, valeur: (d) => d.bonus, case: (d) => points(d.bonus) }, { titre: "Cas", n: true, valeur: (d) => d.n, case: (d) => nombre(d.n) }], l, { tri: 2, sens });
    return [el("p", { class: "aide" }, `Les ${combos.trios.length} trios les plus marqués, sur ${nombre(combos.trios_total)} possibles. Avec autant de trios, les premiers doivent toujours un peu à la chance : leurs bonus sont déjà réduits pour en tenir compte.`),
      meilleursEtPires(l, (d) => d.bonus, table, ["Ils se renforcent", "Ils se gênent", "Tous ces trios"], 25)];
  },
  duels: ({ unites, garder }) => {
    const { lignes, colonnes: toutes } = rangees(unites, garder), noms = G.noms;
    const l = lignes.flatMap((a) => toutes.filter((b) => a !== b && unites[a].duels[b] !== null).map((b) => ({ a, b, ecart: unites[a].duels[b], v: unites[a].duels_v[b], n: unites[a].duels_n[b] }))).sort((x, y) => y.ecart - x.ecart);
    const table = (l, sens) => tableau([{ titre: "Duel", case: (d) => [lienUnite(noms[d.a], " "), el("span", { class: "aide contre" }, "contre"), lienUnite(noms[d.b])] }, { titre: "Écart", n: true, valeur: (d) => d.ecart, case: (d) => points(d.ecart) },
      { titre: "Victoires", aide: "La part des matchs gagnés quand l'une est dans le deck, et l'autre en face", n: true, valeur: (d) => d.v, case: (d) => pourcent(d.v, 1) }], l, { tri: 1, sens });
    return [el("p", { class: "aide" }, "En ligne, ton unité. En colonne, celle d'en face. Du bleu au vert : ton unité fait mieux que prévu contre elle. Rouge : elle souffre."),
      l.length ? el("div", { class: "cote-a-cote" }, el("div", {}, matrice({ titre: "Chaque unité contre chaque unité", lignes, colonnes: toutes, enTete: enTeteUnite, max: 0.05, valeur: (i, j) => (lignes[i] === toutes[j] ? null : unites[lignes[i]].duels[toutes[j]]),
        aide: (i, j) => { const a = lignes[i], b = toutes[j]; return a === b ? noms[a] : `${noms[a]} contre ${noms[b]}\nÉcart : ${points(unites[a].duels[b])} points\n${pourcent(unites[a].duels_v[b], 1)} de victoires, ${cas(unites[a].duels_n[b])}`; } }), echelle(0.05)),
      // Sans filtre, « X bat Y » et « Y perd contre X » disent la même chose : la liste des pires n'apporte rien.
      l.length > COURT ? bloc("Les meilleurs remèdes", "Quoi jouer contre qui.", table(l.slice(0, 15), -1)) : bloc("Tous ces duels", null, table(l, -1))) : el("p", { class: "aide" }, "Rien ne correspond à ces filtres.")];
  },
};
