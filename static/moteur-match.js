// Un match contre l'IA, calculé dans le navigateur, à côté de la page.
// Python (MicroPython) tient les règles. Le cerveau de l'IA est calculé ici : que des multiplications.
const MICROPYTHON = "https://cdn.jsdelivr.net/npm/@micropython/micropython-webassembly-pyscript@1.26.0/micropython.mjs";
const CACHE = 256;       // neurones par couche (voir ia/entrainer.py)
let partie = null, choix = null, note = null;

async function lire(adresse) {
  const reponse = await fetch(adresse);
  if (!reponse.ok) throw new Error("fichier introuvable");
  return reponse;
}

async function charger({ python, cerveau }) {
  const { loadMicroPython } = await import(MICROPYTHON);
  const mp = await loadMicroPython({ heapsize: 16 * 1024 * 1024 });
  for (const [nom, adresse] of Object.entries(python)) {
    mp.FS.writeFile(`/${nom}.py`, await (await lire(adresse)).text());
  }
  mp.runPython('import sys\nsys.path.append("/")\nimport partie, vue');
  partie = mp.globals.get("partie");
  const vue = mp.globals.get("vue");
  const poids = new Float32Array(await (await lire(cerveau)).arrayBuffer());
  let ici = 0;
  const prendre = (n) => { ici += n; return poids.subarray(ici - n, ici); };
  const reseau = (sorties) => [[vue.VUE, CACHE], [CACHE, CACHE], [CACHE, sorties]].map(([entrees, s]) => ({ poids: prendre(entrees * s), biais: prendre(s) }));
  choix = reseau(vue.ACTIONS);
  note = reseau(1);
  if (ici !== poids.length) throw new Error("cerveau d'une autre version");
}

function passer(couches, x) {
  couches.forEach(({ poids, biais }, k) => {
    const y = new Float64Array(biais.length);
    for (let i = 0; i < y.length; i++) {
      let s = biais[i];
      const d = i * x.length;
      for (let j = 0; j < x.length; j++) if (x[j]) s += poids[d + j] * x[j];
      y[i] = k < couches.length - 1 ? Math.tanh(s) : s;
    }
    x = y;
  });
  return x;
}

// L'IA joue sa manche. Rend ses décisions, montrées seulement après le combat.
function jouerIa() {
  const decisions = [];
  for (;;) {
    const [vue, permises] = JSON.parse(partie.vue_ia());
    const s = passer(choix, vue);
    const a = permises.reduce((m, i) => (s[i] > s[m] ? i : m));
    const total = permises.reduce((t, i) => t + Math.exp(s[i] - s[a]), 0);
    const chances = Math.max(0, Math.min(1, (passer(note, vue)[0] + 1) / 2));
    const [prete, phrase] = JSON.parse(partie.jouer_ia(a));
    // Elle voit le plateau de son côté : on écrit les cases vues du tien.
    const deTonCote = phrase.replace(/ en ([a-e])([1-4])$/, (_, x, rang) => ` en ${rang}${"edcba"["abcde".indexOf(x)]}`);
    decisions.push({ numero: a, phrase: deTonCote, confiance: 1 / total, chances });
    if (prete) return decisions;
  }
}

const ORDRES = {
  charger,
  nouvelle: (d) => JSON.parse(partie.nouvelle(JSON.stringify(d.partie))),
  agir: (d) => JSON.parse(partie.agir(JSON.stringify(d.action))),
  combattre: () => {
    const decisions = jouerIa();
    return { decisions, combat: JSON.parse(partie.combattre()), etat: JSON.parse(partie.etat()) };
  },
};

onmessage = async ({ data }) => {
  try {
    postMessage({ numero: data.numero, resultat: await ORDRES[data.genre](data) });
  } catch (erreur) {
    postMessage({ numero: data.numero, erreur: String(erreur.message || erreur) });
  }
};
