// Trie le tableau des unités quand on clique sur un titre de colonne.
const tableau = document.getElementById("unites");
const titres = [...tableau.rows[0].cells];
const ordreDepart = [...tableau.rows].slice(1);

titres.forEach((titre, colonne) => {
  const bouton = titre.querySelector(".tri");
  if (!bouton) return;
  bouton.addEventListener("click", () => {
    // 1er clic : croissant. 2e clic : décroissant. 3e clic : ordre de départ.
    const avant = titre.getAttribute("aria-sort");
    titres.forEach((t) => t.removeAttribute("aria-sort"));
    if (avant === "descending") {
      ordreDepart.forEach((ligne) => ligne.parentNode.append(ligne));
      return;
    }
    const inverse = avant === "ascending";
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
