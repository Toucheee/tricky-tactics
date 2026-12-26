//! Fait jouer Kregg contre lui-même, sur tous les cœurs du PC.
//!
//! arene <regles.bin> <matchs> <graine> <joueur A> <joueur B> [fichier de leçons]
//! Un joueur : cerveau.bin (instinct seul, toujours son coup préféré), cerveau.bin~ (instinct qui varie ses
//! coups), cerveau.bin%24 (instinct, puis il relit ses places contre 24 équipes imaginées) ou
//! cerveau.bin@adversaires,essais,mains,finalistes,malins,prevoit,logique,marge (il réfléchit ; les cinq derniers sont facultatifs). On peut ajouter +a.bin+b.bin :
//! d'autres styles de joueurs, qu'il imagine en face une fois sur deux. Et a.bin&b.bin : le juge de b.bin donne aussi son avis.

use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::Instant;

use moteur::entrainement::{self, LECON, LECON_GENERALE};
use moteur::jeu::*;
use moteur::recherche::{decks_de_la_meta, instinct, regles_du_match, utilite, Etape, Recherche, Reglages};
use moteur::relecture::relire;
use moteur::reseau::Cerveau;

struct Participant {
    cerveau: Cerveau,
    reglages: Option<Reglages>,
    varie: bool,
    /// Équipes imaginées pour relire ses places (0 = il ne relit pas).
    relit: usize,
}

fn nombres(fichier: &str) -> Vec<f32> {
    let octets = std::fs::read(fichier).unwrap_or_else(|e| panic!("{fichier} : {e}"));
    octets.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect()
}

fn participant(texte: &str) -> Participant {
    let varie = texte.ends_with('~');
    let (texte, autres) = texte.split_once('+').unwrap_or((texte, ""));
    let (texte, relit) = texte.trim_end_matches('~').split_once('%').map_or((texte.trim_end_matches('~'), 0), |(t, n)| (t, n.parse().unwrap()));
    let morceaux: Vec<&str> = texte.split('@').collect();
    let mut fichiers = morceaux[0].split('&').map(|f| Cerveau::lire(&nombres(f)).expect("cerveau illisible"));
    let mut cerveau = fichiers.next().unwrap();
    cerveau.juges = fichiers.collect();
    for f in autres.split('+').filter(|f| !f.is_empty()) {
        cerveau.autres.push(Cerveau::lire(&nombres(f)).expect("cerveau illisible"));
    }
    let reglages = morceaux.get(1).map(|t| Reglages::lire(t));
    Participant { cerveau, reglages, varie, relit }
}

/// Joue la suite d'un match à partir d'une situation d'après combat, en réfléchissant ou à l'instinct. Rend la note du premier camp.
fn suite(depart: &Partie, r: &Regles, j: &Participant, instinctif: bool, h: &mut Hasard) -> f32 {
    let mut p = depart.clone();
    loop {
        p.remplir(0, h);
        p.remplir(1, h);
        for camp in 0..2 {
            if let Some(reglages) = j.reglages.filter(|_| !instinctif) {
                Recherche::new(r, &j.cerveau, reglages).tour(&mut p, camp, h);
            } else {
                instinct(&mut p, r, camp, &j.cerveau, h, false, true);
            }
        }
        let premier = h.entier(2) as u8;
        let (gagnant, _) = p.combat(r, premier);
        p.finir_manche(gagnant);
        if p.finie() {
            return p.note(0);
        }
    }
}

/// Une leçon : ce que Kregg voyait, ce qui était permis, sa décision, le résultat du match.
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
    // Avec la variable APRES : aussi des leçons pour le juge : la situation après chaque combat, qui gagne le match, et à la place de
    // « avantage » ce que chaque joueur pense de ses chances au début de la manche suivante, en réfléchissant.
    let apres = std::env::var("APRES").ok().map(|f| Mutex::new(std::fs::File::create(f).unwrap()));
    // Avec la variable MANQUES (0 à 1) : la part des améliorations que le joueur A n'a pas débloquées, au hasard à chaque match.
    let manques: f32 = std::env::var("MANQUES").ok().and_then(|v| v.parse().ok()).unwrap_or(0.0);
    // Avec la variable META=1 : un match sur deux se joue avec des decks de la meta, les autres avec des decks au hasard.
    let meta = std::env::var("META").is_ok_and(|v| v == "1");
    // Avec la variable DECKS : un fichier de decks à essayer (6 unités et 2 Gears, un octet chacun). Un match sur deux, l'un d'eux
    // affronte un deck de la meta ; les autres se jouent une fois sur deux entre decks de la meta, sinon au hasard.
    let essayes = std::env::var("DECKS").ok().map(|f| std::fs::read(f).unwrap());
    // Avec la variable JOUES : le fichier où écrire les decks de chaque match (8 octets par camp), puis le résultat du premier (0, 1 ou 2).
    let joues = std::env::var("JOUES").ok().map(|f| Mutex::new(std::fs::File::create(f).unwrap()));
    // Pour A puis B : unités posées, dont gâchées (les enlever ne change rien au combat), matchs annoncés à 70 % ou plus, dont perdus.
    let gaches = Mutex::new([[0usize; 4]; 2]);
    let fils = std::env::var("FILS").ok().and_then(|v| v.parse().ok()).unwrap_or(10);
    let (suivant, debut) = (AtomicUsize::new(0), Instant::now());
    // SECONDES : après ce temps, il ne commence plus de match (ceux en cours se terminent).
    let limite: f32 = std::env::var("SECONDES").ok().and_then(|v| v.parse().ok()).unwrap_or(f32::MAX);
    let finis = AtomicUsize::new(0);
    // Les points de A dans chaque paire de matchs (mêmes decks, camps échangés) : une paire gagnée des deux côtés dépend moins des decks.
    let paires: Mutex<std::collections::HashMap<usize, Vec<f64>>> = Mutex::default();
    let total = Mutex::new((0.0f32, 0usize, 0usize, 0usize));     // points de A, combats simulés, manches, leçons
    // Pour A : combats perdus, dont sauvés par la relecture, combats gagnés, dont gâchés par elle.
    let relus = Mutex::new([0usize; 4]);
    // Pour A, quand il réfléchit : manches, chances annoncées, matchs vraiment gagnés, et combats essayés.
    let confiance = Mutex::new([0.0f64; 4]);
    // Avec la variable REJEU : combien de fois rejouer la suite d'une situation de chaque match (à la façon du joueur B).
    let rejeu: usize = std::env::var("REJEU").ok().and_then(|v| v.parse().ok()).unwrap_or(0);
    // Avec la variable PLACES : pour A et B, unités posées, points de chances perdus, unités qui perdent 4 points ou plus. Et par unité.
    let places = std::env::var("PLACES").is_ok().then(|| Mutex::new(([[0.0f64; 3]; 2], [[0.0f64; 3]; 24])));
    std::thread::scope(|s| {
        for _ in 0..fils {
            s.spawn(|| loop {
                let n = suivant.fetch_add(1, Ordering::Relaxed);
                if n >= matchs || debut.elapsed().as_secs_f32() > limite {
                    return;
                }
                let mut h = Hasard(graine.wrapping_mul(1_000_003).wrapping_add(n as u64).wrapping_mul(0x9E37_79B9));
                h.suivant();
                let camp_a = n % 2;
                // Avec des decks au hasard, chaque paire de matchs se joue avec les mêmes, camps échangés.
                let mut r = regles_du_match(&r, &mut Hasard(graine.wrapping_mul(977) + n as u64 / 2));
                if meta && n / 2 % if essayes.is_some() { 4 } else { 2 } == 0 {
                    let mut h = Hasard(graine.wrapping_mul(1313) + n as u64 / 2 + 1);
                    h.0 = h.suivant();
                    decks_de_la_meta(&mut r, &mut h);
                }
                if let Some(l) = essayes.as_ref().filter(|_| n / 2 % 2 == 1) {
                    let mut h = Hasard(graine.wrapping_mul(1717) + n as u64 / 2 + 1);
                    h.0 = h.suivant();
                    decks_de_la_meta(&mut r, &mut h);
                    let d = l.chunks_exact(8).nth(n / 4 % (l.len() / 8)).unwrap();
                    r.noms[0].copy_from_slice(&d[..6]);
                    r.gears[0].copy_from_slice(&d[6..]);
                    r.couts[0] = r.noms[0].map(|nom| r.tarifs[nom as usize]);
                }
                let mut p = Partie::nouvelle(&r, &mut h);
                let (mut posees, mut sur) = ([[0usize; 2]; 2], [false; 2]);
                if manques > 0.0 {
                    let mut h = Hasard(graine.wrapping_mul(7919) + n as u64 + 1);
                    h.0 = h.suivant();
                    p.joueurs[camp_a].bloques = std::array::from_fn(|_| (1..4).map(|t| ((h.part() < manques) as u8) << t).sum());
                }
                let mut etapes: [Vec<Etape>; 2] = [Vec::new(), Vec::new()];
                let (mut combats, mut pensees) = (0, [Vec::new(), Vec::new()]);
                let (mut annonces, mut combats_a, mut vues): (Vec<f32>, usize, Vec<Partie>) = (Vec::new(), 0, Vec::new());
                while !p.finie() {
                    let mut avant = None;
                    for camp in 0..2 {
                        let j = &joueurs[(camp != camp_a) as usize];
                        // Chacun joue sans voir ce que l'autre fait dans la même manche.
                        if let Some(reglages) = j.reglages {
                            let mut c = Recherche::new(&r, &j.cerveau, reglages);
                            let l = c.tour(&mut p, camp, &mut h);
                            pensees[camp].push(l[0].valeur.clamp(-1.0, 1.0));
                            etapes[camp].extend(l);
                            combats += c.combats;
                            if camp == camp_a {
                                combats_a += c.combats;
                                annonces.extend(etapes[camp].last().map(|e| e.valeur));
                            }
                        } else {
                            instinct(&mut p, &r, camp, &j.cerveau, &mut h, !j.varie, true);
                            if j.relit > 0 {
                                let sans = p.joueurs[camp].equipe;
                                relire(&mut p, &r, camp, &j.cerveau, j.relit, &mut h);
                                if camp == camp_a {
                                    avant = Some(sans);
                                }
                            }
                        }
                    }
                    if let Some(places) = &places {
                        for camp in 0..2 {
                            let qui = (camp != camp_a) as usize;
                            let Some(e) = etapes[camp].last() else { continue };
                            let mut h = Hasard(graine.wrapping_mul(2311) + (n * 40 + p.manche as usize * 2 + camp) as u64);
                            h.0 = h.suivant();
                            for (nom, gain) in Recherche::mal_placees(&r, &joueurs[0].cerveau, &e.avant, camp, &e.apres, &mut h) {
                                let mut t = places.lock().unwrap();
                                for (k, v) in [1.0, gain as f64 * 50.0, (gain >= 0.08) as u8 as f64].into_iter().enumerate() {
                                    t.0[qui][k] += v;
                                    if qui == 0 {
                                        t.1[r.noms[camp][nom as usize] as usize][k] += v;
                                    }
                                }
                            }
                        }
                    }
                    let premier = h.entier(2) as u8;
                    let (gagnant, _) = p.combat(&r, premier);
                    for camp in 0..2 {
                        let qui = (camp != camp_a) as usize;
                        if joueurs[qui].reglages.is_none() {
                            continue;
                        }
                        sur[qui] |= etapes[camp].last().is_some_and(|e| e.valeur >= 0.4);
                        let e = p.joueurs[camp].equipe;
                        for i in (0..e.nombre).filter(|&i| e.pieces[i].neuve) {
                            posees[qui][0] += 1;
                            posees[qui][1] += (utilite(&p, &r, camp, i, premier) <= 0.01) as usize;
                        }
                    }
                    if let Some(equipe) = avant {
                        // Le même combat avec les places de l'instinct : la relecture a-t-elle sauvé ou gâché ?
                        let mut q = p.clone();
                        q.joueurs[camp_a].equipe = equipe;
                        let (a, b) = (q.combat(&r, premier).0 == camp_a as i8, gagnant == camp_a as i8);
                        let mut t = relus.lock().unwrap();
                        t[if a { 2 } else { 0 }] += 1;
                        t[if a { 3 } else { 1 }] += (a != b) as usize;
                    }
                    p.finir_manche(gagnant);
                    if (apres.is_some() || rejeu > 0) && !p.finie() {
                        vues.push(p.clone());
                    }
                    p.remplir(0, &mut h);
                    p.remplir(1, &mut h);
                }
                {
                    let mut g = gaches.lock().unwrap();
                    for qui in 0..2 {
                        let perdu = p.note(if qui == 0 { camp_a } else { 1 - camp_a }) < 0.0;
                        for (t, v) in g[qui].iter_mut().zip([posees[qui][0], posees[qui][1], sur[qui] as usize, (sur[qui] && perdu) as usize]) {
                            *t += v;
                        }
                    }
                }
                if rejeu > 0 && !vues.is_empty() {
                    // Une situation du match, rejouée beaucoup de fois : ses vraies chances, à côté de l'avis du juge de chaque joueur.
                    let v = &vues[h.entier(vues.len())];
                    let points: f32 = (0..rejeu).map(|_| suite(v, &r, &joueurs[1], false, &mut h)).sum();
                    let debut = Instant::now();
                    let vite: Vec<f32> = (0..64).map(|_| suite(v, &r, &joueurs[1], true, &mut h)).collect();
                    let avis = |j: &Participant| (j.cerveau.apres_combat(v, &r, 0) - j.cerveau.apres_combat(v, &r, 1)) / 2.0;
                    eprintln!("{} {:.4} {:.4} {:.4} {:.4} {:.4} {:.5}", v.manche, avis(&joueurs[0]), avis(&joueurs[1]), points / rejeu as f32,
                              vite[..8].iter().sum::<f32>() / 8.0, vite.iter().sum::<f32>() / 64.0, debut.elapsed().as_secs_f32() / 64.0);
                }
                if let Some(f) = &joues {
                    let mut l: Vec<u8> = (0..2).flat_map(|c| r.noms[c].into_iter().chain(r.gears[c])).collect();
                    l.push((p.note(0) + 1.0) as u8);
                    f.lock().unwrap().write_all(&l).unwrap();
                }
                let mut octets = Vec::new();
                if let Some(f) = &sortie {
                    for camp in 0..2 {
                        ecrire(&mut octets, joueurs[(camp != camp_a) as usize].cerveau.general(), &r, camp, &etapes[camp], p.note(camp));
                    }
                    f.lock().unwrap().write_all(&octets).unwrap();
                }
                if let Some(f) = &apres {
                    let mut lecons = Vec::new();
                    for (k, vue) in vues.iter().enumerate() {
                        for camp in 0..2 {
                            let pensee = pensees[camp].get(k + 1).copied().unwrap_or(0.0);
                            entrainement::lecon(&mut lecons, joueurs[0].cerveau.general(), vue, &r, camp, &[false; ACTIONS], 0, pensee, p.note(camp));
                        }
                    }
                    f.lock().unwrap().write_all(&lecons).unwrap();
                }
                {
                    let mut c = confiance.lock().unwrap();
                    let gagne = (p.note(camp_a) as f64 + 1.0) / 2.0;
                    for v in &annonces {
                        c[0] += 1.0;
                        c[1] += (v.clamp(-1.0, 1.0) as f64 + 1.0) / 2.0;
                        c[2] += gagne;
                    }
                    c[3] += combats_a as f64;
                }
                finis.fetch_add(1, Ordering::Relaxed);
                paires.lock().unwrap().entry(n / 2).or_default().push((p.note(camp_a) as f64 + 1.0) / 2.0);
                let mut t = total.lock().unwrap();
                t.0 += (p.note(camp_a) + 1.0) / 2.0;
                t.1 += combats;
                t.2 += p.jouees;
                t.3 += octets.len() / if joueurs[0].cerveau.general() { LECON_GENERALE } else { LECON };
            });
        }
    });
    let (t, matchs) = (total.lock().unwrap(), finis.load(Ordering::Relaxed).max(1));
    let secondes = debut.elapsed().as_secs_f32();
    if let Some(p) = &places {
        eprintln!("{:?}", p.lock().unwrap());
    }
    // Les paires finies : combien, leur moyenne, et deux fois l'incertitude de cette moyenne.
    let l: Vec<f64> = paires.lock().unwrap().values().filter(|v| v.len() == 2).map(|v| (v[0] + v[1]) / 2.0).collect();
    let moyenne = l.iter().sum::<f64>() / l.len().max(1) as f64;
    let ecart = l.iter().map(|v| (v - moyenne).powi(2)).sum::<f64>() / l.len().saturating_sub(1).max(1) as f64;
    let marge = 2.0 * (ecart / l.len().max(1) as f64).sqrt();
    println!("{{\"paires\": [{}, {moyenne:.4}, {marge:.4}], \"gagnes\": {:.4}, \"matchs\": {matchs}, \"secondes\": {secondes:.1}, \"combats\": {}, \"manches\": {}, \"lecons\": {}, \"relus\": {:?}, \"confiance\": {:?}, \"gaches\": {:?}}}",
             l.len(), t.0 / matchs as f32, t.1, t.2, t.3, relus.lock().unwrap(), confiance.lock().unwrap(), gaches.lock().unwrap());
}
