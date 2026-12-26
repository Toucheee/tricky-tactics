//! Kregg réfléchit : il essaie des façons de jouer dans le simulateur, comme un moteur d'échecs.
//!
//! 1. Il imagine des équipes que l'adversaire pourrait poser, avec ce qu'il a le droit de savoir.
//! 2. Pour ses 3 cartes, il passe en revue tous les achats possibles.
//! 3. Il améliore les meilleurs plans (cases, Gears, achats) en simulant les combats.
//! 4. Il compare avec ce qu'il peut espérer en relançant ses cartes.

use crate::jeu::*;
use crate::{departs, meta};
use crate::reseau::{prefere, tirer, Cerveau};

#[derive(Clone, Copy, Default)]
pub struct Reglages {
    /// Équipes adverses imaginées.
    pub adversaires: usize,
    /// Plans essayés pour chaque main de cartes.
    pub essais: usize,
    /// Mains imaginées pour savoir si une relance vaut le coup.
    pub mains: usize,
    /// Combien de ses meilleurs plans il revérifie à la fin contre des équipes neuves (0 = aucun).
    pub finalistes: usize,
    /// Pour chaque équipe adverse, il en imagine autant et garde la plus forte contre lui (0 ou 1 = la première venue).
    pub malins: usize,
    /// Avant de relancer, il compte aussi les relances suivantes.
    pub prevoit: bool,
    /// Il cherche l'unité qui sert le moins et lui essaie toutes les cases, au lieu de tout changer au hasard.
    /// À notes presque égales, il préfère le plan où chaque unité sert.
    pub logique: bool,
    /// Ce qu'il donne en plus à la marge des combats (les PV qui restent) : un combat perdu de peu vaut mieux qu'écrasé.
    pub marge: f32,
    /// À la fin, il essaie toutes les cases pour chaque unité arrivée dans la manche.
    pub polit: bool,
    /// Il se met à la place de l'adversaire : trois équipes imaginées sur quatre viennent d'un joueur qui réfléchit aussi,
    /// avec autant d'essais (0 = un joueur qui joue d'instinct).
    pub fort: usize,
    /// Pour départager ses finalistes, il joue aussi les manches suivantes, autant de fois contre chaque équipe (0 = non).
    pub loin: usize,
    /// Combien de manches de plus il joue alors (0 = une seule, 9 = jusqu'à la fin du match).
    pub manches: usize,
    /// Les plans essayés par les deux joueurs dans ces manches (0 = ils jouent d'instinct).
    pub pense: usize,
    /// Il essaie aussi, à partir de son meilleur plan, les idées du joueur : garder un Gear, une unité ou de l'énergie pour
    /// surprendre plus tard, et mettre une unité devant un Garden Gnome adverse. À utiliser avec « loin », qui voit la suite.
    pub idees: bool,
    /// Avant de garder ses meilleurs achats, il essaie d'autres cases pour autant d'achats différents : un bon achat mal posé
    /// au premier essai n'est plus oublié (Garden Gnome devant un Haymaker, Root Wizard à côté du Woodcarver...).
    pub large: usize,
    /// Combien de Kregg réfléchissent ensemble, chacun face à ses propres équipes imaginées (0 ou 1 = un seul). Dans le navigateur,
    /// chacun a son cœur du processeur : l'attente ne change pas.
    pub ensemble: usize,
    /// Pour mesurer seulement : il connaît le vrai deck d'en face. Dit ce que rapporterait, au mieux, de bien le deviner.
    pub sait: bool,
    /// Ce qu'il retire à ses chances pour chaque unité qu'il a sur le plateau, tant que le match continue : une unité montrée, l'adversaire
    /// peut y répondre. En réfléchissant, il surestimait d'environ 5 points de chances chaque unité posée.
    pub montre: f32,
}

impl Reglages {
    /// Lit « 20,160,4,6,... » : les réglages dans l'ordre, les derniers sont facultatifs.
    pub fn lire(texte: &str) -> Reglages {
        let l: Vec<usize> = texte.split(',').map(|v| v.parse().unwrap()).collect();
        let n = |i: usize| l.get(i).copied().unwrap_or(0);
        Reglages {
            adversaires: n(0), essais: n(1), mains: n(2), finalistes: n(3), malins: n(4), prevoit: n(5) == 1, logique: n(6) == 1,
            marge: n(7) as f32 / 100.0, polit: n(8) == 1, fort: n(9), loin: n(10), manches: n(11), pense: n(12), idees: n(13) != 0,
            large: n(14), ensemble: n(15), sait: n(16) == 1, montre: n(17) as f32 / 100.0,
        }
    }
}

/// Garden Gnome, dans la liste des unités (NOMS dans combat.rs).
const GNOME: u8 = 23;

/// Ce que l'adversaire imaginé essaie : équipes, puis mains avant de relancer.
const FORT: (usize, usize) = (6, 2);

/// Les genres de coups d'un joueur (voir « coups_joues » dans ia/revue.py).
pub const DEPLACE: i32 = 0;
pub const POSE: i32 = 1;
pub const AMELIORE: i32 = 2;
pub const GEAR_POSE: i32 = 3;
pub const RELANCE: i32 = 4;
pub const FINI: i32 = 5;

/// Un coup déjà joué, à noter.
pub struct Coup {
    pub genre: i32,
    pub nom: u8,
    /// L'amélioration (1 à 3) ou le Gear (1 ou 2).
    pub valeur: u8,
    /// Vrai après la dernière relance : ces cartes sont encore en main à la fin.
    pub derniere: bool,
    /// Le joueur à ce moment. Ses cartes : celles qu'il n'a pas utilisées avant la relance suivante.
    pub avant: Joueur,
}

/// gain : ce que la meilleure autre idée ajoute à ses chances (négatif = son coup était le meilleur).
/// apport : ce que son coup vaut de plus qu'un autre pris au hasard. relance : la meilleure idée était de relancer.
pub struct NoteCoup {
    pub gain: f32,
    pub hasard: f32,
    pub apport: f32,
    pub relance: bool,
    pub mieux: Joueur,
}

/// Une décision de la manche, dans l'ordre : le plan pour une main, puis relancer ou se dire prêt.
pub struct Etape {
    pub avant: Partie,
    pub apres: Joueur,
    pub relance: bool,
    pub valeur: f32,
    /// Les autres achats comparés, du meilleur au moins bon, avec leurs chances.
    pub compares: Vec<(Joueur, f32)>,
}

#[derive(Clone)]
pub struct Plan {
    pub joueur: Joueur,
    notes: Vec<f32>,
}
impl Plan {
    fn moyenne(&self) -> f32 {
        self.notes.iter().sum::<f32>() / self.notes.len() as f32
    }
}

/// Un adversaire imaginé : ce qu'il a posé, qui agit en premier, et son deck s'il a fallu le deviner.
#[derive(Clone)]
pub struct Adverse {
    pub joueur: Joueur,
    pub premier: u8,
    pub regles: Option<Regles>,
}

/// Les règles d'un nouveau match : une carte et des decks neufs s'ils sont tirés au hasard, sinon toujours
/// les mêmes.
pub fn regles_du_match(r: &Regles, h: &mut Hasard) -> Regles {
    let mut r = r.clone();
    if !r.tarifs.is_empty() {
        crate::tous::deck_au_hasard(&mut r, 0, h);
        crate::tous::deck_au_hasard(&mut r, 1, h);
        if !r.cartes.is_empty() {
            r.carte = r.cartes[h.entier(r.cartes.len())].clone();
        }
    }
    r
}

/// Deux decks de la meta, à la place des decks au hasard. Les deux premières unités coûtent 7 au plus : c'est l'énergie de départ.
pub fn decks_de_la_meta(r: &mut Regles, h: &mut Hasard) {
    for camp in 0..2 {
        loop {
            let d = imaginer_deck(r, &Equipe::default(), camp, h);
            if d.couts[camp][0] + d.couts[camp][1] <= 7 {
                *r = d;
                break;
            }
        }
    }
}

/// Deux paires de départ à moins de 2 points de % l'une de l'autre se valent : il varie entre elles.
const DEPARTS_EGAUX: f32 = 2.0;

/// Les places, dans son deck, des deux unités avec lesquelles commencer. D'après des matchs réfléchis (voir ia/departs.py), pas d'après
/// son instinct : à l'instinct, personne ne punit un Haymaker au départ. None : aucune paire ne coûte 7 au plus.
pub fn choisir_depart(r: &Regles, camp: usize, h: &mut Hasard) -> Option<(usize, usize)> {
    let mut paires = Vec::new();
    for a in 0..6 {
        for b in a + 1..6 {
            let (x, y) = (r.noms[camp][a] as usize, r.noms[camp][b] as usize);
            if r.couts[camp][a] + r.couts[camp][b] <= 7 {
                paires.push((departs::SEULES[x] + departs::SEULES[y] + departs::PAIRES[x][y], (a, b)));
            }
        }
    }
    let mieux = paires.iter().map(|p| p.0).fold(f32::MIN, f32::max);
    paires.retain(|p| p.0 >= mieux - DEPARTS_EGAUX);
    if paires.is_empty() { None } else { Some(paires[h.entier(paires.len())].1) }
}

/// Decks comparés pour en imaginer un, et importance des combos dans ce choix.
const DECKS_COMPARES: usize = 8;
const COMBOS: f32 = 4.0;

/// Une carte au hasard. poids : à quel point chacune est jouée (voir meta.rs).
fn selon_la_meta(poids: &[f32], permise: impl Fn(u8) -> bool, h: &mut Hasard) -> u8 {
    let total: f32 = (0..poids.len()).filter(|&n| permise(n as u8)).map(|n| poids[n]).sum();
    let mut reste = h.part() * total;
    let mut choix = 0;
    for n in (0..poids.len()).filter(|&n| permise(n as u8)) {
        choix = n as u8;
        reste -= poids[n];
        if reste < 0.0 {
            break;
        }
    }
    choix
}

/// Ce que valent les duos et les couples unité + Gear d'un deck.
fn combos(noms: &[u8; 6], gears: &[u8; 2]) -> f32 {
    noms.iter().enumerate().map(|(i, &a)| {
        gears.iter().map(|&g| meta::PORTEURS[a as usize][g as usize - 1]).sum::<f32>()
            + noms[..i].iter().map(|&b| meta::DUOS[a as usize][b as usize]).sum::<f32>()
    }).sum()
}

/// Les règles vues par un joueur qui ne connaît du deck d'en face que ce qui a été montré. Il s'attend à un deck de la meta :
/// les cartes que les vrais joueurs utilisent, et plus souvent celles qui vont bien ensemble (Woodcarver et Frog Charm...).
pub fn imaginer_deck(r: &Regles, vue: &Equipe, camp: usize, h: &mut Hasard) -> Regles {
    let mut r = r.clone();
    let montres = vue.liste().iter().fold(0u8, |m, p| m | 1 << p.nom);
    let poses = vue.liste().iter().filter(|p| p.gear > 0).fold(0u8, |m, p| m | 1 << (p.gear - 1));
    let mut mieux = (f32::MIN, r.noms[camp], r.gears[camp]);
    for _ in 0..DECKS_COMPARES {
        // On efface d'abord ce qui est caché, pour ne rien en savoir.
        let mut noms: [u8; 6] = std::array::from_fn(|i| if montres >> i & 1 == 1 { r.noms[camp][i] } else { 255 });
        let mut gears: [u8; 2] = std::array::from_fn(|g| if poses >> g & 1 == 1 { r.gears[camp][g] } else { 0 });
        for i in (0..6).filter(|i| montres >> i & 1 == 0) {
            noms[i] = selon_la_meta(&meta::UNITES, |n| !noms.contains(&n), h);
        }
        for g in (0..2).filter(|g| poses >> g & 1 == 0) {
            gears[g] = selon_la_meta(&meta::GEARS, |n| !gears.contains(&(n + 1)), h) + 1;
        }
        // Un peu de hasard dans la note : les decks sans combo restent possibles.
        let note = COMBOS * combos(&noms, &gears) - (-h.part().max(1e-6).ln()).max(1e-6).ln();
        if note > mieux.0 {
            mieux = (note, noms, gears);
        }
    }
    (r.noms[camp], r.gears[camp]) = (mieux.1, mieux.2);
    r.couts[camp] = mieux.1.map(|nom| r.tarifs[nom as usize]);
    r
}

pub struct Recherche<'a> {
    pub r: &'a Regles,
    pub cerveau: &'a Cerveau,
    pub reglages: Reglages,
    pub combats: usize,
    /// Les combats essayés par les adversaires imaginés qui réfléchissent.
    chez_lui: std::cell::Cell<usize>,
    /// Le meilleur plan trouvé pour chaque achat différent, dans la dernière recherche.
    vus: Vec<Plan>,
    /// Les plans notés contre toutes les équipes, dans la dernière recherche.
    solides: Vec<Plan>,
}

/// Joue une manche avec le réseau seul. sur : toujours son choix préféré.
pub fn instinct(p: &mut Partie, r: &Regles, camp: usize, c: &Cerveau, h: &mut Hasard, sur: bool, relancer: bool) {
    for _ in 0..40 {
        let mut ok = p.permises(r, camp);
        ok[RELANCER] &= relancer;
        let parts = c.probabilites(p, r, camp, &ok);
        let a = if sur { prefere(&parts) } else { tirer(&parts, h).unwrap_or(PRET) };
        if p.jouer(r, camp, a, h) {
            return;
        }
    }
}

/// Le match tel que ce camp le connaît : l'adversaire est reconstruit avec ce qu'on a vu de lui.
pub fn sans_secret(p: &Partie, r: &Regles, camp: usize) -> Partie {
    let mut m = p.clone();
    let autre = 1 - camp;
    m.joueurs[autre] = Joueur {
        coeurs: p.joueurs[autre].coeurs,
        energie: p.energie_adverse(r, camp),
        relances: 3,                    // on ne sait pas combien il lui en reste
        main: [VIDE; 3],
        equipe: p.vus[autre],
        bloques: [0; 6],                // ni ce qu'il a débloqué
    };
    m.deplacements[autre] = 0;
    m.quittees[autre] = [0; 6];
    m
}

/// Ce qu'une unité change à un combat : 0 si on peut l'enlever sans rien changer, 2 ou plus si elle fait gagner.
pub fn utilite(m: &Partie, r: &Regles, camp: usize, place: usize, premier: u8) -> f32 {
    let issue = |m: &Partie| match m.combat(r, premier) {
        (-1, _) => 0.0,
        (g, reste) => (1.0 + reste) * if g == camp as i8 { 1.0 } else { -1.0 },
    };
    let mut sans = m.clone();
    let e = &mut sans.joueurs[camp].equipe;
    e.pieces.copy_within(place + 1.., place);
    e.nombre -= 1;
    e.pieces[e.nombre] = Piece::default();
    issue(m) - issue(&sans)
}

fn au_sort(cases: u32, h: &mut Hasard) -> Option<u8> {
    let n = cases.count_ones() as usize;
    if n == 0 {
        return None;
    }
    let mut reste = h.entier(n);
    (0..20u8).find(|&c| {
        let libre = cases >> c & 1 == 1;
        if libre && reste == 0 {
            return true;
        }
        reste -= libre as usize;
        false
    })
}

/// Change de case une unité arrivée dans la manche, ou en échange deux.
pub fn bouger(p: &mut Partie, camp: usize, h: &mut Hasard) {
    let libres = p.libres(camp);
    let e = &mut p.joueurs[camp].equipe;
    let mobiles: Vec<usize> = (0..e.nombre).filter(|&i| e.pieces[i].neuve).collect();
    if mobiles.is_empty() {
        return;
    }
    let i = mobiles[h.entier(mobiles.len())];
    let k = mobiles[h.entier(mobiles.len())];
    if k != i && h.entier(3) == 0 {
        let c = e.pieces[i].case;
        e.pieces[i].case = e.pieces[k].case;
        e.pieces[k].case = c;
    } else if let Some(c) = au_sort(libres, h) {
        e.pieces[i].case = c;
    }
}

/// Pose, retire ou change de place un Gear de la manche.
pub fn changer_gear(j: &mut Joueur, h: &mut Hasard) {
    let e = &mut j.equipe;
    if h.entier(3) > 0 {
        let poses: Vec<usize> = (0..e.nombre).filter(|&i| e.pieces[i].gear > 0 && e.pieces[i].gear_neuf).collect();
        if !poses.is_empty() {
            e.pieces[poses[h.entier(poses.len())]].gear = 0;
        }
    }
    let (gears, e) = (j.gears(), &mut j.equipe);
    let nus: Vec<usize> = (0..e.nombre).filter(|&i| e.pieces[i].gear == 0).collect();
    if gears == 0 || nus.is_empty() || h.entier(6) == 0 {
        return;
    }
    let g = if gears == 3 { h.entier(2) as u8 + 1 } else { gears };
    let i = nus[h.entier(nus.len())];
    e.pieces[i].gear = g;
    e.pieces[i].gear_neuf = true;
}

/// Un achat : (place de la carte, amélioration). Amélioration 0 = poser l'unité.
pub type Achats = Vec<(usize, u8)>;

/// Tous les achats possibles avec les cartes en main, sans doublon.
pub fn tous_les_achats(j: &Joueur, couts: &[i32; 6]) -> Vec<Achats> {
    fn suite(j: &Joueur, couts: &[i32; 6], place: usize, ici: &mut Achats, liste: &mut Vec<Achats>, vus: &mut Vec<Vec<(u8, u8)>>, main: &[u8; 3]) {
        if place == 3 {
            let mut cle: Vec<(u8, u8)> = ici.iter().map(|&(p, t)| (main[p], t)).collect();
            cle.sort();
            if !vus.contains(&cle) {
                vus.push(cle);
                liste.push(ici.clone());
            }
            return;
        }
        suite(j, couts, place + 1, ici, liste, vus, main);
        let nom = main[place];
        if nom >= 6 || couts[nom as usize] > j.energie {
            return;
        }
        let mut k = *j;
        k.energie -= couts[nom as usize];
        if let Some(i) = j.equipe.unite(nom) {
            for t in j.tiers_possibles(i) {
                let mut k = k;
                k.equipe.pieces[i].tiers |= 1 << t;
                ici.push((place, t));
                suite(&k, couts, place + 1, ici, liste, vus, main);
                ici.pop();
            }
        } else {
            k.equipe.pieces[k.equipe.nombre] = Piece { nom, neuve: true, ..Piece::default() };
            k.equipe.nombre += 1;
            ici.push((place, 0));
            suite(&k, couts, place + 1, ici, liste, vus, main);
            ici.pop();
        }
    }
    let (mut liste, mut vus) = (Vec::new(), Vec::new());
    suite(j, couts, 0, &mut Vec::new(), &mut liste, &mut vus, &j.main);
    liste
}

impl<'a> Recherche<'a> {
    pub fn new(r: &'a Regles, cerveau: &'a Cerveau, reglages: Reglages) -> Self {
        Recherche { r, cerveau, reglages, combats: 0, chez_lui: Default::default(), vus: Vec::new(), solides: Vec::new() }
    }

    /// Une équipe que l'adversaire pourrait poser. Une sur quatre (selon n) joue autrement que Kregg.
    /// Si son deck est caché, elle complète au hasard ce qu'il a déjà montré.
    pub fn imaginer_une(&self, base: &Partie, camp: usize, n: usize, h: &mut Hasard) -> Adverse {
        let (autre, styles) = (1 - camp, self.cerveau.adversaires());
        let regles = (self.r.deck_cache && !self.reglages.sait).then(|| imaginer_deck(self.r, &base.vus[autre], autre, h));
        let r = regles.as_ref().unwrap_or(self.r);
        let mut m = base.clone();
        m.remplir(autre, h);
        if self.reglages.fort > 0 && n % 4 != 3 {
            // Il voit tes unités et y répond, comme toi tu réponds aux siennes.
            let reglages = Reglages { adversaires: FORT.0, essais: self.reglages.fort, mains: FORT.1, prevoit: true, ..Reglages::default() };
            let mut lui = Recherche::new(r, self.cerveau, reglages);
            lui.tour(&mut m, autre, h);
            self.chez_lui.set(self.chez_lui.get() + lui.combats);
            return Adverse { joueur: m.joueurs[autre], premier: (n / 2 % 2) as u8, regles };
        }
        if n % 4 == 3 {
            let achats = tous_les_achats(&m.joueurs[autre], &r.couts[autre]);
            let choix = &achats[h.entier(achats.len())];
            Recherche::new(r, self.cerveau, self.reglages).acheter(&mut m, autre, choix, None, h);
            bouger(&mut m, autre, h);
        }
        instinct(&mut m, r, autre, styles[n % styles.len()], h, false, true);
        Adverse { joueur: m.joueurs[autre], premier: (n / 2 % 2) as u8, regles }
    }

    /// Les équipes que l'adversaire pourrait poser.
    pub fn imaginer(&self, base: &Partie, camp: usize, h: &mut Hasard) -> Vec<Adverse> {
        let autre = 1 - camp;
        // Ce que l'adversaire peut attendre de lui : ses unités déjà vues, avec d'autres cartes.
        let moi: Vec<Joueur> = (0..if self.reglages.malins > 1 { 8 } else { 0 }).map(|_| {
            let mut m = base.clone();
            m.joueurs[camp].main = [VIDE; 3];
            m.remplir(camp, h);
            instinct(&mut m, self.r, camp, self.cerveau, h, false, true);
            m.joueurs[camp]
        }).collect();
        let une = |n: usize, h: &mut Hasard| self.imaginer_une(base, camp, n, h);
        (0..self.reglages.adversaires).map(|n| {
            let mut mieux = une(n, h);
            if moi.is_empty() {
                return mieux;
            }
            let force = |a: &Adverse| moi.iter().enumerate().map(|(k, j)| {
                let mut m = base.clone();
                m.joueurs[camp] = *j;
                m.joueurs[autre] = a.joueur;
                let (gagnant, reste) = m.combat(a.regles.as_ref().unwrap_or(self.r), (k % 2) as u8);
                if gagnant == autre as i8 { 1.0 + 0.1 * reste } else { -0.1 * reste }
            }).sum::<f32>();
            let mut score = force(&mieux);
            for _ in 1..self.reglages.malins {
                let autre_idee = une(n, h);
                let s = force(&autre_idee);
                if s > score {
                    (mieux, score) = (autre_idee, s);
                }
            }
            mieux
        }).collect()
    }

    /// Fait des achats. Les cases : celles d'un plan déjà essayé, sinon celles que l'instinct propose.
    pub fn acheter(&self, m: &mut Partie, camp: usize, achats: &Achats, modele: Option<&Joueur>, h: &mut Hasard) {
        for &(place, tier) in achats {
            if tier > 0 {
                m.ameliorer(self.r, camp, place, tier);
                continue;
            }
            let nom = m.joueurs[camp].main[place];
            let libres = m.libres(camp);
            let deja = modele.and_then(|j| j.equipe.unite(nom).map(|i| j.equipe.pieces[i].case)).filter(|&c| libres >> c & 1 == 1);
            let case = deja.or_else(|| {
                if h.entier(4) == 0 {
                    return au_sort(libres, h);
                }
                let parts = self.cerveau.probabilites(m, self.r, camp, &m.permises(self.r, camp));
                let debut = ACHETER + nom as usize * 20;
                tirer(&parts[debut..debut + 20], h).map(|c| c as u8)
            }).or_else(|| au_sort(libres, h));
            if let Some(case) = case {
                m.acheter(self.r, camp, place, case);
            }
        }
    }

    /// Simule le combat contre des équipes imaginées, et estime la suite du match.
    fn noter(&mut self, base: &Partie, camp: usize, plan: &mut Plan, adversaires: &[Adverse], jusqua: usize) {
        for Adverse { joueur: adversaire, premier, regles } in &adversaires[plan.notes.len()..jusqua] {
            let r = regles.as_ref().unwrap_or(self.r);
            let mut m = base.clone();
            m.joueurs[camp] = plan.joueur;
            m.joueurs[1 - camp] = *adversaire;
            let (gagnant, reste) = m.combat(r, *premier);
            m.finir_manche(gagnant);
            let suite = if m.finie() { m.note(camp) } else {
                self.cerveau.apres_combat(&m, r, camp) - self.reglages.montre * m.joueurs[camp].equipe.nombre as f32
            };
            let marge = if gagnant == camp as i8 { reste } else { -reste };
            plan.notes.push(suite + (0.03 + self.reglages.marge) * marge);
            self.combats += 1;
        }
    }

    /// Les idées du joueur, appliquées à ce plan (voir « idees » dans Reglages).
    fn idees(&self, base: &Partie, camp: usize, plan: &Joueur, h: &mut Hasard) -> Vec<Joueur> {
        let mut l = Vec::new();
        // Garder un Gear pour plus tard.
        for i in 0..plan.equipe.nombre {
            if plan.equipe.pieces[i].gear > 0 && plan.equipe.pieces[i].gear_neuf {
                let mut j = *plan;
                (j.equipe.pieces[i].gear, j.equipe.pieces[i].gear_neuf) = (0, false);
                l.push(j);
            }
        }
        // Dépenser moins : les achats les plus proches des siens, sur les mêmes cases, avec les mêmes Gears.
        let mut moins = Vec::new();
        for a in tous_les_achats(&base.joueurs[camp], &self.r.couts[camp]) {
            let mut m = base.clone();
            self.acheter(&mut m, camp, &a, Some(plan), h);
            let j = &mut m.joueurs[camp];
            if j.energie <= plan.energie {
                continue;
            }
            for p in j.equipe.liste_mut() {
                if let Some(i) = plan.equipe.unite(p.nom) {
                    let g = &plan.equipe.pieces[i];
                    (p.case, p.gear, p.gear_neuf) = (if p.neuve { g.case } else { p.case }, g.gear, g.gear_neuf);
                }
            }
            if coherent(j) {
                moins.push(*j);
            }
        }
        moins.sort_by_key(|j| j.energie);
        l.extend(moins.into_iter().take(4));
        // Prendre le chapeau du Garden Gnome avec une autre unité : la case la plus en avant de sa colonne. Les camps se font face.
        let mut m = base.clone();
        m.joueurs[camp] = *plan;
        let libres = m.libres(camp);
        for g in base.joueurs[1 - camp].equipe.liste().iter().filter(|p| self.r.noms[1 - camp][p.nom as usize] == GNOME) {
            let colonne = 4 - g.case % 5;
            if let Some(case) = (0..4).map(|ligne| ligne * 5 + colonne).find(|&c| libres >> c & 1 == 1) {
                for i in (0..plan.equipe.nombre).filter(|&i| plan.equipe.pieces[i].neuve) {
                    let mut j = *plan;
                    j.equipe.pieces[i].case = case;
                    l.push(j);
                }
            }
        }
        l
    }

    /// Plus loin : la manche, puis les suivantes jouées par les deux, et seulement ensuite l'avis du juge (ou le vrai résultat).
    /// Chacun ne sait de l'autre que ce qu'il a déjà vu : garder un Gear ou une unité en réserve peut donc payer ici.
    /// graine : la même pour tous les plans comparés, pour qu'ils aient les mêmes cartes et la même chance.
    fn voir_plus_loin(&mut self, base: &Partie, camp: usize, joueur: &Joueur, adversaires: &[Adverse], graine: u64) -> f32 {
        let (mut total, fois) = (0.0, self.reglages.loin);
        for (n, Adverse { joueur: adversaire, premier, regles }) in adversaires.iter().enumerate() {
            let r = regles.as_ref().unwrap_or(self.r);
            let mut m = base.clone();
            (m.joueurs[camp], m.joueurs[1 - camp]) = (*joueur, *adversaire);
            m.finir_manche(m.combat(r, *premier).0);
            self.combats += 1;
            if m.finie() {
                total += m.note(camp) * fois as f32;
                continue;
            }
            for k in 0..fois {
                let mut h = Hasard(graine.wrapping_add((n * 64 + k) as u64 * 7919));
                h.0 = h.suivant();
                let mut p = m.clone();
                for manche in 0..self.reglages.manches.max(1) {
                    if p.finie() {
                        break;
                    }
                    p.remplir(0, &mut h);
                    p.remplir(1, &mut h);
                    for c in 0..2 {
                        if self.reglages.pense > 0 {
                            let reglages = Reglages { adversaires: 4, essais: self.reglages.pense, ..Reglages::default() };
                            let mut lui = Recherche::new(r, self.cerveau, reglages);
                            lui.tour(&mut p, c, &mut h);
                            self.combats += lui.combats;
                        } else {
                            instinct(&mut p, r, c, self.cerveau, &mut h, false, true);
                        }
                    }
                    p.finir_manche(p.combat(r, ((k + manche) % 2) as u8).0);
                    self.combats += 1;
                }
                total += if p.finie() { p.note(camp) } else { self.cerveau.apres_combat(&p, r, camp) };
            }
        }
        total / (fois * adversaires.len()).max(1) as f32
    }

    /// À quoi sert chaque unité posée dans la manche : ce que le combat donne avec elle, moins ce qu'il donne sans elle.
    /// Proche de 0 : elle est gâchée (elle ne touche personne, elle ne protège rien).
    fn utilites(&mut self, base: &Partie, camp: usize, joueur: &Joueur, adversaires: &[Adverse]) -> Vec<(usize, f32)> {
        let mut l: Vec<(usize, f32)> = (0..joueur.equipe.nombre).filter(|&i| joueur.equipe.pieces[i].neuve).map(|i| (i, 0.0)).collect();
        for Adverse { joueur: adversaire, premier, regles } in adversaires {
            let r = regles.as_ref().unwrap_or(self.r);
            let mut m = base.clone();
            (m.joueurs[camp], m.joueurs[1 - camp]) = (*joueur, *adversaire);
            for (i, u) in &mut l {
                *u += utilite(&m, r, camp, *i, *premier) / adversaires.len() as f32;
            }
            self.combats += l.len() + 1;
        }
        l
    }

    /// Essaie toutes les autres cases pour une unité (en échangeant avec une unité de la manche si la case est prise).
    /// Les quatre qui promettent le plus sont vérifiées contre toutes les équipes de « preuve ».
    /// Rend la meilleure, et ce qu'elle ajoute à la note du plan (négatif : l'unité était déjà bien placée).
    fn mieux_case(&mut self, base: &Partie, camp: usize, joueur: &Joueur, place: usize, tri: &[Adverse], preuve: &[Adverse], ici: f32) -> Option<(Joueur, f32)> {
        let mut m = base.clone();
        m.joueurs[camp] = *joueur;
        let (libres, case) = (m.libres(camp), joueur.equipe.pieces[place].case);
        let mut idees = Vec::new();
        for c in 0..20u8 {
            let mut j = *joueur;
            if let Some(i) = (0..j.equipe.nombre).find(|&i| i != place && j.equipe.pieces[i].case == c) {
                if !j.equipe.pieces[i].neuve || i < place {
                    continue;
                }
                j.equipe.pieces[i].case = case;
            } else if libres >> c & 1 == 0 {
                continue;
            }
            j.equipe.pieces[place].case = c;
            let mut p = Plan { joueur: j, notes: Vec::with_capacity(tri.len()) };
            self.noter(base, camp, &mut p, tri, tri.len());
            idees.push(p);
        }
        idees.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
        idees.truncate(4);
        let mut mieux: Option<(Joueur, f32)> = None;
        for p in idees {
            let mut p = Plan { joueur: p.joueur, notes: Vec::with_capacity(preuve.len()) };
            self.noter(base, camp, &mut p, preuve, preuve.len());
            if mieux.is_none_or(|(_, g)| p.moyenne() - ici > g) {
                mieux = Some((p.joueur, p.moyenne() - ici));
            }
        }
        mieux
    }

    /// Pour mesurer : ce que chaque unité posée dans la manche gagnerait sur la meilleure autre case (0 si elle est bien placée).
    /// Les équipes en face sont neuves et malines, et la case trouvée est vérifiée contre d'autres équipes que celles qui l'ont choisie.
    pub fn mal_placees(r: &Regles, cerveau: &Cerveau, base: &Partie, camp: usize, joueur: &Joueur, h: &mut Hasard) -> Vec<(u8, f32)> {
        let mut c = Recherche::new(r, cerveau, Reglages { adversaires: 160, malins: 3, ..Reglages::default() });
        let equipes = c.imaginer(base, camp, h);
        let (tri, reste) = equipes.split_at(48);
        let (choix, preuve) = reste.split_at(48);
        (0..joueur.equipe.nombre).filter(|&i| joueur.equipe.pieces[i].neuve).map(|i| {
            let gain = c.mieux_case(base, camp, joueur, i, tri, choix, 0.0).map_or(0.0, |(j, _)| {
                let (mut a, mut b) = (Plan { joueur: j, notes: Vec::new() }, Plan { joueur: *joueur, notes: Vec::new() });
                c.noter(base, camp, &mut a, preuve, preuve.len());
                c.noter(base, camp, &mut b, preuve, preuve.len());
                a.moyenne() - b.moyenne()
            });
            (joueur.equipe.pieces[i].nom, gain)
        }).collect()
    }

    /// D'autres cases pour les unités de la manche : en face de chaque ennemi déjà posé (son GO! part tout droit), à côté de chaque
    /// allié, et quelques-unes au hasard.
    fn autres_places(&self, base: &Partie, camp: usize, joueur: &Joueur, h: &mut Hasard) -> Vec<Joueur> {
        let mut m = base.clone();
        m.joueurs[camp] = *joueur;
        let (libres, e) = (m.libres(camp), &joueur.equipe);
        let mut l = Vec::new();
        for i in (0..e.nombre).filter(|&i| e.pieces[i].neuve) {
            let mut cases = 0u32;
            for ennemi in base.joueurs[1 - camp].equipe.liste() {
                // Une case de cette colonne, tirée au sort. Les camps se font face.
                cases |= au_sort(libres & (0b00001_00001_00001_00001 << (4 - ennemi.case % 5)), h).map_or(0, |c| 1 << c);
            }
            for a in e.liste().iter().filter(|a| a.nom != e.pieces[i].nom) {
                let cote = if a.case % 5 > 0 { 1 << (a.case - 1) } else { 0 } | if a.case % 5 < 4 { 1 << (a.case + 1) } else { 0 };
                cases |= au_sort(libres & cote, h).map_or(0, |c| 1 << c);
            }
            for _ in 0..2 {
                cases |= au_sort(libres, h).map_or(0, |c| 1 << c);
            }
            while let Some(c) = au_sort(cases, h) {
                cases &= !(1 << c);
                let mut j = *joueur;
                j.equipe.pieces[i].case = c;
                l.push(j);
            }
        }
        l
    }

    /// La meilleure façon trouvée de jouer les cartes en main.
    pub fn chercher(&mut self, base: &Partie, camp: usize, adversaires: &[Adverse], essais: usize, h: &mut Hasard) -> Plan {
        let total = adversaires.len();
        let court = (total / 4).max(2).min(total);
        let achats = tous_les_achats(&base.joueurs[camp], &self.r.couts[camp]);
        let plan = |joueur| Plan { joueur, notes: Vec::with_capacity(total) };
        let mut plans = vec![plan(base.joueurs[camp])];
        // Chaque achat possible, avec les cases que l'instinct propose, et l'instinct tout seul.
        for a in &achats {
            let mut m = base.clone();
            self.acheter(&mut m, camp, a, None, h);
            instinct(&mut m, self.r, camp, self.cerveau, h, false, false);
            plans.push(plan(m.joueurs[camp]));
        }
        while plans.len() < essais / 4 {
            let mut m = base.clone();
            instinct(&mut m, self.r, camp, self.cerveau, h, false, false);
            plans.push(plan(m.joueurs[camp]));
        }
        let fait = plans.len();
        for p in &mut plans {
            self.noter(base, camp, p, adversaires, court);
        }
        let trier = |l: &mut Vec<Plan>| l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
        trier(&mut plans);
        // Les essais déjà faits : refaire le même donnerait la même note.
        let mut deja: Vec<Joueur> = plans.iter().map(|p| p.joueur).collect();
        if self.reglages.large > 0 {
            let mut achats: Vec<Plan> = Vec::new();
            for p in &plans {
                if achats.len() < self.reglages.large && !achats.iter().any(|v| memes_achats(&v.joueur, &p.joueur)) {
                    achats.push(p.clone());
                }
            }
            for p in achats {
                let mut ici = p;
                for joueur in self.autres_places(base, camp, &ici.joueur, h) {
                    if deja.contains(&joueur) {
                        continue;
                    }
                    deja.push(joueur);
                    let mut essai = plan(joueur);
                    self.noter(base, camp, &mut essai, adversaires, court);
                    if essai.moyenne() > ici.moyenne() {
                        ici = essai;
                    }
                }
                plans.push(ici);
            }
            trier(&mut plans);
            plans.dedup_by(|a, b| a.joueur == b.joueur);
        }
        self.vus.clear();
        for p in &plans {
            if !self.vus.iter().any(|v| memes_achats(&v.joueur, &p.joueur)) {
                self.vus.push(p.clone());
            }
        }
        self.vus.truncate(5);
        plans.truncate(4);
        for p in &mut plans {
            self.noter(base, camp, p, adversaires, total);
        }
        trier(&mut plans);
        self.solides = plans.clone();
        plans.truncate(2);
        // Avec la logique : le plan étudié, son unité la moins utile, et les cases qu'il reste à lui essayer.
        let mut etude: Option<(Joueur, usize, u32)> = None;
        // On améliore les deux meilleurs, à petits pas.
        for n in fait..essais.max(fait) {
            let k = (n % 4 == 0 && plans.len() > 1) as usize;
            let mut m = base.clone();
            m.joueurs[camp] = plans[k].joueur;
            let mut reflechi = false;
            if self.reglages.logique && k == 0 {
                if etude.is_none_or(|(j, _, _)| j != plans[0].joueur) {
                    let l = self.utilites(base, camp, &plans[0].joueur, &adversaires[..court]);
                    let pire = l.into_iter().min_by(|a, b| a.1.total_cmp(&b.1));
                    etude = Some((plans[0].joueur, pire.map_or(0, |(i, _)| i), if pire.is_some() { m.libres(camp) } else { 0 }));
                }
                if let Some((_, i, cases)) = &mut etude {
                    if let Some(c) = au_sort(*cases, h) {
                        *cases &= !(1 << c);
                        m.joueurs[camp].equipe.pieces[*i].case = c;
                        reflechi = true;
                    }
                }
            }
            for _ in 0..if reflechi { 0 } else { 1 + h.entier(2) } {
                match h.entier(10) {
                    0 | 1 => {
                        // D'autres achats, en gardant les cases déjà trouvées.
                        let garde = m.joueurs[camp];
                        m = base.clone();
                        self.acheter(&mut m, camp, &achats[h.entier(achats.len())], Some(&garde), h);
                        for p in m.joueurs[camp].equipe.liste_mut() {
                            if let Some(i) = garde.equipe.unite(p.nom) {
                                let g = &garde.equipe.pieces[i];
                                if p.neuve {
                                    p.case = g.case;
                                }
                                if p.gear == 0 || p.gear_neuf {
                                    (p.gear, p.gear_neuf) = (g.gear, g.gear_neuf);
                                }
                            }
                        }
                        if !coherent(&m.joueurs[camp]) {
                            m.joueurs[camp] = garde;
                        }
                    }
                    2 | 3 => changer_gear(&mut m.joueurs[camp], h),
                    _ => bouger(&mut m, camp, h),
                }
            }
            if m.joueurs[camp] == plans[k].joueur || deja.contains(&m.joueurs[camp]) {
                continue;
            }
            deja.push(m.joueurs[camp]);
            let mut essai = plan(m.joueurs[camp]);
            self.noter(base, camp, &mut essai, adversaires, court);
            let avant: f32 = plans[k].notes[..court].iter().sum();
            if essai.notes.iter().sum::<f32>() < avant - 0.12 * court as f32 {
                continue;
            }
            self.noter(base, camp, &mut essai, adversaires, total);
            if self.reglages.finalistes > 0 {
                self.solides.push(essai.clone());
            }
            if essai.moyenne() > plans[k].moyenne() {
                plans[k] = essai;
                trier(&mut plans);
            }
        }
        plans.swap_remove(0)
    }

    /// Le même plan, avec les mêmes achats, mais de meilleures cases et de meilleurs Gears.
    fn mieux_placer(&mut self, base: &Partie, camp: usize, depart: &Joueur, adversaires: &[Adverse], h: &mut Hasard) -> Joueur {
        let total = adversaires.len();
        let court = (total / 4).max(2).min(total);
        let mut mieux = Plan { joueur: *depart, notes: Vec::with_capacity(total) };
        self.noter(base, camp, &mut mieux, adversaires, total);
        for _ in 0..self.reglages.essais {
            let mut m = base.clone();
            m.joueurs[camp] = mieux.joueur;
            for _ in 0..1 + h.entier(2) {
                if h.entier(4) == 0 { changer_gear(&mut m.joueurs[camp], h) } else { bouger(&mut m, camp, h) }
            }
            if m.joueurs[camp] == mieux.joueur {
                continue;
            }
            let mut essai = Plan { joueur: m.joueurs[camp], notes: Vec::with_capacity(total) };
            self.noter(base, camp, &mut essai, adversaires, court);
            if essai.notes.iter().sum::<f32>() < mieux.notes[..court].iter().sum::<f32>() - 0.12 * court as f32 {
                continue;
            }
            self.noter(base, camp, &mut essai, adversaires, total);
            if essai.moyenne() > mieux.moyenne() {
                mieux = essai;
            }
        }
        mieux.joueur
    }

    /// Note une manche déjà jouée. p : ce que ce joueur savait, avec ses dernières cartes. joue : ce qu'il a fait.
    /// Rend trois plans avec leurs notes : le sien, le sien mieux placé, et le meilleur trouvé avec ces cartes.
    /// Les notes viennent de « juges » équipes neuves, les mêmes pour les trois : un plan choisi parce qu'il a eu
    /// de la chance pendant la recherche ne garde donc pas cet avantage.
    pub fn juger(&mut self, p: &Partie, camp: usize, joue: &Joueur, juges: usize, h: &mut Hasard) -> Vec<(Joueur, Vec<f32>)> {
        let base = sans_secret(p, self.r, camp);
        let adversaires = self.imaginer(&base, camp, h);
        let place = self.mieux_placer(&base, camp, joue, &adversaires, h);
        let trouve = self.chercher(&base, camp, &adversaires, self.reglages.essais, h).joueur;
        self.reglages.adversaires = juges;
        let neufs = self.imaginer(&base, camp, h);
        [*joue, place, trouve].into_iter().map(|joueur| {
            let mut plan = Plan { joueur, notes: Vec::with_capacity(juges) };
            self.noter(&base, camp, &mut plan, &neufs, juges);
            (joueur, plan.notes)
        }).collect()
    }

    /// Note plusieurs façons de jouer la même manche, contre les mêmes équipes imaginées (exercice « Tes manches perdues »).
    /// Pour chacune : ses notes, puis la part de ces combats qu'elle gagne.
    pub fn comparer(&mut self, p: &Partie, camp: usize, joueurs: &[Joueur], h: &mut Hasard) -> Vec<(Vec<f32>, f32)> {
        let base = sans_secret(p, self.r, camp);
        let equipes = self.imaginer(&base, camp, h);
        joueurs.iter().map(|&joueur| {
            let mut plan = Plan { joueur, notes: Vec::with_capacity(equipes.len()) };
            self.noter(&base, camp, &mut plan, &equipes, equipes.len());
            let mut m = base.clone();
            m.joueurs[camp] = joueur;
            let gagnes = equipes.iter().filter(|a| {
                m.joueurs[1 - camp] = a.joueur;
                m.combat(a.regles.as_ref().unwrap_or(self.r), a.premier).0 == camp as i8
            }).count();
            (plan.notes, gagnes as f32 / equipes.len().max(1) as f32)
        }).collect()
    }

    /// Tout ce qu'une seule carte permet : poser l'unité sur une de ces cases, ou l'améliorer.
    fn utiliser(&self, base: &Partie, camp: usize, j: &Joueur, cartes: &[u8; 3], cases: &[u8], derniere: bool) -> Vec<Joueur> {
        let mut l = Vec::new();
        for (n, &nom) in cartes.iter().enumerate() {
            if nom >= 6 || cartes[..n].contains(&nom) || self.r.couts[camp][nom as usize] > j.energie {
                continue;
            }
            let mut k = *j;
            k.energie -= self.r.couts[camp][nom as usize];
            if let Some(place) = k.main.iter().position(|&c| derniere && c == nom) {
                k.main[place] = VIDE;
            }
            if let Some(i) = j.equipe.unite(nom) {
                for t in j.tiers_possibles(i) {
                    let mut k = k;
                    k.equipe.pieces[i].tiers |= 1 << t;
                    l.push(k);
                }
            } else {
                let mut m = base.clone();
                m.joueurs[camp] = *j;
                let libres = m.libres(camp);
                for &case in cases.iter().filter(|&&c| libres >> c & 1 == 1) {
                    let mut k = k;
                    k.equipe.pieces[k.equipe.nombre] = Piece { nom, case, neuve: true, ..Piece::default() };
                    k.equipe.nombre += 1;
                    l.push(k);
                }
            }
        }
        l
    }

    /// Une unité arrivée dans la manche, sur chaque case libre, ou échangée avec une autre.
    fn deplacements(&self, base: &Partie, camp: usize, j: &Joueur, i: usize) -> Vec<Joueur> {
        let mut m = base.clone();
        m.joueurs[camp] = *j;
        let libres = m.libres(camp);
        let mut l: Vec<Joueur> = (0..20u8).filter(|c| libres >> c & 1 == 1).map(|c| {
            let mut k = *j;
            k.equipe.pieces[i].case = c;
            k
        }).collect();
        for n in (0..j.equipe.nombre).filter(|&n| n != i && j.equipe.pieces[n].neuve) {
            let mut k = *j;
            (k.equipe.pieces[i].case, k.equipe.pieces[n].case) = (j.equipe.pieces[n].case, j.equipe.pieces[i].case);
            l.push(k);
        }
        l
    }

    /// Ce que ce joueur aurait pu faire au lieu de ce coup, sans rien changer d'autre à sa manche.
    fn autrement(&self, base: &Partie, camp: usize, joue: &Joueur, coups: &[Coup], coup: &Coup) -> Vec<Joueur> {
        let couts = &self.r.couts[camp];
        let toutes: Vec<u8> = (0..20).collect();
        let rendre = |k: &mut Joueur| {                 // la carte pas utilisée revient dans sa main
            if let Some(place) = k.main.iter().position(|&c| coup.derniere && c == VIDE) {
                k.main[place] = coup.nom;
            }
        };
        let i = joue.equipe.unite(coup.nom);
        match (coup.genre, i) {
            (DEPLACE, Some(i)) => self.deplacements(base, camp, joue, i),
            (POSE, Some(i)) => {
                let mut l = self.deplacements(base, camp, joue, i);
                let (mut sans, ancienne) = (*joue, joue.equipe.pieces[i]);
                sans.equipe.pieces.copy_within(i + 1.., i);
                sans.equipe.nombre -= 1;
                sans.energie += couts[coup.nom as usize] * (1 + ancienne.tiers.count_ones() as i32);
                rendre(&mut sans);
                let autres = coup.avant.main.map(|c| if c == coup.nom { VIDE } else { c });
                for mut k in self.utiliser(base, camp, &sans, &autres, &toutes, coup.derniere) {
                    if k.equipe.nombre > sans.equipe.nombre {      // son Gear passe sur la remplaçante
                        let p = &mut k.equipe.pieces[sans.equipe.nombre];
                        (p.gear, p.gear_neuf) = (ancienne.gear, ancienne.gear_neuf);
                    }
                    l.push(k);
                }
                l.push(sans);
                l
            }
            (AMELIORE, Some(i)) => {
                let mut sans = *joue;
                sans.equipe.pieces[i].tiers &= !(1 << coup.valeur);
                sans.energie += couts[coup.nom as usize];
                let mut cartes = coup.avant.main;
                if let Some(vide) = cartes.iter().position(|&c| c >= 6) {
                    cartes[vide] = coup.nom;
                }
                rendre(&mut sans);
                let mut l = self.utiliser(base, camp, &sans, &cartes, &toutes, coup.derniere);
                l.retain(|k| k.equipe != joue.equipe);
                l.push(sans);
                l
            }
            (GEAR_POSE, Some(i)) => {
                let mut l = Vec::new();
                let mut sans = *joue;
                sans.equipe.pieces[i].gear = 0;
                for n in (0..joue.equipe.nombre).filter(|&n| n != i) {
                    let p = joue.equipe.pieces[n];
                    if p.gear == 0 || p.gear_neuf {
                        let mut k = sans;
                        (k.equipe.pieces[n].gear, k.equipe.pieces[n].gear_neuf) = (coup.valeur, true);
                        (k.equipe.pieces[i].gear, k.equipe.pieces[i].gear_neuf) = (p.gear, p.gear > 0);
                        l.push(k);
                    }
                }
                l.push(sans);
                l
            }
            // Prêt : un achat, un Gear ou une unité de départ qu'il a oubliés.
            (FINI, _) => {
                let mut l = self.utiliser(base, camp, joue, &coup.avant.main, &toutes, true);
                for g in (1..3u8).filter(|g| joue.gears() >> (g - 1) & 1 == 1) {
                    for n in (0..joue.equipe.nombre).filter(|&n| joue.equipe.pieces[n].gear == 0) {
                        let mut k = *joue;
                        (k.equipe.pieces[n].gear, k.equipe.pieces[n].gear_neuf) = (g, true);
                        l.push(k);
                    }
                }
                for i in 0..joue.equipe.nombre {
                    let p = joue.equipe.pieces[i];
                    if p.neuve && p.offerte && !coups.iter().any(|c| c.genre == DEPLACE && c.nom == p.nom) {
                        l.extend(self.deplacements(base, camp, joue, i));
                    }
                }
                l
            }
            _ => Vec::new(),
        }
    }

    /// Note chaque coup d'une manche déjà jouée : ce qu'il aurait gagné à faire autre chose à la place, le reste
    /// ne changeant pas. Comme « juger » : les idées sont cherchées contre des équipes imaginées, puis notées
    /// contre « juges » équipes neuves. Une relance est comparée au meilleur plan avec les cartes qu'il avait.
    pub fn juger_coups(&mut self, p: &Partie, camp: usize, joue: &Joueur, coups: &[Coup], juges: usize, h: &mut Hasard) -> Vec<NoteCoup> {
        let base = sans_secret(p, self.r, camp);
        let adversaires = self.imaginer(&base, camp, h);
        let imagines = std::mem::replace(&mut self.reglages.adversaires, juges);
        let neufs = self.imaginer(&base, camp, h);
        self.reglages.adversaires = imagines;
        let (total, court) = (adversaires.len(), (adversaires.len() / 2).max(2).min(adversaires.len()));
        let plan = |joueur| Plan { joueur, notes: Vec::with_capacity(juges) };
        let (mut ici, mut vrai) = (plan(*joue), plan(*joue));
        self.noter(&base, camp, &mut ici, &adversaires, total);
        self.noter(&base, camp, &mut vrai, &neufs, juges);
        // Ce qu'une relance depuis ce joueur ajoute à un autre plan : la moyenne de plusieurs mains imaginées. Une main
        // vaut bien plus qu'une autre : c'est elle, l'incertitude.
        let (quelques, moitie) = (&adversaires[..(total / 4).max(4).min(total)], (juges / 2).max(1));
        let espoir = |s: &mut Self, j: &Joueur, sinon: &[f32], h: &mut Hasard| {
            let mains = s.reglages.mains.max(2);
            let l: Vec<f32> = (0..mains).map(|_| {
                let mut m = base.clone();
                m.joueurs[camp] = *j;
                m.relancer(camp, h);
                let mut trouve = plan(s.chercher(&m, camp, quelques, s.reglages.essais, h).joueur);
                s.noter(&base, camp, &mut trouve, &neufs, moitie);
                trouve.notes.iter().zip(sinon).map(|(a, b)| (a - b) / 2.0).sum::<f32>() / moitie as f32
            }).collect();
            let m = l.iter().sum::<f32>() / mains as f32;
            (m, (l.iter().map(|e| (e - m).powi(2)).sum::<f32>() / (mains * (mains - 1)) as f32).sqrt())
        };
        let ecart = |a: &[f32], b: &[f32]| {
            let n = a.len() as f32;
            let l: Vec<f32> = a.iter().zip(b).map(|(a, b)| (a - b) / 2.0).collect();
            let m = l.iter().sum::<f32>() / n;
            (m, (l.iter().map(|e| (e - m).powi(2)).sum::<f32>() / n / n).sqrt())
        };
        coups.iter().map(|coup| {
            if coup.genre == RELANCE {
                let mut m = base.clone();
                m.joueurs[camp] = coup.avant;
                let mut garde = plan(self.chercher(&m, camp, quelques, self.reglages.essais, h).joueur);
                self.noter(&base, camp, &mut garde, &neufs, moitie);
                let (gain, hasard) = espoir(self, &coup.avant, &garde.notes, h);
                return NoteCoup { gain: -gain, hasard, apport: 0.0, relance: false, mieux: garde.joueur };
            }
            let mut l: Vec<Plan> = self.autrement(&base, camp, joue, coups, coup).into_iter().map(plan).collect();
            let mut note = NoteCoup { gain: 0.0, hasard: 0.0, apport: 0.0, relance: false, mieux: *joue };
            if !l.is_empty() {
                for k in &mut l {
                    self.noter(&base, camp, k, &adversaires, court);
                }
                let debut = ici.notes[..court].iter().sum::<f32>() / court as f32;
                note.apport = (debut - l.iter().map(Plan::moyenne).sum::<f32>() / l.len() as f32) / 2.0;
                l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
                l.truncate(6);
                for k in &mut l {
                    self.noter(&base, camp, k, &adversaires, total);
                }
                l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
                let mut mieux = plan(l[0].joueur);
                self.noter(&base, camp, &mut mieux, &neufs, juges);
                (note.gain, note.hasard) = ecart(&mieux.notes, &vrai.notes);
                note.mieux = mieux.joueur;
            }
            // Se dire prêt, c'est aussi ne pas relancer.
            if coup.genre == FINI && joue.relances > 0 && joue.energie >= 2 {
                let (gain, hasard) = espoir(self, joue, &vrai.notes, h);
                if gain > note.gain || l.is_empty() {
                    (note.gain, note.hasard, note.relance, note.mieux) = (gain, hasard, true, *joue);
                }
            }
            note
        }).collect()
    }

    /// Toute la manche. Joue vraiment dans p, et rend les étapes.
    pub fn tour(&mut self, p: &mut Partie, camp: usize, h: &mut Hasard) -> Vec<Etape> {
        if self.reglages.ensemble > 1 {
            return self.tour_ensemble(p, camp, h);
        }
        let mut etapes = Vec::new();
        let depart = sans_secret(p, self.r, camp);
        let adversaires = self.imaginer(&depart, camp, h);
        // D'autres équipes, pour revérifier ses choix : les mêmes pour toute la manche.
        let neufs = if self.reglages.finalistes > 0 { self.imaginer(&depart, camp, h) } else { Vec::new() };
        if self.reglages.malins > 1 {
            self.combats += (adversaires.len() + neufs.len()) * self.reglages.malins * 8;     // pour trier les équipes imaginées
        }
        loop {
            let mut base = sans_secret(p, self.r, camp);
            base.deplacements = [0; 2];
            base.quittees = [[0; 6]; 2];
            let mut meilleur = self.chercher(&base, camp, &adversaires, self.reglages.essais, h);
            let mut vraie = None;
            if self.reglages.finalistes > 0 {
                // Le plan qui a eu de la chance pendant la recherche n'est pas toujours le meilleur : on revérifie.
                let mut l = std::mem::take(&mut self.solides);
                l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
                l.dedup_by(|a, b| a.joueur == b.joueur);
                l.truncate(self.reglages.finalistes);
                if self.reglages.idees && !l.is_empty() {
                    for joueur in self.idees(&base, camp, &l[0].joueur, h) {
                        if !l.iter().any(|p| p.joueur == joueur) {
                            let mut p = Plan { joueur, notes: Vec::with_capacity(adversaires.len()) };
                            self.noter(&base, camp, &mut p, &adversaires, adversaires.len());
                            l.push(p);
                        }
                    }
                }
                let (mut mieux, graine) = (f32::MIN, h.suivant());
                for p in l {
                    let mut essai = Plan { joueur: p.joueur, notes: Vec::with_capacity(neufs.len()) };
                    self.noter(&base, camp, &mut essai, &neufs, neufs.len());
                    let mut note = essai.moyenne() + p.moyenne();
                    if self.reglages.logique {
                        // À notes presque égales, le plan où l'unité la moins utile sert le plus.
                        let moins = self.utilites(&base, camp, &p.joueur, &neufs).iter().map(|&(_, u)| u).fold(0.3, f32::min);
                        note += 0.1 * moins.max(0.0);
                    }
                    if self.reglages.loin > 0 {
                        note += 2.0 * self.voir_plus_loin(&base, camp, &p.joueur, &neufs, graine);
                    }
                    if note > mieux {
                        (mieux, vraie, meilleur) = (note, Some(essai.moyenne()), p);
                    }
                }
            }
            // Pour montrer ce qu'il a comparé : les mêmes équipes adverses pour chaque plan.
            let mut compares = vec![(meilleur.joueur, meilleur.moyenne())];
            for mut v in std::mem::take(&mut self.vus) {
                if !memes_achats(&v.joueur, &meilleur.joueur) {
                    self.noter(&base, camp, &mut v, &adversaires, adversaires.len());
                    compares.push((v.joueur, v.moyenne()));
                }
            }
            compares[1..].sort_by(|a, b| b.1.total_cmp(&a.1));
            compares.truncate(4);
            let valeur = vraie.unwrap_or(meilleur.moyenne());
            let (mut choix, mut relance, mut gain) = (meilleur.joueur, false, valeur);
            if p.joueurs[camp].relances > 0 && self.reglages.mains > 0 {
                // Relancer tout de suite, ou après avoir fait ses achats.
                let mut avant = vec![base.joueurs[camp]];
                if meilleur.joueur.energie != base.joueurs[camp].energie {
                    avant.push(meilleur.joueur);
                }
                let quelques = &adversaires[..(adversaires.len() / 2).max(2).min(adversaires.len())];
                let ici = meilleur.notes[..quelques.len()].iter().sum::<f32>() / quelques.len() as f32;
                // Ce que vaut une relance gardée pour plus tard.
                let mut prix = 0.0;
                if self.reglages.prevoit {
                    let mut sans = Plan { joueur: meilleur.joueur, notes: Vec::new() };
                    sans.joueur.relances -= 1;
                    self.noter(&base, camp, &mut sans, quelques, quelques.len());
                    prix = (ici - sans.moyenne()).max(0.0);
                }
                for j in avant {
                    if j.energie < 2 {
                        continue;
                    }
                    let mut mains = Vec::with_capacity(self.reglages.mains);
                    for _ in 0..self.reglages.mains {
                        let mut m = base.clone();
                        m.joueurs[camp] = j;
                        m.relancer(camp, h);
                        mains.push(self.chercher(&m, camp, quelques, self.reglages.essais / 5, h).moyenne());
                    }
                    let n = mains.len() as f32;
                    let mut espoir = mains.iter().sum::<f32>() / n;
                    if self.reglages.prevoit {
                        // Avec une mauvaise main, il pourra relancer encore : on garde le mieux des deux.
                        for _ in 1..j.relances {
                            espoir = mains.iter().map(|&v| v.max(espoir - prix)).sum::<f32>() / n;
                        }
                    }
                    let espoir = espoir - ici + valeur;
                    if espoir > gain + 0.005 {
                        (choix, relance, gain) = (j, true, espoir);
                    }
                }
            }
            if self.reglages.polit && !relance {
                // Dernier regard : chaque unité de la manche serait-elle mieux ailleurs ?
                let mut toutes = self.imaginer(&depart, camp, h);
                self.combats += toutes.len() * if self.reglages.malins > 1 { self.reglages.malins * 8 } else { 0 };
                toutes.extend_from_slice(&neufs);
                let mut ici = Plan { joueur: choix, notes: Vec::with_capacity(toutes.len()) };
                self.noter(&base, camp, &mut ici, &toutes, toutes.len());
                let (mut joueur, mut note) = (choix, ici.moyenne());
                for i in (0..joueur.equipe.nombre).filter(|&i| choix.equipe.pieces[i].neuve) {
                    if let Some((j, gain)) = self.mieux_case(&base, camp, &joueur, i, &toutes[..(self.reglages.adversaires / 2).max(1)], &toutes, note) {
                        if gain > 0.0 {
                            (joueur, note) = (j, note + gain);
                        }
                    }
                }
                choix = joueur;
            }
            compares[0].0 = if relance { compares[0].0 } else { choix };
            etapes.push(Etape { avant: base, apres: choix, relance, valeur: gain, compares });
            p.joueurs[camp] = choix;
            if !relance {
                self.combats += self.chez_lui.take();
                return etapes;
            }
            p.relancer(camp, h);
        }
    }
}

/// Les équipes qu'un Kregg imagine pour toute la manche.
pub struct Imaginees {
    adversaires: Vec<Adverse>,
    neufs: Vec<Adverse>,
}

/// Ce qu'un Kregg propose aux autres : ses meilleurs plans, et ce que gagnerait une relance (avant, puis après ses achats).
pub struct Proposition {
    pub plans: Vec<Joueur>,
    pub relancer: f32,
    pub acheter_puis_relancer: f32,
}

/// Ils relancent si, en moyenne, ils espèrent au moins ça de plus (la note va de -1 à 1).
const RELANCER_SI: f32 = 0.005;
/// Plans proposés par chacun.
const PROPOSES: usize = 3;
/// Avec « loin » : les plans départagés en jouant la suite, et les idées du joueur ajoutées au plus.
const DEPARTAGES: usize = 5;
const IDEES: usize = 8;
/// Combien de fois ils relisent ensemble les cases du plan choisi.
const RELECTURES: usize = 2;

/// Un Kregg parmi d'autres, dans le navigateur : ce qu'il garde en mémoire pendant la manche (voir « ensemble » dans lib.rs).
pub struct Equipier {
    pub p: Partie,
    pub en_face: Imaginees,
    pub reglages: Reglages,
    /// Le même hasard chez tous, pour qu'une relance leur donne les mêmes cartes ; et le sien.
    pub commun: Hasard,
    pub hasard: Hasard,
    pub combats: usize,
}
impl Equipier {
    pub fn base(&self, r: &Regles, camp: usize) -> Partie {
        Partie { deplacements: [0; 2], quittees: [[0; 6]; 2], ..sans_secret(&self.p, r, camp) }
    }
}

/// Tous notent chaque plan. Rend les plans du meilleur au moins bon.
fn voter(eux: &mut [(Recherche, Imaginees)], base: &Partie, camp: usize, plans: &[Joueur]) -> Vec<(Joueur, f32)> {
    let (mut notes, combien) = (plans.iter().map(|j| (*j, 0.0)).collect::<Vec<(Joueur, f32)>>(), eux.len() as f32);
    for (c, l) in eux {
        for (n, v) in notes.iter_mut().zip(c.noter_plans(base, camp, l, plans)) {
            n.1 += v / combien;
        }
    }
    notes.sort_by(|a, b| b.1.total_cmp(&a.1));
    notes
}

/// Plusieurs Kregg réfléchissent ensemble. Chacun cherche face à ses propres équipes imaginées, puis tous notent les plans de tous :
/// un plan qui a eu de la chance chez l'un est démasqué par les autres.
impl Recherche<'_> {
    pub fn preparer(&mut self, depart: &Partie, camp: usize, h: &mut Hasard) -> Imaginees {
        let l = Imaginees { adversaires: self.imaginer(depart, camp, h), neufs: self.imaginer(depart, camp, h) };
        if self.reglages.malins > 1 {
            self.combats += (l.adversaires.len() + l.neufs.len()) * self.reglages.malins * 8;
        }
        self.combats += self.chez_lui.take();
        l
    }

    /// Un Kregg cherche seul ses meilleurs plans pour cette main.
    pub fn proposer(&mut self, base: &Partie, camp: usize, en_face: &Imaginees, h: &mut Hasard) -> Proposition {
        self.chercher(base, camp, &en_face.adversaires, self.reglages.essais, h);
        let mut l = std::mem::take(&mut self.solides);
        l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
        l.dedup_by(|a, b| a.joueur == b.joueur);
        l.truncate(self.reglages.finalistes.max(1));
        for p in &mut l {
            let mut essai = Plan { joueur: p.joueur, notes: Vec::with_capacity(en_face.neufs.len()) };
            self.noter(base, camp, &mut essai, &en_face.neufs, en_face.neufs.len());
            p.notes.extend(essai.notes);
        }
        l.sort_by(|a, b| b.moyenne().total_cmp(&a.moyenne()));
        let mut sortie = Proposition { plans: l.iter().take(PROPOSES).map(|p| p.joueur).collect(), relancer: -9.0, acheter_puis_relancer: -9.0 };
        let meilleur = &l[0];
        // Et sa meilleure idée avec d'autres achats, pour la comparer.
        sortie.plans.extend(self.vus.iter().find(|v| !memes_achats(&v.joueur, &meilleur.joueur)).map(|v| v.joueur));
        if base.joueurs[camp].relances > 0 && self.reglages.mains > 0 {
            let quelques = &en_face.adversaires[..(en_face.adversaires.len() / 2).max(2).min(en_face.adversaires.len())];
            let ici = meilleur.notes[..quelques.len()].iter().sum::<f32>() / quelques.len() as f32;
            let mut sans = Plan { joueur: meilleur.joueur, notes: Vec::new() };
            sans.joueur.relances -= 1;
            self.noter(base, camp, &mut sans, quelques, quelques.len());
            let prix = (ici - sans.moyenne()).max(0.0);
            for (apres, j) in [(false, base.joueurs[camp]), (true, meilleur.joueur)] {
                if j.energie < 2 || (apres && j.energie == base.joueurs[camp].energie) {
                    continue;
                }
                let mains: Vec<f32> = (0..self.reglages.mains).map(|_| {
                    let mut m = base.clone();
                    m.joueurs[camp] = j;
                    m.relancer(camp, h);
                    self.chercher(&m, camp, quelques, self.reglages.essais / 5, h).moyenne()
                }).collect();
                let n = mains.len() as f32;
                let mut espoir = mains.iter().sum::<f32>() / n;
                for _ in 1..j.relances {
                    espoir = mains.iter().map(|&v| v.max(espoir - prix)).sum::<f32>() / n;
                }
                *(if apres { &mut sortie.acheter_puis_relancer } else { &mut sortie.relancer }) = espoir - ici;
            }
        }
        sortie
    }

    /// La note de chaque plan, face aux équipes de ce Kregg.
    pub fn noter_plans(&mut self, base: &Partie, camp: usize, en_face: &Imaginees, plans: &[Joueur]) -> Vec<f32> {
        plans.iter().map(|&joueur| {
            let (mut a, mut b) = (Plan { joueur, notes: Vec::new() }, Plan { joueur, notes: Vec::new() });
            self.noter(base, camp, &mut a, &en_face.adversaires, en_face.adversaires.len());
            self.noter(base, camp, &mut b, &en_face.neufs, en_face.neufs.len());
            (a.moyenne() + b.moyenne()) / 2.0
        }).collect()
    }

    /// Les idées du joueur, à partir de ce plan : garder un Gear, dépenser moins, se mettre devant un Garden Gnome.
    pub fn proposer_idees(&self, base: &Partie, camp: usize, joueur: &Joueur, h: &mut Hasard) -> Vec<Joueur> {
        let mut l = if self.reglages.idees { self.idees(base, camp, joueur, h) } else { Vec::new() };
        l.truncate(IDEES);
        l
    }

    /// Ce que chaque plan vaut plus tard : ce Kregg joue la suite, avec le même hasard pour tous les plans.
    pub fn noter_la_suite(&mut self, base: &Partie, camp: usize, en_face: &Imaginees, plans: &[Joueur], h: &mut Hasard) -> Vec<f32> {
        let graine = h.suivant();
        plans.iter().map(|j| self.voir_plus_loin(base, camp, j, &en_face.neufs, graine)).collect()
    }

    /// Une meilleure case pour cette unité de la manche, d'après ce Kregg.
    pub fn replacer(&mut self, base: &Partie, camp: usize, en_face: &Imaginees, joueur: &Joueur, place: usize) -> Option<Joueur> {
        let tri = &en_face.neufs[..(en_face.neufs.len() / 2).max(1)];
        self.mieux_case(base, camp, joueur, place, tri, &en_face.adversaires, 0.0).map(|(j, _)| j)
    }

    /// Le tour en entier, à plusieurs. Dans le navigateur, jouer.js fait la même chose avec un Kregg par cœur.
    fn tour_ensemble(&mut self, p: &mut Partie, camp: usize, h: &mut Hasard) -> Vec<Etape> {
        let mut etapes = Vec::new();
        let depart = sans_secret(p, self.r, camp);
        let mut eux: Vec<(Recherche, Imaginees)> = (0..self.reglages.ensemble).map(|_| {
            let mut c = Recherche::new(self.r, self.cerveau, self.reglages);
            let l = c.preparer(&depart, camp, h);
            (c, l)
        }).collect();
        loop {
            let base = Partie { deplacements: [0; 2], quittees: [[0; 6]; 2], ..sans_secret(p, self.r, camp) };
            let avis: Vec<Proposition> = eux.iter_mut().map(|(c, l)| c.proposer(&base, camp, l, h)).collect();
            let mut plans: Vec<Joueur> = Vec::new();
            for j in avis.iter().flat_map(|a| &a.plans) {
                if !plans.contains(j) {
                    plans.push(*j);
                }
            }
            let mut notes = voter(&mut eux, &base, camp, &plans);
            if self.reglages.loin > 0 {
                // Les meilleurs, et les idées du joueur, départagés en jouant aussi la suite.
                let mut l: Vec<Joueur> = notes.iter().take(DEPARTAGES).map(|n| n.0).collect();
                l.extend(eux[0].0.proposer_idees(&base, camp, &notes[0].0, h).into_iter().filter(|j| !plans.contains(j)));
                let mut fins = voter(&mut eux, &base, camp, &l);
                let l: Vec<Joueur> = fins.iter().map(|f| f.0).collect();
                let combien = eux.len() as f32;
                let mut suite = vec![0.0; l.len()];
                for (c, imaginees) in &mut eux {
                    for (s, v) in suite.iter_mut().zip(c.noter_la_suite(&base, camp, imaginees, &l, h)) {
                        *s += v / combien;
                    }
                }
                let mut ordre: Vec<usize> = (0..l.len()).collect();
                ordre.sort_by(|&a, &b| (fins[b].1 + suite[b]).total_cmp(&(fins[a].1 + suite[a])));
                fins = ordre.iter().map(|&i| fins[i]).collect();
                fins.extend(notes.into_iter().filter(|n| !l.contains(&n.0)));
                notes = fins;
            }
            let (mut choix, mut valeur) = notes[0];
            let moyenne = |f: &dyn Fn(&Proposition) -> f32| avis.iter().map(f).sum::<f32>() / avis.len() as f32;
            let (avant, apres) = (moyenne(&|a| a.relancer), moyenne(&|a| a.acheter_puis_relancer));
            let relance = avant.max(apres) > RELANCER_SI;
            if relance {
                choix = if avant >= apres { base.joueurs[camp] } else { choix };
                valeur += avant.max(apres);
            } else {
                for _ in 0..RELECTURES {
                    let mut l = vec![choix];
                    let places: Vec<usize> = (0..choix.equipe.nombre).filter(|&i| choix.equipe.pieces[i].neuve).collect();
                    for (n, (c, imaginees)) in eux.iter_mut().enumerate() {
                        if let Some(j) = places.get(n % places.len().max(1)).and_then(|&i| c.replacer(&base, camp, imaginees, &choix, i)) {
                            if !l.contains(&j) {
                                l.push(j);
                            }
                        }
                    }
                    let mieux = voter(&mut eux, &base, camp, &l)[0];
                    if mieux.0 == choix {
                        break;
                    }
                    (choix, valeur) = mieux;
                }
            }
            // Pour montrer ce qu'ils ont comparé : le choix, puis les meilleurs plans avec d'autres achats.
            let mut compares = vec![if relance { notes[0] } else { (choix, valeur) }];
            for (j, v) in notes {
                if compares.len() < 4 && !compares.iter().any(|(c, _)| memes_achats(c, &j)) {
                    compares.push((j, v));
                }
            }
            etapes.push(Etape { avant: base.clone(), apres: choix, relance, valeur, compares });
            p.joueurs[camp] = choix;
            if !relance {
                self.combats += eux.iter().map(|(c, _)| c.combats).sum::<usize>();
                return etapes;
            }
            p.relancer(camp, h);
        }
    }
}

/// Mêmes unités et mêmes améliorations, peu importe les cases et les Gears.
pub fn memes_achats(a: &Joueur, b: &Joueur) -> bool {
    a.equipe.nombre == b.equipe.nombre
        && a.equipe.liste().iter().all(|p| b.equipe.unite(p.nom).is_some_and(|i| b.equipe.pieces[i].tiers == p.tiers))
}

/// Vrai si aucune case ni aucun Gear n'est utilisé deux fois.
pub fn coherent(j: &Joueur) -> bool {
    let (mut cases, mut gears) = (0u32, 0u8);
    for p in j.equipe.liste() {
        let g = if p.gear > 0 { 1 << p.gear } else { 0 };
        if cases >> p.case & 1 == 1 || gears & g != 0 {
            return false;
        }
        cases |= 1 << p.case;
        gears |= g;
    }
    true
}

impl Etape {
    /// Pareil que « decisions », mais dans l'ordre que ce cerveau préfère : parmi les décisions qui avancent vers le plan, on tire
    /// selon ses propres parts. Jamais de détour (poser ailleurs, puis déplacer). Le plan ne dit rien des cartes à jeter : là, il
    /// garde ses habitudes, sinon la leçon « prêt » lui apprendrait à ne plus en jeter.
    pub fn decisions_a_sa_facon(&self, r: &Regles, camp: usize, c: &Cerveau, h: &mut Hasard) -> Vec<(Partie, usize)> {
        let (mut m, but, mut liste) = (self.avant.clone(), self.apres.equipe, Vec::new());
        for p in m.joueurs[camp].equipe.liste_mut() {
            if p.gear_neuf && but.unite(p.nom).is_none_or(|i| but.pieces[i].gear != p.gear) {
                p.gear = 0;
            }
        }
        for _ in 0..40 {
            let permises = m.permises(r, camp);
            let (mut bonnes, mut bloquees) = ([false; ACTIONS], Vec::new());
            for p in but.liste() {
                let nom = p.nom as usize;
                let Some(i) = m.joueurs[camp].equipe.unite(p.nom) else {
                    bonnes[ACHETER + nom * 20 + p.case as usize] = true;
                    continue;
                };
                let ici = m.joueurs[camp].equipe.pieces[i];
                if ici.neuve && ici.case != p.case {
                    let debut = if ici.offerte { DEPLACER } else { ACHETER } + nom * 20;
                    bonnes[debut + p.case as usize] = true;
                    bloquees.push(debut);
                }
                for t in 1..4 {
                    bonnes[AMELIORER + nom * 3 + t - 1] |= (p.tiers & !ici.tiers) >> t & 1 == 1;
                }
                if p.gear > 0 && ici.gear == 0 {
                    bonnes[GEAR + (p.gear as usize - 1) * 6 + nom] = true;
                }
            }
            let possible = |b: &[bool; ACTIONS]| b.iter().zip(&permises).any(|(&b, &p)| b && p);
            if !possible(&bonnes) {
                // Deux unités qui échangent leurs cases : l'une doit d'abord passer ailleurs.
                for debut in bloquees {
                    bonnes[debut..debut + 20].fill(true);
                }
                if !possible(&bonnes) {
                    bonnes[if self.relance { RELANCER } else { PRET }] = true;
                }
            }
            let parts = c.probabilites(&m, r, camp, &permises);
            // Une carte dont le plan ne se sert pas : il la jette aussi souvent que d'habitude, ni plus ni moins.
            let jetees: Vec<f32> = (0..6).map(|n| if but.unite(n as u8).is_none() { parts[JETER + n] } else { 0.0 }).collect();
            if h.part() < jetees.iter().sum::<f32>() {
                bonnes = std::array::from_fn(|a| a >= JETER && jetees[a - JETER] > 0.0);
            }
            let gardees: Vec<f32> = (0..ACTIONS).map(|a| if bonnes[a] && permises[a] { parts[a].max(1e-20) } else { 0.0 }).collect();
            let Some(a) = tirer(&gardees, h) else { break };
            liste.push((m.clone(), a));
            if a == PRET || a == RELANCER {
                break;
            }
            m.jouer(r, camp, a, h);
        }
        liste
    }

    /// Les petites décisions qui mènent au plan, pour que le réseau apprenne à faire pareil :
    /// déplacer, acheter, améliorer, mettre les Gears, puis relancer ou se dire prêt.
    pub fn decisions(&self, r: &Regles, camp: usize) -> Vec<(Partie, usize)> {
        let mut m = self.avant.clone();
        let mut h = Hasard(0);
        let mut liste = Vec::new();
        let mut faire = |m: &mut Partie, a: usize| {
            if m.permises(r, camp)[a] {
                liste.push((m.clone(), a));
                m.jouer(r, camp, a, &mut h);
                true
            } else {
                false
            }
        };
        let but = self.apres.equipe;
        // Un Gear posé plus tôt dans la manche a pu être repris (le réseau n'a pas de décision pour ça).
        for p in m.joueurs[camp].equipe.liste_mut() {
            if p.gear_neuf && but.unite(p.nom).is_none_or(|i| but.pieces[i].gear != p.gear) {
                p.gear = 0;
            }
        }
        for _ in 0..3 {
            for i in 0..m.joueurs[camp].equipe.nombre {
                let p = m.joueurs[camp].equipe.pieces[i];
                if let Some(k) = but.unite(p.nom) {
                    if p.neuve && but.pieces[k].case != p.case {
                        let debut = if p.offerte { DEPLACER } else { ACHETER };
                        faire(&mut m, debut + p.nom as usize * 20 + but.pieces[k].case as usize);
                    }
                }
            }
        }
        for p in but.liste() {
            if m.joueurs[camp].equipe.unite(p.nom).is_none() {
                faire(&mut m, ACHETER + p.nom as usize * 20 + p.case as usize);
            }
        }
        for p in but.liste() {
            if let Some(i) = m.joueurs[camp].equipe.unite(p.nom) {
                for t in 1..4 {
                    if (p.tiers & !m.joueurs[camp].equipe.pieces[i].tiers) >> t & 1 == 1 {
                        faire(&mut m, AMELIORER + p.nom as usize * 3 + t - 1);
                    }
                }
            }
        }
        for p in but.liste() {
            if let Some(i) = m.joueurs[camp].equipe.unite(p.nom) {
                if p.gear > 0 && m.joueurs[camp].equipe.pieces[i].gear == 0 {
                    faire(&mut m, GEAR + (p.gear as usize - 1) * 6 + p.nom as usize);
                }
            }
        }
        faire(&mut m, if self.relance { RELANCER } else { PRET });
        liste
    }
}

#[cfg(test)]
mod essais {
    use super::*;

    /// Face à un deck inconnu, il s'attend aux combos forts bien plus souvent que le hasard (8 %), sans oublier les autres decks.
    #[test]
    fn decks_de_la_meta() {
        let (woodcarver, juggernut, grenouille, mut h) = (5, 15, 2, Hasard(7));
        let r = Regles { fiches: Vec::new(), carte: vec![b'.'; 40], noms: [[0, 1, 2, 3, 4, 6]; 2], couts: [[2; 6]; 2], gears: [[1, 3]; 2],
                         deck_cache: true, tarifs: (0..24).collect(), cartes: Vec::new() };
        let mut vue = Equipe { nombre: 1, ..Default::default() };
        let (mut combos, mut vues) = (0, [0; 24]);
        for _ in 0..20000 {
            let d = imaginer_deck(&r, &Equipe::default(), 1, &mut h);
            combos += ((d.noms[1].contains(&woodcarver) || d.noms[1].contains(&juggernut)) && d.gears[1].contains(&grenouille)) as usize;
            for (i, n) in d.noms[1].into_iter().enumerate() {
                vues[n as usize] += 1;
                assert!(!d.noms[1][..i].contains(&n) && d.couts[1][i] == n as i32);
            }
            assert!(d.gears[1][0] != d.gears[1][1] && d.gears[1].iter().all(|g| (1..12).contains(g)));
            assert_eq!(d.noms[0], r.noms[0]);
        }
        println!("combos : {combos} sur 20000, cartes : {vues:?}");
        assert!((3000..4500).contains(&combos));
        assert!(vues.iter().all(|&n| n > 100));
        // Ce qui a été montré ne change jamais.
        vue.pieces[0] = Piece { nom: 3, gear: 2, ..Default::default() };
        for _ in 0..500 {
            let d = imaginer_deck(&r, &vue, 1, &mut h);
            assert!(d.noms[1][3] == 3 && d.gears[1][1] == 3);
        }
    }
}
