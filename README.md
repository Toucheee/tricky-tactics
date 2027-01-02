# Tricky Tactics

Simulateur, et Kregg, une IA, pour s'entraîner à Tricky Tactics.
Projet personnel non officiel, sans lien avec les développeurs du jeu.

**Le site : https://toucheee.github.io/tricky-tactics/**

## Lancer le site

**Sur le PC** : double-clic sur `lancer.bat`. Le site s'ouvre sur http://127.0.0.1:5050.
Fermer la fenêtre noire l'arrête.

C'est la version complète : simulateur, données, laboratoire, exercices, pensées de Kregg... Seulement ici : corriger les
données, répondre aux doutes et voir l'entraînement en direct.

**Sur le web**, deux versions :

- https://toucheee.github.io/tricky-tactics/ : la version complète, en lecture seule (à l'accueil depuis le 02/01/2027).
- https://toucheee.github.io/tricky-tactics/testeurs : la version des testeurs, en anglais. Composer un deck, apprendre à noter
  sur une manche d'exemple, « Jouer contre Kregg », « Mes matchs » (noter ses coups, télécharger son avis) et le Wiki.

GitHub refait les deux à chaque envoi sur la branche `main`, si les tests passent (onglet **Actions**). Les fichiers de la
version des testeurs sont listés dans `exporter.py`, son style plus doux est dans `static/public.css`.

**Lire l'avis d'un testeur** : sur le PC, « Mes matchs », bouton « Ouvrir un fichier ». Ses matchs portent son pseudo et ne
comptent pas dans tes scores.

**Faire apprendre ces avis à Kregg** : range les fichiers des testeurs dans `ia/resultats/mes-matchs`, puis `python ia/avis.py`.
Rien n'est mis sur le site : il écrit seulement si l'élève a progressé. Premier essai le 26/12/2026, avec 176 notes : il les retient,
mais n'en devine pas encore de nouvelles (50,2 % ± 1,6 contre l'instinct actuel). Il en faut plus.

**Version complète ailleurs que sur le PC** : bouton **Code**, onglet **Codespaces** (pas encore testé).

## Le nom des cases

Les deux côtés se lisent depuis la coupure du milieu. Ton côté : la lettre d'abord. En face : le chiffre d'abord.

```
 4a  4b  4c  4d  4e
 3a  3b  3c  3d  3e
 2a  2b  2c  2d  2e
 1a  1b  1c  1d  1e
 ===== coupure =====
 a1  b1  c1  d1  e1
 a2  b2  c2  d2  e2
 a3  b3  c3  d3  e3
 a4  b4  c4  d4  e4
```

Dans la base de données de Kregg, ses cases sont notées de son côté : a1 = devant lui à gauche.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `donnees/jeu.json` | Stats des unités et règles, avec la version du jeu. `null` = pas encore relevé |
| `donnees/cartes.json` | Les 23 cartes, une lettre par case |
| `donnees/doutes.json` | Les doutes affichés par le bouton d'avertissement |
| `donnees/archives/` | Copie des anciennes stats à chaque changement de version |
| `champs.py` | La liste des informations à relever |
| `combat.py` | Le moteur de combat : toutes les règles du jeu, sans affichage |
| `match.py` | Un match complet : énergie, cartes, relances, Gears, cœurs |
| `bots.py` | Trois bots simples, pour tester les règles et mesurer Kregg |
| `moteur/` | Le même moteur de combat, en Rust : beaucoup plus rapide, pour Kregg. `fabriquer.bat` le compile |
| `moteur.py` | Appelle le moteur Rust depuis Python |
| `ia/` | Kregg, l'IA : voir plus bas |
| `plateau.py` | Le dessin de la portée d'une unité |
| `stockage.py` | Lire, vérifier et enregistrer les données |
| `app.py` | Les pages du site |
| `templates/` et `static/` | Les pages, le style et les images |
| `static/simulateur.js` | Le simulateur : placer les unités et rejouer les combats |
| `static/arene/` | L'arène en 3D, sur tous les plateaux : `plateau.js` (barres, cases, manches, fin de match), `arene.js` (caméra et mouvements), `personnages.js`, `decor.js`, `modeler.js` |
| `static/etat-match.js` | Dans le simulateur : les decks, les cœurs, l'énergie, la main, et l'affichage de l'analyse de Kregg |
| `static/analyse.js` | L'analyse en direct : partage le travail entre plusieurs copies de Kregg et rassemble leurs idées dix fois par seconde |
| `static/portees.js` | Les cases de la portée et des effets de chaque unité et Gear, sur les plateaux |
| `static/moteur.js` | Fait tourner `combat.py` dans le navigateur, avec MicroPython |
| `static/bulles.js` | Les bulles des mots-clés |
| `static/exercices.js`, `static/cases.js` | La page « Exercices » : apprendre le nom des cases |
| `static/manches-perdues.js` | L'exercice qui te fait refaire les manches perdues contre Kregg, avec les mêmes cartes |
| `interactions-a-filmer.md` | Les combats rares que le simulateur devine encore, à filmer dans le Tactics Hub |
| `exporter.py` | Fabrique le site en ligne dans `site/` : la version complète et celle des testeurs |
| `.github/workflows/site.yml` | Publie la version web à chaque envoi |
| `tests.py` | Vérifications automatiques : `python tests.py` |

## Kregg

Kregg est l'IA du projet. Il a deux cerveaux :

- **Toutes unités** : 24 unités, 11 Gears, 23 cartes, tout tiré au hasard. C'est lui qu'on affronte dans « Jouer contre
  Kregg » : il réfléchit avant chaque combat. Les pages « Données » viennent de lui aussi, mais à l'instinct seulement.
- **Lineup** : le premier, qui ne connaît qu'une carte et un deck. Il n'est plus sur le site, il sert encore à mesurer l'autre.

Il joue en deux temps, comme Stockfish :

1. **L'instinct** : un réseau de neurones propose des coups. Il a appris seul, en jouant des millions de matchs contre
   lui-même et ses anciennes versions : +1 si le match est gagné, -1 s'il est perdu, rien d'autre.
2. **La réflexion** : avant chaque combat, il imagine des équipes que l'adversaire pourrait poser, passe en revue ses
   achats, essaie des milliers de combats et garde le plan qui marche le mieux contre toutes. Un troisième réseau, le
   « juge », estime ses chances de gagner le match après ce combat. Il compare aussi avec une relance des cartes.
   Une fois sur deux, il imagine un joueur d'un autre style (deux anciennes versions) : sans cela, il ne se
   préparait qu'à lui-même.

Ce qu'on peut faire :

- **Jouer contre lui** : partie « Kregg » du site. On choisit la carte et son deck, qu'on peut enregistrer pour le reprendre plus tard ; Kregg compose le sien avec les cartes qu'on lui permet sur la même page, ou joue un des decks enregistrés. On peut y dire quelles améliorations sont débloquées, pour soi et pour lui (`static/tiers.js`, partagé avec le laboratoire).
  Il réfléchit pendant qu'on joue. Après chaque combat, il montre ce qu'il a comparé, et la note de ta manche s'affiche à droite. Un clic sur une manche finie y revient, avec son combat.
- **Garder ses matchs contre lui** : ils restent dans le navigateur. Ils sont rangés par session et par version du moteur, et « Télécharger les nouveaux » ne donne que ceux pas encore téléchargés. À côté de chaque coup de Kregg, dix pastilles (de Brillant à Poubelle, puis Scolaire et Tricky à part) et un drapeau pour un commentaire. Sous un coup moins bon, on peut montrer la ou les cases où on aurait mis l'unité, ou les améliorations à prendre et à éviter (`static/suggestions.js`).
- **Se faire noter par lui** : après chaque manche, et dans « Mes matchs », il compare ce que tu as joué au meilleur plan qu'il trouve avec
  tes cartes, contre 200 équipes adverses imaginées. La pastille dit combien de chances de gagner le match tu as laissé passer : jusqu'à 2 % Meilleur (l'étoile),
  5 % Correct, 10 % OK, 20 % Imprécision, 35 % Blunder, au-delà Poubelle. Très bon : il n'a rien trouvé d'aussi bon. Brillant : et de très loin. Il met aussi une pastille sur chacun de tes coups : ce qu'une autre idée aurait donné à la place,
  le reste de ta manche ne changeant pas. Pour une relance, il imagine 10 mains : c'est sa note la moins sûre.
- **Voir ses matchs commentés**, ses pensées et ses progrès : partie « Kregg » du site.
- **L'entraîner encore** : double-clic sur `ia/entrainer.bat`, sans internet et sans Claude. Il reprend où il en était.
- **Voir l'entraînement en direct** : http://127.0.0.1:5050/ia/direct, avec `lancer.bat` ouvert.
- **Mesurer les versions du premier Kregg** (Lineup) : double-clic sur `ia/evaluer.bat`.
- **Toute la base** : `ia/resultats/matchs.db` (SQLite, seulement sur le PC). Les tables sont décrites dans `ia/journal.py`.

| Fichier | Rôle |
|---|---|
| `ia/vue.py` | Ce qu'il voit et les décisions possibles (198 numéros, dont 128 jouables sur Lineup) |
| `ia/apprendre.py` | L'entraînement de l'instinct (PPO, sur la carte graphique) |
| `ia/juger.py` | L'entraînement du juge |
| `ia/manques.py` | Apprend au juge ce que coûtent les améliorations pas débloquées. À relancer (8 minutes) après chaque nouveau cerveau mis sur le site |
| `ia/meta.py` | Écrit `moteur/src/meta.rs` : les cartes et les combos que Kregg s'attend à voir en face. À relancer après de nouveaux graphiques officiels ou de nouvelles données, puis refabriquer le moteur |
| `ia/departs.py` | Écrit `moteur/src/departs.rs` : ce que vaut chaque unité au départ, d'après les matchs réfléchis des nuits. À relancer après une nouvelle nuit, puis refabriquer le moteur |
| `ia/tous.py`, `moteur/src/tous.rs` | Le Kregg « toutes unités » : 24 unités, 11 Gears, 23 cartes, tout tiré au hasard. Double-clic sur `ia/entrainer-toutes.bat`, ou `ia/nuit.bat` pour 8 heures. Suivi : `ia/resultats/tous/journal.txt` |
| `moteur/src/recherche.rs` | La réflexion |
| `moteur/src/analyse.rs` | L'analyse en direct du simulateur : il cherche sans s'arrêter et garde ses meilleures idées |
| `moteur/src/carnet.rs` | Note tout pendant qu'il joue : équipes, combats, décisions, hésitations, raisons |
| `ia/donnees.py`, `ia/donnees.bat` | Remplit et vérifie la grande base `ia/resultats/kregg.db`, et mesure l'évolution des versions |
| `ia/modele.py` | Estime les chances d'un deck : unités, duos, duels, équilibre des rôles, Gears, carte |
| `ia/pourquoi.py`, `static/donnees-pourquoi.js` | Explique un choix : ce qui change dans les combats avec et sans lui |
| `moteur/src/relecture.rs` | Avant un combat, relit la place de ses unités neuves contre des équipes imaginées |
| `donnees/officiel.json` | Les chiffres de vrais joueurs publiés par l'équipe du jeu (18 au 22 décembre 2026, et ceux d'avant). Kregg s'en sert pour imaginer un deck qu'il ne connaît pas |
| `ia/essais_gears.py`, `moteur/src/essais.rs` | Met chacun des 11 Gears sur chacune des 24 unités dans de vrais combats de Kregg, et compte les combats gagnés en plus. À relancer si une règle du combat change |
| `ia/statistiques.py`, `static/donnees*.js`, `static/graphiques.js` | Les statistiques, et les pages « Données » et « Kregg » qui les montrent |
| `donnees/tags.json`, `ia/etiquettes.py` | Le rôle et les tags de chaque unité |
| `ia/reflexion.py` | Le lien entre un match en Python et la réflexion en Rust |
| `ia/reseau.py` | L'instinct sans PyTorch |
| `ia/journal.py`, `ia/evaluer.py` | La base de données et les mesures du premier Kregg |
| `ia/revue.py`, `static/mes-matchs.js`, `static/remarques.js` | Revoir un match contre lui, et noter un coup bizarre |
| `static/jugement.js`, `ia/noter.py` | La note qu'il donne à tes manches, sur le site et pour tous tes matchs d'un coup |
| `ia/nuit_reflexion.py`, `ia/nuit-reflexion.bat` | Une nuit pour trouver comment mieux réfléchir et mieux juger. Résultat : `ia/resultats/reflexion/journal.txt` |
| `ia/nuit_avance.py`, `ia/nuit-avance.bat` | Une nuit pour savoir si Kregg joue mieux en imaginant un adversaire qui réfléchit, en jouant plusieurs manches d'avance, et en gardant ses cartes. Sans heure de fin. Résultat : `ia/resultats/avance/journal.txt` |
| `ia/decks_faibles.py` | Essaie chaque unité avec toutes les autres et chaque Gear, pour trouver des synergies, pendant cette nuit |
| `ia/examen.py` | Son examen : rejouer les manches de tes vrais matchs |
| `ia/banc.py` | Le banc d'essai : quatre adversaires figés, 2 000 matchs réfléchis par paires, un Elo. Résultats dans `ia/resultats/banc` |
| `ia/partie.py`, `static/moteur-match.js` | Les règles du match contre lui, dans le navigateur |
| `static/cerveau-match.js`, `static/ia/moteur.wasm`, `static/ia/cerveau.bin` | Kregg qui réfléchit, dans le navigateur |
| `static/ensemble.js` | Plusieurs Kregg réfléchissent ensemble, un par cœur du processeur, et choisissent à la moyenne de leurs notes |
| `moteur/src/punir.rs`, `moteur/src/scenes.rs` | Deux mesures : combien il perd si l'adversaire connaît son plan, et s'il trouve un combo donné (Woodcarver + Root Wizard, Gnome contre Haymaker) |
| `static/accueil.js`, `donnees/exemple.json` | L'accueil des testeurs, et la manche d'exemple à noter |
| `static/deck.js` | Le créateur de deck : glisser-déposer, choix de la carte, decks enregistrés |
| `static/coups.js`, `static/arene/rejeu.js` | Comprendre un coup de Kregg, le dire en anglais, et le montrer dans l'arène |
| `static/arene/plat.js` | L'arène en 2D. Le choix 2D ou 3D est dans `static/arene/plateau.js` |
| `ia/avis.py` | Kregg apprend des notes des testeurs |
| `static/avant-match.js`, `static/jouer.js`, `static/modele-decks.js` | L'écran d'avant-match, le match, et le choix des decks |
| `ia/tests_ia.py`, `ia/comparer_match.py`, `moteur/comparer.py` | Ses vérifications, et Rust comparé à Python |

### Données

Kregg « toutes unités » rejoue 200 000 matchs contre lui-même, et tout est noté dans une base SQLite. Le site en tire
les pages « Données » : Unités et Gears (classement, placements, améliorations, unité + Gear, duos, trios, duels), decks et départs,
cartes, et un laboratoire pour poser ses propres questions. Ses matchs commentés, ses pensées et ses progrès sont dans « Kregg ».

- **Tout refaire** : double-clic sur `ia/donnees.bat`. Rien n'est remplacé si un contrôle échoue.
- **Ouvrir la base** : avec DB Browser for SQLite. La table `description` explique les autres, et les vues `v_...` sont
  déjà en clair.
- **Ses raisons sont mesurées** : on lui cache un élément (une unité, la carte, le score...) et on regarde s'il joue
  encore pareil. Ce n'est pas lui qui les écrit.
- **« Pourquoi ? »**, dans le laboratoire, compare ses combats avec et sans un choix, à la même manche et avec une équipe
  aussi chère. Il dit ce qui change, pas toujours la vraie cause.
- **Les défaites évitables** : quand il relit ses places avant de se battre, sans voir l'équipe d'en face, il sauve environ
  un combat perdu sur quatre et gagne 64 % des matchs contre lui-même. Avec le recul, ce serait deux sur trois, mais
  personne ne peut connaître l'équipe d'en face.
- Ces chiffres décrivent **son** jeu dans le simulateur, pas celui des vrais joueurs.

Sa première nuit (22 au 23/12/2026, 8 heures, 28,8 millions de matchs, version 143), à l'instinct des deux côtés :

| Contre | Matchs gagnés | Matchs mesurés |
|---|---|---|
| La version 7 (après 1,1 million de matchs) | 70 % | 3 000 |
| La version 72 (milieu de la nuit) | 55 % | 3 000 |
| La version 23 du cerveau Lineup, sur son seul deck | 15 % | 1 000 |

Il progresse encore, mais lentement. Ces chiffres sont ceux de son instinct seul. La réflexion change tout (23/12/2026) :

| Version 143 qui réfléchit (32 adversaires imaginés, 160 plans, 5 mains) contre | Matchs gagnés | Matchs mesurés |
|---|---|---|
| Elle-même, à l'instinct (une première mesure sur 12 matchs seulement donnait 100 %) | 80 % | 100 |
| La version 23 du cerveau Lineup, qui réfléchit autant, sur son seul deck | 45 % | 40 |

Depuis le 24/12/2026, il réfléchit autrement : il garde les équipes adverses les plus fortes, revérifie ses meilleurs plans,
cherche l'unité qui sert le moins, et essaie toutes les cases avant de finir.

| La nouvelle façon contre l'ancienne, avec les réglages du site | Matchs gagnés | Matchs mesurés |
|---|---|---|
| Réponse rapide | 55 % (± 3) | 960 |
| Réponse longue | 60 % (± 7) | 240 |

Depuis le 26/12/2026, un Kregg par cœur du processeur réfléchit (six au plus), chacun face à ses propres équipes imaginées, puis tous
notent les plans de tous. Dans sa longue réflexion, trois adversaires imaginés sur quatre réfléchissent aussi, et les meilleurs plans sont
départagés en jouant la manche suivante. Le moteur simule aussi les combats presque deux fois plus vite, avec les mêmes résultats.

| La réflexion du 26/12 contre celle du 24/12, 12 fils | Matchs gagnés | Matchs mesurés |
|---|---|---|
| Longue contre longue (la vraie comparaison : même attente) | 60 % (± 6) | 310 |
| Longue contre rapide | 68 % (± 8) | 151 |
| Rapide contre rapide | 61 % (± 5) | 397 |

Essayé le même jour sans gain : des adversaires qui cherchent à contrer son plan, bloquer les améliorations qui ne servent pas, les deux
camps imaginés qui se répondent plusieurs fois (51 %), et six Kregg avec seulement plus de calcul (54 % ± 7, longue contre longue).

Le 24/12, il perdait aussi moins de matchs qu'il croyait gagnés (23 % contre 36 %), et moins d'unités sont mal placées (1 % contre 9 %).
Son juge a aussi réappris sur les matchs de la nuit : 53 % (± 2) contre l'ancien juge, sur 2 880 matchs.
Pour savoir ce qu'il lui reste à apprendre, `REJEU=40` dans l'arène rejoue 40 fois la suite d'une même situation : ses avis
s'écartent encore d'environ 16 points des vraies chances.

Essais du 23/12/2026, chacun mesuré contre la version 143 à l'instinct (12 000 matchs par façon de jouer) :

| Essai de 4 à 5 minutes | Matchs gagnés |
|---|---|
| Continuer comme avant, vitesse plus douce | 51 % |
| Pareil, en le poussant à essayer chaque Gear sur chaque unité | 51 % |
| Lui faire imiter les manches où il réfléchit (« conseils ») | 47 % |

Les conseils l'affaiblissent : ils sont coupés (`FILS_CONSEILS = 0` dans `ia/tous.py`). Son instinct a maintenant
3 déplacements par manche au lieu de 12 : il promenait ses unités sans jouer mieux.
`python ia/paires.py` compte les paires Gear / unité qu'il essaie vraiment, et `python ia/tous.py bilan` compare le
cerveau de la nuit à celui du site (fait tout seul à la fin d'une nuit).

Ce qui compte dans sa réflexion (23/12/2026, version 143 des deux côtés, à partir de 16 équipes imaginées et 80 plans) :

| Changement | Matchs gagnés | Matchs mesurés |
|---|---|---|
| Réfléchir à ses relances (2 mains imaginées), contre ne jamais relancer | 73 % | 120 |
| 8 mains imaginées au lieu de 2 | 56 % | 70 |
| Revérifier ses 6 meilleurs plans contre des équipes neuves | 55 % | 400 |
| Ça, 6 mains au lieu de 4, et prévoir plusieurs relances | 53 % | 400 |
| 3 fois plus d'équipes imaginées | 53 % | 100 |
| 4 fois plus de plans essayés | 48 % | 100 |

À part la première ligne, ces écarts sont trop petits pour être sûrs : `ia/nuit-reflexion.bat` les départage en une nuit.

Les outils (PyTorch pour carte graphique NVIDIA, numpy) sont dans un dossier à part : `tricky-ia-gpu`, dans le dossier de
l'utilisateur. Le moteur demande Rust (https://rustup.rs).
Il joue bien **dans le simulateur** : si le simulateur se trompe, il apprend l'erreur aussi.

## Limites

- Ne jamais utiliser Kregg contre d'autres joueurs ni pendant un match en ligne.
- Pas de bot connecté au vrai jeu.
- Pas de reverse engineering : relever les stats affichées, mesurer le reste en filmant le bac à sable.
- Ne jamais inventer une stat : une valeur inconnue reste vide, une supposition va dans les doutes.

## Plan

1. [x] Relever les données (les détails à confirmer sont dans la page Doutes)
2. [x] Coder le combat (`combat.py`) et la page du simulateur
3. [ ] Comparer au vrai jeu et corriger les écarts (une dizaine de combats et des trajets filmés rejoués, voir ci-dessous)
4. [ ] Simuler des milliers de placements au hasard et garder les meilleurs (première version : bouton « Chercher un meilleur placement »)
5. [ ] Entraîner Kregg (premier essai fait : une carte, un deck ; Stable-Baselines3 remplacé par un moteur en Rust et un entraînement sur la carte graphique, bien plus rapides)
6. [x] Ajouter les Gears, le terrain et les autres unités (faits dès l'étape 2)

## Fidélité du moteur

Comparé image par image aux vidéos :

- Farmer contre Batter, Farmer et Batter : mêmes coups, même ordre, à 0,15 s près ; le Farmer tombe à 5,4 s dans les deux cas.
- Hunter contre Bucketeer : mêmes dégâts (2, 2, 4, 4), aux mêmes moments pour le Hunter.
- Trajets d'unités peu gênées (Batter, Lobber, Hexcaster, Root Wizard) : identiques.
- Trajets d'une unité seule : 13 sur 13 identiques. En foule très serrée, c'est encore le point le plus faible.
- Match filmé sur Lineup : le Slinger adverse contourne le rocher par le même chemin.
- Exemple « 5 contre 5 » joué 3 fois dans le Tactics Hub : toujours le même résultat (Archer et Herbalist survivent). Le simulateur donne le même gagnant, mais l'Herbalist y meurt à la toute fin : le combat est très serré.
- Le jeu avance par pas de 0,05 s : une attaque dure le temps affiché plus un pas (mesuré sur 7 duels).
- 8 petits combats de mêlée filmés : mêmes sauts vers les mêmes cases, 8 fois sur 8.
- 8 combats variés de 5 à 7 unités sur Classic : même gagnant 8 fois sur 8 (pour deux d'entre eux, le film s'arrête juste avant la fin). La plupart des morts tombent à 1 s près ; les écarts plus grands sont notés dans `tests.py` (`test_combats_varies_filmes`).
- 8 combats de 7 ou 8 unités avec Gears, sur 8 autres cartes : même gagnant 7 fois sur 8, après réglage sur ces mêmes films. Le huitième, Collapse, suit le film coup par coup jusqu'à 14 s, puis donne l'autre gagnant : 0,1 s d'écart suffit à le changer.
- 6 combats de 8 unités tirés au hasard sur 6 autres cartes, résultat noté avant de filmer : 5 gagnants justes sur 6. Le sixième a servi à corriger le simulateur.
- 3 autres combats tirés au hasard, filmés sur un vrai téléphone : 2 gagnants justes sur 3 avant correction. Total à l'aveugle : 7 sur 9.
- Roulade du Haymaker filmée sur 9 cartes (eau, haies, rochers, barils, ronces) : même arrivée et même premier pas, 20 fois sur 20.
- 41 interactions rares listées, une quarantaine de combats filmés le 22/12/2026 : 10 règles corrigées (« GO! », chapeau contre roulade, provocations, poussées, Assassins, Piranha...). Le détail est dans `interactions-a-filmer.md`.
- 23/12/2026, près de 90 combats filmés, dont beaucoup avec la Frog Witch : place et sortie des squelettes, choix de la cible, cadence du Batter et du Slinger T1, rebond du Frog Charm, cases quittées par un allié... Sur 10 combats de 6 à 8 unités prédits avant de filmer, 8 gagnants justes ; les 2 autres ont servi à corriger le simulateur.
- 23/12/2026, avec le simulateur corrigé : 9 nouveaux combats à 4 contre 4 tirés au hasard, avec Gears, sur 9 cartes. Résultat calculé avant de regarder le film : 9 gagnants justes sur 9, et exactement les mêmes survivants 8 fois sur 9.
- 23/12/2026, erreur trouvée par le joueur dans un match contre Kregg : étourdi par le chapeau du Garden Gnome T2, le Haymaker s'arrête net au lieu de finir sa roulade. Vérifié par 5 films, prévus avant de filmer : 5 sur 5. Aucun des 1 224 combats commentés du site ne change.
- Essais faits dans le Tactics Hub : obstacles cassés ou contournés (6 essais), cible à égale distance, explosion du Seedling T2, délai de frappe des 24 unités, place des squelettes de la Frog Witch, soin de l'Herbalist. La plupart sont aussi des tests automatiques.

Au même instant, l'unité la plus proche du centre passe d'abord (filmé). À égalité parfaite, on ne sait pas quelle équipe commence.
Le simulateur joue les 2 cas : « Solide » si le gagnant est le même (99,9 % de 2 200 combats au hasard), « Fragile » sinon.
Tout ce qui est estimé est marqué « estimé » dans `combat.py` et listé dans la page Doutes.

## Informations manquantes

- [x] Taille et forme du plateau : 5 colonnes, 8 lignes, cases carrées
- [x] Stats de base, passifs et améliorations de 24 unités
- [x] PV gagnés par amélioration
- [x] Vitesse de déplacement (24 unités)
- [x] Déroulement d'une manche : ressources, nombre d'unités, condition de victoire
- [x] Règles de ciblage et de déplacement
- [x] Effets du terrain et des Gears
- [x] Mots-clés (Stun, Root, Shield, Invisible et Anti-Heal confirmés par le joueur, en français ; les autres sont les textes du jeu)

## Décisions

- 22/12/2026 : l'autorisation de l'équipe du jeu est considérée comme obtenue.
- 22/12/2026 : site fait avec Flask, données dans des fichiers JSON séparés du code.
- 22/12/2026 : stats relevées sur la v1.41, dans une vidéo du Tactics Hub. Textes gardés en anglais, comme dans le jeu.
- 22/12/2026 : les améliorations s'appellent T1, T2 et T3.
- 22/12/2026 : portée au contact = les 8 cases autour. À distance = écart en colonnes + écart en lignes.
- 22/12/2026 : dépôt public et version web sur GitHub Pages. Les réponses aux doutes passent par les Issues GitHub.
- 22/12/2026 : site en thème sombre, sur toute la largeur, avec les images du fan kit.
- 22/12/2026 : chaque amélioration donne le même nombre de PV, que ce soit T1, T2 ou T3 (vu dans un match).
- 22/12/2026 : Nugget n'est pas une unité, il est retiré du site.
- 22/12/2026 : vitesses notées en secondes par case, mesurées en vidéo à 60 images par seconde.
- 22/12/2026 : bonus de vitesse additionnés, puis temps = base ÷ (1 + bonus). Dégâts et soins arrondis au plus proche (faux : corrigé le 25/12/2026).
- 22/12/2026 : casser un obstacle compte comme 2 cases de marche par coup nécessaire (mesuré dans le Hub).
- 22/12/2026 : les essais dans le jeu se font uniquement dans le Tactics Hub, jamais pendant un match en ligne.
- 22/12/2026 : un seul moteur, en Python, pour le site, les tests et le futur Kregg. Le navigateur le lit avec MicroPython 1.26, chargé depuis cdn.jsdelivr.net.
- 22/12/2026 : tous les « GO! » passent avant le reste. Seuls ceux du Haymaker, du Garden Gnome et du Beekeeper ont un délai, comme Acorn Bomb ; un Frog Charm les annule (règle du joueur, filmée).
- 24/12/2026 : tant que l'unité au Frog Charm est en l'air, un « GO! » à délai ne la touche pas : ni les dégâts de la roulade du Haymaker, ni Acorn Bomb. Seul un effet donné directement à l'unité compte (règle du joueur). L'ancien moteur laissait passer les dégâts de la roulade.
- 24/12/2026, filmé : si l'unité au Frog Charm et un Haymaker adverse arrivent sur la même case, chacun rebondit d'une case devant lui, sans se pousser. La case qu'elle quitte reste prise tant qu'elle est en l'air.
- 25/12/2026, filmé : les PV ont des virgules. Seuls les chiffres affichés sont arrondis. Un coup fait au moins 1 dégât, un soin rend au moins 1 PV.
- 25/12/2026, filmé : deux coups au même instant comptent tous les deux, puis viennent les soins. Le Spicy Pepper ajoute 8 % des dégâts de base, plus 1,06 fois la part de PV perdue (mesuré sur 5 unités).
- 25/12/2026, filmé : une unité projetée est hors jeu 0,65 s. Au même instant, les coups passent avant les choix. À nombre de pas égal, une unité de contact va vers l'ennemi dont le chemin est libre. Dernière série prévue avant de filmer : 12 gagnants justes sur 12.
- 22/12/2026 : l'énergie de l'adversaire n'est plus affichée, ses deux troupes de départ le sont.
- 22/12/2026 : Kregg peut bouger ses unités de la manche autant qu'il veut avant le combat (erreur signalée par le joueur). Avant la version 7, il ne pouvait bouger chaque unité de départ qu'une fois.
- 24/12/2026 : Kregg choisit ses deux unités de départ d'après 55 800 matchs réfléchis, plus d'après son instinct. Haymaker et Garden Gnome au départ font perdre des matchs (remarque du joueur, confirmée).

## Images

Les images de `static/img` viennent du [fan kit officiel](https://trickytactics.com/fan-kit/) de Tricky Tactics.
Elles appartiennent à l'équipe du jeu : à créditer, et à ne jamais vendre.
Les icônes de `static/img/effets-combat` sont redessinées pour ce site.
La police des titres est Lilita One (licence SIL Open Font License). L'arène est dessinée avec Three.js (licence MIT, `static/arene/three.LICENSE.txt`) ; ses personnages et son décor sont modelés à la main dans le code, sans aucun fichier du jeu.
