// Fait tourner combat.py dans le navigateur, à côté de la page pour ne pas la bloquer.
// MicroPython = une petite version de Python faite pour le web.
const MICROPYTHON = "https://cdn.jsdelivr.net/npm/@micropython/micropython-webassembly-pyscript@1.26.0/micropython.mjs";
let python = null;

async function charger({ moteur, stats }) {
  const { loadMicroPython } = await import(MICROPYTHON);
  python = await loadMicroPython({ heapsize: 16 * 1024 * 1024 });
  const reponse = await fetch(moteur);
  if (!reponse.ok) throw new Error("combat.py introuvable");
  python.runPython(await reponse.text());
  python.globals.get("charger_stats")(JSON.stringify(stats));
}

const hasard = (liste) => liste[Math.floor(Math.random() * liste.length)];

// Essaie des placements pour tes unités (camp 0) et garde le meilleur.
function chercher({ equipes, carte }, duree) {
  const noter = python.globals.get("noter_equipe");
  const note = (e) => noter(JSON.stringify({ equipes: e, carte }));
  const libres = [];
  for (let y = 4; y < 8; y++) for (let x = 0; x < 5; x++) {
    if (!carte || ".P".includes(carte[y][x])) libres.push([x, y]);
  }
  const depart = note(equipes);
  let meilleur = { equipes, note: depart }, essais = 0;
  const fin = Date.now() + duree;
  while (Date.now() < fin) {
    // 1 essai sur 3 : tout au hasard. Sinon : on bouge une unité du meilleur placement.
    const essai = meilleur.equipes.map((u) => ({ ...u }));
    const miennes = essai.filter((u) => u.camp === 0);
    if (essais % 3 === 0) {
      const cases = [...libres].sort(() => Math.random() - 0.5);
      miennes.forEach((u, i) => { [u.x, u.y] = cases[i]; });
    } else {
      const u = hasard(miennes), [x, y] = hasard(libres);
      const occupant = miennes.find((a) => a.x === x && a.y === y);
      if (occupant) { occupant.x = u.x; occupant.y = u.y; }
      u.x = x; u.y = y;
    }
    const n = note(essai);
    essais++;
    if (n > meilleur.note) meilleur = { equipes: essai, note: n };
    if (essais % 5 === 0) postMessage({ genre: "avance", essais, reste: fin - Date.now() });
  }
  return { ...meilleur, depart, essais };
}

onmessage = async ({ data }) => {
  try {
    let resultat = null;
    if (data.genre === "charger") await charger(data);
    if (data.genre === "simuler") resultat = JSON.parse(python.globals.get("simuler")(JSON.stringify(data.demande)));
    if (data.genre === "chercher") resultat = chercher(data.demande, data.duree);
    postMessage({ genre: "reponse", numero: data.numero, resultat });
  } catch (erreur) {
    postMessage({ genre: "reponse", numero: data.numero, erreur: String(erreur.message || erreur) });
  }
};
