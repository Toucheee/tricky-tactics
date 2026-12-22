// L'entraînement en direct : relit la base de données toutes les 4 secondes.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const NOMS = { hasard: "Bot au hasard", simple: "Bot au plan simple" };
  const nombre = (n) => n.toLocaleString("fr-FR");
  let avant = null;

  function equipe(liste) {
    const td = creer("td", { className: "equipe-fin" });
    for (const [nom, , , tiers, gear] of liste) {
      const s = creer("span", { title: nom }, creer("img", { src: PAGE.images[nom], alt: nom, className: "mini" }));
      tiers.forEach((t) => s.append(creer("img", { src: PAGE.tiers[nom][t - 1], alt: `amélioration ${t}` })));
      if (gear) s.append(creer("img", { src: PAGE.gears[gear].image, alt: PAGE.gears[gear].nom }));
      td.append(s);
    }
    return td;
  }

  async function lire() {
    try {
      const d = await (await fetch(PAGE.source)).json();
      const vitesse = avant && d.heure > avant.heure ? (d.matchs - avant.matchs) / (d.heure - avant.heure) : null;
      if (!avant || d.matchs !== avant.matchs) avant = { heure: d.heure, matchs: d.matchs, vitesse: vitesse ?? null };
      el("etat").textContent = !d.matchs ? "Aucun match pour l'instant."
        : d.en_cours ? "L'IA s'entraîne en ce moment. La page se met à jour toute seule." : "L'entraînement est arrêté.";
      el("chiffres").replaceChildren(
        creer("li", {}, creer("b", {}, nombre(d.matchs)), " matchs joués"),
        creer("li", {}, creer("b", {}, nombre(d.versions)), d.versions > 1 ? " versions enregistrées" : " version enregistrée"),
        ...(d.en_cours && avant.vitesse ? [creer("li", {}, creer("b", {}, nombre(Math.round(avant.vitesse))), " matchs par seconde")] : []));
      courbe(el("courbe"), d.points.map((p) => ({ ...p, titre: "Vers" })), [["hasard", "Contre le hasard", "#3987e5"],
        ["simple", "Contre le plan simple", "#d95926"], ["elle", "Contre ses anciennes versions", "#199e70"]]);
      el("derniers").tBodies[0].replaceChildren(
        creer("tr", {}, ...["Résultat", "Adversaire", "L'IA", "L'adversaire"].map((t) => creer("th", {}, t))),
        ...d.derniers.map((m) => creer("tr", {},
          creer("td", {}, creer("b", { className: m.resultat === 1 ? "bonus" : "adverse" }, m.resultat === 1 ? "Gagné" : m.resultat ? "Perdu" : "Égalité"), ` en ${m.manches} manches`),
          creer("td", {}, NOMS[m.adversaire] || `Elle-même, version ${Number(m.adversaire)}`), equipe(m.equipe), equipe(m.equipe_adverse))));
    } catch {
      el("etat").textContent = "Le site du PC ne répond plus. Relance lancer.bat.";
    }
    setTimeout(lire, 4000);
  }
  lire();
})();
