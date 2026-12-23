// Kregg note ta manche, comme un moteur d'échecs. Il compare ce que tu as joué au meilleur plan qu'il trouve avec les mêmes cartes,
// contre beaucoup d'équipes adverses imaginées : il juge ta décision, pas le résultat du combat. Voir ia/noter.py et recherche.rs (juger).
const jugement = {
  // Chances de gagner le match laissées passer, jusqu'à cette limite.
  ECHELLE: [[0.02, "excellent"], [0.05, "correct"], [0.10, "ok"], [0.20, "imprecision"], [2, "blunder"]],

  // Prépare le calcul, à côté de la page. Rend une fonction : (match, numéro de la manche) -> le jugement, rangé dans la manche.
  preparer(PAGE) {
    const adresse = (a) => new URL(a, location.href).href, cles = (o, f) => Object.fromEntries(Object.entries(o).map(([n, v]) => [n, f(v)]));
    let regles, kregg, pret = null, file = Promise.resolve();
    function ouvrir(fichier) {
      const ouvrier = new Worker(PAGE.static + fichier, { type: "module" }), attentes = {};
      let numero = 0;
      ouvrier.onmessage = ({ data }) => { const { ok, non } = attentes[data.numero]; delete attentes[data.numero]; data.erreur ? non(new Error(data.erreur)) : ok(data.resultat); };
      return (genre, contenu = {}) => new Promise((ok, non) => { attentes[++numero] = { ok, non }; ouvrier.postMessage({ genre, numero, ...contenu }); });
    }
    function charger() {
      [regles, kregg] = [ouvrir("moteur-match.js"), ouvrir("cerveau-match.js")];
      return Promise.all([regles("charger", { python: cles(PAGE.python, adresse) }), kregg("charger", { cerveau: adresse(PAGE.cerveau), moteur: adresse(PAGE.moteur), regles: PAGE.regles })]);
    }
    async function calculer(match, n) {
      const manche = match.manches[n], deja = manche.jugement;
      if (deja && deja.cerveau === PAGE.version && deja.moteur === PAGE.version_moteur) return deja;
      await (pret ??= charger());
      const lettres = PAGE.cartes[match.carte], numeros = (d) => [...d.unites.map((x) => PAGE.noms.indexOf(x)), ...d.gears.map((g) => PAGE.cles_gears.indexOf(g) + 1)];
      const situation = await regles("a_noter", { question: { match, numero: n, stats: PAGE.stats, couts: PAGE.couts, carte: lettres, noms_gears: cles(PAGE.gears, (g) => g.nom) } });
      await kregg("prendre", { carte: lettres.join(""), toi: numeros(match.toi), kregg: numeros(match.kregg), bloques: tiers.bloques(match.toi) });
      const plans = await regles("jugement", { reponse: await kregg("juger", { situation, reglages: PAGE.reflexion.juger }) });
      // Un écart plus petit que l'incertitude du calcul ne compte pas.
      const gain = ({ gain, hasard }) => (gain > 2 * hasard ? gain : 0), [joue, place, trouve] = plans, perte = Math.max(gain(place), gain(trouve));
      const brillant = !perte && trouve.gain < -0.03 && trouve.gain < -3 * trouve.hasard;
      const mieux = perte ? (gain(place) >= gain(trouve) ? place : trouve) : null;
      return manche.jugement = { cerveau: PAGE.version, moteur: PAGE.version_moteur, note: brillant ? "brillant" : jugement.ECHELLE.find(([limite]) => perte <= limite)[1],
        perte: Math.round(perte * 1000) / 1000, placement: Math.round(gain(place) * 1000) / 1000, equipe: mieux && mieux.equipe,
        conseils: mieux ? jugement.ecarts(joue.equipe, mieux.equipe, PAGE) : [] };
    }
    // Un seul calcul à la fois.
    return (match, n) => { const r = file.then(() => calculer(match, n)); file = r.catch(() => {}); return r; };
  },

  // Ce qui change entre ton équipe et la sienne, en phrases.
  ecarts(tienne, sienne, PAGE) {
    const l = [], de = (equipe, u) => equipe.find((v) => v.nom === u.nom), tiers = (u) => u.tiers.map((t) => "T" + t).join(" et ") || "aucune amélioration", gear = (u) => PAGE.gears[u.gear].nom;
    for (const u of sienne) {
      const a = de(tienne, u);
      if (!a) { l.push(`Poser ${u.nom}${u.tiers.length ? ` avec ${tiers(u)}` : ""} en ${nomCase(u.x, u.y)}${u.gear ? `, avec ${gear(u)}` : ""}`); continue; }
      if (a.x !== u.x || a.y !== u.y) l.push(`${u.nom} en ${nomCase(u.x, u.y)} au lieu de ${nomCase(a.x, a.y)}`);
      if (tiers(a) !== tiers(u)) l.push(`${u.nom} : ${tiers(u)} au lieu de ${tiers(a)}`);
      if (a.gear !== u.gear) l.push(u.gear ? `${gear(u)} sur ${u.nom}` : `Pas de Gear sur ${u.nom}`);
    }
    for (const a of tienne) if (!de(sienne, a)) l.push(`Ne pas acheter ${a.nom}`);
    return l;
  },

  rond(creer, note) {
    const r = creer("span", { className: `pastille p-${note}`, title: PASTILLES[note][1] }, PASTILLES[note][0]);
    r.setAttribute("role", "img");
    r.setAttribute("aria-label", PASTILLES[note][1]);
    return r;
  },
  // Le bloc à afficher. voir : montre le combat avec l'équipe conseillée (facultatif).
  montrer(creer, j, voir) {
    const p = (v) => Math.round(v * 100) + " %", gros = j.perte > 0.02, texte = j.note === "brillant" ? "Kregg n'a rien trouvé d'aussi bon." : !gros ? "Kregg n'a pas trouvé nettement mieux."
      : `Tu laisses passer ${p(j.perte)} de chances de gagner le match. ` + (j.placement >= j.perte - 0.02 ? "Tes achats étaient bons : c'est le placement." : j.placement > 0.02 ? `Le placement compte pour ${p(j.placement)}, le reste vient des achats.` : "Le placement allait : ce sont les achats.");
    return creer("div", { className: "jugement" }, creer("p", {}, jugement.rond(creer, j.note), creer("b", {}, PASTILLES[j.note][1]), creer("span", {}, texte)),
      ...(gros ? [creer("ul", {}, ...j.conseils.map((t) => creer("li", {}, t)))] : []), ...(gros && voir ? [voir(j.equipe)] : []));
  },
};
