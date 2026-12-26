// Montre un coup de Kregg sur le plateau : la carte qui tombe sur sa case, l'unité qui se déplace, l'amélioration, le Gear, la relance, « prêt ».
// P : le plateau (voir creerScene dans plateau.js). Les objets qui volent sont de simples éléments de page, posés par-dessus l'arène.
import { JAUNE } from "./plateau.js";

const attendre = (ms) => new Promise((ok) => setTimeout(ok, ms));

// PAGE : les données de la page. cadre : l'élément qui contient l'arène.
export function creerRejeu(P, cadre, PAGE) {
  const calque = document.createElement("div");
  calque.className = "rejeu"; calque.setAttribute("aria-hidden", "true");
  cadre.append(calque);
  let tour = 0;                                // change à chaque nouveau coup : l'animation d'avant s'arrête

  const image = (src, nom) => {
    if (!src) { const s = document.createElement("b"); s.textContent = nom.split(" ").map((m) => m[0]).join(""); return s; }
    const i = new Image(); i.src = src; i.alt = ""; return i;
  };
  function objet(classe, ...contenu) { const e = document.createElement("div"); e.className = classe; e.append(...contenu); calque.append(e); return e; }
  function bouton(icone, couleur) {
    const b = objet("bouton-geant " + couleur);
    b.innerHTML = `<svg><use href="#b-${icone}"/></svg>`;
    return b;
  }
  // Avec tous ses PV, comme au début d'un combat.
  function figurine(u) {
    const s = PAGE.stats[u.nom], pv = s.vie + s.amelioration_vie * u.tiers.length;
    return { ...u, tiers: [...u.tiers], cle: undefined, pv, pv_max: pv, bouclier: 0, mana: s.mana_depart, mana_max: s.mana_max };
  }
  const poseA = (e, [x, y]) => { e.style.left = x + "px"; e.style.top = y + "px"; };
  const milieu = (u, h = 0.35) => P.ecran(u.x + 0.5, u.y + 0.5, P.plat ? 0 : h);

  // etapes : voir coups.etapes. i : le numéro du coup.
  async function jouer(lettres, etapes, i) {
    const moi = ++tour, encore = () => moi === tour, { coup, unites: avant } = etapes[i], fini = etapes[i + 1].unites.map(figurine);
    calque.replaceChildren();
    const debut = avant.map(figurine), le = (l) => l.find((u) => u.camp === 1 && u.nom === coup.nom), case_ = coup.x === undefined ? null : { x: coup.x, y: coup.y, couleur: JAUNE, alpha: 1, vide: true };
    // Atterrir : l'unité est déjà au sol, il ne reste que le petit écrasement et la poussière.
    const montrer = (unites, plus = {}) => P.montrer({ terrain: lettres, unites, marques: [], ...plus }, true);
    const atterrir = (u) => { if (u && !P.calme) u.pose = performance.now() - 190; };
    const arriver = (plus) => { montrer(fini, plus); return le(fini); };
    const vite = P.calme;

    if (coup.genre === "poser") {
      montrer(debut, { marques: [case_] });
      if (vite) return arriver({ marques: [case_] });
      const taille = P.largeur(coup.x + 0.5, coup.y + 0.5), [x, y] = milieu(coup), prix = document.createElement("span");
      prix.textContent = PAGE.couts[coup.nom];
      const nom = document.createElement("small"); nom.textContent = coup.nom;
      const carte = objet("carte-volante", image(PAGE.images[coup.nom], coup.nom), prix, nom);
      carte.style.width = taille * 1.35 + "px"; poseA(carte, [x, y]);
      const haut = -(y + taille * 2);
      await carte.animate([{ transform: `translate(-50%, -50%) translateY(${haut}px) rotate(-14deg) scale(1.25)` }, { transform: `translate(-50%, -50%) translateY(${haut * 0.35}px) rotate(5deg) scale(1.2)`, offset: 0.55 }, { transform: "translate(-50%, -50%) scale(1)" }],
        { duration: 620, easing: "cubic-bezier(.5,0,.9,.6)", fill: "both" }).finished;
      if (!encore()) return;
      const u = arriver({ marques: [case_] });
      atterrir(u);
      carte.animate([{ opacity: 1, transform: "translate(-50%, -50%) scale(1)" }, { opacity: 0, transform: "translate(-50%, -50%) scale(1.5, .5)" }], { duration: 200, fill: "both" });
    } else if (coup.genre === "deplacer") {
      const u = le(debut), arrivee = le(fini);
      if (!u) return arriver();
      const ancienne = { x: u.x, y: u.y, couleur: "#ffffff", alpha: 0.7, vide: true }, de = [u.x, u.y];
      const plus = { marques: [ancienne, case_], plats: [() => P.fleche(...de, arrivee.x, arrivee.y, JAUNE, 0.35)] };
      montrer(debut, plus);
      if (vite) return arriver(plus);
      await attendre(260);
      const depart = performance.now(), duree = 700;
      u.porte = true;
      while (encore()) {
        const p = Math.min(1, (performance.now() - depart) / duree), q = p * p * (3 - 2 * p);
        u.x = de[0] + (arrivee.x - de[0]) * q; u.y = de[1] + (arrivee.y - de[1]) * q;
        if (p === 1) break;
        await new Promise(requestAnimationFrame);
      }
      if (!encore()) return;
      atterrir(arriver(plus));
    } else if (coup.genre === "tier" || coup.genre === "gear") {
      const u = le(debut), src = coup.genre === "tier" ? PAGE.tiers[coup.nom]?.[coup.tier - 1] : PAGE.gears[coup.gear]?.image, plus = u ? { marques: [{ x: u.x, y: u.y, couleur: JAUNE, alpha: 1, vide: true }] } : {};
      montrer(debut, plus);
      if (vite || !u) return arriver(plus);
      const taille = P.largeur(u.x + 0.5, u.y + 0.5), [x, y] = milieu(u), jeton = objet("jeton-volant " + coup.genre, image(src, coup.genre === "tier" ? "T" + coup.tier : coup.gear)), mot = document.createElement("small");
      mot.textContent = coup.genre === "tier" ? "T" + coup.tier : PAGE.gears[coup.gear].nom;
      jeton.append(mot);
      jeton.style.width = taille * 1.15 + "px"; poseA(jeton, [x, y]);
      const loin = coup.genre === "gear" ? -(y + taille * 1.5) : -taille * 1.15;
      await jeton.animate([{ opacity: coup.genre === "gear" ? 1 : 0, transform: `translate(-50%, -50%) translateY(${loin}px) scale(${coup.genre === "gear" ? 1 : 0.2})` },
        { opacity: 1, transform: `translate(-50%, -50%) translateY(${-taille * 1.15}px) scale(1.25)`, offset: 0.35 }, { opacity: 1, transform: `translate(-50%, -50%) translateY(${-taille * 1.15}px) scale(1.15)`, offset: 0.7 },
        { opacity: 0.2, transform: "translate(-50%, -50%) scale(.3)" }], { duration: 1050, easing: "ease-in-out", fill: "both" }).finished;
      if (!encore()) return;
      jeton.remove();
      const v = arriver(plus);
      if (v) v.change = performance.now();
    } else {
      montrer(debut);
      const icone = { relancer: "relancer", pret: "pret", revendre: "corbeille", reprendre: "annuler" }[coup.genre];
      if (!icone) return arriver();
      const b = bouton(icone, coup.genre === "pret" ? "vert" : ""), dessin = b.querySelector("svg");
      if (vite) return arriver();
      const mettre = (k) => `translate(-50%, -50%) scale(${k})`;
      await b.animate([{ opacity: 0, transform: mettre(0.3) }, { opacity: 1, transform: mettre(1.12), offset: 0.7 }, { opacity: 1, transform: mettre(1) }], { duration: 260, easing: "ease-out", fill: "both" }).finished;
      await attendre(140);
      if (!encore()) return;
      b.animate([{ transform: mettre(1) }, { transform: mettre(0.84) }, { transform: mettre(1.06) }, { transform: mettre(1) }], { duration: 300 });            // on appuie dessus
      if (coup.genre === "relancer") dessin.animate([{ rotate: "0deg" }, { rotate: "720deg" }], { duration: 900, easing: "cubic-bezier(.3,0,.2,1)" });
      if (coup.genre === "pret") { const onde = objet("onde"); onde.animate([{ opacity: 0.9, transform: mettre(0.6) }, { opacity: 0, transform: mettre(2.4) }], { duration: 700, delay: 120, easing: "ease-out", fill: "both" }); }
      await attendre(coup.genre === "relancer" ? 1050 : 950);
      if (!encore()) return;
      arriver();
      b.animate([{ opacity: 1, transform: mettre(1) }, { opacity: 0, transform: mettre(0.7) }], { duration: 220, fill: "both" });
    }
  }
  // Montre seulement un plateau, sans rien animer.
  const poser = (lettres, unites) => { tour++; calque.replaceChildren(); P.montrer({ terrain: lettres, unites: unites.map(figurine), marques: [] }, true); };
  return { poser, jouer: (...a) => jouer(...a).catch((erreur) => console.error(erreur)), arreter() { tour++; calque.replaceChildren(); } };
}
