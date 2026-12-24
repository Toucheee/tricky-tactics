//! Chaque Gear sur chaque unité : le même combat, sans Gear puis avec chacun des 11. Lancé par ia/essais_gears.py.
//!
//! essais <regles.bin> <combats.bin> <essais.bin> <sortie.bin> <fils> <secondes>
//! combats : 76 octets chacun (carte, premier, manche, nombre, puis 12 fois nom, camp, x, y, améliorations, Gear).
//! essais : le numéro d'un combat (4 octets) et la place d'une unité dedans (1 octet). Dans le désordre : on peut s'arrêter en route.
//! sortie : pour chaque unité et chaque Gear, les totaux décrits plus bas (nombres à virgule de 8 octets).

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::Instant;

use moteur::combat::{Combat, Pion};

const COMBAT: usize = 76;
/// Les totaux généraux : essais, gagnés sans Gear, écart, écart au carré, combats sauvés, combats gâchés,
/// puis pour l'unité : dégâts, reçus, soins, éliminations, en vie, et la durée en secondes (avec le Gear moins sans).
const GENERAL: usize = 12;
/// Puis (essais, écart, écart au carré) selon : manche (6 cases), améliorations (8), ligne (4), carte (23), chaque ennemi (24),
/// chaque allié (24), chaque Gear d'en face (12).
const DEBUTS: [usize; 7] = [0, 6, 14, 18, 41, 65, 89];
const TOTAUX: usize = GENERAL + 3 * 101;

fn jouer(r: &moteur::jeu::Regles, pions: &[Pion], carte: &[u8], premier: u8, place: usize) -> [f64; 7] {
    let mut c = Combat::new(&r.fiches, pions, carte, 1, premier);
    let g = c.jouer();
    let u = &c.unites[place];
    [g.map_or(0.5, |g| (g == pions[place].camp) as u8 as f64), u.inflige as f64, u.recu as f64, u.soigne as f64, u.eliminations as f64, u.vivant as u8 as f64, c.t as f64 / 1000.0]
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let lire = |i: usize| std::fs::read(&args[i]).unwrap();
    let nombres: Vec<f64> = lire(0).chunks_exact(8).map(|b| f64::from_le_bytes(b.try_into().unwrap())).collect();
    let (r, combats, essais) = (moteur::lire_regles(&nombres), lire(1), lire(2));
    let (fils, secondes): (usize, f64) = (args[4].parse().unwrap(), args[5].parse().unwrap());
    let (suivant, debut, total) = (AtomicUsize::new(0), Instant::now(), Mutex::new(vec![0.0f64; 24 * 12 * TOTAUX]));
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| {
                let mut t = vec![0.0f64; 24 * 12 * TOTAUX];
                loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if (n + 1) * 5 > essais.len() || debut.elapsed().as_secs_f64() > secondes {
                        break;
                    }
                    let e = &essais[n * 5..n * 5 + 5];
                    let ici = u32::from_le_bytes(e[..4].try_into().unwrap()) as usize * COMBAT;
                    let (c, place) = (&combats[ici..ici + COMBAT], e[4] as usize);
                    let mut pions: Vec<Pion> = c[4..].chunks_exact(6).take(c[3] as usize)
                        .map(|p| Pion { nom: p[0], camp: p[1], x: p[2] as i32, y: p[3] as i32, tiers: p[4], gear: p[5] }).collect();
                    let (carte, camp, nom) = (&r.cartes[c[0] as usize], pions[place].camp, pions[place].nom as usize);
                    let pris: Vec<u8> = pions.iter().enumerate().filter(|(i, p)| *i != place && p.camp == camp && p.gear > 0).map(|(_, p)| p.gear).collect();
                    let ligne = if camp == 0 { pions[place].y - 4 } else { 3 - pions[place].y } as usize;
                    let mut groupes = vec![DEBUTS[0] + c[2] as usize, DEBUTS[1] + (pions[place].tiers >> 1 & 7) as usize, DEBUTS[2] + ligne, DEBUTS[3] + c[0] as usize];
                    for (_, p) in pions.iter().enumerate().filter(|(i, _)| *i != place) {
                        groupes.push(DEBUTS[if p.camp == camp { 5 } else { 4 }] + p.nom as usize);
                        if p.camp != camp && p.gear > 0 {
                            groupes.push(DEBUTS[6] + p.gear as usize);
                        }
                    }
                    pions[place].gear = 0;
                    let sans = jouer(&r, &pions, carte, c[1], place);
                    // Un Gear n'existe qu'une fois par équipe : celui d'une coéquipière est passé.
                    for g in (1..12u8).filter(|g| !pris.contains(g)) {
                        pions[place].gear = g;
                        let avec = jouer(&r, &pions, carte, c[1], place);
                        let l = &mut t[(nom * 12 + g as usize) * TOTAUX..][..TOTAUX];
                        let ecart = avec[0] - sans[0];
                        for (case, v) in l.iter_mut().zip([1.0, sans[0], ecart, ecart * ecart, (ecart > 0.0) as u8 as f64, (ecart < 0.0) as u8 as f64]) {
                            *case += v;
                        }
                        for i in 1..7 {
                            l[5 + i] += avec[i] - sans[i];
                        }
                        for &k in &groupes {
                            for (case, v) in l[GENERAL + 3 * k..].iter_mut().zip([1.0, ecart, ecart * ecart]) {
                                *case += v;
                            }
                        }
                    }
                }
                total.lock().unwrap().iter_mut().zip(t).for_each(|(a, b)| *a += b);
            });
        }
    });
    let t = total.lock().unwrap();
    std::fs::write(&args[3], t.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>()).unwrap();
    println!("{} {}", suivant.load(Ordering::Relaxed).min(essais.len() / 5), debut.elapsed().as_secs_f64());
}
