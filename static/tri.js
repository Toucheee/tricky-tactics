// Trie le tableau des unités quand on clique sur un titre de colonne.
const tableau = document.getElementById("unites");
const titres = [...tableau.rows[0].cells];

titres.forEach((titre, colonne) => {
  const bouton = titre.querySelector(".tri");
  if (!bouton) return;
  bouton.addEventListener("click", () => {
    // Deuxième clic sur la même colonne : on inverse l'ordre.
    const inverse = titre.getAttribute("aria-sort") === "ascending";
    titres.forEach((t) => t.removeAttribute("aria-sort"));
    titre.setAttribute("aria-sort", inverse ? "descending" : "ascending");

    const valeur = (ligne) => ligne.cells[colonne].dataset.v;
    const lignes = [...tableau.rows].slice(1);
    lignes.sort((a, b) => {
      // Les valeurs inconnues (None en Python) restent toujours en bas.
      const inconnues = (valeur(a) === "None") - (valeur(b) === "None");
      if (inconnues) return inconnues;
      const ordre = valeur(a).localeCompare(valeur(b), "fr", { numeric: true });
      const nombres = Number(valeur(a)) - Number(valeur(b));
      return (Number.isNaN(nombres) ? ordre : nombres) * (inverse ? -1 : 1);
    });
    lignes.forEach((ligne) => ligne.parentNode.append(ligne));
  });
});
