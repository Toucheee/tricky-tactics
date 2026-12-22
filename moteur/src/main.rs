//! Fait jouer Lorelei contre elle-même, sur tous les cœurs du PC.
//!
//! arene <regles.bin> <matchs> <graine> <joueur A> <joueur B> [fichier de leçons]
//! Un joueur : cerveau.bin (instinct seul, toujours son coup préféré), cerveau.bin~ (instinct qui varie ses
//! coups) ou cerveau.bin@adversaires,essais,mains (il réfléchit). On peut ajouter +a.bin+b.bin :
//! d'autres styles de joueurs, qu'il imagine en face une fois sur deux.

use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::Instant;

use moteur::entrainement::{self, LECON, LECON_GENERALE};
use moteur::jeu::*;
use moteur::recherche::{instinct, regles_du_match, Etape, Recherche, Reglages};
use moteur::reseau::Cerveau;

struct Participant {
    cerveau: Cerveau,
    reglages: Option<Reglages>,
    varie: bool,
}

fn nombres(fichier: &str) -> Vec<f32> {
    let octets = std::fs::read(fichier).unwrap_or_else(|e| panic!("{fichier} : {e}"));
    octets.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect()
}

fn participant(texte: &str) -> Participant {
    let varie = texte.ends_with('~');
    let (texte, autres) = texte.split_once('+').unwrap_or((texte, ""));
    let morceaux: Vec<&str> = texte.trim_end_matches('~').split('@').collect();
    let mut cerveau = Cerveau::lire(&nombres(morceaux[0])).expect("cerveau illisible");
    for f in autres.split('+').filter(|f| !f.is_empty()) {
        cerveau.autres.push(Cerveau::lire(&nombres(f)).expect("cerveau illisible"));
    }
    let reglages = morceaux.get(1).map(|t| {
        let n: Vec<usize> = t.split(',').map(|v| v.parse().unwrap()).collect();
        Reglages { adversaires: n[0], essais: n[1], mains: n[2] }
    });
    Participant { cerveau, reglages, varie }
}

/// Une leçon : ce que Lorelei voyait, ce qui était permis, sa décision, le résultat du match.
fn ecrire(sortie: &mut Vec<u8>, general: bool, r: &Regles, camp: usize, etapes: &[Etape], resultat: f32) {
    for e in etapes {
        for (m, action) in e.decisions(r, camp) {
            entrainement::lecon(sortie, general, &m, r, camp, &m.permises(r, camp), action, resultat, e.valeur);
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let r = moteur::lire_regles(&nombres(&args[0]).iter().map(|&v| v as f64).collect::<Vec<f64>>());
    let (matchs, graine): (usize, u64) = (args[1].parse().unwrap(), args[2].parse().unwrap());
    let joueurs = [participant(&args[3]), participant(&args[4])];
    let sortie = args.get(5).map(|f| Mutex::new(std::fs::File::create(f).unwrap()));
    let fils = std::env::var("FILS").ok().and_then(|v| v.parse().ok()).unwrap_or(10);
    let (suivant, debut) = (AtomicUsize::new(0), Instant::now());
    let total = Mutex::new((0.0f32, 0usize, 0usize, 0usize));     // points de A, combats simulés, manches, leçons
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| loop {
                let n = suivant.fetch_add(1, Ordering::Relaxed);
                if n >= matchs {
                    return;
                }
                let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64).wrapping_mul(0x9E37_79B9));
                h.suivant();
                let camp_a = n % 2;
                // Avec des decks au hasard, chaque paire de matchs se joue avec les mêmes, camps échangés.
                let r = regles_du_match(&r, &mut Hasard(graine.wrapping_mul(977) + n as u64 / 2));
                let mut p = Partie::nouvelle(&r, &mut h);
                let mut etapes: [Vec<Etape>; 2] = [Vec::new(), Vec::new()];
                let mut combats = 0;
                while !p.finie() {
                    for camp in 0..2 {
                        let j = &joueurs[(camp != camp_a) as usize];
                        // Chacun joue sans voir ce que l'autre fait dans la même manche.
                        if let Some(reglages) = j.reglages {
                            let mut c = Recherche::new(&r, &j.cerveau, reglages);
                            etapes[camp].extend(c.tour(&mut p, camp, &mut h));
                            combats += c.combats;
                        } else {
                            instinct(&mut p, &r, camp, &j.cerveau, &mut h, !j.varie, true);
                        }
                    }
                    let (gagnant, _) = p.combat(&r, h.entier(2) as u8);
                    p.finir_manche(gagnant);
                    p.remplir(0, &mut h);
                    p.remplir(1, &mut h);
                }
                let mut octets = Vec::new();
                if let Some(f) = &sortie {
                    for camp in 0..2 {
                        ecrire(&mut octets, joueurs[(camp != camp_a) as usize].cerveau.general(), &r, camp, &etapes[camp], p.note(camp));
                    }
                    f.lock().unwrap().write_all(&octets).unwrap();
                }
                let mut t = total.lock().unwrap();
                t.0 += (p.note(camp_a) + 1.0) / 2.0;
                t.1 += combats;
                t.2 += p.jouees;
                t.3 += octets.len() / if joueurs[0].cerveau.general() { LECON_GENERALE } else { LECON };
            });
        }
    });
    let t = total.lock().unwrap();
    let secondes = debut.elapsed().as_secs_f32();
    println!("{{\"gagnes\": {:.4}, \"matchs\": {matchs}, \"secondes\": {secondes:.1}, \"combats\": {}, \"manches\": {}, \"lecons\": {}}}",
             t.0 / matchs as f32, t.1, t.2, t.3);
}
