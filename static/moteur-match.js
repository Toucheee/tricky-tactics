// Un match contre Lorelei, calculé dans le navigateur, à côté de la page.
// Python (MicroPython) tient les règles du match. Lorelei est en Rust : moteur.wasm, fabriqué depuis moteur/.
const MICROPYTHON = "https://cdn.jsdelivr.net/npm/@micropython/micropython-webassembly-pyscript@1.26.0/micropython.mjs";
const PLACE = 20000;                              // nombres réservés pour sa réponse
let partie = null, rust = null, ia = 0, entree = 0, sortie = 0, reglages = null;

async function lire(adresse) {
  const reponse = await fetch(adresse);
  if (!reponse.ok) throw new Error("fichier introuvable : " + adresse);
  return reponse;
}

async function charger({ python, cerveau, moteur, regles, reflexion }) {
  reglages = reflexion;
  const [{ loadMicroPython }, poids, code, ...textes] = await Promise.all([
    import(MICROPYTHON), lire(cerveau).then((r) => r.arrayBuffer()), lire(moteur).then((r) => r.arrayBuffer()),
    ...Object.values(python).map((a) => lire(a).then((r) => r.text()))]);
  const mp = await loadMicroPython({ heapsize: 16 * 1024 * 1024 });
  Object.keys(python).forEach((nom, i) => mp.FS.writeFile(`/${nom}.py`, textes[i]));
  mp.runPython('import sys\nsys.path.append("/")\nimport partie');
  partie = mp.globals.get("partie");

  rust = (await WebAssembly.instantiate(code, {})).instance.exports;
  const ranger = (Genre, valeurs) => {
    const ici = rust.reserver(valeurs.length * Genre.BYTES_PER_ELEMENT);
    new Genre(rust.memory.buffer, ici, valeurs.length).set(valeurs);
    return [ici, valeurs.length];
  };
  ia = rust.preparer(...ranger(Float64Array, regles), ...ranger(Float32Array, new Float32Array(poids)));
  if (!ia) throw new Error("cerveau d'une autre version");
  [entree] = ranger(Int32Array, new Int32Array(200));
  [sortie] = ranger(Int32Array, new Int32Array(PLACE));
}

// Lorelei joue sa manche. Rend ses plans, montrés seulement après le combat.
function jouerIa() {
  const debut = performance.now(), situation = JSON.parse(partie.situation());
  new Int32Array(rust.memory.buffer, entree, situation.length).set(situation);
  const { adversaires, essais, mains } = reglages, graine = Math.floor(Math.random() * 2 ** 31);
  const n = rust.reflechir(ia, entree, situation.length, adversaires, essais, mains, graine, sortie, PLACE);
  if (n > PLACE) throw new Error("réponse trop longue");
  const reponse = [...new Int32Array(rust.memory.buffer, sortie, n)];
  const plans = JSON.parse(partie.jouer_ia(JSON.stringify(reponse)));
  // Elle voit le plateau de son côté : on écrit les cases vues du tien.
  for (const p of plans) {
    p.phrases = p.phrases.map((t) => t.replace(/ en ([a-e])([1-4])$/, (_, x, rang) => ` en ${rang}${"edcba"["abcde".indexOf(x)]}`));
  }
  return { plans, combats: reponse[0], duree: (performance.now() - debut) / 1000 };
}

const ORDRES = {
  charger,
  nouvelle: (d) => JSON.parse(partie.nouvelle(JSON.stringify(d.partie))),
  agir: (d) => JSON.parse(partie.agir(JSON.stringify(d.action))),
  combattre: () => {
    const pensee = jouerIa();
    return { pensee, combat: JSON.parse(partie.combattre()), etat: JSON.parse(partie.etat()) };
  },
};

onmessage = async ({ data }) => {
  try {
    postMessage({ numero: data.numero, resultat: await ORDRES[data.genre](data) });
  } catch (erreur) {
    postMessage({ numero: data.numero, erreur: String(erreur.message || erreur) });
  }
};
