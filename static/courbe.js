// Une courbe selon le nombre de matchs joués : une part de matchs gagnés (0 à 100 %), ou un niveau en points.
// points : [{ x, titre, cle1: 0.5, cle2: null }], series : [[cle, nom, couleur]]
function courbe(boite, points, series, unite = "%") {
  if (!points.length) return;
  const L = Math.max(280, boite.clientWidth - 30), H = 240, gauche = 48, droite = 20, haut = 12, bas = 34;
  const fin = Math.max(1, points[points.length - 1].x);
  const X = (n) => gauche + (n / fin) * (L - gauche - droite), enPoints = unite === "points";
  const valeurs = points.flatMap((p) => series.map(([cle]) => p[cle] ?? 0));
  // Des repères ronds, assez espacés pour rester lisibles.
  const pas = enPoints ? [100, 200, 500, 1000].find((n) => (Math.max(...valeurs) - Math.min(...valeurs)) / n <= 6) || 2000 : 0.25;
  const mini = enPoints ? Math.floor(Math.min(...valeurs) / pas) * pas : 0, maxi = enPoints ? Math.ceil(Math.max(...valeurs) / pas) * pas || pas : 1;
  const Y = (v) => haut + ((maxi - v) / (maxi - mini)) * (H - haut - bas), lire = (v) => (enPoints ? Math.round(v) : Math.round(v * 100) + " %");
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
  if (series.length > 1) neuf.append(legende);
  const dessin = ajouter(neuf, "svg", { width: L, height: H, role: "img", "aria-label": (enPoints ? "Niveau" : "Part de matchs gagnés") + " selon le nombre de matchs joués" });
  for (let v = mini; v <= maxi + 1e-9; v += pas) {
    ajouter(dessin, "line", { x1: gauche, x2: L - droite, y1: Y(v), y2: Y(v), class: "repere" });
    ajouter(dessin, "text", { x: gauche - 6, y: Y(v) + 4, "text-anchor": "end" }, lire(v));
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
      .map(([cle, nom]) => `${nom.toLowerCase()} ${lire(p[cle])}`).join(", ") + ".";
  };
  boite.replaceChildren(...neuf.childNodes);
}
