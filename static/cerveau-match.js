// Kregg réfléchit ici, à côté de la page, pendant que tu fais tes achats. Il est en Rust : moteur.wasm (dossier moteur/).
// Il ne reçoit que ce qu'il a le droit de savoir : voir « situation » dans ia/reflexion.py.
const PLACE = 20000;                              // nombres réservés pour sa réponse
let rust = null, ia = 0, sortie = 0, bilan = 0, analyse = 0;

function ranger(Genre, valeurs) {
  const ici = rust.reserver(valeurs.length * Genre.BYTES_PER_ELEMENT);
  new Genre(rust.memory.buffer, ici, valeurs.length).set(valeurs);
  return ici;
}
async function lire(adresse) {
  const reponse = await fetch(adresse);
  if (!reponse.ok) throw new Error("fichier introuvable : " + adresse);
  return reponse.arrayBuffer();
}

const ORDRES = {
  async charger({ cerveau, moteur, regles }) {
    const [octets, code] = await Promise.all([lire(cerveau), lire(moteur)]), poids = new Float32Array(octets);
    rust = (await WebAssembly.instantiate(code, {})).instance.exports;
    ia = rust.preparer(ranger(Float64Array, regles), regles.length, ranger(Float32Array, poids), poids.length);
    if (!ia) throw new Error("cerveau d'une autre version");
    sortie = ranger(Int32Array, new Int32Array(PLACE));
  },
  // carte : 40 lettres. toi, kregg : 6 numéros d'unités puis 2 numéros de Gears. bloques : les améliorations que Kregg n'a pas, unité par unité.
  // Rend les places, dans son deck, des deux unités avec lesquelles il préfère commencer.
  nouveau({ carte, toi, kregg, bloques }) {
    const mettre = (deck, b) => { rust.nouveau_match(ia, ranger(Int32Array, [...[...carte].map((c) => c.charCodeAt(0)), 1, ...toi, ...deck])); rust.bloquer(ia, ranger(Int32Array, b)); };
    mettre(kregg, bloques);
    const depart = rust.choisir_depart(ia, Math.floor(Math.random() * 2 ** 31));
    if (depart < 0) throw new Error("aucune paire de départ possible");
    const a = Math.floor(depart / 6), b = depart % 6, ordre = [0, 1, 2, 3, 4, 5];
    [ordre[0], ordre[a]] = [ordre[a], ordre[0]];
    [ordre[1], ordre[b]] = [ordre[b], ordre[1]];
    mettre([...ordre.map((i) => kregg[i]), kregg[6], kregg[7]], ordre.map((i) => bloques[i]));
    return ordre;
  },
  // Pour « Mes matchs » : Kregg prend ta place (camp 0), avec ton deck tel que tu l'as joué, et tes améliorations. camp 1 : il garde la sienne.
  prendre({ carte, toi, kregg, bloques, camp = 0 }) {
    rust.nouveau_match(ia, ranger(Int32Array, [...[...carte].map((c) => c.charCodeAt(0)), camp, ...toi, ...kregg]));
    rust.bloquer(ia, ranger(Int32Array, bloques));
  },
  // Beaucoup de combats d'un coup. Chaque équipe : 6 nombres par unité. Rend [gagnant (-1 = égalité), part de PV restante] pour chacun.
  essayer({ carte, fiches, combats }) {
    if (!bilan) bilan = ranger(Int32Array, new Int32Array(1000));
    const f = ranger(Float64Array, fiches), c = ranger(Uint8Array, [...carte].map((l) => l.charCodeAt(0))), pions = ranger(Int32Array, new Int32Array(72));
    return combats.map(({ unites, premier }) => {
      new Int32Array(rust.memory.buffer, pions, unites.length).set(unites);
      const g = rust.combattre(f, pions, unites.length / 6, c, 1, premier, bilan, 1000), b = new Int32Array(rust.memory.buffer, bilan, 1000);
      let pv = 0, total = 0;
      for (let i = 4; i < 4 + 7 * Math.min(b[3], 142); i += 7) if (b[i] === g) { pv += b[i + 1]; total += b[i + 2]; }
      return [g, total ? pv / total : 0];
    });
  },
  // Compare une manche déjà jouée à ce qu'il aurait trouvé (voir jugement.js).
  juger({ situation, reglages: [adversaires, essais, juges] }) {
    const n = rust.juger_manche(ia, ranger(Int32Array, situation), situation.length, adversaires, essais, juges, Math.floor(Math.random() * 2 ** 31), sortie, PLACE);
    if (n > PLACE) throw new Error("réponse trop longue");
    return [...new Int32Array(rust.memory.buffer, sortie, n)];
  },
  // Plusieurs façons de jouer la même manche, notées contre les mêmes équipes : [chances de gagner le match, écart avec la première, incertitude, part des manches gagnées].
  comparer({ situation, joueurs, juges }) {
    const nombres = [...situation, joueurs.length, ...joueurs.flat()];
    rust.comparer_plans(ia, ranger(Int32Array, nombres), nombres.length, juges, Math.floor(Math.random() * 2 ** 31), sortie, PLACE);
    const l = new Int32Array(rust.memory.buffer, sortie, 4 * joueurs.length);
    return joueurs.map((_, i) => [l[4 * i] / 1000, l[4 * i + 1] / 1e4, l[4 * i + 2] / 1e4, l[4 * i + 3] / 1000]);
  },
  // Note chaque coup de cette manche.
  juger_coups({ situation, reglages: [adversaires, essais, mains, juges] }) {
    const n = rust.juger_coups(ia, ranger(Int32Array, situation), situation.length, adversaires, essais, mains, juges, Math.floor(Math.random() * 2 ** 31), sortie, PLACE);
    if (n > PLACE) throw new Error("réponse trop longue");
    return [...new Int32Array(rust.memory.buffer, sortie, n)];
  },
  // L'analyse en continu du simulateur (voir analyse.js et moteur/src/analyse.rs). Une seule à la fois : la nouvelle remplace l'ancienne.
  analyser({ carte, toi, kregg, bloques, situation, mode, graine, rang, copies }) {
    if (analyse) rust.arreter(analyse);
    rust.nouveau_match(ia, ranger(Int32Array, [...[...carte].map((c) => c.charCodeAt(0)), 0, ...toi, ...kregg]));
    rust.bloquer(ia, ranger(Int32Array, bloques));
    analyse = rust.commencer(ia, ranger(Int32Array, situation), situation.length, mode, rang, copies, graine, Math.floor(Math.random() * 2 ** 31));
  },
  // Cherche pendant « duree » millisecondes. idees : les meilleures de toutes les copies, à noter devant le jury (rien si ce sont les mêmes).
  avancer({ duree, equipes: [recherche, jury], idees }) {
    const debut = performance.now();
    if (idees) { const l = [idees.length, ...idees.flat()]; rust.juger_idees(ia, analyse, ranger(Int32Array, l), l.length); }
    let n, combats = 40, avant = debut;
    do {
      n = rust.avancer(ia, analyse, Math.round(combats), recherche, jury, sortie, PLACE);
      // Des bouts d'environ 15 ms : certains combats sont dix fois plus longs à calculer que d'autres.
      const maintenant = performance.now();
      combats = Math.max(20, Math.min(600, combats * Math.min(4, 15 / Math.max(0.1, maintenant - avant))));
      avant = maintenant;
    } while (performance.now() - debut < duree && !new Int32Array(rust.memory.buffer, sortie, 3)[2]);
    if (n > PLACE) throw new Error("réponse trop longue");
    return [...new Int32Array(rust.memory.buffer, sortie, n)];
  },
  // plus : finalistes, adversaires malins, prévoit, logique, marge, dernier regard, adversaire qui réfléchit, puis les manches d'avance (voir « regler » dans moteur/src/lib.rs).
  reflechir({ situation, reglages: [adversaires, essais, mains, ...plus] }) {
    rust.regler(ia, ...Array.from({ length: 13 }, (_, i) => plus[i] || 0));
    const debut = performance.now(), graine = Math.floor(Math.random() * 2 ** 31);
    const n = rust.reflechir(ia, ranger(Int32Array, situation), situation.length, adversaires, essais, mains, graine, sortie, PLACE);
    if (n > PLACE) throw new Error("réponse trop longue");
    return { reponse: [...new Int32Array(rust.memory.buffer, sortie, n)], duree: (performance.now() - debut) / 1000 };
  },
  // Un ordre quand plusieurs Kregg réfléchissent ensemble (voir ensemble.js, et « ensemble » dans moteur/src/lib.rs).
  ensemble({ ordre, nombres, plus }) {
    if (ordre === 0) rust.regler(ia, ...Array.from({ length: 13 }, (_, i) => plus[i] || 0));
    const n = rust.ensemble(ia, ordre, ranger(Int32Array, nombres), nombres.length, sortie, PLACE);
    if (n > PLACE) throw new Error("réponse trop longue");
    return [...new Int32Array(rust.memory.buffer, sortie, n)];
  },
};

onmessage = async ({ data }) => {
  try {
    postMessage({ numero: data.numero, resultat: await ORDRES[data.genre](data) });
  } catch (erreur) {
    postMessage({ numero: data.numero, erreur: String(erreur.message || erreur) });
  }
};
