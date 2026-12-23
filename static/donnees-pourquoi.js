// « Pourquoi ? » : Kregg explique un choix avec ce qui change vraiment dans les combats (voir ia/pourquoi.py).
// Une phrase n'est écrite que si l'écart dépasse ce que le hasard peut donner. Sinon, il le dit.
const question = { unite: 0, sujet: "cases", a: null, b: null, cote: "a" };
const SUJETS = {
  cases: ["Où la placer", (i) => `en ${nomCase(i % 5, 4 + Math.floor(i / 5))}`], allies: ["Avec qui", (i) => `avec ${G.noms[i]}`], ennemis: ["Contre qui", (i) => `contre ${G.noms[i]}`],
  gears: ["Quel Gear", (i) => (i ? `avec ${NOM_GEAR(G.gears[i - 1])}` : "sans Gear")], tiers: ["Quelle amélioration", (i) => `avec T${i + 1} en premier`], cartes: ["Sur quelle carte", (i) => `sur ${G.cartes[i]}`],
};
const SENS_LIGNE = ["tout devant", "en deuxième ligne", "en troisième ligne", "tout au fond"];

// L'écart entre deux choix (ou entre un choix et tous les autres), et sa marge d'erreur, mesure par mesure.
function comparerChoix(fiche, sujet, a, b) {
  const s = fiche[sujet], somme = (l) => l.reduce((x, y) => x + y, 0), exclusif = ["cases", "gears", "tiers"].includes(sujet);
  const n = s.n[a], nb = b === null ? Math.max(1, (exclusif ? somme(s.n) : fiche.n) - n) : s.n[b];
  // Une unité fait environ 3 combats par match, et ils se ressemblent : on les compte ensemble, par prudence.
  // Les places, elles, ne sont comptées qu'une fois par match, au moment où l'unité est posée.
  const repete = sujet === "cases" ? 1 : fiche.n / somme(fiche.cases.n);
  const mesures = {};
  POURQUOI.mesures.forEach((nom, k) => {
    const x = s.ecarts[a]?.[k], y = b === null ? 0 : s.ecarts[b]?.[k];
    if (x === null || x === undefined || y === null || y === undefined) return;
    const marge = 1.96 * (fiche.varie[k] ?? 0) * Math.sqrt(repete / Math.max(1, n) + repete / Math.max(1, nb));
    mesures[nom] = { v: x - y, marge, sur: Math.abs(x - y) > marge, moyenne: fiche.moyennes[k] };
  });
  return { n, nb, mesures };
}

// Les faits du jeu qui aident à comprendre : la place, la portée, les capacités. Jamais une cause inventée.
function contexte(u, sujet, a, b) {
  const l = [], ligne = (n) => Math.floor(n / 5), nom = G.noms[u.i];
  if (sujet === "cases") {
    l.push(`${nomCase(a % 5, 4 + ligne(a))} est ${SENS_LIGNE[ligne(a)]}${b === null ? "" : `, ${nomCase(b % 5, 4 + ligne(b))} ${ligne(a) === ligne(b) ? "aussi" : `est ${SENS_LIGNE[ligne(b)]}`}`}. ${nom} : ${u.fiche.portee === "Contact" ? "attaque au contact" : u.fiche.portee.toLowerCase()}.`);
    if (a % 5 === 0 || a % 5 === 4) l.push("C'est une case de bord : moins d'ennemis peuvent l'entourer, mais elle met plus de temps à rejoindre l'autre côté.");
  }
  if (sujet === "allies" || sujet === "ennemis") {
    const c = Object.entries(u.unites[a].capacites).map(([t, ou]) => t + (ou ? ` (${ou})` : ""));
    l.push(`${G.noms[a]} : ${u.unites[a].role.toLowerCase()}, ${u.unites[a].portee.toLowerCase()}${c.length ? `. Ses capacités : ${c.join(", ")}` : ""}.`);
  }
  if (sujet === "gears" && a) l.push(`${NOM_GEAR(G.gears[a - 1])} : ${D.effets_gears[G.gears[a - 1]]}`);
  if (sujet === "tiers") l.push(`T${a + 1} : ${D.textes[nom][a]}`);
  if (sujet === "cartes") { const t = D.plateaux[G.cartes[a]].join(""), n = [...t].filter((x) => "HR".includes(x)).length, e = [...t].filter((x) => x === "E").length; l.push(n + e ? `Cette carte a ${n} obstacle${n > 1 ? "s" : ""} qui cachent la vue et ${e} case${e > 1 ? "s" : ""} d'eau.` : "Cette carte est vide : rien ne cache la vue."); }
  return l;
}

// Ce que Kregg en dit : le verdict, les raisons du combat, puis la suite du match.
function expliquer(u, sujet, a, b) {
  const { n, mesures: m } = comparerChoix(u.p, sujet, a, b), nom = G.noms[u.i], dire = SUJETS[sujet][1], face = b === null ? "les autres choix" : dire(b);
  if (n < 200 || !m.gagne) return { verdict: "Kregg n'a presque jamais essayé : il ne peut rien en dire.", raisons: [], suite: [], m, vide: true };
  const mieux = m.gagne.v > 0, v = Math.abs(m.gagne.v * 100), force = v >= 8 ? "nettement " : v >= 3 ? "" : "un peu ";
  const verdict = m.gagne.sur ? `${nom} gagne ${force}${mieux ? "plus" : "moins"} de combats ${dire(a)} que ${b === null ? "d'habitude" : face} : ${points(m.gagne.v)} points.` : `Pour les combats gagnés, ${dire(a)} ou ${face}, c'est pareil : l'écart (${points(m.gagne.v)}) ne dépasse pas le hasard.`;
  const plus = (x) => (x.v > 0 ? "plus" : "moins"), net = (x, seuil) => x && x.sur && Math.abs(x.v) >= seuil, part = (x) => `${x.v >= 0 ? "+" : "−"}${Math.round(Math.abs(x.v / x.moyenne) * 100)} %`;
  const raisons = [];
  // [ce que ça pèse, est-ce que ça va dans le sens du résultat, la phrase]
  const ajouter = (x, seuil, bon, texte) => { if (net(x, seuil)) raisons.push([Math.abs(x.v / (x.moyenne || 1)), bon === mieux, texte]); };
  ajouter(m.inflige, u.p.moyennes[3] * 0.03, m.inflige?.v > 0, `Elle fait ${plus(m.inflige ?? { v: 0 })} de dégâts : ${virgule(Math.abs(m.inflige?.v ?? 0))} par combat (${part(m.inflige ?? { v: 0, moyenne: 1 })}).`);
  ajouter(m.eliminations, 0.03, m.eliminations?.v > 0, `Elle élimine ${plus(m.eliminations ?? { v: 0 })} d'ennemis (${part(m.eliminations ?? { v: 0, moyenne: 1 })}).`);
  if (net(m.recu, u.p.moyennes[4] * 0.03)) {
    const encaisse = m.recu.v > 0, vit = (m.tient?.v ?? 0) >= 0;
    raisons.push([Math.abs(m.recu.v / m.recu.moyenne), encaisse ? vit === mieux : mieux, encaisse ? `Elle encaisse plus de coups (${part(m.recu)})${vit ? " et tient quand même aussi longtemps : ses alliées sont moins visées." : ", et elle tient moins longtemps."}` : `Elle prend moins de coups (${part(m.recu)})${mieux ? " : elle est mieux protégée." : " : ce sont ses alliées qui les prennent, ou elle arrive trop tard."}`]);
  }
  ajouter(m.vivante, 0.015, m.vivante?.v > 0, `Elle survit ${plus(m.vivante ?? { v: 0 })} souvent : ${points(m.vivante?.v)} points.`);
  if (!net(m.vivante, 0.015)) ajouter(m.tient, 0.015, m.tient?.v > 0, `Elle tient ${m.tient?.v > 0 ? "plus" : "moins"} longtemps : ${points(m.tient?.v)} points de la durée du combat.`);
  if ((u.p.moyennes[8] ?? 0) > 1) ajouter(m.soigne, u.p.moyennes[8] * 0.05, m.soigne?.v > 0, `Elle rend ${plus(m.soigne ?? { v: 0 })} de PV (${part(m.soigne ?? { v: 0, moyenne: 1 })}).`);
  if (net(m.duree, 0.4)) raisons.push([Math.abs(m.duree.v / m.duree.moyenne), null, `Les combats durent ${virgule(Math.abs(m.duree.v))} s de ${m.duree.v > 0 ? "plus" : "moins"}.`]);
  raisons.sort((x, y) => (y[1] === true) - (x[1] === true) || y[0] - x[0]);
  const suite = [], s = m.suite, g = m.match;
  if (s && g) {
    if (s.sur && Math.abs(s.v) >= 0.01) suite.push(`Aux manches suivantes, ses combats sont ${s.v > 0 ? "mieux" : "moins bien"} gagnés : ${points(s.v)} points.${m.gagne.sur && (s.v > 0) !== mieux ? (mieux ? " Le gain est donc immédiat, mais il se paie ensuite." : " C'est donc un choix qui coûte tout de suite et rapporte plus tard.") : ""}`);
    else suite.push(`Aux manches suivantes, ça ne change presque rien${m.gagne.sur ? " : l'effet est surtout immédiat" : ""}.`);
    suite.push(g.sur && Math.abs(g.v) >= 0.01 ? `Sur le match entier : ${points(g.v)} points de victoires.` : "Sur le match entier, pas d'écart sûr.");
  }
  return { verdict, raisons, suite, m };
}

let POURQUOI = null;

async function pagePourquoi(nomUnite, sujetVoulu, aVoulu, bVoulu) {
  const [p, unites] = await Promise.all([charger("pourquoi.json"), charger("unites.json")]);
  POURQUOI = p;
  const q = question;
  if (nomUnite && G.noms.includes(nomUnite)) { q.unite = G.noms.indexOf(nomUnite); q.a = q.b = null; }
  if (SUJETS[sujetVoulu]) { q.sujet = sujetVoulu; q.a = aVoulu ? +aVoulu : null; q.b = bVoulu ? +bVoulu : null; }
  const zone = el("div");
  const image = (i, classe = "") => ({ cases: () => el("b", { class: "case-choisie" }, nomCase(i % 5, 4 + Math.floor(i / 5))), allies: () => portrait(G.noms[i], classe), ennemis: () => portrait(G.noms[i], classe), gears: () => (i ? imageGear(G.gears[i - 1], classe) : vide("0")), tiers: () => imageTier(G.noms[q.unite], i + 1, classe), cartes: () => el("b", { class: "nom-carte" }, G.cartes[i]) })[q.sujet]();

  function dessiner() {
    const u = { i: q.unite, p: p.unites[q.unite], fiche: unites[q.unite], unites }, s = u.p[q.sujet], dire = SUJETS[q.sujet][1];
    const bloquee = (i) => q.sujet === "tiers" && !tiers.de("toi", G.noms[q.unite]).includes(i + 1);      // pas débloquée : elle n'est pas proposée
    const valeur = (i) => (s.n[i] >= 200 && !bloquee(i) ? s.ecarts[i]?.[0] ?? null : null), connus = s.n.map((_, i) => [valeur(i), i]).filter(([v]) => v !== null).sort((x, y) => y[0] - x[0]);
    if (q.a === null || q.a >= s.n.length) q.a = connus[0]?.[1] ?? 0;
    if (q.b !== null && (q.b >= s.n.length || q.b === q.a)) q.b = null;
    history.replaceState(null, "", `#labo/pourquoi/${encodeURIComponent(G.noms[q.unite])}/${q.sujet}/${q.a}${q.b === null ? "" : "/" + q.b}`);
    const max = { cases: 0.1, allies: 0.06, ennemis: 0.08, gears: 0.12, tiers: 0.1, cartes: 0.08 }[q.sujet];
    const choisir = (i) => { if (q.cote === "a") { if (q.b === i) q.b = null; q.a = i; } else q.b = q.a === i ? null : i; dessiner(); };
    const aide = (i) => `${valeur(i) === null ? "Pas assez d'essais" : `${points(valeur(i))} points de combats gagnés`}\n${nombre(s.n[i])} combats`;
    const grille = q.sujet === "cases" ? demiPlateau({ couleur: (n) => teinte(valeur(n), max), texte: (n) => (valeur(n) === null ? "" : points(valeur(n), 0)), aide, clic: choisir, choisies: [q.a, q.b] })
      : el("div", { class: "tuiles-choix" + (q.sujet === "cartes" ? " larges" : "") }, s.n.map((_, i) => ((q.sujet === "allies" && i === q.unite) || (q.sujet === "ennemis" && i === q.unite) || bloquee(i) ? null : el("button", { type: "button", style: valeur(i) === null ? null : peindre(teinte(valeur(i), max)), class: [q.a === i && "choix-a", q.b === i && "choix-b", valeur(i) === null && "inconnu"].filter(Boolean).join(" ") || null, "aria-label": dire(i), "data-aide": `${dire(i)[0].toUpperCase() + dire(i).slice(1)}\n${aide(i)}`, onclick: () => choisir(i) }, image(i), el("small", {}, valeur(i) === null ? "?" : points(valeur(i), 0))))));
    const e = expliquer(u, q.sujet, q.a, q.b), noms = { gagne: "Combats gagnés", match: "Matchs gagnés", suite: "Manches suivantes", inflige: "Dégâts faits", recu: "Dégâts reçus", eliminations: "Éliminations", vivante: "Survie", soigne: "Soins", duree: "Durée" };
    const relatif = new Set(["inflige", "recu", "eliminations", "soigne", "duree"]);
    const fente = (cote, i) => el("button", { type: "button", class: "fente" + (q.cote === cote ? " active" : ""), "data-aide": cote === "a" ? "Ce choix\nClique ici, puis dans la grille" : "Comparé à\nClique ici, puis dans la grille", onclick: () => { q.cote = cote; dessiner(); } }, i === null ? vide("tous") : image(i, ""), el("small", {}, cote === "a" ? "Ce choix" : "comparé à"));
    zone.replaceChildren(
      el("div", { class: "question" }, choisirImage(G.noms.map((n, i) => [i, () => portrait(n, ""), n]), q.unite, (v) => { q.unite = +v; q.a = q.b = null; dessiner(); }, "Unité"), choix(Object.entries(SUJETS).map(([k, v]) => [k, v[0]]), q.sujet, (v) => { q.sujet = v; q.a = q.b = null; q.cote = "a"; dessiner(); }, "Question")),
      el("div", { class: "pourquoi" },
        el("section", { class: "bloc" }, el("div", { class: "fentes" }, fente("a", q.a), el("span", {}, "ou"), fente("b", q.b), q.b === null ? null : el("button", { type: "button", onclick: () => { q.b = null; dessiner(); } }, "Comparer à tous")), grille, echelle(max),
          connus.length ? el("p", { class: "aide" }, `Le mieux : ${dire(connus[0][1])}. Le moins bien : ${dire(connus[connus.length - 1][1])}.`) : null),
        el("section", { class: "bloc parole" }, el("h2", {}, portrait(G.noms[q.unite]), " ", image(q.a)), el("p", { class: "verdict" }, e.verdict),
          e.vide ? null : [el("h3", {}, "Pendant le combat"), e.raisons.length ? el("ul", {}, e.raisons.map(([, sens, texte]) => el("li", { class: sens === true ? "pour" : sens === false ? "malgre" : null }, sens === false ? "Malgré ça : " + texte[0].toLowerCase() + texte.slice(1) : texte))) : el("p", {}, e.m.gagne.sur ? "Je ne vois pas pourquoi dans les chiffres de cette unité : l'effet passe sans doute par le reste de l'équipe." : "Rien ne change nettement."),
            el("h3", {}, "Sur le long terme"), el("ul", {}, e.suite.map((t) => el("li", {}, t)))],
          el("h3", {}, "À savoir"), el("ul", {}, contexte(u, q.sujet, q.a, q.b).map((t) => el("li", {}, t))),
          e.vide ? null : el("details", {}, el("summary", {}, "Les chiffres"), Object.entries(noms).filter(([k]) => e.m[k]).map(([k, nom]) => { const x = e.m[k], v = relatif.has(k) ? x.v / (x.moyenne || 1) : x.v; return el("div", { class: "ligne-barre", "data-aide": `${nom}\nMarge : ± ${virgule((x.marge / (relatif.has(k) ? x.moyenne || 1 : 1)) * 100)}${x.sur ? "" : "\nPas assez net pour conclure"}` }, el("span", { class: x.sur ? null : "pas-sur" }, nom), barreEcart(v, 0.25), el("span", {}, (v >= 0 ? "+" : "−") + virgule(Math.abs(v) * 100) + (relatif.has(k) ? " %" : ""))); })))));
  }
  dessiner();
  return [el("p", { class: "aide" }, "Choisis une unité et une question, puis une image de la grille. Kregg compare ses combats avec et sans ce choix, à la même manche et avec autant d'unités et d'améliorations. Il dit ce qui change, pas toujours la vraie cause."), zone];
}
