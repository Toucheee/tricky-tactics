//! Des milliers de matchs de Kregg contre lui-même, pour l'entraînement (ia/apprendre.py).

use std::sync::atomic::{AtomicU32, AtomicUsize, Ordering};
use std::sync::Mutex;

use crate::jeu::*;
use crate::recherche::{bouger, changer_gear, instinct, regles_du_match, tous_les_achats, Etape, Recherche, Reglages};
use crate::relecture::relire;
use crate::reseau::{tirer, Cerveau};
use crate::tous;

/// Octets par leçon : 34 nombres, 300 bits de plateau, 198 bits de décisions permises, la
/// décision, puis l'avantage et le résultat (voir FORMAT dans ia/apprendre.py).
pub const LECON: usize = 208;
/// Part de l'écart passée d'une décision à la précédente (GAE).
const LAMBDA: f32 = 0.95;

pub fn ecrire(sortie: &mut Vec<u8>, vue: &[f32; VUE], permises: &[bool; ACTIONS], action: usize, a: f32, b: f32) {
    for v in &vue[..34] {
        sortie.extend(v.to_le_bytes());
    }
    let mut bits = [0u8; 63];
    for (i, v) in vue[34..].iter().enumerate() {
        bits[i / 8] |= ((*v != 0.0) as u8) << (i % 8);
    }
    for (i, v) in permises.iter().enumerate() {
        bits[38 + i / 8] |= (*v as u8) << (i % 8);
    }
    sortie.extend(bits);
    sortie.push(action as u8);
    sortie.extend(a.to_le_bytes());
    sortie.extend(b.to_le_bytes());
}

/// Pareil pour le cerveau « toutes unités » (voir FORMAT dans ia/tous.py).
pub const LECON_GENERALE: usize = 12 * 8 + tous::COMMUN * 4 + tous::PLATEAU + 34;

/// Une leçon, telle que ce genre de cerveau voit le match.
pub fn lecon(sortie: &mut Vec<u8>, general: bool, p: &Partie, r: &Regles, camp: usize, permises: &[bool; ACTIONS], action: usize, a: f32, b: f32) {
    if !general {
        return ecrire(sortie, &p.voir(r, camp), permises, action, a, b);
    }
    let v = tous::voir(p, r, camp);
    sortie.extend(v.unites.as_flattened());
    v.commun.iter().for_each(|x| sortie.extend(x.to_le_bytes()));
    sortie.extend(v.carte);
    let mut bits = [0u8; 25];
    for (i, v) in permises.iter().enumerate() {
        bits[i / 8] |= (*v as u8) << (i % 8);
    }
    sortie.extend(bits);
    sortie.push(action as u8);
    sortie.extend(a.to_le_bytes());
    sortie.extend(b.to_le_bytes());
}

/// Le style de l'élève : ce qu'un combat lui rapporte en plus du match. Tout à 0 : seul le match compte.
/// 1. gagner en gardant des PV ; 2. perdre de justesse plutôt que largement ; 3. gagner vite. Changé par « regler_style ».
static STYLE: [AtomicU32; 3] = [const { AtomicU32::new(0) }; 3];
/// Le chrono d'un combat, en millisecondes : gagner à la fin ne rapporte rien pour la vitesse.
const LENT: f32 = 30_000.0;

pub fn regler_style(style: [f32; 3]) {
    for (garde, v) in STYLE.iter().zip(style) {
        garde.store(v.to_bits(), Ordering::Relaxed);
    }
}

/// Ce que ce combat rapporte à ce camp. pv : la part de PV qui reste au gagnant.
fn recompense(style: [f32; 3], camp: usize, gagnant: i8, pv: f32, duree: i64) -> f32 {
    match gagnant {
        -1 => 0.0,
        g if g == camp as i8 => style[0] * pv + style[2] * (1.0 - duree as f32 / LENT).max(0.0),
        _ => -style[1] * pv,
    }
}

struct Pas {
    /// La leçon déjà écrite ; ses 8 derniers octets (avantage, résultat) sont remplis à la fin du match.
    octets: Vec<u8>,
    valeur: f32,
    /// Ce que le combat qui suit cette décision rapporte (voir STYLE).
    gain: f32,
}

/// Joue des matchs. adversaires[n] : le cerveau en face au match n (0 = le même, les deux côtés
/// donnent alors des leçons). Rend les leçons et la note de chaque match.
pub fn generer(r: &Regles, cerveaux: &[Cerveau], adversaires: &[i32], graine: u64, fils: usize) -> (Vec<u8>, Vec<f32>) {
    let suivant = AtomicUsize::new(0);
    let style = [0, 1, 2].map(|i| f32::from_bits(STYLE[i].load(Ordering::Relaxed)));
    let tout = Mutex::new((Vec::new(), vec![0.0f32; adversaires.len()]));
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| {
                let (mut octets, mut notes) = (Vec::new(), Vec::new());
                loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if n >= adversaires.len() {
                        break;
                    }
                    let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64));
                    h.0 = h.suivant();
                    let eleve = n % 2;
                    let r = &regles_du_match(r, &mut h);
                    let mut p = Partie::nouvelle(r, &mut h);
                    let mut pas: [Vec<Pas>; 2] = [Vec::new(), Vec::new()];
                    while !p.finie() {
                        for camp in 0..2 {
                            let apprend = camp == eleve || adversaires[n] == 0;
                            let c = &cerveaux[if apprend { 0 } else { adversaires[n] as usize }];
                            for essai in 0.. {
                                let permises = p.permises(r, camp);
                                // Jamais plus de 60 décisions : au-delà, il se dit prêt.
                                let action = if essai == 60 { PRET } else { tirer(&c.probabilites(&p, r, camp, &permises), &mut h).unwrap_or(PRET) };
                                if apprend {
                                    let mut octets = Vec::with_capacity(LECON_GENERALE);
                                    lecon(&mut octets, c.general(), &p, r, camp, &permises, action, 0.0, 0.0);
                                    pas[camp].push(Pas { octets, valeur: c.valeur(&p, r, camp), gain: 0.0 });
                                }
                                if p.jouer(r, camp, action, &mut h) {
                                    break;
                                }
                            }
                        }
                        let (gagnant, pv, duree) = p.combat_minute(r, h.entier(2) as u8);
                        for camp in 0..2 {
                            if let Some(dernier) = pas[camp].last_mut() {
                                dernier.gain = recompense(style, camp, gagnant, pv, duree);
                            }
                        }
                        p.finir_manche(gagnant);
                        p.remplir(0, &mut h);
                        p.remplir(1, &mut h);
                    }
                    for camp in 0..2 {
                        let (mut avantage, mut apres) = (0.0, p.note(camp));
                        let mut a = vec![0.0; pas[camp].len()];
                        for (i, e) in pas[camp].iter().enumerate().rev() {
                            avantage = e.gain + apres - e.valeur + LAMBDA * avantage;
                            a[i] = avantage;
                            apres = e.valeur;
                        }
                        for (e, a) in pas[camp].iter().zip(a) {
                            octets.extend(&e.octets[..e.octets.len() - 8]);
                            octets.extend(a.to_le_bytes());
                            octets.extend((a + e.valeur).to_le_bytes());
                        }
                    }
                    notes.push((n, p.note(eleve)));
                }
                let mut t = tout.lock().unwrap();
                t.0.extend(octets);
                for (n, v) in notes {
                    t.1[n] = v;
                }
            });
        }
    });
    tout.into_inner().unwrap()
}

/// Joue une manche à l'instinct et la rend telle quelle, main par main, comme si c'était un plan réfléchi. Pour vérifier les
/// leçons : en recopiant son propre jeu, il ne doit ni progresser ni s'affaiblir.
fn manche_recopiee(p: &mut Partie, r: &Regles, camp: usize, c: &Cerveau, h: &mut Hasard) -> Vec<Etape> {
    let (mut etapes, mut avant) = (Vec::new(), p.clone());
    for _ in 0..60 {
        let a = tirer(&c.probabilites(p, r, camp, &p.permises(r, camp)), h).unwrap_or(PRET);
        if a == PRET || a == RELANCER {
            etapes.push(Etape { avant: avant.clone(), apres: p.joueurs[camp], relance: a == RELANCER, valeur: 0.0, compares: Vec::new() });
        }
        if p.jouer(r, camp, a, h) {
            break;
        }
        if a == RELANCER {
            avant = p.clone();
        }
    }
    etapes
}

/// Joue une manche à l'instinct, puis relit ses places contre « combien » équipes imaginées. Rend ce qu'il
/// fallait faire depuis ses dernières cartes : l'instinct apprendra à trouver ces places tout seul.
pub fn manche_relue(p: &mut Partie, r: &Regles, camp: usize, c: &Cerveau, combien: usize, h: &mut Hasard) -> Etape {
    let mut avant = p.clone();
    for _ in 0..40 {
        let a = tirer(&c.probabilites(p, r, camp, &p.permises(r, camp)), h).unwrap_or(PRET);
        let pret = p.jouer(r, camp, a, h);
        if a == RELANCER {
            avant = p.clone();
        }
        if pret {
            break;
        }
    }
    let valeur = relire(p, r, camp, c, combien, h).1;
    avant.deplacements[camp] = 0;
    avant.quittees[camp] = [0; 6];
    Etape { avant, apres: p.joueurs[camp], relance: false, valeur, compares: Vec::new() }
}

/// Des leçons à imiter : ce que Kregg décide quand il prend son temps. Dans chaque match, une manche sur trois
/// est jouée ainsi : en réfléchissant (reflechit fois sur 100), sinon en relisant ses places. relit = 0 : en recopiant son propre jeu.
pub fn conseils(r: &Regles, cerveau: &Cerveau, matchs: usize, graine: u64, fils: usize, reglages: Reglages, relit: usize, reflechit: usize) -> Vec<u8> {
    let suivant = AtomicUsize::new(0);
    let tout = Mutex::new(Vec::new());
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| {
                let mut octets = Vec::new();
                loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if n >= matchs {
                        break;
                    }
                    let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64));
                    h.0 = h.suivant();
                    let r = &regles_du_match(r, &mut h);
                    let mut p = Partie::nouvelle(r, &mut h);
                    while !p.finie() {
                        for camp in 0..2 {
                            if h.entier(3) > 0 {
                                instinct(&mut p, r, camp, cerveau, &mut h, false, true);
                                continue;
                            }
                            let pense = h.entier(100) < reflechit;
                            let etapes = if pense {
                                Recherche::new(r, cerveau, reglages).tour(&mut p, camp, &mut h)
                            } else if relit == 0 {
                                manche_recopiee(&mut p, r, camp, cerveau, &mut h)
                            } else {
                                vec![manche_relue(&mut p, r, camp, cerveau, relit, &mut h)]
                            };
                            for e in &etapes {
                                for (m, action) in e.decisions_a_sa_facon(r, camp, cerveau, &mut h) {
                                    // Une leçon compare la bonne décision à toutes celles qu'elle connaît. En cacher une (relancer, jeter)
                                    // la rendrait plus rare : jusqu'au 25/12/2026, il apprenait ainsi à finir sans relancer.
                                    let mut permises = m.permises(r, camp);
                                    if !pense && relit > 0 {
                                        // Relire ses places n'apprend qu'une chose : la case de chaque unité.
                                        let debut = match action {
                                            ACHETER..AMELIORER => action - (action - ACHETER) % 20,
                                            DEPLACER..JETER => action - (action - DEPLACER) % 20,
                                            _ => continue,
                                        };
                                        (0..ACTIONS).filter(|a| !(debut..debut + 20).contains(a)).for_each(|a| permises[a] = false);
                                    }
                                    lecon(&mut octets, cerveau.general(), &m, r, camp, &permises, action, 0.0, e.valeur);
                                }
                            }
                        }
                        let (gagnant, _) = p.combat(r, h.entier(2) as u8);
                        p.finir_manche(gagnant);
                        p.remplir(0, &mut h);
                        p.remplir(1, &mut h);
                    }
                }
                tout.lock().unwrap().extend(octets);
            });
        }
    });
    tout.into_inner().unwrap()
}

/// Des leçons pour le juge : la situation juste après chaque combat, avant les nouvelles cartes, et le
/// résultat final du match. Une manche sur trois est jouée autrement que l'instinct, car la réflexion
/// a besoin d'estimer aussi ces situations-là. manques : un joueur sur deux n'a pas débloqué toutes ses améliorations, et
/// seules ses leçons à lui sont gardées.
pub fn apres_combats(r: &Regles, cerveau: &Cerveau, matchs: usize, graine: u64, fils: usize, manques: bool) -> Vec<u8> {
    let suivant = AtomicUsize::new(0);
    let tout = Mutex::new(Vec::new());
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| {
                let mut octets = Vec::new();
                loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if n >= matchs {
                        break;
                    }
                    let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64));
                    h.0 = h.suivant();
                    let r = &regles_du_match(r, &mut h);
                    let mut p = Partie::nouvelle(r, &mut h);
                    if manques {
                        let part = h.part();
                        p.joueurs[n % 2].bloques = std::array::from_fn(|_| (1..4).map(|t| ((h.part() < part) as u8) << t).sum());
                    }
                    let recherche = Recherche::new(r, cerveau, Reglages { adversaires: 0, essais: 0, mains: 0, ..Default::default() });
                    let mut vues: Vec<Partie> = Vec::new();
                    while !p.finie() {
                        for camp in 0..2 {
                            if h.entier(3) > 0 {
                                instinct(&mut p, r, camp, cerveau, &mut h, false, true);
                                continue;
                            }
                            for _ in 0..h.entier(3) {
                                if p.joueurs[camp].relances > 0 {
                                    p.relancer(camp, &mut h);
                                }
                            }
                            let achats = tous_les_achats(&p.joueurs[camp], &r.couts[camp]);
                            recherche.acheter(&mut p, camp, &achats[h.entier(achats.len())], None, &mut h);
                            for _ in 0..h.entier(4) {
                                bouger(&mut p, camp, &mut h);
                            }
                            for _ in 0..h.entier(3) {
                                changer_gear(&mut p.joueurs[camp], &mut h);
                            }
                            if h.entier(2) == 0 {
                                instinct(&mut p, r, camp, cerveau, &mut h, false, false);
                            }
                            p.deplacements[camp] = 0;
                            p.quittees[camp] = [0; 6];
                        }
                        let (gagnant, _) = p.combat(r, h.entier(2) as u8);
                        p.finir_manche(gagnant);
                        if !p.finie() {
                            vues.push(p.clone());
                        }
                        p.remplir(0, &mut h);
                        p.remplir(1, &mut h);
                    }
                    for vue in &vues {
                        for camp in (0..2).filter(|c| !manques || *c == n % 2) {
                            lecon(&mut octets, cerveau.general(), vue, r, camp, &[false; ACTIONS], 0, 0.0, p.note(camp));
                        }
                    }
                }
                tout.lock().unwrap().extend(octets);
            });
        }
    });
    tout.into_inner().unwrap()
}
