// Kregg analyse une position en continu, comme un moteur d'échecs. Plusieurs copies cherchent ensemble (cerveau-match.js) et se
// partagent le travail. Ici, on rassemble leurs idées. La recherche elle-même est dans moteur/src/analyse.rs.
const analyse = {
  // Jusqu'à tant de secondes : combien d'équipes adverses pour chercher, et combien pour noter. Une première idée tout de suite,
  // l'essentiel en 3 s, puis des petits ajustements. Il passe plus tôt à l'étape suivante s'il n'a plus rien à essayer.
  ETAPES: [[0.15, 8, 48], [0.5, 24, 96], [1.1, 64, 240], [2.6, 160, 720], [6, 320, 1500], [Infinity, 640, 3000]],
  FIN: 3,                     // secondes : son conseil est prêt
  CALME: 1.5,                 // son meilleur coup est « stable » quand il n'a pas changé depuis ce temps
  ARRET: 6,                   // après 3 s, il continue les petits ajustements, et s'arrête quand rien n'a changé depuis ce temps
  LIMITE: 20,                 // ou de toute façon après ce temps
  TRANCHES: [[0.3, 25], [3, 80], [Infinity, 120]],            // jusqu'à tant de secondes : millisecondes entre deux partages d'idées
  VOIR: 100,                  // millisecondes entre deux mises à jour de l'écran (la moitié moins souvent ensuite)
  FINALISTES: 8,              // idées notées devant le jury
  UNITE: 7,                   // nombres pour décrire une unité

  // Un joueur écrit par Rust : énergie, relances, 3 cartes, puis ses unités. Rend [joueur, place du nombre suivant].
  lireJoueur(l, i) {
    const fin = i + 6 + l[i + 5] * this.UNITE, unites = [];
    for (let k = i + 6; k < fin; k += this.UNITE) unites.push({ nom: l[k], case: l[k + 1], tiers: [1, 2, 3].filter((t) => l[k + 2] >> t & 1), gear: l[k + 3], neuve: Boolean(l[k + 4]), offerte: Boolean(l[k + 5]), gear_neuf: Boolean(l[k + 6]) });
    const j = { energie: l[i], relances: l[i + 1], main: l.slice(i + 2, i + 5), unites, nombres: l.slice(i, fin) };
    // Les mêmes unités avec les mêmes améliorations : la même ligne, peu importe les cases et les Gears.
    j.achats = unites.map((u) => u.nom + ":" + u.tiers.join("")).sort().join();
    j.cle = unites.map((u) => [u.nom, u.case, u.tiers.join(""), u.gear].join(":")).sort().join();
    return [j, fin];
  },
  // La réponse d'une copie : voir « ecrire » dans moteur/src/analyse.rs.
  lire(l) {
    const note = (i) => ({ n: l[i], chances: l[i + 1], manche: l[i + 2] });
    const r = { combats: l[0], recherche: l[1], epuise: Boolean(l[2]), actuel: note(3), idees: [], jugees: [], relances: [] };
    let i = 6;
    const liste = (dans, nombres, faire) => { for (let n = l[i++]; n > 0; n--) { const [joueur, suite] = this.lireJoueur(l, i + nombres); dans.push({ ...faire(i), joueur }); i = suite; } };
    liste(r.idees, 1, (k) => ({ force: l[k] }));
    liste(r.jugees, 3, note);
    r.repere = l[i++];
    liste(r.relances, 3, (k) => ({ mains: l[k], chances: l[k + 1], ecart: l[k + 2] }));
    return r;
  },

  // Rassemble ce que les copies ont trouvé. copies : la dernière réponse de chacune.
  // tout : garde aussi les idées qui ne diffèrent que par le placement (quand il n'y a rien à acheter).
  fondre(copies, fixe, tout) {
    const recherche = Math.max(...copies.map((r) => r.recherche)), idees = new Map(), part = (v) => Math.max(0, Math.min(1, v / 10000));
    for (const r of copies) if (r.recherche === recherche) for (const x of r.idees) idees.set(x.joueur.cle, { joueur: x.joueur, force: x.force });
    // Le jury est partagé entre les copies : on fait la moyenne de leurs notes. Équipe adverse décidée d'avance : elles ont toutes la même.
    const additionner = (l) => { const n = l.reduce((s, x) => s + x.n, 0), somme = (cle) => l.reduce((s, x) => s + x[cle] * x.n, 0) / Math.max(1, n); return { n, chances: somme("chances"), manche: somme("manche") }; };
    const notes = new Map();
    for (const r of copies) for (const x of r.jugees) notes.set(x.joueur.cle, [...(notes.get(x.joueur.cle) || []), x]);
    let plein = 0;
    for (const [cle, l] of notes) { const t = additionner(l); notes.set(cle, t); plein = Math.max(plein, t.n); }
    const jugees = [...idees.values()].filter((x) => (notes.get(x.joueur.cle)?.n || 0) >= Math.max(1, 0.7 * plein));
    // Une idée pas encore notée : on enlève à sa note de recherche la chance que les autres avaient eue.
    const chance = jugees.length ? jugees.reduce((s, x) => s + x.force - notes.get(x.joueur.cle).chances, 0) / jugees.length : 0;
    for (const x of idees.values()) {
      const t = notes.get(x.joueur.cle), jugee = jugees.includes(x);
      Object.assign(x, { jugee, chances: jugee ? t.chances : x.force - chance, manche: jugee ? t.manche : null, choix: jugee ? (t.chances * t.n + (x.force - chance) * recherche) / (t.n + recherche) : x.force - chance });
    }
    const triees = [...idees.values()].sort((a, b) => b.choix - a.choix), lignes = [];
    for (const x of triees) if (tout || !lignes.some((l) => l.joueur.achats === x.joueur.achats)) lignes.push(x);
    // À noter ensuite : la meilleure de chaque ligne, puis les suivantes.
    const finalistes = [...lignes.slice(0, 5), ...triees.filter((x) => !lignes.includes(x))].slice(0, this.FINALISTES).sort((a, b) => b.choix - a.choix).map((x) => x.joueur);
    lignes.sort((a, b) => b.chances - a.chances);
    const l = lignes.map((x) => ({ relance: false, chances: part(x.chances), manche: x.manche === null ? null : part(x.manche), joueur: x.joueur, jugee: x.jugee }));
    // Les relances. Chaque copie a ses mains et son jury : on additionne ce que chacune gagne sur le meilleur plan.
    const relances = new Map();
    for (const r of copies) if (r.repere >= 0) for (const e of r.relances) {
      const d = relances.get(e.joueur.achats) || { mains: 0, somme: 0, carres: 0 }, ecart = e.chances - r.repere;
      relances.set(e.joueur.achats, { joueur: e.joueur, mains: d.mains + e.mains, somme: d.somme + e.mains * ecart, carres: d.carres + e.mains * (e.ecart ** 2 + ecart ** 2) });
    }
    for (const e of relances.values()) {
      if (e.mains < 10) continue;
      const m = e.somme / e.mains;
      l.push({ relance: true, chances: part(m + lignes[0].chances), manche: null, joueur: e.joueur, jugee: true, mains: e.mains, hasard: Math.sqrt(Math.max(0, e.carres / e.mains - m * m) / e.mains) / 10000 });
    }
    // Relancer coûte une relance : à égalité ou presque, il préfère jouer (comme en match).
    const valeur = (x) => x.chances - (x.relance ? 0.005 : 0);
    l.sort((a, b) => valeur(b) - valeur(a));
    const actuel = additionner(copies.map((r) => r.actuel));
    return { lignes: l, finalistes, combats: copies.reduce((s, r) => s + r.combats, 0), equipes: fixe ? 1 : recherche + plein, epuise: copies.every((r) => r.epuise),
      actuel: { chances: part(actuel.chances), manche: part(actuel.manche) } };
  },

  // K : ce que la page donne sur Kregg (app.py). groupes : des équipes de copies, une fonction (ordre, contenu) par copie. Une seule
  // équipe cherche à la fois. L'autre est prête : une nouvelle position n'attend pas que l'ancienne finisse son calcul. voir(r) reçoit les idées dix fois par seconde.
  preparer(K, groupes, voir) {
    const adresse = (a) => new URL(a, location.href).href, dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
    const equipes = groupes.map((demandes) => ({ demandes, pret: null, travail: null }));
    let tour = 0, reveiller = () => {};
    const suivant = () => { reveiller(); return ++tour; };          // l'analyse en cours s'arrête tout de suite, même si elle dormait
    const charger = (e) => (e.pret ??= Promise.all(e.demandes.map((d) => d("charger", { cerveau: adresse(K.cerveau), moteur: adresse(K.moteur), regles: K.regles }))));
    async function chercher(position, moi, equipe) {
      const { demandes } = equipe, N = demandes.length;
      await charger(equipe);
      if (moi !== tour) return;
      const arret = new Promise((ok) => { reveiller = ok; }), pause = (ms) => Promise.race([dormir(ms), arret]);
      const graine = Math.floor(Math.random() * 2 ** 31), copies = demandes.map(() => null), fixe = position.mode >= 2;
      await Promise.all(demandes.map((d, rang) => d("analyser", { ...position, graine, rang, copies: N })));
      const debut = performance.now(), temps = () => (performance.now() - debut) / 1000;
      let fini = false, montre = false, meilleure = "", depuis = 0, idees = null, version = 0, etape = 0;
      const rassembler = () => {
        const r = analyse.fondre(copies.filter(Boolean), fixe, position.mode === 3), cles = r.finalistes.map((j) => j.cle).join("/");
        const [, recherche] = analyse.ETAPES[etape], pret = r.epuise && copies.every((c) => c && (fixe || c.recherche === recherche) && c.cles === idees?.cles);
        if (pret && etape < analyse.ETAPES.length - 1) etape++;
        r.complet = pret && (fixe || etape === analyse.ETAPES.length - 1 && recherche === analyse.ETAPES[etape][1]);
        if (cles !== idees?.cles) { idees = { cles, nombres: r.finalistes.map((j) => j.nombres) }; version++; }
        return r;
      };
      const travail = demandes.map(async (d, n) => {
        let recue = 0;
        while (!fini && moi === tour) {
          const t = temps(), nouvelles = recue !== version, cles = idees?.cles;
          etape = Math.max(etape, analyse.ETAPES.findIndex(([fin]) => t < fin));
          const [, recherche, jury] = analyse.ETAPES[etape];
          recue = version;
          const reponse = analyse.lire(await d("avancer", { duree: analyse.TRANCHES.find(([fin]) => t < fin)[1], equipes: [recherche, Math.ceil(jury / N)], idees: nouvelles ? idees.nombres : null }));
          copies[n] = { ...reponse, cles };
          if (copies.every(Boolean)) rassembler();
          if (reponse.epuise) await pause(30);        // plus rien à essayer : il laisse le processeur tranquille en attendant les autres
        }
      });
      const montrer = async () => {
        while (moi === tour && !copies.some((r) => r?.idees.length)) await pause(5);         // la première idée, dès qu'il en a une
        while (moi === tour) {
          const r = rassembler(), t = temps(), mieux = r.lignes[0], ici = mieux.relance + mieux.joueur.cle;
          if (ici !== meilleure) { meilleure = ici; depuis = t; }
          fini = (t >= analyse.FIN && t - depuis >= analyse.ARRET) || t >= analyse.LIMITE || r.complet;
          if (!montre) { montre = true; for (const e of equipes) charger(e).catch(() => {}); }      // l'autre équipe se prépare
          voir({ ...r, secondes: t, fini, stable: t - depuis >= analyse.CALME || r.complet });
          if (fini) return;
          await pause(t < analyse.FIN ? analyse.VOIR : 2 * analyse.VOIR);
        }
      };
      await Promise.all([montrer(), ...travail]);
    }
    return {
      // Une nouvelle position remplace l'ancienne : les copies qui cherchaient finissent leur petit bout de travail, puis s'arrêtent.
      async chercher(position) {
        const moi = suivant();
        let equipe;
        while (moi === tour && !(equipe = equipes.find((e) => !e.travail))) await Promise.race(equipes.map((e) => e.travail));
        if (moi !== tour) return;
        equipe.travail = chercher(position, moi, equipe).catch((erreur) => { if (moi === tour) { suivant(); voir({ erreur }); } }).finally(() => { equipe.travail = null; });
        await equipe.travail;
      },
      arreter() { suivant(); },
    };
  },
};
