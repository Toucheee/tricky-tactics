//! Des situations fabriquées, pour voir si Kregg saisit un combo quand il a les bonnes cartes.
//!
//! scenes <regles.bin> <cerveau.bin> <woodcarver|gnome> <situations> <graine> <réglages 1> <réglages 2> ...
//!
//! woodcarver : son Woodcarver T3 est posé, il a deux cartes Root Wizard et l'énergie pour le poser avec T3.
//! gnome : un Haymaker adverse est posé, il a deux cartes Garden Gnome et l'énergie pour le poser avec T2.
//! Pour chaque façon de réfléchir : combien de fois il joue le combo en entier, et la part des combats gagnés contre des
//! adversaires qui réfléchissent. La première ligne force le combo (le mieux posé possible) : s'il gagne plus que Kregg, Kregg le rate.

use std::sync::{atomic::{AtomicUsize, Ordering}, Mutex};

use moteur::jeu::*;
use moteur::recherche::{decks_de_la_meta, regles_du_match, Recherche, Reglages};
use moteur::reseau::Cerveau;

const WOODCARVER: u8 = 5;
const HAYMAKER: u8 = 6;
const ROOT_WIZARD: u8 = 20;
const GNOME: u8 = 23;
const LEGER: &str = "8,40,2,2,1,1,1,0,1";
const RESTE: &str = "12,100,0,4,3,1,1,0,1";
/// Équipes adverses pour choisir la meilleure pose du combo, puis autant d'autres pour compter les combats gagnés.
const EN_FACE: usize = 8;

fn nombres(fichier: &str) -> Vec<f32> {
    std::fs::read(fichier).unwrap().chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect()
}

/// Met cette unité à cette place du deck.
fn placer(r: &mut Regles, camp: usize, place: usize, nom: u8) {
    if let Some(i) = r.noms[camp].iter().position(|&n| n == nom) {
        r.noms[camp].swap(i, place);
    } else {
        r.noms[camp][place] = nom;
    }
    r.couts[camp] = r.noms[camp].map(|n| r.tarifs[n as usize]);
}

/// Vrai si cette équipe joue le combo : l'unité 2 du deck est là avec son amélioration, à la bonne place.
fn combo(gnome: bool, moi: &Equipe, lui: &Equipe) -> bool {
    let Some(i) = moi.unite(2) else { return false };
    let p = &moi.pieces[i];
    if gnome {
        p.tiers >> 2 & 1 == 1 && lui.unite(0).is_some_and(|h| p.case % 5 == 4 - lui.pieces[h].case % 5)
    } else {
        p.tiers >> 3 & 1 == 1 && moi.unite(0).is_some_and(|w| {
            let c = moi.pieces[w].case;
            c / 5 == p.case / 5 && c.abs_diff(p.case) == 1
        })
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let regles = moteur::lire_regles(&nombres(&args[0]).iter().map(|&v| v as f64).collect::<Vec<f64>>());
    let cerveau = Cerveau::lire(&nombres(&args[1])).unwrap();
    let gnome = args[2] == "gnome";
    let (situations, graine): (usize, u64) = (args[3].parse().unwrap(), args[4].parse().unwrap());
    let facons: Vec<Reglages> = args[5..].iter().map(|t| Reglages::lire(t)).collect();
    let fils = std::env::var("FILS").ok().and_then(|v| v.parse().ok()).unwrap_or(10);
    let suivant = AtomicUsize::new(0);
    // Par façon (la première : le combo forcé) : combos joués, combats gagnés. Une ligne par situation.
    let notes: Mutex<Vec<Vec<[f64; 2]>>> = Mutex::new(Vec::new());
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| loop {
                let n = suivant.fetch_add(1, Ordering::Relaxed);
                if n >= situations {
                    return;
                }
                let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64).wrapping_mul(0x9E37_79B9) | 1);
                h.0 = h.suivant();
                let mut r = regles_du_match(&regles, &mut h);
                loop {
                    decks_de_la_meta(&mut r, &mut h);
                    if gnome {
                        placer(&mut r, 0, 2, GNOME);
                        placer(&mut r, 1, 0, HAYMAKER);
                    } else {
                        placer(&mut r, 0, 0, WOODCARVER);
                        placer(&mut r, 0, 2, ROOT_WIZARD);
                    }
                    if (0..2).all(|c| r.couts[c][0] + r.couts[c][1] <= 7) {
                        break;
                    }
                }
                let leger = Reglages::lire(LEGER);
                let mut p = Partie::nouvelle(&r, &mut h);
                for camp in 0..2 {
                    Recherche::new(&r, &cerveau, leger).tour(&mut p, camp, &mut h);
                }
                p.finir_manche(p.combat(&r, 0).0);
                p.remplir(1, &mut h);
                p.joueurs[0].main = [2, 2, [1, 3, 4, 5][h.entier(4)]];
                p.joueurs[0].energie = p.joueurs[0].energie.max(8);
                let e = &mut p.joueurs[0].equipe;
                if let Some(i) = e.unite(2) {
                    // L'unité du combo a déjà été posée à la manche 1 : on l'enlève.
                    e.pieces.copy_within(i + 1.., i);
                    e.nombre -= 1;
                    e.pieces[e.nombre] = Piece::default();
                }
                if !gnome {
                    let i = e.unite(0).unwrap();
                    e.pieces[i].tiers |= 1 << 3;
                }
                p.vus = [p.joueurs[0].equipe, p.joueurs[1].equipe];
                let en_face: Vec<Joueur> = (0..2 * EN_FACE).map(|_| {
                    let mut m = p.clone();
                    m.joueurs[1].main = [VIDE; 3];
                    m.remplir(1, &mut h);
                    Recherche::new(&r, &cerveau, leger).tour(&mut m, 1, &mut h);
                    m.joueurs[1]
                }).collect();
                let gagnes = |moi: &Joueur, l: &[Joueur]| l.iter().map(|lui| (0..2).filter(|&premier| {
                    let mut m = p.clone();
                    m.joueurs = [*moi, *lui];
                    m.combat(&r, premier).0 == 0
                }).count() as f64 / 2.0).sum::<f64>() / l.len() as f64;
                // Le combo forcé, sur toutes les cases qui conviennent, puis le reste de l'énergie joué en réfléchissant.
                let mut mieux = (-1.0, p.joueurs[0]);
                for case in (0..20u8).filter(|&c| p.libres(0) >> c & 1 == 1) {
                    let mut m = p.clone();
                    m.acheter(&r, 0, 0, case);
                    m.ameliorer(&r, 0, 1, if gnome { 2 } else { 3 });
                    if !combo(gnome, &m.joueurs[0].equipe, &p.joueurs[1].equipe) {
                        continue;
                    }
                    // L'unité du combo ne bouge plus ; il réfléchit normalement au reste.
                    let i = m.joueurs[0].equipe.unite(2).unwrap();
                    m.joueurs[0].equipe.pieces[i].neuve = false;
                    m.joueurs[0].relances = 0;
                    Recherche::new(&r, &cerveau, Reglages::lire(RESTE)).tour(&mut m, 0, &mut h);
                    let g = gagnes(&m.joueurs[0], &en_face[..EN_FACE]);
                    if g > mieux.0 {
                        mieux = (g, m.joueurs[0]);
                    }
                }
                if mieux.0 < 0.0 {
                    continue; // aucune case ne permet le combo
                }
                let mut ligne = vec![[1.0, gagnes(&mieux.1, &en_face[EN_FACE..])]];
                let g = h.suivant();
                for f in &facons {
                    let mut m = p.clone();
                    m.joueurs[0].relances = 0;
                    Recherche::new(&r, &cerveau, *f).tour(&mut m, 0, &mut Hasard(g));
                    let moi = m.joueurs[0];
                    ligne.push([combo(gnome, &moi.equipe, &p.joueurs[1].equipe) as u8 as f64, gagnes(&moi, &en_face[EN_FACE..])]);
                }
                notes.lock().unwrap().push(ligne);
            });
        }
    });
    let notes = notes.into_inner().unwrap();
    let n = notes.len() as f64;
    println!("{n} situations : combo joué, combats gagnés (écart avec le combo forcé)");
    for k in 0..=facons.len() {
        let ecarts: Vec<f64> = notes.iter().map(|l| l[k][1] - l[0][1]).collect();
        let ecart = ecarts.iter().sum::<f64>() / n;
        let doute = 2.0 * ecarts.iter().map(|e| (e - ecart).powi(2)).sum::<f64>().sqrt() / n;
        println!("{:48} {:5.1}% {:6.1}%  {:+5.1} ± {:.1}", if k == 0 { "combo forcé" } else { &args[4 + k] }, 100.0 * notes.iter().map(|l| l[k][0]).sum::<f64>() / n,
                 100.0 * notes.iter().map(|l| l[k][1]).sum::<f64>() / n, 100.0 * ecart, 100.0 * doute);
        if k > 0 {
            // Là où le combo est nettement meilleur que ce qu'il joue, et là où il est nettement moins bon.
            let part = |voulu: &dyn Fn(f64) -> bool| 100.0 * ecarts.iter().filter(|&&e| voulu(e)).count() as f64 / n;
            println!("{:48} combo meilleur de 20 points ou plus : {:.0} %, moins bon de 20 points ou plus : {:.0} %", "", part(&|e| e <= -0.2), part(&|e| e >= 0.2));
        }
    }
}
