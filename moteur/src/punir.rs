//! Combien de fois Kregg se fait-il punir ? Pour chaque façon de réfléchir, dans les mêmes situations de match :
//! - puni : la part des combats perdus quand l'adversaire connaît son plan et cherche la meilleure réponse avec ses cartes ;
//! - gagne : la part des combats gagnés contre un adversaire qui réfléchit bien, mais sans connaître son plan ;
//! - suite : ses chances de gagner le match après ces combats-là (de -1 à 1).
//!
//! punir <regles.bin> <cerveau.bin> <matchs> <graine> <réglages 1> <réglages 2> ...

use std::sync::{atomic::{AtomicUsize, Ordering}, Mutex};

use moteur::jeu::*;
use moteur::recherche::{decks_de_la_meta, regles_du_match, sans_secret, Adverse, Recherche, Reglages};
use moteur::reseau::Cerveau;

/// Comment sont jouées les manches qui mènent à chaque situation, et comment réfléchit l'adversaire qui ne connaît pas le plan.
const DEROULE: &str = "8,40,2,2,1,1,1,0,1";
const FORT: &str = "20,160,4,6,1,1,1,0,1,16";
/// Plans essayés pour punir, et mains de cartes (la sienne, puis après une ou deux relances).
const REPONSES: usize = 120;
const MAINS: usize = 3;

fn nombres(fichier: &str) -> Vec<f32> {
    std::fs::read(fichier).unwrap().chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect()
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let regles = moteur::lire_regles(&nombres(&args[0]).iter().map(|&v| v as f64).collect::<Vec<f64>>());
    let cerveau = Cerveau::lire(&nombres(&args[1])).unwrap();
    let (matchs, graine): (usize, u64) = (args[2].parse().unwrap(), args[3].parse().unwrap());
    let facons: Vec<Reglages> = args[4..].iter().map(|t| Reglages::lire(t)).collect();
    let fils = std::env::var("FILS").ok().and_then(|v| v.parse().ok()).unwrap_or(10);
    // SECONDES : après ce temps, il ne commence plus de situation (celles en cours se terminent).
    let secondes: f64 = std::env::var("SECONDES").ok().and_then(|v| v.parse().ok()).unwrap_or(f64::MAX);
    let (suivant, lance) = (AtomicUsize::new(0), std::time::Instant::now());
    // Par situation puis par façon : puni, gagne, suite, énergie gardée, combats simulés, secondes.
    let notes: Mutex<Vec<Vec<[f64; 6]>>> = Mutex::new(Vec::new());
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| loop {
                let n = suivant.fetch_add(1, Ordering::Relaxed);
                if n >= matchs || lance.elapsed().as_secs_f64() > secondes {
                    return;
                }
                let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64).wrapping_mul(0x9E37_79B9) | 1);
                h.0 = h.suivant();
                let mut r = regles_du_match(&regles, &mut h);
                if n % 4 != 0 {
                    decks_de_la_meta(&mut r, &mut h);
                }
                // Une seule situation par match : la manche 1, 2, 3 ou 4.
                let mut p = Partie::nouvelle(&r, &mut h);
                for _ in 0..n / 4 % 4 {
                    for camp in 0..2 {
                        Recherche::new(&r, &cerveau, Reglages::lire(DEROULE)).tour(&mut p, camp, &mut h);
                    }
                    let mut q = p.clone();
                    q.finir_manche(p.combat(&r, h.entier(2) as u8).0);
                    if q.finie() {
                        p = Partie::nouvelle(&r, &mut h);
                        break;
                    }
                    p = q;
                    p.remplir(0, &mut h);
                    p.remplir(1, &mut h);
                }
                let (camp, autre) = (n / 16 % 2, 1 - n / 16 % 2);
                let forts: Vec<Joueur> = (0..3).map(|_| {
                    let mut m = p.clone();
                    m.joueurs[autre].main = [VIDE; 3];
                    m.remplir(autre, &mut h);
                    Recherche::new(&r, &cerveau, Reglages::lire(FORT)).tour(&mut m, autre, &mut h);
                    m.joueurs[autre]
                }).collect();
                let mut ligne = Vec::new();
                let g = h.suivant();
                for f in &facons {
                    let (mut h, debut) = (Hasard(g), std::time::Instant::now());
                    let mut m = p.clone();
                    let mut c = Recherche::new(&r, &cerveau, *f);
                    c.tour(&mut m, camp, &mut h);
                    let (secondes, moi) = (debut.elapsed().as_secs_f64(), m.joueurs[camp]);
                    let issue = |lui: &Joueur| {
                        let mut t = [0.0f64; 2];
                        for premier in 0..2 {
                            let mut m = p.clone();
                            (m.joueurs[camp], m.joueurs[autre]) = (moi, *lui);
                            let gagnant = m.combat(&r, premier).0;
                            t[0] += (gagnant == camp as i8) as u8 as f64 / 2.0;
                            m.finir_manche(gagnant);
                            t[1] += (if m.finie() { m.note(camp) } else { cerveau.apres_combat(&m, &r, camp) }) as f64 / 2.0;
                        }
                        t
                    };
                    // Lui connaît le plan : il répond avec sa main, ou avec les suivantes.
                    let mut h = Hasard(g ^ 0x5555);
                    let connu: Vec<Adverse> = (0..2).map(|premier| Adverse { joueur: moi, premier, regles: None }).collect();
                    let mut essai = p.clone();
                    let mut pire = 1.0f64;
                    for k in 0..MAINS {
                        if k > 0 {
                            if essai.joueurs[autre].relances == 0 {
                                break;
                            }
                            essai.relancer(autre, &mut h);
                        }
                        let base = Partie { deplacements: [0; 2], quittees: [[0; 6]; 2], ..sans_secret(&essai, &r, autre) };
                        let plan = Recherche::new(&r, &cerveau, Reglages::default()).chercher(&base, autre, &connu, REPONSES, &mut h);
                        pire = pire.min(issue(&plan.joueur)[0]);
                    }
                    let t = forts.iter().map(issue).fold([0.0; 2], |a, b| [a[0] + b[0] / 3.0, a[1] + b[1] / 3.0]);
                    ligne.push([1.0 - pire, t[0], t[1], moi.energie as f64, c.combats as f64, secondes]);
                }
                notes.lock().unwrap().push(ligne);
            });
        }
    });
    let notes = notes.into_inner().unwrap();
    let n = notes.len() as f64;
    // Moyenne, et deux fois l'incertitude de l'écart avec la première façon.
    println!("{:48} {:>15} {:>15} {:>16} {:>8} {:>8} {:>6}", format!("{n} situations"), "puni", "gagne", "suite", "énergie", "combats", "s");
    for (k, texte) in args[4..].iter().enumerate() {
        let m = |c: usize| notes.iter().map(|l| l[k][c]).sum::<f64>() / n;
        let e = |c: usize| {
            let d: Vec<f64> = notes.iter().map(|l| l[k][c] - l[0][c]).collect();
            let moyenne = d.iter().sum::<f64>() / n;
            2.0 * (d.iter().map(|v| (v - moyenne).powi(2)).sum::<f64>()).sqrt() / n
        };
        println!("{texte:48} {:6.1}% ± {:4.1} {:6.1}% ± {:4.1} {:+7.3} ± {:.3} {:8.2} {:8.0} {:6.2}", 100.0 * m(0), 100.0 * e(0), 100.0 * m(1), 100.0 * e(1), m(2), e(2), m(3), m(4), m(5));
    }
}
