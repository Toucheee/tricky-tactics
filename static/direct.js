// L'entraînement en direct : relit la base de données toutes les 4 secondes.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent);
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const nombre = (n) => n.toLocaleString("fr-FR");
  let avant = null;

  async function lire() {
    try {
      const d = await (await fetch(PAGE.source)).json();
      const vitesse = avant && d.heure > avant.heure ? (d.matchs - avant.matchs) / (d.heure - avant.heure) : null;
      if (!avant || d.matchs !== avant.matchs) avant = { heure: d.heure, matchs: d.matchs, vitesse: vitesse ?? null };
      el("etat").textContent = !d.matchs ? "Aucun match pour l'instant."
        : (d.en_cours ? "Lorelei s'entraîne en ce moment. La page se met à jour toute seule." : "L'entraînement est arrêté.") + (d.toutes ? " Cerveau « toutes unités » : une nouvelle version toutes les 4 minutes environ." : "");
      el("chiffres").replaceChildren(
        creer("li", {}, creer("b", {}, nombre(d.matchs)), " matchs joués"),
        creer("li", {}, creer("b", {}, nombre(d.versions)), d.versions > 1 ? " versions enregistrées" : " version enregistrée"),
        ...(d.en_cours && avant.vitesse ? [creer("li", {}, creer("b", {}, nombre(Math.round(avant.vitesse))), " matchs par seconde")] : []));
      courbe(el("courbe"), d.points.map((p) => ({ ...p, titre: "Vers" })),
        [["elle", "Contre ses anciennes versions", "#199e70"], ["hasard", "Contre un joueur au hasard", "#3987e5"]]);
    } catch {
      el("etat").textContent = "Le site du PC ne répond plus. Relance lancer.bat.";
    }
    setTimeout(lire, 4000);
  }
  lire();
})();
