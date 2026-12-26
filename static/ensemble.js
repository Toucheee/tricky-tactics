// Plusieurs Kregg réfléchissent ensemble, un par cœur du processeur. Chacun imagine ses propres équipes adverses et cherche seul, puis
// tous notent les plans de tous : un plan qui a eu de la chance chez l'un est démasqué par les autres.
// La même chose existe en Rust, pour les matchs d'essai : voir « tour_ensemble » dans moteur/src/recherche.rs.
window.kreggs = (function () {
  const RELANCER_SI = 5000, RELECTURES = 2, DEPARTAGES = 5, MONTRES = 4, LE_PLUS = 6;     // RELANCER_SI : en millionièmes, comme les notes
  const taille = (l, i) => 6 + 7 * l[i + 5];                              // un joueur en nombres : voir « ecrire_joueur » dans lib.rs
  const lireJoueurs = (l, i) => { const joueurs = []; while (i < l.length) { joueurs.push(l.slice(i, i + taille(l, i))); i += taille(l, i); } return joueurs; };
  const unites = (j) => Array.from({ length: j[5] }, (_, i) => j.slice(6 + 7 * i, 13 + 7 * i));
  const achats = (j) => unites(j).map((u) => u[0] + ":" + u[2]).sort().join();
  const chances = (note) => Math.trunc((Math.max(-1e6, Math.min(1e6, note)) + 1e6) / 2000);      // sur 1000
  const hasard = () => Math.floor(Math.random() * 2 ** 31);

  // tous : une fonction par Kregg, qui lui donne un ordre. Rend la même réponse que « reflechir » dans cerveau-match.js.
  // utile (facultatif) : dit si la réponse sert encore. Sinon il s'arrête en route et ne rend rien.
  async function reflechir(tous, { situation, reglages, utile = () => true }) {
    const debut = performance.now(), commune = hasard(), [adversaires, essais, mains, ...plus] = reglages, etapes = [];
    const ordre = (k, genre, nombres = []) => k("ensemble", { ordre: genre, nombres, plus });
    const moyenne = (l) => l.reduce((s, v) => s + v, 0) / l.length;
    let combats = 0;
    let avant = (await Promise.all(tous.map((k) => ordre(k, 0, [adversaires, essais, mains, commune, hasard(), ...situation]))))[0];
    async function noter(plans, genre) {
      const notes = await Promise.all(tous.map((k) => ordre(k, genre, [plans.length, ...plans.flat()])));
      return plans.map((_, i) => moyenne(notes.map((n) => n[i])));
    }
    async function voter(plans) {
      const notes = await noter(plans, 2);
      return plans.map((plan, i) => ({ plan, note: notes[i] })).sort((a, b) => b.note - a.note);
    }
    // Les meilleurs plans, et les idées du joueur (garder un Gear, dépenser moins...), départagés en jouant aussi la suite du match.
    async function departager(notes) {
      const idees = lireJoueurs(await ordre(tous[0], 6, notes[0].plan), 0), connus = new Set(notes.map((n) => n.plan.join()));
      const fins = await voter([...notes.slice(0, DEPARTAGES).map((n) => n.plan), ...idees.filter((i) => !connus.has(i.join()))]);
      const suite = await noter(fins.map((f) => f.plan), 5), pris = new Set(fins.map((f) => f.plan.join()));
      const total = fins.map((f, i) => [f, f.note + suite[i]]).sort((a, b) => b[1] - a[1]).map(([f]) => f);
      return [...total, ...notes.filter((n) => !pris.has(n.plan.join()))];
    }
    const sansDoublon = (plans) => [...new Map(plans.map((p) => [p.join(), p])).values()];
    for (;;) {
      if (!utile()) return null;
      const avis = await Promise.all(tous.map((k) => ordre(k, 1)));
      if (!utile()) return null;
      combats = avis.reduce((s, a) => s + a[0], 0);
      let notes = await voter(sansDoublon(avis.flatMap((a) => lireJoueurs(a, 4))));
      if (plus[7]) notes = await departager(notes);
      const tot = moyenne(avis.map((a) => a[1])), tard = moyenne(avis.map((a) => a[2])), relance = Math.max(tot, tard) > RELANCER_SI;
      let choix = notes[0];
      if (relance) choix = { plan: tot >= tard ? avant : choix.plan, note: choix.note + Math.max(tot, tard) };
      else for (let fois = 0; fois < RELECTURES; fois++) {
        // Chacun cherche une meilleure case pour une des unités arrivées dans la manche.
        const neuves = unites(choix.plan).flatMap((u, i) => (u[4] ? [i] : []));
        if (!neuves.length) break;
        const idees = await Promise.all(tous.map((k, n) => ordre(k, 3, [neuves[n % neuves.length], ...choix.plan])));
        const mieux = (await voter(sansDoublon([choix.plan, ...idees.filter((i) => i.length)])))[0];
        if (mieux.plan.join() === choix.plan.join()) break;
        choix = mieux;
      }
      // Pour montrer ce qu'ils ont comparé : le choix, puis les meilleurs plans avec d'autres achats.
      const compares = [relance ? notes[0] : choix];
      for (const n of notes) if (compares.length < MONTRES && !compares.some((c) => achats(c.plan) === achats(n.plan))) compares.push(n);
      etapes.push([Number(relance), chances(choix.note), ...avant, ...choix.plan, compares.length, ...compares.flatMap((c) => [chances(c.note), ...c.plan])]);
      if (!relance) return { reponse: [combats, etapes.length, ...etapes.flat()], duree: (performance.now() - debut) / 1000 };
      avant = (await Promise.all(tous.map((k) => ordre(k, 4, choix.plan))))[0];
    }
  }

  // ouvrir : démarre un programme à côté de la page et rend la fonction qui lui parle. Rend une fonction qui parle à tous les Kregg.
  // La moitié des cœurs annoncés : l'autre moitié n'existe que sur le papier, et la page a besoin de place.
  return function (ouvrir, combien = Math.max(1, Math.min(LE_PLUS, Math.floor((navigator.hardwareConcurrency || 2) / 2)))) {
    const tous = Array.from({ length: combien }, () => ouvrir("cerveau-match.js"));
    const chacun = (genre, contenu, l = tous) => Promise.all(l.map((k) => k(genre, contenu)));
    const ORDRES = {
      charger: (c) => chacun("charger", c),
      prendre: (c) => chacun("prendre", c),
      // Le premier choisit les deux unités de départ, les autres reçoivent son deck dans cet ordre.
      async nouveau(c) {
        const ordre = await tous[0]("nouveau", c);
        await chacun("prendre", { ...c, camp: 1, kregg: [...ordre.map((i) => c.kregg[i]), c.kregg[6], c.kregg[7]], bloques: ordre.map((i) => c.bloques[i]) }, tous.slice(1));
        return ordre;
      },
      reflechir: ({ utile, ...c }) => (utile && !utile() ? null : tous.length > 1 ? reflechir(tous, { ...c, utile }) : tous[0]("reflechir", c)),
    };
    // Une demande à la fois : une réflexion se fait en plusieurs allers-retours.
    let avant = Promise.resolve();
    return Object.assign((genre, contenu = {}) => {
      const ici = avant.then(() => (ORDRES[genre] ? ORDRES[genre](contenu) : tous[0](genre, contenu)));
      avant = ici.catch(() => {});
      return ici;
    }, { combien });
  };
})();
