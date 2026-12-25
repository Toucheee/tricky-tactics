// La page « Unités et Gears » : chacun (classement, tableau, zones), puis ensemble (Gears, duos, trios, duels).
// L'adresse dit quelle vue montrer : #unites/tableau, #unites/couples... Les filtres servent à toutes les vues.
const ensemble = { vue: "classement", mien: false, quoi: "", tag: "", texte: "", gear: "", par: "gear", vedettes: false, choisi: null };
const VUES = [["classement", "Classement"], ["tableau", "Tableau"], ["zones", "Zones"], ["couples", "Unité + Gear"], ["duos", "Duos"], ["trios", "Trios"], ["duels", "Duels"]];
const CHACUN = ["classement", "tableau", "zones"];           // les vues qui montrent aussi les Gears seuls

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

// Le classement des Gears, avec les mêmes rangs que celui des unités.
const classementGears = (gears) => el("div", { class: "rangs" }, RANGS.map(([nom, seuil, c], i) => {
  const l = gears.filter((g) => g.victoires - 0.5 >= seuil && (i === 0 || g.victoires - 0.5 < RANGS[i - 1][1])).sort((a, b) => b.victoires - a.victoires);
  return l.length ? el("div", { class: "rang" }, el("b", { style: "--c:" + c }, nom), el("div", {}, l.map((g) => el("a", { class: "carte-u", href: "#gear/" + g.cle, "data-aide": `${NOM_GEAR(g.cle)}\n${pourcent(g.victoires, 1)} de victoires (± ${virgule(g.marge * 100)}), ${cas(g.n)}` }, imageGear(g.cle, ""), el("span", {}, NOM_GEAR(g.cle)), el("small", {}, pourcent(g.victoires)))))) : null;
}));

function tableauUnites(l, tous, essais) {
  const max = Math.max(...tous.map((u) => Math.abs(u.victoires - 0.5))), meilleur = (valeurs) => classer(valeurs)[0];
  return tableau([{ titre: "Unité", valeur: (u) => u.nom, case: (u) => lienUnite(u.nom) }, { titre: "Rôle", valeur: (u) => u.role, case: (u) => etiquetteRole(u.role), aide: "Un classement du site, pas du jeu" }, { titre: "Coût", n: true, valeur: (u) => u.cout },
      { titre: "Victoires", n: true, valeur: (u) => u.victoires, case: (u) => el("span", { "data-aide": `${u.nom}\n± ${virgule(u.marge * 100)}, ${cas(u.n)}` }, pourcent(u.victoires, 1)), aide: "Quand elle est dans le deck de Kregg et pas en face" }, { titre: "Écart", valeur: (u) => u.victoires, case: (u) => barreEcart(u.victoires - 0.5, max) },
      { titre: "Posée si vue", n: true, valeur: (u) => u.pose_si_proposee, case: (u) => pourcent(u.pose_si_proposee), aide: "Quand Kregg a la carte en main, peut la payer, et n'a pas déjà posé l'unité" },
      { titre: "Améliorée si vue", n: true, valeur: (u) => u.ameliore_si_proposee, case: (u) => pourcent(u.ameliore_si_proposee), aide: "Quand l'unité est déjà posée et que sa carte revient" },
      { titre: "Dégâts", n: true, valeur: (u) => u.part_degats, case: (u) => pourcent(u.part_degats), aide: "Sa part des dégâts de l'équipe" }, { titre: "Par énergie", n: true, valeur: (u) => u.degats_par_energie, case: (u) => virgule(u.degats_par_energie), aide: "Dégâts par combat et par énergie dépensée sur elle" },
      { titre: "Survie", n: true, valeur: (u) => u.vivante, case: (u) => pourcent(u.vivante), aide: "Part des combats qu'elle finit en vie" }, { titre: "Ligne", n: true, valeur: (u) => u.ligne, case: (u) => virgule(u.ligne), aide: "Place moyenne : 1 = devant, 4 = au fond" },
      { titre: "Mieux avec", case: (u) => { const g = meilleur(essais.unites[G.noms.indexOf(u.nom)].map((x) => x.effet)), t = meilleur(u.tiers_effet), d = meilleur(u.duos.map((v, i) => (G.noms[i] === u.nom ? null : v))); return [t ? el("span", { "data-aide": `T${t[0] + 1} en premier\n${points(t[1])} points` }, imageTier(u.nom, t[0] + 1)) : null, g ? el("span", { "data-aide": `${NOM_GEAR(G.gears[g[0]])}\n${points(g[1])} points` }, imageGear(G.gears[g[0]])) : null, d ? el("span", { "data-aide": `${G.noms[d[0]]}\n${points(d[1])} points ensemble` }, portrait(G.noms[d[0]])) : null]; }, aide: "Sa meilleure première amélioration, son meilleur Gear et sa meilleure partenaire" }], l, { tri: 3 });
}

function tableauGears(l, tous, essais) {
  const effets = (g) => essais.unites.map((u) => u[G.gears.indexOf(g.cle)].effet), moyen = (g) => effets(g).reduce((a, b) => a + b, 0) / effets(g).length;
  const max = Math.max(...tous.map((g) => Math.abs(g.victoires - 0.5)), 0.02);
  return tableau([{ titre: "Gear", valeur: (g) => NOM_GEAR(g.cle), case: (g) => lienGear(g.cle) },
      { titre: "Victoires", n: true, valeur: (g) => g.victoires, case: (g) => pourcent(g.victoires, 1), aide: "La part des matchs gagnés quand il est dans le deck, et pas dans celui d'en face" }, { titre: "Marge", n: true, valeur: (g) => g.marge, case: (g) => "± " + virgule(g.marge * 100) },
      { titre: "Écart", valeur: (g) => g.victoires, case: (g) => barreEcart(g.victoires - 0.5, max), aide: "La différence avec 50 % de victoires. À droite, du bleu au vert : il fait gagner. À gauche, en rouge : il fait perdre" },
      { titre: "Usage", n: true, valeur: (g) => g.usage, case: (g) => pourcent(g.usage, 1), aide: "Sa part de tous les Gears portés dans les combats" },
      { titre: "Posé", n: true, valeur: (g) => g.posee, case: (g) => pourcent(g.posee), aide: "La part des matchs où il finit sur une unité, quand il est dans le deck" },
      { titre: "Survie", n: true, valeur: (g) => g.vivante, case: (g) => pourcent(g.vivante), aide: "La part des combats que son porteur finit en vie" },
      { titre: "Ligne", n: true, valeur: (g) => g.ligne, case: (g) => virgule(g.ligne), aide: "La place moyenne de son porteur : 1 = tout devant, 4 = au fond" },
      { titre: "Ses porteurs", case: (g) => petitsPortraits(classer(g.porteurs).slice(0, 5), (v) => `${pourcent(v)} des fois`), aide: "À qui Kregg le donne le plus souvent" },
      { titre: "Effet moyen", n: true, valeur: moyen, case: (g) => points(moyen(g)), aide: "Les combats gagnés en plus grâce à lui, sur 100, en moyenne sur les 24 unités" },
      { titre: "Mieux sur", case: (g) => petitsPortraits(classer(effets(g)).slice(0, 4), (v) => `${points(v)} points de combats gagnés`), aide: "Les unités à qui il fait gagner le plus de combats" },
      { titre: "À éviter sur", case: (g) => petitsPortraits(classer(effets(g)).slice(-4).reverse(), (v) => `${points(v)} points de combats gagnés`), aide: "Les unités à qui il apporte le moins, ou qu'il fait perdre" }], l, { tri: 1 });
}

PAGES.unites = async (vue) => {
  const [unites, gears, essais, combos] = await Promise.all(["unites", "gears", "essais-gears", "combos"].map((n) => charger(n + ".json")));
  const f = ensemble, zone = el("div"), barre = el("div", { class: "filtres" });
  if (VUES.some(([v]) => v === vue)) f.vue = vue;
  const contient = (nom) => nom.toLowerCase().includes(f.texte.trim().toLowerCase());
  const garder = (u) => f.quoi !== "gears" && (!f.quoi || f.quoi === "unites" || u.role === f.quoi) && (!f.tag || f.tag in u.capacites || u.comportement.some(([t]) => t === f.tag) || u.portee === f.tag || "Coût " + u.cout === f.tag) && contient(u.nom);
  const garderGear = (g) => ["", "gears"].includes(f.quoi) && !f.tag && contient(NOM_GEAR(g.cle));

  // Chacun : les unités d'abord, les Gears dessous.
  const deux = (l, lg, partieUnites, partieGears) => [l.length ? [lg.length ? el("h2", {}, "Unités") : null, partieUnites()] : null, lg.length ? [l.length ? el("h2", { id: "les-gears" }, "Gears") : null, partieGears()] : null];
  const contenu = {
    classement: (l, lg) => [f.mien ? null : el("p", { class: "aide" }, "Victoires quand la carte est dans le deck de Kregg et pas en face. S : 57 % et plus. A : 52,5 %. B : autour de 50 %. C : moins de 47,5 %. D : moins de 43 %."),
      f.mien ? monClassement(unites, garder) : deux(l, lg, () => classement(l), () => classementGears(lg))],
    tableau: (l, lg) => deux(l, lg, () => tableauUnites(l, unites, essais), () => tableauGears(lg, gears, essais)),
    zones: (l, lg) => zones([l.length ? { points: unites.map((u) => ({ nom: u.nom, image: D.images[u.nom], lien: "unite/" + encodeURIComponent(u.nom), usage: u.usage, ecart: u.combat_ecart, officiel: D.officiel.unites?.[u.nom] })), visible: (p) => l.some((u) => u.nom === p.nom) } : null,
      lg.length ? { quoi: "Gear", points: gears.map((g) => ({ nom: NOM_GEAR(g.cle), image: D.gears[g.cle].image, lien: "gear/" + g.cle, usage: g.usage, ecart: g.combat_ecart, officiel: D.officiel.gears?.[g.cle] })), visible: (p) => lg.some((g) => NOM_GEAR(g.cle) === p.nom) } : null].filter(Boolean)),
  };
  const dessiner = () => {
    const l = unites.filter(garder), lg = CHACUN.includes(f.vue) ? gears.filter(garderGear) : [];
    const rien = !l.length && !lg.length && !(f.vue === "classement" && f.mien);
    zone.replaceChildren(...[rien ? el("p", { class: "aide" }, "Rien ne correspond à ces filtres.") : CHACUN.includes(f.vue) ? contenu[f.vue](l, lg) : ENSEMBLE[f.vue]({ unites, essais, combos, garder })].flat(9).filter(Boolean));
  };

  const tags = [...new Set(unites.flatMap((u) => ["Coût " + u.cout, u.portee, ...Object.keys(u.capacites), ...u.comportement.map(([t]) => t)]))].sort((a, b) => a.localeCompare(b));
  const dessinerBarre = () => {
    const seuls = CHACUN.includes(f.vue);
    if (!seuls && ["unites", "gears"].includes(f.quoi)) f.quoi = "";
    barre.replaceChildren(...[f.vue === "classement" ? choix([["", "Celui de Kregg"], ["1", "Le mien"]], f.mien ? "1" : "", (v) => { f.mien = !!v; dessiner(); }, "Quel classement") : null, liste([...(seuls ? [["", "Unités et Gears"], ["unites", "Toutes les unités"], ["gears", "Tous les Gears"]] : [["", "Toutes les unités"]]), ...G.roles.map((r) => [r, r])], f.quoi, (v) => { f.quoi = v; dessiner(); }, "Quoi montrer"),
      liste([["", "Tous les tags"], ...tags.map((t) => [t, t])], f.tag, (v) => { f.tag = v; dessiner(); }, "Tag"),
      f.vue === "couples" ? liste([["", "Tous les Gears"], ...G.gears.map((g, i) => [i, NOM_GEAR(g)])], f.gear, (v) => { f.gear = v; dessiner(); }, "Gear") : null,
      el("input", { type: "search", placeholder: seuls ? "Filtrer par nom" : "Filtrer par unité", "aria-label": "Filtrer par nom", value: f.texte, oninput: (ev) => { f.texte = ev.target.value; dessiner(); } })].filter(Boolean));
  };
  const montrer = (v) => { f.vue = v; history.replaceState(null, "", "#unites/" + v); dessinerBarre(); dessiner(); };
  montrer(f.vue);
  return [titre("Unités et Gears", "Ce que vaut chaque carte entre les mains de Kregg, et ce qui marche ensemble. Clique sur une image pour sa fiche."),
    el("div", { class: "filtres vues" }, choix(VUES, f.vue, montrer, "Quoi comparer")), barre, zone];
};
