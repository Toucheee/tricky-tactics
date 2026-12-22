// Les morceaux de graphiques des pages de données. Tout est dessiné ici, sans bibliothèque.
// Couleurs : bleu = mieux que prévu, rouge = moins bien, gris = pareil. Une couleur suit toujours la même chose.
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
const points = (v, n = 1) => (v === null || v === undefined ? "–" : (v >= 0 ? "+" : "−") + virgule(Math.abs(v * 100), n));

// Du rouge au bleu en passant par le gris du fond. v = l'écart, max = l'écart le plus fort.
function teinte(v, max) {
  if (v === null || v === undefined) return "transparent";
  const force = Math.min(1, Math.abs(v) / max);
  return `color-mix(in oklab, ${v >= 0 ? "#338ced" : "#dc4a4b"} ${Math.round(force * 100)}%, #343b47)`;
}
// Du fond au bleu clair, pour une quantité de 0 à 1.
const intensite = (v) => `color-mix(in oklab, #8ec1fa ${Math.round(Math.min(1, v) * 100)}%, #2a313d)`;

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
  return el("span", { class: "barre-ecart", "data-aide": aide }, el("i", { style: `left:${v >= 0 ? 50 : 50 - part}%;width:${part}%;background:${v >= 0 ? "#338ced" : "#dc4a4b"}` }));
}
// Une barre simple, de 0 à 1.
const barre = (v, couleur = "#338ced", aide) => el("span", { class: "barre-simple", "data-aide": aide }, el("i", { style: `width:${Math.max(0, Math.min(1, v ?? 0)) * 100}%;background:${couleur}` }));

// Une tuile : un grand nombre et ce qu'il veut dire.
const tuile = (valeur, titre, detail, aide) => el("div", { class: "tuile-nombre", "data-aide": aide, tabindex: aide ? 0 : null }, el("b", {}, valeur), el("span", {}, titre), detail ? el("small", {}, detail) : null);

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
  colonnes.forEach((c, i) => tete.append(el("th", { "data-aide": c.aide ? c.titre + "\n" + c.aide : null }, c.valeur ? el("button", { type: "button", class: "tri", onclick: () => { sens = i === tri ? -sens : c.n ? -1 : 1; if (!c.n && i !== tri) sens = -1; tri = i; dessiner(); } }, c.titre) : c.titre)));
  dessiner();
  return el("div", { class: "defile" }, el("table", { class: "liste" }, el("thead", {}, tete), corps));
}

// Une grille de couleurs : lignes x colonnes. valeur(i, j) rend l'écart, aide(i, j) le texte de la bulle.
function matrice({ lignes, colonnes, enTete, valeur, max, aide, clic, titre }) {
  const table = el("table", { class: "matrice", "aria-label": titre });
  table.append(el("tr", {}, el("th", {}), colonnes.map((c) => el("th", { class: "col" }, enTete(c)))));
  lignes.forEach((l, i) => table.append(el("tr", {}, el("th", {}, enTete(l)), colonnes.map((c, j) => {
    const v = valeur(i, j);
    return el("td", { style: `background:${teinte(v, max)}`, class: v === null || v === undefined ? "vide" : clic ? "cliquable" : null, "data-aide": aide(i, j), onclick: clic && v !== null ? () => clic(i, j) : null });
  }))));
  return el("div", { class: "defile" }, table);
}
const echelle = (max, gauche = "moins bien", droite = "mieux") => el("p", { class: "echelle" }, el("span", {}, `${points(-max, 0)} pts, ${gauche}`), el("i"), el("span", {}, `${droite}, ${points(max, 0)} pts`));

// Un plateau 5 x 4 vu du côté de Lorelei (a1 en haut à gauche = devant). couleur(n), texte(n), aide(n) : n de 0 à 19.
function demiPlateau({ carte, couleur, texte, aide, classe = "" }) {
  const table = el("table", { class: "grille plateau-chaleur " + classe });
  for (let y = 0; y < 4; y++) {
    table.append(el("tr", {}, [0, 1, 2, 3, 4].map((x) => {
      const n = y * 5 + x, terrain = carte ? carte[20 + n] : ".";
      if ("HREJX".includes(terrain)) return el("td", { class: "obstacle" }, icone("t-" + terrain, "terrain"));
      return el("td", { style: `background:${couleur(n)}`, "data-aide": `${nomCase(x, y + 4)}\n${aide(n)}` }, texte(n) ?? "", el("small", {}, nomCase(x, y + 4)));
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
