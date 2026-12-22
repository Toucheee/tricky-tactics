// Une courbe de matchs gagnés (0 à 100 %) selon le nombre de matchs joués.
// points : [{ x, titre, cle1: 0.5, cle2: null }], series : [[cle, nom, couleur]]
function courbe(boite, points, series) {
  if (!points.length) return;
  const L = Math.max(280, boite.clientWidth - 30), H = 240, gauche = 48, droite = 20, haut = 12, bas = 34;
  const fin = Math.max(1, points[points.length - 1].x);
  const X = (n) => gauche + (n / fin) * (L - gauche - droite), Y = (v) => haut + (1 - v) * (H - haut - bas);
  const ajouter = (parent, nom, attributs, texte) => {
    const e = document.createElementNS("http://www.w3.org/2000/svg", nom);
    for (const [k, v] of Object.entries(attributs)) e.setAttribute(k, v);
    if (texte !== undefined) e.textContent = texte;
    parent.append(e);
    return e;
  };
  const neuf = document.createElement("div");
  const legende = document.createElement("p");
  legende.className = "legende";
  for (const [, nom, couleur] of series) {
    const s = document.createElement("span"), i = document.createElement("i");
    i.style.background = couleur;
    s.append(i, nom);
    legende.append(s);
  }
  neuf.append(legende);
  const dessin = ajouter(neuf, "svg", { width: L, height: H, role: "img", "aria-label": "Part de matchs gagnés selon le nombre de matchs joués" });
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    ajouter(dessin, "line", { x1: gauche, x2: L - droite, y1: Y(v), y2: Y(v), class: "repere" });
    ajouter(dessin, "text", { x: gauche - 6, y: Y(v) + 4, "text-anchor": "end" }, v * 100 + " %");
  }
  [["start", 0], ["middle", 0.5], ["end", 1]].forEach(([ancre, part]) => ajouter(dessin, "text",
    { x: X(fin * part), y: H - 12, "text-anchor": ancre }, Math.round(fin * part).toLocaleString("fr-FR") + (part === 1 ? " matchs" : "")));
  for (const [cle, , couleur] of series) {
    const connus = points.filter((p) => p[cle] !== null);
    ajouter(dessin, "polyline", { points: connus.map((p) => `${X(p.x)},${Y(p[cle])}`).join(" "), fill: "none", stroke: couleur, "stroke-width": 2 });
    if (connus.length < 30) connus.forEach((p) => ajouter(dessin, "circle", { cx: X(p.x), cy: Y(p[cle]), r: 4, fill: couleur }));
  }
  const viseur = ajouter(dessin, "line", { y1: haut, y2: H - bas, class: "viseur", visibility: "hidden" });
  const lecture = document.createElement("p");
  lecture.className = "aide";
  lecture.textContent = "Passe la souris sur la courbe pour lire les chiffres.";
  neuf.append(lecture);
  dessin.onpointermove = dessin.onpointerdown = (ev) => {
    const x = ev.clientX - dessin.getBoundingClientRect().left;
    const p = points.reduce((a, c) => (Math.abs(X(c.x) - x) < Math.abs(X(a.x) - x) ? c : a));
    viseur.setAttribute("x1", X(p.x)); viseur.setAttribute("x2", X(p.x)); viseur.setAttribute("visibility", "visible");
    lecture.textContent = `${p.titre}, ${p.x.toLocaleString("fr-FR")} matchs : ` + series.filter(([cle]) => p[cle] !== null)
      .map(([cle, nom]) => `${nom.toLowerCase()} ${Math.round(p[cle] * 100)} %`).join(", ") + ".";
  };
  boite.replaceChildren(...neuf.childNodes);
}
