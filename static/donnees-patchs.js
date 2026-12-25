// La page « Patchs » de Kregg : ce qui a changé chaque jour, et ce que ça lui a vraiment apporté. Données : ia/patchs.py.
const enPoints = (p) => Math.round(400 * Math.log10(p / (1 - p)));                     // comme aux échecs : 55 % = +35, 76 % = +200
const ETATS_PATCH = { "en ligne": "en-ligne", "en cours": "en-cours", "remplacé": "remplace", "Kregg inchangé": "remplace" };

// Un progrès est sûr quand toute sa marge est au-dessus de 50 %.
function duelPatch(d) {
  const m = erreurType(d.gagnes, d.matchs), sens = d.gagnes - m > 0.5 ? "bon" : d.gagnes + m < 0.5 ? "mauvais" : "nul", signe = enPoints(d.gagnes);
  const place = (v) => Math.max(0, Math.min(100, (v - 0.35) / 0.3 * 100)) + "%";
  return el("div", { class: "duel-patch " + sens, "data-aide": `${pourcent(d.gagnes, 1)} ± ${virgule(m * 100)} sur ${nombre(d.matchs)} matchs.\nLe trait clair est la marge d'erreur, la ligne du milieu est 50 %.` },
    el("span", { class: "nom" }, el("strong", {}, d.nom), el("small", {}, `contre ${d.face}`)),
    el("span", { class: "jauge" }, el("i", { style: `left:${place(d.gagnes - m)};right:calc(100% - ${place(d.gagnes + m)})` }), el("b", { style: `left:${place(d.gagnes)}` })),
    el("span", { class: "chiffre" }, pourcent(d.gagnes, 1), el("small", {}, sens === "nul" ? "pas sûr" : `${signe > 0 ? "+" : "−"}${Math.abs(signe)} points`)));
}

PAGES.patchs = async () => {
  const p = await charger("patchs.json"), a = p.apprentissage, jour = (d) => new Date(d + "T12:00").toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
  const heure = a.reduce((x, y) => (Math.abs(y.heures - 1) < Math.abs(x.heures - 1) ? y : x)), fin = a[a.length - 1];
  const vitesse = (fin.niveau - heure.niveau) / (fin.heures - heure.heures);
  const gagnes = p.jours.flatMap((j) => j.duels).filter((d) => d.en_ligne);
  return [titre("Patchs", "Ce qui a changé chez Kregg chaque jour, et ce que ça lui a apporté. 200 points de plus = environ 76 % de victoires contre l'ancien."),
    el("div", { class: "tuiles-patch" },
      el("div", {}, el("small", {}, "Première heure d'entraînement"), el("b", {}, `+${heure.niveau}`), el("span", {}, "points")),
      el("div", {}, el("small", {}, "Ensuite"), el("b", {}, `+${Math.round(vitesse)}`), el("span", {}, "points par heure")),
      el("div", {}, el("small", {}, "Améliorations mises en ligne"), el("b", {}, gagnes.length), el("span", {}, "depuis la première nuit"))),
    el("div", { class: p.anciens.length ? "colonnes" : "" }, bloc("Son instinct, heure par heure", "Pendant la première nuit. Ses coups sans réfléchir, mesurés contre ses autres versions.",
        courbes({ titreX: "Entraînement", titreY: "Niveau", lireX: (v) => virgule(v) + " h", lireY: (v) => Math.round(v), hauteur: 250, points: true,
          series: [{ nom: "Niveau", couleur: COULEURS[0], valeurs: a.map((x) => ({ x: x.heures, y: x.niveau, aide: `(version ${x.version})` })) }] })),
      p.anciens.length ? bloc("Les anciens Kregg contre celui du site", `Leur part de victoires, en réfléchissant. Sous 50 %, l'ancien est moins fort. Référence : ${p.reference.nom}, ${jour(p.reference.jour)}.`,
        p.anciens.map((n) => duelPatch({ nom: `${jour(n.jour)}, ${n.nom}`, face: "le Kregg du site", gagnes: n.gagnes, matchs: n.matchs }))) : null),
    p.jours.map((j) => el("section", { class: "bloc patch" },
      el("h2", {}, jour(j.date), el("span", { class: "etat " + ETATS_PATCH[j.etat] }, j.etat)),
      el("h3", {}, j.titre),
      el("div", { class: "corps" }, el("ul", {}, j.change.map((c) => el("li", {}, c))), j.duels.length ? el("div", {}, j.duels.map(duelPatch)) : null),
      el("p", { class: "conclusion" }, j.conclusion)))];
};
