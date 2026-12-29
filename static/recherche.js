// La recherche en haut du site : une unité, un Gear, une carte ou une page. Touche / pour y aller.
(function () {
  const choses = JSON.parse(document.getElementById("a-chercher").textContent);      // [[sorte, nom, image, [[texte, adresse]]]]
  const boite = document.getElementById("recherche"), champ = boite.querySelector("input"), liste = boite.querySelector("ul"), loupe = boite.querySelector("button");
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const simple = (texte) => texte.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");      // sans accents

  // Le mot « ancien », sur le site en ligne : la version complète, qui n'existe que sur le PC (lancer.bat doit être ouvert).
  const ANCIEN = ["Only on your PC, with lancer.bat open", "Old site", null, [["Open", "http://127.0.0.1:5050/"]]];

  function trouver(texte) {
    const t = simple(texte.trim());
    if (!t) return [];
    if (t === "ancien" && document.body.classList.contains("publique")) return [ANCIEN];
    // D'abord les noms qui commencent par le texte, puis les mots, puis le reste.
    const rang = (nom) => { const n = simple(nom); return n.startsWith(t) ? 0 : n.includes(" " + t) ? 1 : n.includes(t) ? 2 : 3; };
    return choses.map((c) => [rang(c[1]), c]).filter(([r]) => r < 3).sort((a, b) => a[0] - b[0]).slice(0, 8).map(([, c]) => c);
  }
  function fermer() { liste.hidden = true; boite.classList.remove("ouverte"); }
  function montrer() {
    const trouves = trouver(champ.value);
    liste.replaceChildren(...trouves.map(([sorte, nom, image, liens]) => creer("li", {},
      image ? creer("img", { src: image, alt: "" }) : creer("i", {}),
      // Le nom mène au premier lien ; les autres sont à droite.
      creer("a", { href: liens[0][1], className: "nom" }, nom, creer("small", {}, sorte)), ...liens.slice(liens.length > 1 ? 0 : 1).map(([texte, adresse]) => creer("a", { href: adresse }, texte)))));
    if (champ.value.trim() && !trouves.length) liste.append(creer("li", { className: "aide" }, "Nothing by that name."));
    liste.hidden = !champ.value.trim();
  }
  champ.addEventListener("input", montrer);
  champ.addEventListener("focus", montrer);
  loupe.addEventListener("click", () => { boite.classList.add("ouverte"); champ.focus(); });
  liste.addEventListener("click", (e) => { if (e.target.closest("a")) { champ.value = ""; fermer(); champ.blur(); } });
  document.addEventListener("pointerdown", (e) => { if (!boite.contains(e.target)) fermer(); });
  boite.addEventListener("keydown", (e) => {
    const liens = [...liste.querySelectorAll(".nom")], ici = liens.indexOf(document.activeElement);
    if (e.key === "Escape") { champ.value = ""; fermer(); champ.blur(); }
    if (e.key === "Enter" && document.activeElement === champ) liens[0]?.click();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); (liens[ici + (e.key === "ArrowDown" ? 1 : -1)] ?? (e.key === "ArrowUp" ? champ : liens[0]))?.focus(); }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.ctrlKey || e.altKey || e.metaKey || e.target.matches("input, textarea, select")) return;
    e.preventDefault();
    boite.classList.add("ouverte");
    champ.focus();
  });
})();
