//! L'examen de Kregg : des milliers de situations de match toujours identiques, face à des adversaires forts dont les réponses sont
//! calculées une seule fois. Chaque façon de réfléchir passe le même examen : l'écart entre deux façons se voit plus vite qu'en duel.
//!
//! examen fabriquer <regles.bin> <cerveau.bin> <situations> <graine> <examen.bin>
//! examen passer <regles.bin> <cerveau.bin> <examen.bin> <joueur> <notes.f32>
//!
//! Un joueur : cerveau.bin@réglages, ou cerveau.bin&juge.bin@réglages. Le cerveau de « passer » note tout le monde de la même façon.
//! Pour chaque situation, notes.f32 garde deux nombres : la part des combats gagnés, et ses chances de match ensuite (de -1 à 1).
//! examen.bin ne se relit qu'avec le programme qui l'a écrit : si Partie ou Joueur changent dans jeu.rs, il faut le refabriquer.

use std::io::Write;
use std::sync::{atomic::{AtomicUsize, Ordering}, Mutex};

use moteur::jeu::*;
use moteur::recherche::{decks_de_la_meta, regles_du_match, Recherche, Reglages};
use moteur::reseau::Cerveau;

/// Comment sont jouées les manches qui mènent à chaque situation, et comment réfléchit l'adversaire fort.
const DEROULE: &str = "8,24,2";
const FORT: &str = "10,80,3,3,1,1,1,0,1,8";
/// Réponses de l'adversaire pour chaque situation, chacune avec d'autres cartes en main.
const REPONSES: usize = 8;

#[derive(Clone)]
struct Sujet {
    noms: [[u8; 6]; 2],
    couts: [[i32; 6]; 2],
    gears: [[u8; 2]; 2],
    carte: [u8; 40],
    partie: Partie,
    camp: usize,
    reponses: [Joueur; REPONSES],
}

fn nombres(fichier: &str) -> Vec<f32> {
    let octets = std::fs::read(fichier).unwrap_or_else(|e| panic!("{fichier} : {e}"));
    octets.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect()
}

fn cerveau(texte: &str) -> Cerveau {
    let mut l = texte.split('&').map(|f| Cerveau::lire(&nombres(f)).expect("cerveau illisible"));
    let mut c = l.next().unwrap();
    c.juges = l.collect();
    c
}

fn hasard(graine: u64, n: usize) -> Hasard {
    let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64).wrapping_mul(0x9E37_79B9) | 1);
    h.0 = h.suivant();
    h
}

/// Une situation : la manche 1, 2, 3 ou 4 d'un match, trois fois sur quatre entre decks de la meta.
fn sujet(regles: &Regles, c: &Cerveau, n: usize, h: &mut Hasard) -> Sujet {
    loop {
        let mut r = regles_du_match(regles, h);
        if n % 4 != 0 {
            decks_de_la_meta(&mut r, h);
        }
        let mut p = Partie::nouvelle(&r, h);
        for _ in 0..n / 4 % 4 {
            for camp in 0..2 {
                Recherche::new(&r, c, Reglages::lire(DEROULE)).tour(&mut p, camp, h);
            }
            p.finir_manche(p.combat(&r, h.entier(2) as u8).0);
            if p.finie() {
                break;
            }
            p.remplir(0, h);
            p.remplir(1, h);
        }
        if p.finie() {
            continue;
        }
        let (camp, autre) = (n / 16 % 2, 1 - n / 16 % 2);
        let reponses = std::array::from_fn(|_| {
            let mut m = p.clone();
            m.joueurs[autre].main = [VIDE; 3];
            m.remplir(autre, h);
            Recherche::new(&r, c, Reglages::lire(FORT)).tour(&mut m, autre, h);
            m.joueurs[autre]
        });
        return Sujet { noms: r.noms, couts: r.couts, gears: r.gears, carte: r.carte[..].try_into().unwrap(), partie: p, camp, reponses };
    }
}

/// Une façon de réfléchir devant une situation : la part des combats gagnés, et ses chances de match après.
fn passer(regles: &Regles, s: &Sujet, joueur: &Cerveau, reglages: Reglages, juge: &Cerveau, h: &mut Hasard) -> [f32; 2] {
    let r = Regles { noms: s.noms, couts: s.couts, gears: s.gears, carte: s.carte.to_vec(), ..regles.clone() };
    let mut m = s.partie.clone();
    Recherche::new(&r, joueur, reglages).tour(&mut m, s.camp, h);
    let moi = m.joueurs[s.camp];
    let mut t = [0.0; 2];
    for lui in &s.reponses {
        for premier in 0..2 {
            let mut m = s.partie.clone();
            (m.joueurs[s.camp], m.joueurs[1 - s.camp]) = (moi, *lui);
            let gagnant = m.combat(&r, premier).0;
            m.finir_manche(gagnant);
            t[0] += (gagnant == s.camp as i8) as u8 as f32 / (2 * REPONSES) as f32;
            t[1] += (if m.finie() { m.note(s.camp) } else { juge.apres_combat(&m, &r, s.camp) }) / (2 * REPONSES) as f32;
        }
    }
    t
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let regles = moteur::lire_regles(&nombres(&args[1]).iter().map(|&v| v as f64).collect::<Vec<f64>>());
    let juge = cerveau(&args[2]);
    let fils = std::env::var("FILS").ok().and_then(|v| v.parse().ok()).unwrap_or(10);
    let suivant = AtomicUsize::new(0);
    const TAILLE: usize = std::mem::size_of::<Sujet>();
    if args[0] == "fabriquer" {
        let (combien, graine): (usize, u64) = (args[3].parse().unwrap(), args[4].parse().unwrap());
        // On ajoute à la suite : l'examen peut grandir plus tard, avec une autre graine.
        let sortie = Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(&args[5]).unwrap());
        std::thread::scope(|s| {
            for _ in 0..fils {
                s.spawn(|| loop {
                    let n = suivant.fetch_add(1, Ordering::Relaxed);
                    if n >= combien {
                        return;
                    }
                    // À zéro d'abord : les octets de remplissage ne sont jamais lus au hasard.
                    let mut octets = vec![0u8; TAILLE];
                    let un = sujet(&regles, &juge, n, &mut hasard(graine, n));
                    unsafe { std::ptr::copy_nonoverlapping(&un as *const Sujet as *const u8, octets.as_mut_ptr(), TAILLE) };
                    sortie.lock().unwrap().write_all(&octets).unwrap();
                });
            }
        });
        return;
    }
    let octets = std::fs::read(&args[3]).unwrap();
    assert_eq!(octets.len() % TAILLE, 0, "examen écrit par un autre programme : le refabriquer");
    let sujets: Vec<Sujet> = octets.chunks_exact(TAILLE).map(|b| unsafe { std::ptr::read_unaligned(b.as_ptr() as *const Sujet) }).collect();
    let (qui, facon) = args[4].split_once('@').unwrap();
    let (joueur, reglages) = (cerveau(qui), Reglages::lire(facon));
    let notes = Mutex::new(vec![[0.0f32; 2]; sujets.len()]);
    let debut = std::time::Instant::now();
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| loop {
                let n = suivant.fetch_add(1, Ordering::Relaxed);
                let Some(un) = sujets.get(n) else { return };
                let t = passer(&regles, un, &joueur, reglages, &juge, &mut hasard(77, n));
                notes.lock().unwrap()[n] = t;
            });
        }
    });
    let notes = notes.into_inner().unwrap();
    std::fs::write(&args[5], notes.as_flattened().iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>()).unwrap();
    println!("{} situations en {:.0} s", notes.len(), debut.elapsed().as_secs_f32());
}
