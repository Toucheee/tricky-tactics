// L'accueil des testeurs : composer un deck, puis apprendre à noter les coups de Kregg sur une manche d'exemple, puis jouer.
(function () {
  const PAGE = JSON.parse(document.getElementById("donnees").textContent), EXEMPLE = JSON.parse(document.getElementById("exemple").textContent);
  const el = (id) => document.getElementById(id);
  const creer = (balise, options = {}, ...contenu) => { const e = Object.assign(document.createElement(balise), options); e.append(...contenu); return e; };
  const image = (adresse, titre, classe = "") => (adresse ? creer("img", { src: adresse, alt: titre, title: titre, className: classe }) : creer("span", { className: "initiales " + classe, title: titre }, titre.split(" ").map((mot) => mot[0]).join("")));
  const dessin = (nom) => { const s = creer("span", { className: "ico" }); s.innerHTML = `<svg aria-hidden="true"><use href="#b-${nom}"/></svg>`; return s; };

  // L'exemple n'est pas un match du testeur : ses notes restent à part, et ne partent jamais avec son fichier.
  const match = EXEMPLE, n = match.manches.length - 1, manche = match.manches[n], fini = () => manche.coups_kregg.every((_, i) => remarques.lire(manche, i));
  manche.remarques = memoire.lire("exemple", []).filter((r) => manche.coups_kregg[r.coup] === r.texte);

  let rejeu = null;          // l'arène, fabriquée quand l'exemple apparaît
  function montrerExemple() {
    el("etape-exemple").hidden = false;
    if (rejeu) return;
    const cadre = el("scene").querySelector(".cadre-arene");
    rejeu = Promise.all([import(PAGE.arene), import(PAGE.rejeu)]).then(([m, r]) => {
      const scene = m.creerScene(cadre, cadre.querySelector("table"), { gear: (cle) => PAGE.gears[cle].image, symbole: (nom, t) => PAGE.tiers[nom][t - 1], visage: (nom) => PAGE.images[nom] });
      el("scene").append(m.boutonsVue());
      const rejeu = r.creerRejeu(scene, cadre, PAGE);
      rejeu.poser(PAGE.cartes[match.carte], coups.etapes(PAGE, match, n)[0].unites);
      return rejeu;
    });
    rejeu.catch((erreur) => { console.error(erreur); el("avancee").textContent = "Your browser can't show the arena. Try an up-to-date Chrome, Edge or Firefox."; });
    el("coups-exemple").replaceChildren(remarques.liste({ creer, dessin, PAGE, image, match, numero: n, scene: el("scene"), garder: () => { memoire.ecrire("exemple", manche.remarques); avancer(); },
      voir: (i) => rejeu.then((r) => r.jouer(PAGE.cartes[match.carte], coups.etapes(PAGE, match, n), i)) }));
    avancer();
  }
  function avancer() {
    const faits = manche.coups_kregg.filter((_, i) => remarques.lire(manche, i)).length;
    el("avancee").textContent = fini() ? "That's all there is to it." : `${faits} of ${manche.coups_kregg.length} moves rated. You can skip the ones you're not sure about.`;
  }

  const createur = createurDeck({ PAGE, creer, image, changer: suivre, enregistre() {
    montrerExemple(); suivre(createur.etat());
    el("etape-exemple").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  } });
  // La suite apparaît une fois le deck enregistré. Le bouton pour jouer attend un deck complet.
  function suivre(etat) {
    if (etat.decks.length) montrerExemple();
    el("etape-jouer").hidden = !(etat.decks.length && etat.pret);
  }
  el("createur").append(createur.element);
})();
