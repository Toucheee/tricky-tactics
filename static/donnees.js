// Les statistiques : la navigation, le résumé, les départs, les cartes et la base.
// L'adresse après # dit quelle page montrer : #unites, #unite/Hunter, #matchs/12...
// Deux parties du site s'en servent : « Données » (/donnees) et « Kregg » (/ia).
const D = JSON.parse(document.getElementById("donnees").textContent);
const fichiers = {}, PAGES = {};
const CHEZ_KREGG = ["matchs", "pensees", "patchs", "progres"];                                  // le reste est dans « Données »
const DANS_LE_MENU = { unite: "unites", gear: "unites", essai: "unites", base: "accueil" };   // quel onglet allumer pour les autres pages
// Les anciennes adresses mènent toujours au bon endroit.
const ANCIENNES = { gears: () => { ensemble.quoi = "gears"; return "unites/classement"; }, combos: (vue) => "unites/" + ({ gears: "couples", trios: "trios", duels: "duels" }[vue] ?? "duos"), departs: () => "decks/departs", evolution: () => "progres" };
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
  let adresse = decodeURIComponent(location.hash.slice(1));
  const [vieille, ...suite] = adresse.split("/");
  if (ANCIENNES[vieille]) { adresse = ANCIENNES[vieille](...suite); history.replaceState(null, "", "#" + adresse); }
  const [page, ...reste] = adresse.split("/"), nom = PAGES[page] ? page : D.partie === "kregg" ? "matchs" : "accueil", boite = document.getElementById("donnees-page");
  // Une page de l'autre partie du site : on y va.
  const partie = CHEZ_KREGG.includes(nom) ? "kregg" : "donnees";
  if (partie !== D.partie) { location.replace(D.adresses[partie] + location.hash); return; }
  const onglet = DANS_LE_MENU[nom] ?? nom;
  document.querySelectorAll(".sous-menu [data-page]").forEach((a) => { a.classList.toggle("ici", a.dataset.page === onglet); if (a.dataset.page === onglet) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  document.querySelector(".sous-menu .ici")?.scrollIntoView({ block: "nearest", inline: "center" });
  document.title = `${{ unite: reste[0], gear: NOM_GEAR(reste[0]), essai: `${NOM_GEAR(reste[1])} sur ${reste[0]}` }[nom] ?? document.querySelector(`.sous-menu [data-page="${onglet}"]`)?.textContent ?? "Données"} - Tricky Tactics`;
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

// Du vert (les meilleures) au rouge (les plus faibles), en passant par le bleu.
const RANGS = [["S", 0.07, degrade(1)], ["A", 0.025, degrade(0.7)], ["B", -0.025, degrade(0.35)], ["C", -0.07, degrade(-0.55)], ["D", -9, degrade(-1)]];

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
  if (duos[0]?.bonus > 0) ajouter("#unites/duos", duos[0].unites.map((i) => portrait(G.noms[i])), `${duos[0].unites.map((i) => G.noms[i]).join(" et ")} s'entendent le mieux : ${points(duos[0].bonus)} points de plus que prévu.`);
  if (duos[duos.length - 1]?.bonus < 0) { const d = duos[duos.length - 1]; ajouter("#unites/duos", d.unites.map((i) => portrait(G.noms[i])), `${d.unites.map((i) => G.noms[i]).join(" et ")} se gênent : ${points(d.bonus)} points.`); }
  const duel = unites.flatMap((u, i) => u.duels.map((v, j) => [v, i, j, u.duels_n[j]])).filter(([v, i, j, n]) => i !== j && v !== null && v > 2 * erreurType(0.5, n)).sort((a, b) => b[0] - a[0])[0];
  if (duel) ajouter("#unites/duels", [portrait(G.noms[duel[1]]), portrait(G.noms[duel[2]])], `${G.noms[duel[1]]} est le meilleur remède contre ${G.noms[duel[2]]} : ${points(duel[0])} points.`);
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
  return [titre("Résumé", `Tout vient de ${nombre(G.matchs)} matchs que Kregg a joués contre lui-même, d'instinct : 24 unités, 11 Gears et 23 cartes, tirés au hasard à chaque match. Ce sont ses chiffres, pas ceux des vrais joueurs.`),
    el("h2", {}, "À retenir"), aRetenir(unites, gears, cartes, combos, pensees),
    colonnes(bloc("Combien de manches dure un match ?", null, G.longueur.map((v, i) => (v ? el("div", { class: "ligne-barre" }, `${i + 1} manche${i ? "s" : ""}`, barre(v), el("span", {}, pourcent(v))) : null))),
      bloc("Agir en premier, ça compte ?", "Au même instant, un camp agit avant l'autre. Il est tiré au sort à chaque combat.",
        el("div", { class: "tuiles" }, tuile(pourcent(G.premier, 1), "de combats gagnés", "par celui qui agit en premier"), tuile(pourcent(G.premier_change, 1), "des combats", "auraient tourné autrement si l'autre avait commencé")))),
    el("h2", {}, "D'où viennent ces chiffres"),
    el("div", { class: "tuiles" }, tuile(nombre(G.matchs), "matchs analysés"), tuile(nombre(G.manches), "combats", `${virgule(G.duree)} s en moyenne`), tuile(nombre(G.poses), "unités suivies", "une ligne par unité et par combat"),
      tuile(nombre(G.coups), "décisions notées", "avec ce qu'il a écarté"), tuile((G.faite_le ?? "").replace(/^le /, "").split(" à ")[0], "dernière mise à jour", `Kregg version ${G.version}`)),
    el("p", {}, el("a", { href: "#base" }, "Voir la base de données et ses contrôles"))];
};

// --- Départs : les deux unités posées dès le début, dans « Decks » --------------------------------------------------

async function pageDeparts() {
  const { unites, paires } = await charger("departs.json"), noms = G.noms, zone = el("div"), choisi = { but: "match", avec: "" };
  const TITRES = { match: "Matchs gagnés", manche1: "Manche 1 gagnée" };
  const colonne = (cle) => ({ titre: TITRES[cle], n: true, valeur: (d) => d[cle], case: (d) => pourcent(d[cle], 1) });
  const table = (l, sens, max) => tableau([{ titre: "Départ", classe: "paire", case: (d) => d.unites.map((i) => lienUnite(noms[i])) }, { ...colonne("match"), titre: "Matchs", aide: "Matchs gagnés" }, { ...colonne("manche1"), titre: "Manche 1", aide: "Manche 1 gagnée" },
    { titre: "Coût", n: true, valeur: (d) => d.cout, case: (d) => d.cout }], l, { tri: choisi.but === "match" ? 1 : 2, sens, max });
  const montrer = () => {
    const l = choisi.avec === "" ? paires : paires.filter((d) => d.unites.includes(+choisi.avec)), max = choisi.avec === "" ? 15 : 8;
    zone.replaceChildren(el("div", { class: "deux-tables" }, bloc("Les meilleurs départs", null, table(l, -1, max)), bloc("Les pires départs", null, table(l, 1, max))),
      bloc("Avec quelle unité commencer ?", "L'écart compare la même unité au départ et gardée pour plus tard, dans un deck tiré au hasard. À droite : mieux vaut commencer avec.",
        tableau([{ titre: "Unité", valeur: (d) => d.nom, case: (d) => lienUnite(d.nom) }, { titre: "Écart sur le match", n: true, valeur: (d) => d.match_ecart, case: (d) => points(d.match_ecart) },
          { titre: "", case: (d) => barreEcart(d.match_ecart, 0.08) }, { titre: "Écart sur la manche 1", n: true, valeur: (d) => d.manche1_ecart, case: (d) => points(d.manche1_ecart) },
          { ...colonne("match"), aide: "Quand elle est au départ" }, { ...colonne("manche1"), aide: "Quand elle est au départ" }], unites.map((u, i) => ({ ...u, nom: noms[i] })), { tri: 1 })));
  };
  montrer();
  return [el("p", { class: "aide" }, `Les deux unités posées dès le début, 7 d'énergie au plus : ${paires.length} paires possibles. D'après ${nombre(G.matchs)} matchs de Kregg contre lui-même, avec des decks et des départs tirés au hasard. Chaque chiffre est à 2,5 points près.`),
    el("div", { class: "filtres" }, choix([["match", "Pour gagner le match"], ["manche1", "Pour gagner la manche 1"]], choisi.but, (v) => { choisi.but = v; montrer(); }, "Classer par"),
      liste([["", "Toutes les unités"], ...noms.map((n, i) => [i, n])], "", (v) => { choisi.avec = v; montrer(); }, "Avec cette unité")), zone];
}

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
