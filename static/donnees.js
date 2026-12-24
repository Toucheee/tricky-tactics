// Les pages « Données » : la navigation, l'accueil, les duos, les cartes, l'évolution et la base.
// L'adresse après # dit quelle page montrer : #unites, #unite/Hunter, #matchs/12...
const D = JSON.parse(document.getElementById("donnees").textContent);
const fichiers = {}, PAGES = {};
const MENU = [["accueil", "Vue d'ensemble"], ["unites", "Unités"], ["gears", "Gears"], ["departs", "Départs"], ["combos", "Combos et duels"], ["decks", "Decks"], ["cartes", "Cartes"], ["labo", "Laboratoire"],
  ["pensees", "Ses pensées"], ["matchs", "Matchs commentés"], ["evolution", "Évolution"], ["base", "La base"]];
const ROLES = { Tank: 0, Combattant: 1, Soutien: 2, "Contrôle": 3, Tireur: 4 };
const NOM_GEAR = (cle) => D.gears[cle]?.nom ?? cle;

// Chaque fichier n'est téléchargé qu'une fois. « G » (general.json) est toujours chargé.
let G;
const charger = (nom) => (fichiers[nom] ??= fetch(D.dossier + nom + "?v=" + D.version).then((r) => { if (!r.ok) throw new Error(nom); return r.json(); }));

function portrait(nom, classe = "visage-u") {
  const adresse = D.images[nom];
  return adresse ? el("img", { class: classe, src: adresse, alt: "" }) : el("span", { class: classe + " sans-image", "aria-hidden": "true" }, nom.split(" ").map((m) => m[0]).join(""));
}
const imageGear = (cle, classe = "visage-u") => (D.gears[cle]?.image ? el("img", { class: classe, src: D.gears[cle].image, alt: "" }) : el("span", { class: classe }));
const imageTier = (nom, t, classe = "visage-u") => (D.tiers[nom]?.[t - 1] ? el("img", { class: classe, src: D.tiers[nom][t - 1], alt: "" }) : el("b", {}, "T" + t));
const lienGear = (cle) => el("a", { class: "unite-lien", href: "#gear/" + cle }, imageGear(cle), NOM_GEAR(cle));
const lienUnite = (nom, ...suite) => el("a", { class: "unite-lien", href: "#unite/" + encodeURIComponent(nom) }, portrait(nom), nom, ...suite);
const titre = (texte, aide) => [el("h1", {}, texte), el("p", { class: "aide" }, aide)];
const bloc = (nom, aide, ...enfants) => el("section", { class: "bloc" }, el("h2", {}, nom), aide ? el("p", { class: "aide" }, aide) : null, ...enfants);
const colonnes = (...x) => el("div", { class: "colonnes" }, ...x);
const cas = (n) => `sur ${nombre(n)} cas`;
const erreurType = (p, n) => 1.96 * Math.sqrt(Math.max(p * (1 - p), 0.0025) / Math.max(n, 1));
const etiquetteRole = (role) => el("span", { class: "tag role", style: "--c:" + COULEURS[ROLES[role]] }, role);
const ligneEcart = (tete, v, max, aide) => el("div", { class: "ligne-barre", "data-aide": aide }, tete, barreEcart(v, max), el("span", {}, points(v)));
// Les plus forts et les plus faibles d'une liste d'écarts : [indice, valeur].
const classer = (valeurs) => valeurs.map((v, i) => [i, v]).filter(([, v]) => v !== null && v !== undefined).sort((a, b) => b[1] - a[1]);

async function afficher() {
  const [page, ...reste] = decodeURIComponent(location.hash.slice(1) || "accueil").split("/");
  const nom = PAGES[page] ? page : "accueil", boite = document.getElementById("donnees-page");
  const onglet = { unite: "unites", gear: "gears", essai: "gears" }[nom] ?? nom;
  document.getElementById("menu-donnees").replaceChildren(...MENU.map(([cle, texte]) => el("a", { href: "#" + cle, class: cle === onglet ? "ici" : null, "aria-current": cle === onglet ? "page" : null }, texte)));
  document.querySelector("#menu-donnees .ici")?.scrollIntoView({ block: "nearest", inline: "center" });
  const demande = (afficher.numero = (afficher.numero || 0) + 1);
  try {
    G ??= await charger("general.json");
    const contenu = await PAGES[nom](...reste);
    if (demande !== afficher.numero || contenu === null) return;
    boite.replaceChildren(...[contenu].flat(9).filter(Boolean));
    boite.dataset.page = nom;
    if (!reste.length || nom === "unite" || nom === "gear" || nom === "essai") scrollTo(0, 0);
  } catch (e) {
    console.error(e);
    boite.replaceChildren(el("p", { class: "erreur" }, "Ces données n'ont pas pu être chargées. Recharge la page."));
  }
}

// --- Vue d'ensemble -----------------------------------------------------------------------------

// Du bleu clair (les meilleures) au rouge (les plus faibles), avec un gris au milieu.
const RANGS = [["S", 0.07, BLEUS[3]], ["A", 0.025, BLEUS[2]], ["B", -0.025, "#a3adbb"], ["C", -0.07, ROUGES[3]], ["D", -9, ROUGES[2]]];

function classement(unites) {
  const rangs = RANGS.map(([nom, seuil, c], i) => [nom, c, unites.filter((u) => u.victoires - 0.5 >= seuil && (i === 0 || u.victoires - 0.5 < RANGS[i - 1][1])).sort((a, b) => b.victoires - a.victoires)]);
  return el("div", { class: "rangs" }, rangs.map(([nom, c, us]) => el("div", { class: "rang" }, el("b", { style: "--c:" + c }, nom), el("div", {}, us.map((u) =>
    el("a", { class: "carte-u", href: "#unite/" + encodeURIComponent(u.nom), "data-aide": `${u.nom}\n${pourcent(u.victoires, 1)} de victoires (± ${virgule(u.marge * 100)}), ${cas(u.n)}` }, portrait(u.nom, ""), el("span", {}, u.nom), el("small", {}, pourcent(u.victoires))))))));
}

// Des phrases tirées des chiffres, seulement quand l'écart dépasse la marge d'erreur.
function aRetenir(unites, gears, cartes, combos, pensees) {
  const l = [], ajouter = (lien, images, texte) => l.push(el(lien ? "a" : "div", lien ? { href: lien } : {}, images.length ? el("span", { class: "images" }, images) : null, el("span", {}, texte)));
  const tri = [...unites].sort((a, b) => b.victoires - a.victoires), pire = tri[tri.length - 1];
  ajouter("#unite/" + encodeURIComponent(tri[0].nom), [portrait(tri[0].nom)], `${tri[0].nom} est la meilleure carte à avoir : ${pourcent(tri[0].victoires)} de victoires avec elle dans le deck.`);
  ajouter("#unite/" + encodeURIComponent(pire.nom), [portrait(pire.nom)], `${pire.nom} est la plus faible entre les mains de Kregg : ${pourcent(pire.victoires)} de victoires.`);
  const sur = (d) => Math.abs(d.bonus ?? 0) > 2 * erreurType(0.5, d.n);
  const duos = combos.duos.filter(sur).sort((a, b) => b.bonus - a.bonus);
  if (duos[0]?.bonus > 0) ajouter("#combos", duos[0].unites.map((i) => portrait(G.noms[i])), `${duos[0].unites.map((i) => G.noms[i]).join(" et ")} s'entendent le mieux : ${points(duos[0].bonus)} points de plus que prévu.`);
  if (duos[duos.length - 1]?.bonus < 0) { const d = duos[duos.length - 1]; ajouter("#combos", d.unites.map((i) => portrait(G.noms[i])), `${d.unites.map((i) => G.noms[i]).join(" et ")} se gênent : ${points(d.bonus)} points.`); }
  const duel = unites.flatMap((u, i) => u.duels.map((v, j) => [v, i, j, u.duels_n[j]])).filter(([v, i, j, n]) => i !== j && v !== null && v > 2 * erreurType(0.5, n)).sort((a, b) => b[0] - a[0])[0];
  if (duel) ajouter("#combos/duels", [portrait(G.noms[duel[1]]), portrait(G.noms[duel[2]])], `${G.noms[duel[1]]} est le meilleur remède contre ${G.noms[duel[2]]} : ${points(duel[0])} points.`);
  const g = [...gears].sort((a, b) => b.victoires - a.victoires)[0];
  ajouter("#gear/" + g.cle, [imageGear(g.cle)], `${NOM_GEAR(g.cle)} est le Gear qui rapporte le plus : ${pourcent(g.victoires, 1)} de victoires.`);
  const e = unites.flatMap((u) => u.tiers_effet.map((v, t) => [v, u.nom, t + 1, u.tiers_n[t]])).filter(([v, , , n]) => v !== null && n > 300).sort((a, b) => b[0] - a[0])[0];
  if (e) ajouter("#unite/" + encodeURIComponent(e[1]), [portrait(e[1]), imageTier(e[1], e[2])], `Pour ${e[1]}, commence par T${e[2]} : ${points(e[0])} points par rapport à ses autres améliorations.`);
  const longue = [...cartes].sort((a, b) => b.duree - a.duree);
  ajouter("#cartes", [], `Les combats les plus longs sont sur ${longue[0].nom} (${virgule(longue[0].duree)} s), les plus courts sur ${longue[longue.length - 1].nom} (${virgule(longue[longue.length - 1].duree)} s).`);
  ajouter("#pensees", [], `Quand Kregg perd un combat, ${pourcent(pensees.erreurs.sauvables)} du temps, une seule unité posée ailleurs l'aurait fait gagner. Mais il ne pouvait pas voir l'équipe d'en face.`);
  if (pensees.coeurs) ajouter("#pensees", [], `Mener 3 cœurs à 1, c'est gagner le match ${pourcent(pensees.coeurs[2][0])} du temps.`);
  return el("div", { class: "a-retenir" }, l);
}

PAGES.accueil = async () => {
  const [unites, gears, cartes, combos, pensees] = await Promise.all(["unites", "gears", "cartes", "combos", "pensees"].map((n) => charger(n + ".json")));
  return [titre("Données", `Tout vient de ${nombre(G.matchs)} matchs que Kregg a joués contre lui-même : 24 unités, 11 Gears et 23 cartes, tirés au hasard à chaque match. Ce sont ses chiffres, pas ceux des vrais joueurs. C'est son nouveau cerveau « toutes unités » ; dans « Jouer contre Kregg », tu affrontes encore celui de la carte Lineup.`),
    el("div", { class: "tuiles" }, tuile(nombre(G.matchs), "matchs analysés"), tuile(nombre(G.manches), "combats"), tuile(nombre(G.poses), "unités suivées", "une ligne par unité et par combat"),
      tuile(nombre(G.coups), "décisions notées", "avec ce qu'il a écarté"), tuile(virgule(G.duree) + " s", "par combat", "en moyenne"), tuile(nombre(G.entrainement), "matchs d'entraînement", `version ${G.version}`)),
    el("h2", {}, "À retenir"), aRetenir(unites, gears, cartes, combos, pensees),
    el("h2", {}, "Le classement des unités"),
    el("p", { class: "aide" }, "Victoires quand l'unité est dans le deck et pas dans celui d'en face. Les decks sont tirés au hasard : le chiffre dit donc bien ce que l'unité apporte, jouée par Kregg. S : 57 % et plus. A : 52,5 %. B : autour de 50 %. C : moins de 47,5 %. D : moins de 43 %."),
    classement(unites),
    colonnes(bloc("Combien de manches dure un match ?", null, G.longueur.map((v, i) => (v ? el("div", { class: "ligne-barre" }, `${i + 1} manche${i ? "s" : ""}`, barre(v), el("span", {}, pourcent(v))) : null))),
      bloc("Agir en premier, ça compte ?", "Au même instant, un camp agit avant l'autre. Il est tiré au sort à chaque combat.",
        el("div", { class: "tuiles" }, tuile(pourcent(G.premier, 1), "de combats gagnés", "par celui qui agit en premier"), tuile(pourcent(G.premier_change, 1), "des combats", "auraient tourné autrement si l'autre avait commencé"))))];
};

// --- Combos et duels ----------------------------------------------------------------------------

PAGES.combos = async (mode = "duos") => {
  const [unites, combos, essais] = await Promise.all([charger("unites.json"), charger("combos.json"), charger("essais-gears.json")]);
  const noms = G.noms, ordre = [...unites].map((u, i) => [u, i]).sort((a, b) => b[0].victoires - a[0].victoires).map(([, i]) => i), zone = el("div");
  const enTete = (i) => el("a", { href: "#unite/" + encodeURIComponent(noms[i]), "data-aide": noms[i] }, portrait(noms[i], ""));
  const modes = {
    duos: () => {
      const sur = combos.duos.filter((d) => d.bonus !== null), tri = [...sur].sort((a, b) => b.bonus - a.bonus);
      const table = (l) => tableau([{ titre: "Duo", case: (d) => d.unites.map((i) => lienUnite(noms[i], " ")) }, { titre: "Bonus", n: true, valeur: (d) => d.bonus, case: (d) => points(d.bonus) },
        { titre: "Victoires", aide: "La part des matchs gagnés avec ces deux unités dans le deck", n: true, valeur: (d) => d.victoires, case: (d) => pourcent(d.victoires, 1) }, { titre: "Marge", n: true, valeur: (d) => -d.n, case: (d) => "± " + virgule(erreurType(d.victoires, d.n) * 100) }], l, { tri: 1, sens: l[0]?.bonus > 0 ? -1 : 1 });
      return [el("p", { class: "aide" }, "Le bonus d'un duo : ses victoires quand les deux sont dans le deck, moins ce qu'on attendrait en additionnant la valeur de chacune. Bleu : elles s'entraident. Rouge : elles se gênent. Le chiffre est en points ; une case grise vaut presque zéro."),
        el("div", { class: "cote-a-cote" }, el("div", {}, matrice({ titre: "Bonus de chaque duo", lignes: ordre, colonnes: ordre, enTete, max: 0.05, valeur: (i, j) => (i === j ? null : unites[ordre[i]].duos[ordre[j]]),
          aide: (i, j) => (i === j ? noms[ordre[i]] : `${noms[ordre[i]]} et ${noms[ordre[j]]}\nBonus : ${points(unites[ordre[i]].duos[ordre[j]])} points\n${pourcent(unites[ordre[i]].duos_v[ordre[j]], 1)} de victoires, ${cas(unites[ordre[i]].duos_n[ordre[j]])}`) }),
        echelle(0.05)), colonnes(bloc("Les meilleurs duos", null, table(tri.slice(0, 12))), bloc("Les duos à éviter", null, table(tri.slice(-12).reverse()))))];
    },
    duels: () => [el("p", { class: "aide" }, "En ligne, ton unité. En colonne, celle d'en face. Bleu : ton unité fait mieux que prévu contre elle. Rouge : elle souffre."),
      matrice({ titre: "Chaque unité contre chaque unité", lignes: ordre, colonnes: ordre, enTete, max: 0.05, valeur: (i, j) => (i === j ? null : unites[ordre[i]].duels[ordre[j]]),
        aide: (i, j) => (i === j ? noms[ordre[i]] : `${noms[ordre[i]]} contre ${noms[ordre[j]]}\nÉcart : ${points(unites[ordre[i]].duels[ordre[j]])} points\n${pourcent(unites[ordre[i]].duels_v[ordre[j]], 1)} de victoires, ${cas(unites[ordre[i]].duels_n[ordre[j]])}`) }), echelle(0.05)],
    trios: () => {
      const table = (l, s) => tableau([{ titre: "Trio", case: (d) => d.unites.map((i) => lienUnite(noms[i], " ")) }, { titre: "Victoires", n: true, valeur: (d) => d.victoires, case: (d) => pourcent(d.victoires, 1) },
        { titre: "Bonus", aide: "Ce que le trio ajoute, en plus de ses trois duos", n: true, valeur: (d) => d.bonus, case: (d) => points(d.bonus) }, { titre: "Cas", n: true, valeur: (d) => d.n, case: (d) => nombre(d.n) }], l, { tri: 2, sens: s, max: 25 });
      return [el("p", { class: "aide" }, `Parmi ${nombre(combos.trios_total)} trios possibles. Avec autant de trios, les premiers doivent toujours un peu à la chance : leurs bonus sont déjà réduits pour en tenir compte.`),
        colonnes(bloc("Ils se renforcent", null, table(combos.trios.slice(0, 25), -1)), bloc("Ils se gênent", null, table(combos.trios.slice(-20), 1)))];
    },
    gears: () => {
      const cles = G.gears, combosGears = essais.unites.flatMap((l, u) => l.map((x, g) => ({ ...x, u, g }))).sort((a, b) => b.effet - a.effet);
      const table = (l, sens) => tableau([{ titre: "Combo", case: (x) => versEssai(x.u, x.g, portrait(noms[x.u]), imageGear(cles[x.g]), `${NOM_GEAR(cles[x.g])} sur ${noms[x.u]}`) }, { titre: "Effet", aide: "Les combats gagnés en plus, sur 100", n: true, valeur: (x) => x.effet, case: (x) => points(x.effet) },
        { titre: "Sauvés", aide: "Combats perdus sans lui, gagnés avec", n: true, valeur: (x) => x.sauves, case: (x) => pourcent(x.sauves, 1) }, { titre: "Gâchés", aide: "Combats gagnés sans lui, perdus avec", n: true, valeur: (x) => x.gaches, case: (x) => pourcent(x.gaches, 1) }], l, { tri: 1, sens });
      return [el("p", { class: "aide" }, "Le même combat rejoué sans Gear, puis avec : combien de combats gagnés en plus, sur 100 ? " + nombre(essais.essais) + " essais, faits exprès sur toutes les unités. Clique sur une case pour le détail."),
        el("div", { class: "cote-a-cote" }, el("div", {}, matrice({ tout: true, titre: "Chaque Gear sur chaque unité", lignes: ordre, colonnes: cles, enTete: (x) => (typeof x === "number" ? enTete(x) : el("a", { href: "#gear/" + x, "data-aide": NOM_GEAR(x) }, imageGear(x, ""))), max: 0.2, valeur: (i, j) => essais.unites[ordre[i]][j].effet, clic: (i, j) => { location.hash = lienEssai(ordre[i], j); },
          aide: (i, j) => `${NOM_GEAR(cles[j])} sur ${noms[ordre[i]]}\n${aideEssai(essais.unites[ordre[i]][j])}` }), echelle(0.2)), colonnes(bloc("Les meilleurs combos", null, table(combosGears.slice(0, 15), -1)), bloc("Les combos à éviter", null, table(combosGears.slice(-15), 1))))];
    } };
  const montrer = (m) => { history.replaceState(null, "", "#combos/" + m); zone.replaceChildren(...[modes[m]()].flat().filter(Boolean)); };
  mode = modes[mode] ? mode : "duos";
  zone.append(...[modes[mode]()].flat());
  return [titre("Combos et duels", "Quelles unités jouer ensemble, contre qui, et avec quel Gear. Les unités sont rangées de la meilleure à la moins bonne."),
    el("div", { class: "filtres" }, choix([["duos", "Duos"], ["trios", "Trios"], ["duels", "Duels"], ["gears", "Unité et Gear"]], mode, montrer, "Quoi comparer")), zone];
};

// --- Départs : les deux unités posées dès le début --------------------------------------------------

PAGES.departs = async () => {
  const { unites, paires } = await charger("departs.json"), noms = G.noms, zone = el("div"), choisi = { but: "match", avec: "" };
  const TITRES = { match: "Matchs gagnés", manche1: "Manche 1 gagnée" };
  const colonne = (cle) => ({ titre: TITRES[cle], n: true, valeur: (d) => d[cle], case: (d) => pourcent(d[cle], 1) });
  const table = (l, sens, max) => tableau([{ titre: "Départ", classe: "paire", case: (d) => d.unites.map((i) => lienUnite(noms[i])) }, { ...colonne("match"), titre: "Matchs", aide: "Matchs gagnés" }, { ...colonne("manche1"), titre: "Manche 1", aide: "Manche 1 gagnée" },
    { titre: "Coût", n: true, valeur: (d) => d.cout, case: (d) => d.cout }], l, { tri: choisi.but === "match" ? 1 : 2, sens, max });
  const montrer = () => {
    const l = choisi.avec === "" ? paires : paires.filter((d) => d.unites.includes(+choisi.avec)), max = choisi.avec === "" ? 15 : 8;
    zone.replaceChildren(el("div", { class: "deux-tables" }, bloc("Les meilleurs départs", null, table(l, -1, max)), bloc("Les pires départs", null, table(l, 1, max))),
      bloc("Avec quelle unité commencer ?", "L'écart compare la même unité au départ et gardée pour plus tard, dans un deck tiré au hasard. Bleu : mieux vaut commencer avec.",
        tableau([{ titre: "Unité", valeur: (d) => d.nom, case: (d) => lienUnite(d.nom) }, { titre: "Écart sur le match", n: true, valeur: (d) => d.match_ecart, case: (d) => points(d.match_ecart) },
          { titre: "", case: (d) => barreEcart(d.match_ecart, 0.08) }, { titre: "Écart sur la manche 1", n: true, valeur: (d) => d.manche1_ecart, case: (d) => points(d.manche1_ecart) },
          { ...colonne("match"), aide: "Quand elle est au départ" }, { ...colonne("manche1"), aide: "Quand elle est au départ" }], unites.map((u, i) => ({ ...u, nom: noms[i] })), { tri: 1 })));
  };
  montrer();
  return [titre("Départs", `Les deux unités posées dès le début, 7 d'énergie au plus : ${paires.length} paires possibles. D'après ${nombre(G.matchs)} matchs de Kregg contre lui-même, avec des decks et des départs tirés au hasard. Chaque chiffre est à 2,5 points près.`),
    el("div", { class: "filtres" }, choix([["match", "Pour gagner le match"], ["manche1", "Pour gagner la manche 1"]], choisi.but, (v) => { choisi.but = v; montrer(); }, "Classer par"),
      liste([["", "Toutes les unités"], ...noms.map((n, i) => [i, n])], "", (v) => { choisi.avec = v; montrer(); }, "Avec cette unité")), zone];
};

// --- Cartes -------------------------------------------------------------------------------------

PAGES.cartes = async (choisie) => {
  const cartes = await charger("cartes.json"), mode = { v: "cases" };
  const plateau = (c, petit) => { const max = Math.max(...c.cases); return demiPlateau({ carte: c.plateau.join(""), classe: petit ? "petit" : "", couleur: (n) => (mode.v === "cases" ? intensite(c.cases[n] / max) : teinte(c.cases_effet[n], 0.08)),
    texte: (n) => (mode.v === "cases" ? (c.cases[n] >= 0.03 ? Math.round(c.cases[n] * 100) : "") : c.cases_effet[n] === null ? "" : points(c.cases_effet[n], 0)), aide: (n) => `${pourcent(c.cases[n], 1)} de ses unités neuves\nEffet : ${points(c.cases_effet[n])} points` }); };
  const c = cartes.find((x) => x.nom === choisie);
  if (c) {
    const l = classer(c.unites), zone = el("div"), legende = el("div"), dessiner = () => { zone.replaceChildren(plateau(c)); legende.replaceChildren(mode.v === "cases" ? echelleQuantite("rarement", "souvent") : echelle(0.08)); };
    dessiner();
    return [el("p", {}, el("a", { href: "#cartes" }, "Toutes les cartes")), titre(c.nom, `${nombre(c.n)} matchs. Un combat y dure ${virgule(c.duree)} s, un match ${virgule(c.manches)} manches.`),
      colonnes(bloc("Où il pose ses unités", "Son côté du plateau : la première ligne est en haut. Un chiffre = la part de ses unités, ou l'effet de la case en points.", el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode.v, (v) => { mode.v = v; dessiner(); }, "Quoi montrer")), zone, legende),
        bloc("Les unités qui y gagnent", "Par rapport à leur valeur sur les autres cartes.", l.slice(0, 7).map(([i, v]) => ligneEcart(lienUnite(G.noms[i]), v, 0.1))),
        bloc("Les unités qui y perdent", "Par rapport à leur valeur sur les autres cartes.", l.slice(-7).reverse().map(([i, v]) => ligneEcart(lienUnite(G.noms[i]), v, 0.1))))];
  }
  const legende = el("div"), zone = el("div", { class: "cartes" }), dessiner = () => { legende.replaceChildren(mode.v === "cases" ? echelleQuantite("rarement", "souvent") : echelle(0.08)); zone.replaceChildren(...cartes.map((k) => { const l = classer(k.unites); return el("a", { href: "#cartes/" + encodeURIComponent(k.nom), style: "color:inherit;text-decoration:none" }, el("h3", {}, k.nom), plateau(k, true),
    el("p", { class: "aide" }, l.slice(0, 3).map(([i, v]) => el("span", { "data-aide": `${G.noms[i]}\n${points(v)} points sur cette carte` }, portrait(G.noms[i]))), ` ${virgule(k.duree)} s par combat`)); })); };
  dessiner();
  return [titre("Cartes", "Où Kregg place ses unités sur chaque carte, et les trois unités qui y gagnent le plus en valeur. Clique sur une carte pour le détail."),
    el("div", { class: "filtres" }, choix([["cases", "Ses places"], ["effet", "Ce qui gagne"]], mode.v, (v) => { mode.v = v; dessiner(); }, "Quoi montrer")), legende, zone];
};

// --- Évolution ----------------------------------------------------------------------------------

PAGES.evolution = async () => {
  const [e, unites] = await Promise.all([charger("evolution.json"), charger("unites.json")]);
  const tri = unites.map((u, i) => [u.victoires, i]).sort((a, b) => b[0] - a[0]).map(([, i]) => i), choisies = [tri[0], tri[1], tri[2], tri[tri.length - 1]];
  const mesures = { victoires: ["Victoires dans le deck", 0.5], presence: ["Présence à la fin du match"], equipee: ["Porte un Gear"], ligne: ["Place moyenne (1 = devant)"] };
  let mesure = "victoires";
  const X = (v) => (v >= 1e6 ? virgule(v / 1e6) + " M" : nombre(v / 1000) + " k") + " matchs", graphe = el("div"), liste_ = el("div", { class: "filtres" });
  const dessiner = () => {
    graphe.replaceChildren(courbes({ titreX: "Entraînement", titreY: mesures[mesure][0], lireX: X, lireY: (v) => (mesure === "ligne" ? virgule(v) : pourcent(v)), repere: mesures[mesure][1], hauteur: 320,
      series: choisies.map((i, k) => ({ nom: G.noms[i], couleur: COULEURS[k], valeurs: e.map((p) => ({ x: p.matchs, y: p[mesure][i] })) })) }));
    liste_.replaceChildren(...choisies.map((i, k) => el("button", { type: "button", class: "tag role", style: "--c:" + COULEURS[k], onclick: () => { if (choisies.length > 1) { choisies.splice(k, 1); dessiner(); } } }, G.noms[i] + " ×")),
      choisies.length < 5 ? liste([["", "Ajouter une unité…"], ...G.noms.map((n, i) => [i, n]).filter(([i]) => !choisies.includes(i)).sort((a, b) => a[1].localeCompare(b[1]))], "", (v) => { choisies.push(+v); dessiner(); }, "Ajouter une unité") : null);
  };
  dessiner();
  const seule = (nom, aide, cle, lire, reste = {}) => bloc(nom, aide, courbes({ titreX: "Entraînement", titreY: nom, lireX: X, lireY: lire, series: [{ nom, couleur: COULEURS[0], valeurs: e.map((p) => ({ x: p.matchs, y: p[cle] ?? null })) }], hauteur: 210, ...reste }));
  return [titre("Évolution", `Comment son jeu a changé pendant l'entraînement, sur ${e.length} versions. Chacune a rejoué ${nombre(e[0]?.sur ?? 0)} matchs pour ces mesures.`),
    bloc("Ses goûts, unité par unité", "Compare jusqu'à cinq unités. Clique sur un nom pour l'enlever.", el("div", { class: "filtres" }, choix(Object.entries(mesures).map(([k, v]) => [k, v[0]]), mesure, (v) => { mesure = v; dessiner(); }, "Mesure")), liste_, graphe),
    colonnes(seule("Son niveau", "Comme aux échecs : 200 points de plus = environ 76 % de victoires. La première version mesurée vaut 0.", "niveau", (v) => Math.round(v)),
      seule("Ses hésitations", "En bits : 1 = il hésite entre 2 choix, 3 = entre 8. Plus c'est bas, plus il est sûr de lui.", "hesitation", (v) => virgule(v)),
      seule("Sa lucidité", "0 % : ses estimations ne valent pas mieux qu'un pile ou face. 100 % : il devinerait toujours le gagnant, ce qui est impossible sans voir le jeu d'en face.", "confiance", (v) => pourcent(v)),
      seule("Relances par match", "Combien de fois il change ses cartes.", "relances", (v) => virgule(v)),
      seule("Durée d'un combat", "En secondes.", "duree", (v) => virgule(v)), seule("Longueur d'un match", "En manches.", "manches", (v) => virgule(v, 2)))];
};

// --- La base ------------------------------------------------------------------------------------

PAGES.base = async () => {
  const tables = G.tables ?? [];
  return [titre("La base de données", "Tous ces chiffres viennent d'une vraie base SQLite, gardée sur le PC. Elle s'ouvre avec un logiciel gratuit comme DB Browser for SQLite."),
    el("div", { class: "tuiles" }, tuile(nombre(tables.reduce((s, t) => s + t.lignes, 0)), "lignes en tout"), tuile(tables.length, "tables"), tuile(nombre(G.taille_mo ?? 0) + " Mo", "sur le disque", "ia/resultats/kregg.db"), tuile(G.controles?.length ?? 0, "contrôles réussis", G.faite_le)),
    colonnes(bloc("Ce que contient chaque table", null, el("table", { class: "liste schema" }, el("tr", {}, ["Table", "Lignes", "Colonnes"].map((t) => el("th", {}, enTeteAide(t)))), tables.map((t) => el("tr", {}, el("td", {}, t.nom), el("td", { class: "n" }, nombre(t.lignes)), el("td", {}, t.colonnes.join(", "), t.aide ? el("div", { class: "aide" }, t.aide) : null))))),
      bloc("Les contrôles", "Refaits à chaque fabrication. Un seul échec, et la nouvelle base est refusée.", el("ul", {}, (G.controles ?? []).map((c) => el("li", {}, c)))),
      bloc("Des questions à lui poser", "À copier dans l'onglet « Execute SQL » de DB Browser.", [["Les cases préférées de Hunter, et leurs victoires", "select case_, count(*) n, avg(combat_gagne) victoires\nfrom v_poses where unite = 'Hunter' and neuve = 1\ngroup by case_ order by n desc;"],
        ["Ce qui le pousse à poser un Garden Gnome", "select r.element, r.unite, avg(r.effet_envie) effet, count(*) n\nfrom v_raisons r join v_coups c on c.id = r.coup\nwhere c.genre = 'poser' and c.unite = 'Garden Gnome'\ngroup by 1, 2 having n > 20 order by effet desc;"],
        ["Les combats perdus de justesse, sauvables en bougeant une unité", "select j.*, m.duree_ms from joueurs j join manches m using (partie, manche)\nwhere m.gagnant <> j.camp and placements_gagnants > 0\norder by placements_gagnants desc limit 50;"]].map(([t, q]) => [el("h3", {}, t), el("pre", { class: "requete" }, q)])))];
};

addEventListener("hashchange", afficher);
addEventListener("DOMContentLoaded", afficher);
