// Les règles d'un match contre Kregg, calculées dans le navigateur par Python (MicroPython), à côté de la page.
// Kregg, lui, réfléchit dans cerveau-match.js.
const MICROPYTHON = "https://cdn.jsdelivr.net/npm/@micropython/micropython-webassembly-pyscript@1.26.0/micropython.mjs";
let partie = null;

async function lire(adresse) {
  const reponse = await fetch(adresse);
  if (!reponse.ok) throw new Error("fichier introuvable : " + adresse);
  return reponse.text();
}

// Joue la manche de Kregg. Rend ses plans, montrés seulement après le combat.
function jouerIa({ reponse, duree }) {
  const plans = JSON.parse(partie.jouer_ia(JSON.stringify(reponse)));
  // Il voit le plateau de son côté : on écrit les cases vues du tien.
  for (const p of plans) {
    p.phrases = p.phrases.map((t) => t.replace(/ en ([a-e])([1-4])$/, (_, x, rang) => ` en ${rang}${"edcba"["abcde".indexOf(x)]}`));
  }
  return { plans, combats: reponse[0], duree };
}

const ORDRES = {
  async charger({ python }) {
    const [{ loadMicroPython }, ...textes] = await Promise.all([import(MICROPYTHON), ...Object.values(python).map(lire)]);
    const mp = await loadMicroPython({ heapsize: 16 * 1024 * 1024 });
    Object.keys(python).forEach((nom, i) => mp.FS.writeFile(`/${nom}.py`, textes[i]));
    mp.runPython('import sys\nsys.path.append("/")\nimport partie');
    partie = mp.globals.get("partie");
  },
  nouvelle: (d) => ({ etat: JSON.parse(partie.nouvelle(JSON.stringify(d.partie))), situation: JSON.parse(partie.situation()) }),
  // Pour « Mes matchs » : ce que tu savais au début d'une manche, puis la réponse de Kregg jouée à ta place.
  avant: (d) => JSON.parse(partie.a_ta_place(JSON.stringify(d.question))),
  conseil: ({ reponse }) => JSON.parse(partie.conseil(JSON.stringify(reponse))),
  // L'exercice « Tes manches perdues » (voir manches-perdues.js).
  reprendre: (d) => JSON.parse(partie.reprendre(JSON.stringify(d.question))),
  agir_exercice: (d) => JSON.parse(partie.agir_exercice(JSON.stringify(d.action))),
  en_face: (d) => JSON.parse(partie.en_face(JSON.stringify(d.question))),
  reponse_en_face: ({ reponse }) => JSON.parse(partie.reponse_en_face(JSON.stringify(reponse))),
  plan_fini: () => JSON.parse(partie.plan_fini()),
  plan_de_ce_jour: (d) => JSON.parse(partie.plan_de_ce_jour(JSON.stringify(d.question))),
  // Pour noter une de tes manches (voir jugement.js).
  a_noter: (d) => JSON.parse(partie.a_noter(JSON.stringify(d.question))),
  jugement: ({ reponse }) => JSON.parse(partie.jugement(JSON.stringify(reponse))),
  a_noter_coup_par_coup: (d) => JSON.parse(partie.a_noter_coup_par_coup(JSON.stringify(d.question))),
  notes_des_coups: ({ reponse }) => JSON.parse(partie.notes_des_coups(JSON.stringify(reponse))),
  agir: (d) => JSON.parse(partie.agir(JSON.stringify(d.action))),
  combattre: (d) => {
    const pensee = jouerIa(d.plan), combat = JSON.parse(partie.combattre()), etat = JSON.parse(partie.etat());
    return { pensee, combat, etat, situation: etat.fini ? null : JSON.parse(partie.situation()) };
  },
};

onmessage = async ({ data }) => {
  try {
    postMessage({ numero: data.numero, resultat: await ORDRES[data.genre](data) });
  } catch (erreur) {
    postMessage({ numero: data.numero, erreur: String(erreur.message || erreur) });
  }
};
