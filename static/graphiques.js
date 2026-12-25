// Les morceaux de graphiques des pages de données. Tout est dessiné ici, sans bibliothèque.
// Couleurs : bleu = mieux que prévu, rouge = moins bien, gris = pareil, jaune = une quantité. Une couleur suit toujours la même chose.
const COULEURS = ["#338ced", "#e76624", "#00a888", "#d28e05", "#9887ef"];

// Jamais de « : » ni de « % » tout seul en début de ligne.
const insecable = (x) => (x instanceof Node ? x : String(x).replace(/ ([:;!?%»])/g, "\u00a0$1").replace(/« /g, "«\u00a0"));

// el("div", { class: "x", onclick: f }, "texte", autre) : fabrique un élément de page.
function el(nom, attributs = {}, ...enfants) {
  const svg = ["svg", "g", "line", "polyline", "circle", "text", "rect", "image", "path"].includes(nom);
  const e = svg ? document.createElementNS("http://www.w3.org/2000/svg", nom) : document.createElement(nom);
  for (const [cle, v] of Object.entries(attributs)) {
    if (v === null || v === undefined || (v === false && !cle.startsWith("aria-"))) continue;
    if (cle.startsWith("on")) e.addEventListener(cle.slice(2), v);
    else e.setAttribute(cle, cle.startsWith("aria-") || v !== true ? insecable(v) : "");
  }
  e.append(...enfants.flat(9).filter((x) => x !== null && x !== undefined && x !== false).map(insecable));
  return e;
}

const nombre = (n) => Math.round(n).toLocaleString("fr-FR");
const virgule = (v, n = 1) => (v === null || v === undefined ? "–" : v.toLocaleString("fr-FR", { minimumFractionDigits: n, maximumFractionDigits: n }));
const pourcent = (v, n = 0) => (v === null || v === undefined ? "–" : virgule(v * 100, n) + " %");
// Un écart en points de pourcentage : +3,2 ou −1,0.
const points = (v, n = 1) => (v === null || v === undefined ? "–" : Math.abs(v * 100) < 0.5 / 10 ** n ? "0" : (v >= 0 ? "+" : "−") + virgule(Math.abs(v * 100), n));

// Un dégradé continu, du complètement nul au super bien : rouge vif, rouge sombre, bleu sombre (pareil), bleu, turquoise, vert vif.
// Chaque étape : [part de l'écart le plus fort, de −1 à 1 ; couleur].
const ETAPES = [[-1, "#ff5b45"], [-0.7, "#d93636"], [-0.4, "#9c2734"], [-0.15, "#5e2a3e"], [0, "#2c3850"], [0.15, "#21508f"], [0.35, "#2478d4"], [0.55, "#1f9fd0"], [0.75, "#1fb796"], [1, "#4ee06a"]];
const GRIS = "#2b313c", JAUNES = ["#4d3f13", "#8a6b18", "#c99a22", "#ffd04a", "#fff3bd"];
const rvb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));

// La couleur d'une part, de −1 à 1 : un mélange des deux étapes qui l'entourent.
function degrade(part) {
  const p = Math.max(-1, Math.min(1, part)), i = Math.max(1, ETAPES.findIndex(([x]) => p <= x));
  const [[x0, c0], [x1, c1]] = [ETAPES[i - 1], ETAPES[i]], k = (p - x0) / (x1 - x0), a = rvb(c0), b = rvb(c1);
  return "#" + a.map((v, n) => Math.round(v + (b[n] - v) * k).toString(16).padStart(2, "0")).join("");
}
const teinte = (v, max) => (v === null || v === undefined ? "transparent" : degrade(v / max));
// La même, jamais sombre : pour une barre fine, qui doit se voir même courte.
const teinteVive = (v, max) => degrade((v < 0 ? -1 : 1) * (0.45 + 0.55 * Math.min(1, Math.abs(v ?? 0) / max)));
// Pour une quantité de 0 à 1 : du gris au jaune clair.
const intensite = (v) => (v < 0.03 ? GRIS : JAUNES[Math.min(4, Math.floor(v * 5))]);
// Le fond d'une case, et une encre qui se lit dessus.
const eclat = (c) => rvb(c).map((v) => ((v / 255 + 0.055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
const peindre = (fond) => `background:${fond};color:${fond[0] === "#" && eclat(fond) > 0.2 ? "#0a0c10" : "#fff"}`;

// --- La bulle d'aide : tout élément avec data-aide l'affiche au survol, au clavier ou au toucher ---
(function () {
  const bulle = document.getElementById("infobulle");
  const cacher = () => { bulle.hidden = true; };
  const montrer = (cible, x, y) => {
    bulle.replaceChildren(...cible.dataset.aide.split("\n").map((ligne, i) => el(i ? "p" : "b", {}, ligne)));
    bulle.hidden = false;
    const r = bulle.getBoundingClientRect();
    bulle.style.left = Math.max(6, Math.min(x + 14, innerWidth - r.width - 6)) + "px";
    bulle.style.top = (y + 18 + r.height > innerHeight ? Math.max(6, y - r.height - 12) : y + 18) + "px";
  };
  document.addEventListener("pointermove", (ev) => { const c = ev.target.closest?.("[data-aide]"); if (c) montrer(c, ev.clientX, ev.clientY); else cacher(); });
  document.addEventListener("pointerdown", (ev) => { const c = ev.target.closest?.("[data-aide]"); if (c) montrer(c, ev.clientX, ev.clientY); });
  document.addEventListener("focusin", (ev) => { const c = ev.target.closest?.("[data-aide]"); if (c && c.matches(":focus-visible")) { const r = c.getBoundingClientRect(); montrer(c, r.left, r.bottom); } else cacher(); });
  addEventListener("scroll", cacher, true);
})();

// Une barre qui part du milieu : à droite si l'écart est positif, à gauche sinon.
function barreEcart(v, max, aide) {
  const part = Math.min(1, Math.abs(v ?? 0) / max) * 50;
  return el("span", { class: "barre-ecart", "data-aide": aide }, el("i", { style: `left:${v >= 0 ? 50 : 50 - part}%;width:${part}%;background:${teinteVive(v, max)}` }));
}
// Une barre simple, de 0 à 1.
const barre = (v, couleur = "#338ced", aide) => el("span", { class: "barre-simple", "data-aide": aide }, el("i", { style: `width:${Math.max(0, Math.min(1, v ?? 0)) * 100}%;background:${couleur}` }));

// Une tuile : un grand nombre et ce qu'il veut dire.
const tuile = (valeur, titre, detail, aide) => el("div", { class: "tuile-nombre", "data-aide": aide, tabindex: aide ? 0 : null }, el("b", {}, valeur), el("span", {}, titre), detail ? el("small", {}, detail) : null);

// Ce que veut dire chaque titre de colonne, affiché au survol. Une colonne peut avoir sa propre explication (aide).
const AIDES = {
  "Unité": "L'unité dont parle la ligne", "Gear": "Le Gear dont parle la ligne", "Duo": "Deux unités dans le même deck", "Trio": "Trois unités dans le même deck", "Coût": "Le prix de l'unité en énergie",
  "Victoires": "La part des matchs gagnés quand elle est dans le deck, et pas dans celui d'en face",
  "Écart": "La différence avec 50 % de victoires. À droite, en bleu : elle fait gagner. À gauche, en rouge : elle fait perdre",
  "Marge": "L'incertitude due au hasard : le vrai chiffre a 95 chances sur 100 d'être dans cet intervalle. Deux chiffres plus proches que leur marge sont à égalité",
  "Bonus": "Ce que ces unités gagnent à être ensemble, en plus de la valeur de chacune, en points de pourcentage", "Cas": "Le nombre de matchs sur lesquels le chiffre est calculé",
  "Ligne": "La place moyenne : 1 = tout devant, 4 = au fond", "Combats": "Le nombre de combats sur lesquels le chiffre est calculé", "Combats gagnés": "La part des combats gagnés, une manche à la fois",
  "Dégâts": "Les dégâts infligés pendant ce combat", "Reçus": "Les dégâts reçus pendant ce combat", "Soins": "Les PV rendus pendant ce combat", "Élim.": "Le nombre d'ennemis éliminés", "PV à la fin": "Les PV qui restent, sur le maximum",
  "Manche": "Un match dure de 3 à 5 manches", "Unités": "Le nombre d'unités sur le plateau", "Améliorations": "Le nombre d'améliorations achetées, toutes unités confondues", "Énergie sur le plateau": "Tout ce qui a été dépensé en unités et en améliorations",
  "Énergie gardée": "L'énergie non dépensée au moment du combat", "Relances gardées": "Les relances qui restent au moment du combat", "Durée": "La durée du combat, en secondes",
  "Table": "Le nom de la table dans la base", "Lignes": "Le nombre de lignes de la table", "Colonnes": "Ce qui est noté sur chaque ligne", "Élément": "Ce qu'on cache à Kregg pour voir si son choix change",
};
// Un titre de colonne expliqué au survol : souligné en pointillé.
const enTeteAide = (titre, aide = AIDES[titre]) => (titre instanceof Node ? titre : el("span", aide ? { class: "explique", "data-aide": `${titre}\n${aide}` } : {}, titre));

// Un tableau qu'on trie en cliquant sur ses titres. colonnes : [{ titre, aide, valeur(ligne), case(ligne), n: true si c'est un nombre }]
function tableau(colonnes, lignes, options = {}) {
  let tri = options.tri ?? 0, sens = options.sens ?? -1;
  const corps = el("tbody"), tete = el("tr");
  const dessiner = () => {
    const valeur = colonnes[tri].valeur;
    const rangees = [...lignes].sort((a, b) => {
      const x = valeur(a), y = valeur(b);
      if (x === null || x === undefined) return 1;
      if (y === null || y === undefined) return -1;
      return (typeof x === "string" ? -x.localeCompare(y) : x - y) * sens;
    });
    corps.replaceChildren(...rangees.slice(0, options.max ?? 999).map((l) => el("tr", options.clic ? { class: "cliquable", onclick: () => options.clic(l) } : {}, colonnes.map((c) => el("td", { class: c.n ? "n" : c.classe }, c.case ? c.case(l) : String(c.valeur(l) ?? "–"))))));
    [...tete.children].forEach((th, i) => (i === tri ? th.setAttribute("aria-sort", sens < 0 ? "descending" : "ascending") : th.removeAttribute("aria-sort")));
  };
  colonnes.forEach((c, i) => tete.append(el("th", {}, c.valeur ? el("button", { type: "button", class: "tri", onclick: () => { sens = i === tri ? -sens : c.n ? -1 : 1; if (!c.n && i !== tri) sens = -1; tri = i; dessiner(); } }, enTeteAide(c.titre, c.aide)) : enTeteAide(c.titre, c.aide))));
  dessiner();
  return el("div", { class: "defile" }, el("table", { class: "liste" }, el("thead", {}, tete), corps));
}

// Une grille de couleurs : lignes x colonnes. valeur(i, j) rend l'écart, aide(i, j) le texte de la bulle. Le chiffre, en points, est écrit dans la case.
// tout : écrit aussi les écarts presque nuls.
function matrice({ lignes, colonnes, enTete, valeur, max, aide, clic, titre, tout, vedette }) {
  const table = el("table", { class: "matrice", "aria-label": titre });
  table.append(el("tr", {}, el("th", {}), colonnes.map((c) => el("th", { class: "col" }, enTete(c)))));
  lignes.forEach((l, i) => table.append(el("tr", {}, el("th", {}, enTete(l)), colonnes.map((c, j) => {
    const v = valeur(i, j);
    return el("td", { style: peindre(teinte(v, max)), class: v === null || v === undefined ? "vide" : [clic && "cliquable", vedette?.(i, j) && "vedette"].filter(Boolean).join(" ") || null, "data-aide": aide(i, j), onclick: clic && v !== null ? () => clic(i, j) : null }, v === null || v === undefined || (!tout && Math.abs(v) < max / 10) ? null : points(v, 0));
  }))));
  return el("div", { class: "defile" }, table);
}
// La légende : le même dégradé, avec les écarts en points.
const echelle = (max, gauche = "moins bien", droite = "mieux") => {
  const reperes = [-1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1], bande = Array.from({ length: 41 }, (_, i) => degrade(i / 20 - 1)).join(",");
  return el("div", { class: "echelle suite" },
    el("div", { class: "degrade", style: `background:linear-gradient(90deg,${bande})` }, reperes.map((p) => { const v = p * max, n = Number.isInteger(Math.round(v * 1e4) / 100) ? 0 : 1; return el("i", { style: peindre(degrade(p)).split(";")[1] }, p ? points(v, n) : "0"); })),
    el("b", {}, gauche), el("small", {}, "en points de pourcentage"), el("b", {}, droite));
};
// La légende des quantités : du gris au jaune.
const echelleQuantite = (peu = "peu", beaucoup = "beaucoup") => el("div", { class: "echelle" }, el("b", {}, peu), [GRIS, ...JAUNES].map((c) => el("span", { style: peindre(c) })), el("b", {}, beaucoup));

// Un plateau 5 x 4 vu du côté de celui qui joue (a1 en haut à gauche = devant). couleur(n), texte(n), aide(n) : n de 0 à 19.
function demiPlateau({ carte, couleur, texte, aide, classe = "", clic, choisies = [] }) {
  const table = el("table", { class: "grille plateau-chaleur " + classe });
  for (let y = 0; y < 4; y++) {
    table.append(el("tr", {}, [0, 1, 2, 3, 4].map((x) => {
      const n = y * 5 + x, terrain = carte ? carte[20 + n] : ".";
      if ("HREJX".includes(terrain)) return el("td", { class: "obstacle" }, icone("t-" + terrain, "terrain"));
      return el("td", { style: peindre(couleur(n)), class: [clic && "cliquable", choisies.includes(n) && "choisie"].filter(Boolean).join(" ") || null, onclick: clic ? () => clic(n) : null, "data-aide": `${nomCase(x, y + 4)}\n${aide(n)}` }, texte(n) ?? "", el("small", {}, nomCase(x, y + 4)));
    })));
  }
  return table;
}

// Des courbes. series : [{ nom, couleur, valeurs: [{ x, y }] }]. Un seul axe, une bulle qui lit tout à la même position.
function courbes({ series, lireX, lireY, titreX, titreY, mini, maxi, hauteur = 260, repere, diagonale, points: ronds }) {
  const boite = el("figure", { class: "courbes" });
  const dessiner = () => {
    const L = Math.max(280, boite.clientWidth || 600), H = hauteur, g = 46, d = series.length > 1 && series.length <= 5 && L > 520 ? 110 : 14, h = 12, b = 34;
    const tous = series.flatMap((s) => s.valeurs.filter((p) => p.y !== null));
    if (!tous.length) return boite.replaceChildren(el("p", { class: "aide" }, "Pas encore assez de données."));
    const xs = tous.map((p) => p.x), ys = tous.map((p) => p.y);
    const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1e-9);
    const brut = (maxi ?? Math.max(...ys)) - (mini ?? Math.min(...ys)) || 1, dix = 10 ** Math.floor(Math.log10(brut / 4));
    const pas = [1, 2, 2.5, 5, 10].map((k) => k * dix).find((k) => brut / k <= 5);
    const y0 = mini ?? Math.floor(Math.min(...ys) / pas) * pas, y1 = maxi ?? Math.ceil(Math.max(...ys) / pas) * pas;
    const X = (v) => g + ((v - x0) / (x1 - x0)) * (L - g - d), Y = (v) => h + ((y1 - v) / (y1 - y0)) * (H - h - b);
    const svg = el("svg", { width: L, height: H, role: "img", "aria-label": `${titreY} selon ${titreX}` });
    for (let v = y0; v <= y1 + pas / 9; v += pas) svg.append(el("line", { x1: g, x2: L - d, y1: Y(v), y2: Y(v), class: "repere" }), el("text", { x: g - 6, y: Y(v) + 4, "text-anchor": "end" }, lireY(v)));
    [0, 0.5, 1].forEach((k, i) => svg.append(el("text", { x: X(x0 + k * (x1 - x0)), y: H - 14, "text-anchor": ["start", "middle", "end"][i] }, lireX(x0 + k * (x1 - x0)))));
    if (repere !== undefined) svg.append(el("line", { x1: g, x2: L - d, y1: Y(repere), y2: Y(repere), class: "milieu" }));
    if (diagonale) svg.append(el("line", { x1: X(x0), x2: X(x1), y1: Y(x0), y2: Y(x1), class: "milieu" }));
    const fins = [];
    for (const s of series) {
      const connus = s.valeurs.filter((p) => p.y !== null);
      if (!connus.length) continue;
      svg.append(el("polyline", { points: connus.map((p) => `${X(p.x)},${Y(p.y)}`).join(" "), fill: "none", stroke: s.couleur, "stroke-width": 2, "stroke-linejoin": "round" }));
      if (ronds) connus.forEach((p) => svg.append(el("circle", { cx: X(p.x), cy: Y(p.y), r: 4, fill: s.couleur })));
      const fin = connus[connus.length - 1];
      if (d > 20) fins.push([Y(fin.y), s]);
    }
    // Les noms au bout des lignes, écartés s'ils se touchent.
    fins.sort((p, q) => p[0] - q[0]).forEach((f, i) => { if (i && f[0] < fins[i - 1][0] + 15) f[0] = fins[i - 1][0] + 15; svg.append(el("text", { x: L - d + 8, y: f[0] + 4, class: "nom-serie" }, f[1].nom)); });
    const viseur = el("line", { y1: h, y2: H - b, class: "viseur", visibility: "hidden" });
    svg.append(viseur, el("rect", { x: g, y: h, width: L - g - d, height: H - h - b, fill: "transparent", "data-aide": titreY }));
    const abscisses = [...new Set(xs)].sort((p, q) => p - q);
    svg.addEventListener("pointermove", (ev) => {
      const x = ev.clientX - svg.getBoundingClientRect().left, v = abscisses.reduce((p, q) => (Math.abs(X(q) - x) < Math.abs(X(p) - x) ? q : p));
      viseur.setAttribute("x1", X(v)); viseur.setAttribute("x2", X(v)); viseur.setAttribute("visibility", "visible");
      svg.lastChild.dataset.aide = [`${titreX} : ${lireX(v)}`, ...series.map((s) => { const p = s.valeurs.find((q) => q.x === v && q.y !== null); return p ? `${s.nom} : ${lireY(p.y)}${p.aide ? " " + p.aide : ""}` : null; }).filter(Boolean)].join("\n");
    }, true);
    svg.addEventListener("pointerleave", () => viseur.setAttribute("visibility", "hidden"));
    const legende = series.length > 1 ? el("p", { class: "legende" }, series.map((s) => el("span", {}, el("i", { style: "background:" + s.couleur }), s.nom))) : null;
    boite.replaceChildren(...[legende, svg].filter(Boolean));
  };
  new ResizeObserver(() => { if (boite.clientWidth && boite.dataset.largeur !== String(boite.clientWidth)) { boite.dataset.largeur = boite.clientWidth; dessiner(); } }).observe(boite);
  return boite;
}

function icone(nom, classe = "ico") {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use");
  s.setAttribute("class", classe); s.setAttribute("aria-hidden", "true"); u.setAttribute("href", "#" + nom);
  s.append(u);
  return s;
}

// Des boutons dont un seul est choisi.
function choix(options, actuel, changer, nom) {
  const boite = el("div", { class: "choix", role: "group", "aria-label": nom });
  options.forEach(([cle, texte]) => boite.append(el("button", { type: "button", "aria-pressed": cle === actuel, onclick: (ev) => { [...boite.children].forEach((b) => b.setAttribute("aria-pressed", b === ev.currentTarget)); changer(cle); } }, texte)));
  return boite;
}
const liste = (options, actuel, changer, nom) => {
  const s = el("select", { "aria-label": nom, onchange: () => changer(s.value) }, options.map(([v, t]) => el("option", { value: v, selected: String(v) === String(actuel) }, t)));
  return s;
};

// Un choix en images : un bouton montre l'image choisie, et ouvre une grille. options : [[valeur, image, nom]].
function choisirImage(options, actuel, changer, nom, large) {
  const boite = el("div", { class: "selecteur" }), panneau = el("div", { class: "selecteur-panneau" + (large ? " large" : ""), hidden: true });
  const bouton = el("button", { type: "button", class: "selecteur-bouton", "aria-haspopup": "true", "aria-expanded": "false" });
  const ouvrir = (oui) => { panneau.hidden = !oui; bouton.setAttribute("aria-expanded", oui); };
  const montrer = (v) => { const o = options.find(([x]) => String(x) === String(v)) ?? options[0]; bouton.replaceChildren(o[1]()); bouton.dataset.aide = `${nom}\n${o[2]}`; bouton.setAttribute("aria-label", `${nom} : ${o[2]}`); [...panneau.children].forEach((b, i) => b.setAttribute("aria-pressed", options[i] === o)); };
  options.forEach(([v, image, texte]) => panneau.append(el("button", { type: "button", "aria-label": texte, "data-aide": texte, onclick: () => { montrer(v); ouvrir(false); changer(v); } }, image())));
  bouton.addEventListener("click", () => { const oui = panneau.hidden; document.querySelectorAll(".selecteur-panneau").forEach((p) => { p.hidden = true; p.previousElementSibling.setAttribute("aria-expanded", "false"); }); ouvrir(oui); });
  montrer(actuel);
  boite.append(bouton, panneau);
  return boite;
}
document.addEventListener("pointerdown", (ev) => document.querySelectorAll(".selecteur-panneau:not([hidden])").forEach((p) => { if (!p.parentNode.contains(ev.target)) { p.hidden = true; p.previousElementSibling.setAttribute("aria-expanded", "false"); } }));
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") document.querySelectorAll(".selecteur-panneau").forEach((p) => { p.hidden = true; }); });

// Quatre zones, comme le graphique publié par l'équipe du jeu : à droite les plus jouées, en haut celles qui font gagner.
// graphiques : [{ points, visible, quoi }], un par sorte de carte, avec les mêmes boutons pour tous.
// points : [{ nom, image, lien, usage, ecart, officiel: [usage %, écart %] }]. visible(p) : son image reste-t-elle affichée ?
const reglageZones = { source: "kregg" };
function zones(graphiques) {
  const aide = el("p", { class: "aide" }), lots = graphiques.map((g) => uneZone(g));
  const dessiner = () => {
    lots.forEach((l) => l.dessiner());
    aide.textContent = insecable(reglageZones.source === "officiel" ? `Les vrais joueurs, du ${D.officiel.dates}, d'après l'équipe du jeu. Kregg s'en sert pour imaginer un deck qu'il ne connaît pas. À gauche, ce qui est peu joué : peut-être surtout par des habitués, donc à lire avec prudence.` : "Les combats de Kregg contre lui-même, avec les règles actuelles. La ligne verticale : l'usage si tout était joué autant.");
  };
  dessiner();
  return [el("div", { class: "filtres" }, choix([["kregg", "Kregg"], ["officiel", "Vrais joueurs"]], reglageZones.source, (v) => { reglageZones.source = v; dessiner(); }, "Quels chiffres")), aide, el("div", { class: "deux-tables" }, lots.map((l) => el("div", { class: "bloc" }, l.boite)))];
}
function uneZone({ points: lot, visible, quoi = "unité" }) {
  const boite = el("figure", { class: "courbes zones" });
  const dessiner = () => {
    const officiel = reglageZones.source === "officiel";
    const l = lot.map((p) => ({ ...p, x: officiel ? (p.officiel ? p.officiel[0] / 100 : null) : p.usage, y: officiel ? (p.officiel ? p.officiel[1] / 100 : null) : p.ecart })).filter((p) => p.x !== null && p.y !== null && p.x !== undefined && p.y !== undefined);
    const L = Math.max(300, boite.clientWidth || 800), H = Math.min(660, Math.max(440, L * 0.62)), g = 52, d = 14, h = 14, etroit = L < 520, b = etroit ? 62 : 46, titres = 44, t = L > 700 ? 42 : 30;
    const milieu = 1 / lot.length, usages = [...l.map((p) => p.x), milieu], large = Math.max(...usages) - Math.min(...usages), x1 = Math.max(...usages) + large * 0.08, x0 = Math.max(0, Math.min(...usages) - large * 0.08), bas = Math.min(...l.map((p) => p.y), -0.02) - 0.015, haut = Math.max(...l.map((p) => p.y), 0.02) + 0.015;
    const X = (v) => g + ((v - x0) / (x1 - x0)) * (L - g - d), Y = (v) => h + titres + ((haut - v) / (haut - bas)) * (H - h - b - 2 * titres);     // une bande libre en haut et en bas, pour les titres
    const svg = el("svg", { width: L, height: H, role: "img", "aria-label": "Victoires selon l'usage" });
    svg.append(el("rect", { x: g, y: h, width: L - g - d, height: Y(0) - h, class: "fond-bon" }), el("rect", { x: g, y: Y(0), width: L - g - d, height: H - b - Y(0), class: "fond-mauvais" }));
    const pasY = haut - bas > 0.25 ? 0.05 : 0.02, pasX = x1 - x0 > 0.2 ? 0.05 : x1 - x0 > 0.09 ? 0.02 : 0.01;
    for (let k = Math.ceil(bas / pasY); k * pasY <= haut; k++) svg.append(el("text", { x: g - 7, y: Y(k * pasY) + 4, "text-anchor": "end" }, k ? points(k * pasY, 0) : "0"));
    for (let k = Math.ceil(x0 / pasX - 1e-9) + 0; k * pasX <= x1; k++) svg.append(el("text", { x: X(k * pasX), y: H - b + 16, "text-anchor": "middle" }, pourcent(k * pasX)));
    svg.append(el("line", { x1: X(milieu), x2: X(milieu), y1: etroit ? h + titres : h, y2: etroit ? H - b - titres : H - b, class: "axe" }), el("line", { x1: g, x2: L - d, y1: Y(0), y2: Y(0), class: "axe" }));
    // Les quatre coins : l'usage par rapport à la ligne verticale, puis la force par rapport à 50 %.
    const e = quoi === "unité" ? "e" : "";
    for (const [x, ancre, usage] of [[g + 10, "start", "Sous-utilisé"], [L - d - 10, "end", "Sur-utilisé"]])
      for (const [y, force] of [[h + 19, `trop fort${e}`], [H - b - 27, "trop faible"]])
        svg.append(el("text", { x, y, "text-anchor": ancre, class: "zone" }, usage + e), el("text", { x, y: y + 18, "text-anchor": ancre, class: "zone" }, "et " + force));
    svg.append(el("text", { x: L - d, y: H - 8, "text-anchor": "end" }, quoi === "unité" ? "Usage : sa part de toutes les unités posées" : "Usage : sa part de tous les Gears portés"), el("text", { x: g, y: etroit ? H - 24 : H - 8 }, etroit ? "En hauteur : combats gagnés, écart avec 50 %" : "En hauteur : combats gagnés, en points d'écart avec 50 %"));
    // Les images trop proches s'écartent ; un trait les relie à leur vraie place.
    const poses = l.map((p) => ({ p, vx: X(p.x), vy: Y(p.y), x: X(p.x), y: Y(p.y) }));
    for (let tour = 0; tour < 250; tour++) {
      let bouge = false;
      poses.forEach((a, i) => poses.slice(i + 1).forEach((c) => {
        const dx = c.x - a.x || 0.01 * (i + 1), dy = c.y - a.y || 0.01, loin = Math.hypot(dx, dy), manque = t * 0.92 - loin;
        if (manque > 0) { bouge = true; const kx = (dx / loin) * manque * 0.5, ky = (dy / loin) * manque * 0.5; a.x -= kx; a.y -= ky; c.x += kx; c.y += ky; }
      }));
      poses.forEach((a) => { a.x = Math.max(g + t / 2, Math.min(L - d - t / 2, a.x)); a.y = Math.max(h + titres + t / 2, Math.min(H - b - titres - t / 2, a.y)); });
      if (!bouge) break;
    }
    // Quand on cherche, seules les images trouvées restent. Les axes et les places ne bougent pas.
    for (const { p, vx, vy, x, y } of poses.filter(({ p }) => !visible || visible(p))) {
      const infos = { "data-aide": `${p.nom}\nUsage : ${pourcent(p.x, 1)}\n${points(p.y)} points de combats gagnés`, onclick: () => { location.hash = p.lien; } };
      if (Math.hypot(x - vx, y - vy) > 6) svg.append(el("line", { x1: vx, y1: vy, x2: x, y2: y, class: "trait" }), el("circle", { cx: vx, cy: vy, r: 3, fill: degrade(p.y >= 0 ? 0.9 : -0.9) }));
      svg.append(p.image ? el("image", { x: x - t / 2, y: y - t / 2, width: t, height: t, href: p.image, ...infos }) : el("g", { class: "cible", ...infos }, el("rect", { x: x - t * 0.4, y: y - t * 0.4, width: t * 0.8, height: t * 0.8, fill: "#2f8a45" }),
        el("text", { x, y: y + 4, "text-anchor": "middle", class: "nom-serie" }, p.nom.split(" ").map((m) => m[0]).join(""))));
    }
    boite.replaceChildren(svg);
  };
  new ResizeObserver(() => { if (boite.clientWidth && boite.dataset.largeur !== String(boite.clientWidth)) { boite.dataset.largeur = boite.clientWidth; dessiner(); } }).observe(boite);
  return { boite, dessiner };
}
