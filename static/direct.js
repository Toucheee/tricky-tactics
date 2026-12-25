// La page « Entraînement » : relit toutes les 10 secondes où en est ia/nuit_avance.py.
(function () {
  const source = document.currentScript.dataset.source, id = (nom) => document.getElementById(nom);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const nombre = (n) => n.toLocaleString("fr-FR"), pourCent = (v) => (v * 100).toFixed(1).replace(".", ",") + " %";

  // Une ligne par façon de réfléchir. Verte ou rouge seulement si l'écart avec 50 % dépasse la marge.
  const ligne = (d) => creer("li", { className: d.victoires - d.marge > 0.5 ? "mieux" : d.victoires + d.marge < 0.5 ? "moins" : "" },
    creer("span", {}, d.facon), creer("b", {}, pourCent(d.victoires)), creer("div", {}, creer("i", { style: `width:${d.victoires * 100}%` })), creer("small", {}, `± ${pourCent(d.marge)}, ${nombre(d.matchs)} matchs`));
  const tableau = (titre, aide, duels) => (duels.length ? [creer("h2", {}, titre), creer("p", { className: "aide" }, aide), creer("ul", { className: "jauges" }, ...duels.map(ligne))] : []);

  async function lire() {
    try {
      const d = await (await fetch(source)).json();
      id("etat").textContent = !d.matchs ? "Aucun résultat pour l'instant." : d.en_cours ? `Dernier résultat il y a ${d.minutes} min.` : `Aucun résultat depuis ${nombre(d.minutes)} minutes : l'entraînement semble arrêté.`;
      id("chiffres").replaceChildren(creer("li", {}, creer("b", {}, nombre(d.cycle)), "ᵉ cycle"), creer("li", {}, creer("b", {}, nombre(d.matchs)), " matchs joués"),
        ...Object.entries(d.examens).map(([nom, v]) => creer("li", {}, creer("b", {}, pourCent(v)), ` contre tes vraies manches : ${nom}`)));
      id("duels").replaceChildren(...tableau("Finales", "Avec toute la réflexion, contre le Kregg du site. C'est ce résultat qui décide.", d.duels.filter((x) => x.finale)),
        ...tableau("Façons de réfléchir", "Réflexion rapide, contre celle du site. À 50 %, elles se valent ; en couleur, l'écart dépasse la marge.", d.duels.filter((x) => !x.finale)));
      id("journal-ia").textContent = d.journal.join("\n");
    } catch {
      id("etat").textContent = "Le site du PC ne répond plus. Relance lancer.bat.";
    }
    setTimeout(lire, 10000);
  }
  lire();
})();
