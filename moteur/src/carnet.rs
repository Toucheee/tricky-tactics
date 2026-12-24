//! Le carnet de Kregg : des matchs contre lui-même, notés dans le détail pour ses statistiques.
//! Cinq tableaux, lus par ia/donnees.py (mêmes colonnes, dans le même ordre) :
//! parties, manches, poses (chaque unité de chaque combat), coups (chaque décision), raisons.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

use crate::combat::{affiche, Combat, GEARS, NOMS};
use crate::jeu::*;
use crate::recherche::regles_du_match;
use crate::reseau::{tirer, Cerveau};
use crate::tous::{self, Vue};

const RIEN: u8 = 255;
/// Ce qu'on cache pour savoir si ça compte : ses 6 unités, les 6 d'en face, la carte, le score,
/// son énergie et ses relances, ses autres cartes en main.
pub const ELEMENTS: usize = 16;

/// Une décision en 3 nombres : genre (0 prêt, 1 relancer, 2 poser, 3 améliorer, 4 Gear, 5 déplacer,
/// 6 jeter), unité, puis la case, l'amélioration ou le Gear.
fn decrire(p: &Partie, r: &Regles, camp: usize, action: usize) -> [u8; 3] {
    let nom = |i: usize| r.noms[camp][i];
    match action {
        PRET => [0, RIEN, RIEN],
        RELANCER => [1, RIEN, RIEN],
        a if a < AMELIORER => {
            let (i, c) = ((a - ACHETER) / 20, (a - ACHETER) % 20);
            [if p.joueurs[camp].equipe.unite(i as u8).is_some() { 5 } else { 2 }, nom(i), c as u8]
        }
        a if a < GEAR => [3, nom((a - AMELIORER) / 3), ((a - AMELIORER) % 3 + 1) as u8],
        a if a < DEPLACER => [4, nom((a - GEAR) % 6), r.gears[camp][(a - GEAR) / 6]],
        a if a < JETER => [5, nom((a - DEPLACER) / 20), ((a - DEPLACER) % 20) as u8],
        a => [6, nom(a - JETER), RIEN],
    }
}

/// Le numéro dans le deck de l'unité que cette décision concerne.
fn concernee(action: usize) -> usize {
    match action {
        PRET | RELANCER => 6,
        a if a < AMELIORER => (a - ACHETER) / 20,
        a if a < GEAR => (a - AMELIORER) / 3,
        a if a < DEPLACER => (a - GEAR) % 6,
        a if a < JETER => (a - DEPLACER) / 20,
        a => a - JETER,
    }
}

/// Ce qu'il verrait sans cet élément. None s'il n'y a rien à cacher.
fn cacher(v: &Vue, e: usize, sauf: usize) -> Option<Vue> {
    let mut w = *v;
    match e {
        0..6 => {
            if e == sauf || v.unites[e][3] >= 20 {
                return None;
            }
            let u = &mut w.unites[e];
            (u[1], u[2], u[3], u[5], u[6]) = (0, 0, RIEN, 0, 0);
        }
        6..12 => {
            if v.unites[e][0] == RIEN {
                return None;
            }
            w.unites[e] = [RIEN, 0, 0, RIEN, 0, 0, 0, 0];
        }
        12 => {
            if v.carte.iter().all(|&t| t == 0) {
                return None;
            }
            w.carte.fill(0);
        }
        13 => {
            if v.commun[0] == 1.0 {
                return None;
            }
            w.commun[..11].fill(0.0);
            (w.commun[0], w.commun[7], w.commun[10]) = (1.0, 1.0, 1.0);
            w.commun[16..26].fill(0.0);
        }
        14 => (w.commun[11], w.commun[12]) = (0.5, 0.5),
        _ => {
            w.unites[..6].iter_mut().enumerate().filter(|(i, _)| *i != sauf).for_each(|(_, u)| u[4] = 0);
            if w.unites[..6] == v.unites[..6] {
                return None;
            }
        }
    }
    Some(w)
}

fn parts(notes: &[f32], permises: &[bool]) -> Vec<f32> {
    let max = notes.iter().zip(permises).filter(|(_, &ok)| ok).fold(f32::MIN, |m, (&v, _)| m.max(v));
    let l: Vec<f32> = notes.iter().zip(permises).map(|(&v, &ok)| if ok { (v - max).exp() } else { 0.0 }).collect();
    let total: f32 = l.iter().sum();
    l.into_iter().map(|v| v / total).collect()
}

/// Un combat, avec le bilan de chaque unité posée.
fn combattre<'a>(p: &Partie, r: &'a Regles, premier: u8) -> (i8, Combat<'a>) {
    let mut c = Combat::new(&r.fiches, &p.pions(r), &r.carte, 1, premier);
    let g = c.jouer().map_or(-1, |g| g as i8);
    (g, c)
}

/// Les dégâts et les éliminations de ses squelettes (Frog Witch) ou de son épouvantail (Gear Strawman).
fn par_invocations(c: &Combat, posees: usize, camp: usize, nom: u8, gear: u8) -> (f64, i64) {
    c.unites[posees..].iter()
        .filter(|i| i.camp as usize == camp && match NOMS[i.nom as usize] {
            "Skeleton" => NOMS[nom as usize] == "Frog Witch",
            _ => GEARS[gear as usize] == "strawman",
        })
        .fold((0.0, 0), |(d, e), i| (d + i.inflige, e + i.eliminations))
}

/// Et si une seule unité neuve avait été ailleurs ? Rend : essais, essais gagnés, puis l'unité et la
/// case d'un essai gagné (255 = aucun).
fn ailleurs(p: &Partie, r: &Regles, camp: usize, premier: u8) -> [u8; 4] {
    let (mut essais, mut gagnes, mut unite, mut place) = (0u8, 0u8, RIEN, RIEN);
    for i in 0..p.joueurs[camp].equipe.nombre {
        if !p.joueurs[camp].equipe.pieces[i].neuve {
            continue;
        }
        for case in (0..20).filter(|&c| p.libres(camp) >> c & 1 == 1) {
            let mut q = p.clone();
            q.joueurs[camp].equipe.pieces[i].case = case;
            essais = essais.saturating_add(1);
            if q.combat(r, premier).0 == camp as i8 {
                gagnes = gagnes.saturating_add(1);
                (unite, place) = (r.noms[camp][p.joueurs[camp].equipe.pieces[i].nom as usize], case);
            }
        }
    }
    [essais, gagnes, unite, place]
}

fn ajouter<const N: usize>(t: &mut Vec<u8>, octets: [u8; N]) {
    t.extend(octets);
}

/// avec_coups, avec_raisons : les premiers matchs sont notés plus en détail.
pub fn observer(r: &Regles, cerveau: &Cerveau, matchs: usize, avec_coups: usize, avec_raisons: usize, graine: u64, fils: usize) -> [Vec<u8>; 5] {
    let suivant = AtomicUsize::new(0);
    let tout = Mutex::new(<[Vec<u8>; 5]>::default());
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| {
                let mut t = <[Vec<u8>; 5]>::default();
                loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if n >= matchs {
                        break;
                    }
                    un_match(r, cerveau, n, n < avec_coups, n < avec_raisons, graine, &mut t);
                }
                let mut tout = tout.lock().unwrap();
                tout.iter_mut().zip(t).for_each(|(a, b)| a.extend(b));
            });
        }
    });
    tout.into_inner().unwrap()
}

fn un_match(base: &Regles, cerveau: &Cerveau, n: usize, avec_coups: bool, avec_raisons: bool, graine: u64, t: &mut [Vec<u8>; 5]) {
    let [parties, manches, poses, coups, raisons] = t;
    let id = (n as u32).to_le_bytes();
    let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64));
    h.0 = h.suivant();
    let r = &regles_du_match(base, &mut h);
    let carte = base.cartes.iter().position(|c| *c == r.carte).map_or(RIEN, |i| i as u8);
    let mut p = Partie::nouvelle(r, &mut h);
    while !p.finie() {
        let manche = p.manche as u8;
        let mut chances = [0.0f32; 2];
        for camp in 0..2 {
            for ordre in 0..=60u8 {
                let permises = p.permises(r, camp);
                let l = cerveau.probabilites(&p, r, camp, &permises);
                let action = if ordre == 60 { PRET } else { tirer(&l, &mut h).unwrap_or(PRET) };
                chances[camp] = (cerveau.valeur(&p, r, camp) + 1.0) / 2.0;
                if avec_coups {
                    noter_coup(&p, r, camp, ordre, action, &l, chances[camp], id, coups);
                }
                if avec_raisons {
                    noter_raisons(&p, r, cerveau, camp, ordre, action, &l, chances[camp], &permises, id, raisons);
                }
                if p.jouer(r, camp, action, &mut h) {
                    break;
                }
            }
        }
        let premier = h.entier(2) as u8;
        let (gagnant, c) = combattre(&p, r, premier);
        let autre = p.combat(r, 1 - premier).0;
        ajouter(manches, id);
        ajouter(manches, [manche, premier, gagnant as u8, autre as u8]);
        ajouter(manches, (c.t as u32).to_le_bytes());
        for camp in 0..2 {
            ajouter(manches, [p.joueurs[camp].energie as u8, p.joueurs[camp].relances as u8, p.joueurs[camp].coeurs as u8]);
            ajouter(manches, chances[camp].to_le_bytes());
            ajouter(manches, if avec_coups { ailleurs(&p, r, camp, premier) } else { [0, 0, RIEN, RIEN] });
        }
        let mut place = 0;
        let posees = p.joueurs[0].equipe.nombre + p.joueurs[1].equipe.nombre;
        for camp in 0..2 {
            for q in p.joueurs[camp].equipe.liste() {
                let u = &c.unites[place];
                place += 1;
                let gear = if q.gear == 0 { 0 } else { r.gears[camp][q.gear as usize - 1] };
                let (degats, eliminations) = par_invocations(&c, posees, camp, u.nom, gear);
                ajouter(poses, id);
                ajouter(poses, [manche, camp as u8, r.noms[camp][q.nom as usize], q.case, q.tiers >> 1,
                                gear,
                                q.neuve as u8, q.offerte as u8, u.vivant as u8, (u.eliminations + eliminations) as u8]);
                for v in [affiche(u.inflige + degats), affiche(u.recu), affiche(u.soigne), affiche(u.pv.max(0.0)), u.pv_max, u.mort_a] {
                    ajouter(poses, (v.clamp(0, 65535) as u16).to_le_bytes());
                }
            }
        }
        p.finir_manche(gagnant);
        p.remplir(0, &mut h);
        p.remplir(1, &mut h);
    }
    let note = p.note(0);
    ajouter(parties, id);
    ajouter(parties, [carte, if note > 0.0 { 1 } else if note < 0.0 { 2 } else { 0 }, p.jouees as u8]);
    for camp in 0..2 {
        ajouter(parties, r.noms[camp]);
        ajouter(parties, r.gears[camp]);
        ajouter(parties, [p.joueurs[camp].coeurs.max(0) as u8]);
    }
}

fn noter_coup(p: &Partie, r: &Regles, camp: usize, ordre: u8, action: usize, l: &[f32], chance: f32, id: [u8; 4], t: &mut Vec<u8>) {
    let j = &p.joueurs[camp];
    ajouter(t, id);
    ajouter(t, [p.manche as u8, camp as u8, ordre]);
    ajouter(t, decrire(p, r, camp, action));
    ajouter(t, [j.energie as u8, j.relances as u8]);
    ajouter(t, j.main.map(|c| if c < 6 { r.noms[camp][c as usize] } else { RIEN }));
    ajouter(t, [l.iter().filter(|&&v| v > 0.0).count() as u8]);
    let entropie: f32 = l.iter().filter(|&&v| v > 0.0).map(|&v| -v * v.log2()).sum();
    for v in [chance, l[action], entropie] {
        ajouter(t, v.to_le_bytes());
    }
    // Les trois autres décisions qui la tentaient le plus.
    let mut autres: Vec<usize> = (0..ACTIONS).filter(|&a| a != action && l[a] > 0.0).collect();
    autres.sort_unstable_by(|&a, &b| l[b].total_cmp(&l[a]));
    for k in 0..3 {
        ajouter(t, autres.get(k).map_or([RIEN; 3], |&a| decrire(p, r, camp, a)));
    }
    for k in 0..3 {
        ajouter(t, autres.get(k).map_or(0.0f32, |&a| l[a]).to_le_bytes());
    }
}

/// Pourquoi ce coup : on cache un élément à la fois, et on regarde s'il le jouerait encore autant,
/// et s'il croirait encore autant à la victoire.
fn noter_raisons(p: &Partie, r: &Regles, cerveau: &Cerveau, camp: usize, ordre: u8, action: usize, l: &[f32], chance: f32, permises: &[bool], id: [u8; 4], t: &mut Vec<u8>) {
    let Some(g) = cerveau.toutes_unites() else { return };
    let v = tous::voir(p, r, camp);
    ajouter(t, id);
    ajouter(t, [p.manche as u8, camp as u8, ordre]);
    for u in &v.unites {
        ajouter(t, [u[0]]);
    }
    let mut effets = [[f32::NAN; ELEMENTS]; 2];
    for e in 0..ELEMENTS {
        if let Some(w) = cacher(&v, e, concernee(action)) {
            effets[0][e] = l[action] - parts(&g.notes(&w), permises)[action];
            effets[1][e] = chance - (g.note.valeur(&w) + 1.0) / 2.0;
        }
    }
    for x in effets.as_flattened() {
        ajouter(t, x.to_le_bytes());
    }
}
