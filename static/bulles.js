// Les bulles des mots-clés (GO!, CRUSH!, Speed...), comme dans le jeu.
// Elles s'ouvrent au survol, au clavier (touche Tab) ou en touchant le mot.
(function () {
  const textes = JSON.parse(document.getElementById("mots-cles").textContent);
  const bulle = document.getElementById("bulle");
  let motOuvert = null;

  function ouvrir(mot) {
    const contenu = textes[mot.dataset.mot];
    if (!contenu || mot === motOuvert) return;
    fermer();
    motOuvert = mot;
    const titre = bulle.querySelector("b");
    titre.textContent = contenu.titre;
    if (contenu.icone) {
      const image = new Image(22, 22);
      image.src = contenu.icone;
      image.alt = "";
      titre.prepend(image);
    }
    bulle.querySelector("p").textContent = contenu.texte;
    bulle.hidden = false;
    mot.setAttribute("aria-describedby", "bulle");

    placer();
  }

  function placer() {
    if (!motOuvert) return;
    // Sous le mot, sans dépasser de l'écran. Au-dessus s'il n'y a pas la place.
    const m = motOuvert.getClientRects()[0];
    const largeur = document.documentElement.clientWidth;
    const gauche = Math.max(8, Math.min(m.left + m.width / 2 - bulle.offsetWidth / 2, largeur - bulle.offsetWidth - 8));
    const dessous = m.bottom + 8 + bulle.offsetHeight < window.innerHeight;
    bulle.style.left = gauche + "px";
    bulle.style.top = (dessous ? m.bottom + 6 : Math.max(8, m.top - bulle.offsetHeight - 6)) + "px";
  }

  function fermer() {
    if (motOuvert) motOuvert.removeAttribute("aria-describedby");
    motOuvert = null;
    bulle.hidden = true;
  }

  const trouver = (e) => e.target.closest ? e.target.closest("[data-mot]") : null;
  document.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "touch") trouver(e) ? ouvrir(trouver(e)) : fermer();
  });
  document.addEventListener("focusin", (e) => trouver(e) ? ouvrir(trouver(e)) : fermer());
  document.addEventListener("click", (e) => trouver(e) ? ouvrir(trouver(e)) : fermer());
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") fermer(); });
  window.addEventListener("scroll", placer, { passive: true, capture: true });
})();
