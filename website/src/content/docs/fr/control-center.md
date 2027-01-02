---
title: "Control Center"
description: "Tous les outils SkillFishOS dans une fenêtre : Tuner, Ventilateur, Moniteur, Jeux, Profils, Noyau, Instantanés, IA, Émulateurs, Console, ISO."
group: Utilisation
order: 4
---

Tous les outils SkillFishOS tiennent dans une fenêtre. Elle s'ouvre depuis le menu (SkillFishOS → Control Center) ou avec `skillfish-control-center`. Une manette la pilote aussi : croix ou stick pour se déplacer, A confirme, B revient, LB et RB changent de section.

![la section État du Control Center de SkillFishOS](/img/control-center-stato.png)

## Les sections

- **État**: un chiffre par carte : fréquence et plafond du GPU, CPU, unités de calcul, ventilateur, noyau, governor, pilote Vulkan, si le dernier démarrage a suivi un arrêt propre. Sous *Actions*, vous choisissez le **Thème** du bureau.
- **Tuner**: la courbe tension/fréquence du governor du GPU, le CPU, les cœurs, les unités de calcul, la VRAM.
- **Ventilateur**: la courbe du ventilateur avec son avance, les capteurs sources, les limites de sécurité, le test PWM.
- **Moniteur**: toutes les mesures, un graphique par unité, plus les barres de fréquence par thread. REC enregistre, CSV exporte.
- **Jeux**: notre Mesa par lanceur ou pour tout le système, l'ordonnanceur scx_bpfland, FSR 4, installation et défaut de GE-Proton.
- **Profils**: plafond, CPU, ventilateur et ordonnanceur en un clic ; enregistrez les vôtres.
- **Noyau**: les noyaux installés, celui par défaut, démarrer une fois, désinstaller.
- **Instantanés**: les instantanés du système et l'entretien btrfs planifié.
- **IA**: Unsloth Studio sur Vulkan : moteur, mise à jour, modèles depuis le Hub Hugging Face, essai de chat, mémoire et réseau.
- **Émulateurs**: EmuDeck, ou les émulateurs un par un depuis Flathub.
- **Console**: Steam Big Picture dans gamescope, maintenant ou depuis l'écran de connexion.
- **ISO**: images disque montées via udisks.

## Tuner

![la section Tuner du Control Center de SkillFishOS](/img/control-center-tuner.png)

L'interrupteur **Governor** en haut de la page allume notre gouverneur GPU, maintenant et à chaque démarrage : sur une nouvelle installation il est éteint, et jusque-là le GPU reste à la fréquence du pilote. La courbe est le graphique : MHz en abscisse, millivolts en ordonnée. Glissez un point, double-clic pour en ajouter un, clic droit pour le retirer, ou tapez les nombres dans le tableau à côté du graphique (+ et − ajoutent et retirent des points). La ligne verticale en pointillés est le plafond, le point bleu est le GPU à l'instant. Trois presets : **Cautious 1850** (le point idéal avec le dissipateur d'origine, presque les mêmes images et dix degrés de moins), **Balanced 2000**, **Performance 2100** (la courbe à quinze points mesurée sur la carte de développement, celle que nous livrons).

**Appliquer est un essai.** Une courbe qui demande trop peu de tension bloque la carte, et sur la BC-250 un blocage se règle en débranchant. Appliquer lance donc la candidate en gardant l'ancienne courbe sur le disque et compte 25 secondes : appuyez sur Garder et la candidate est écrite pour de bon ; ne faites rien, ou la carte meurt et revient, et c'est l'ancienne courbe qui démarre.

Les panneaux s'ouvrent à la demande :

- **CPU** : fréquence, palier d'undervolt (6,25 mV chacun) et limite thermique, chacun avec un curseur et un champ numérique au pas de 1. *Suggérer UV* descend l'undervolt de deux paliers à la fois avec douze secondes de charge par palier ; *Trouver mon max* monte de 3600 à 4000 MHz ; *Test 60 s* charge les valeurs actuelles. Chaque essai affiche un compte à rebours et un bouton Stop ; les valeurs testées ne sont jamais écrites sur le disque, un blocage redémarre donc avec les précédentes. Au-dessus de 3500 MHz avec huit cœurs le gain est nul : c'est la chaleur qui commande.
- **Cœurs** : quels cœurs sont actifs, le SMT, le déblocage des 8 cœurs (6c/12t devient 8c/16t, +20 % mesuré) et *Avant le démarrage (EFI)* : le déblocage fait avant GRUB en un seul démarrage, au lieu du redémarrage supplémentaire du service dans le système.
- **CU** : les 40 unités de calcul en 20 cases (paires) : vert allumé, rouge éteint. Tapez le nombre de CU voulu (8 à 40, par paires) ou cliquez les cases : n'importe quelle paire peut être éteinte, au moins une reste allumée par rangée. **Garder au démarrage** conserve le choix après un redémarrage. *Tester les CU* allume les paires supplémentaires une à une sous vkpeak et signale les erreurs, pour la loterie du silicium.
- **VRAM** : le partage UMA dans la CMOS, appliqué au prochain démarrage. Avec les 512 Mo dynamiques certains jeux choisissent des textures basses : si elles sont floues, essayez 4 ou 6 Go fixes. De 512 Mo à 12 Go, avec les préréglages 512 Mo, 1, 2, 4, 6 et 8 Go.
- **Avancé** : les réglages propres du governor : marge en montée, pas, confirmations en descente, seuils thermiques et de puissance, droop.
- **Test** : vkpeak et le journal de l'assistant.

## Moniteur

![la section Moniteur du Control Center de SkillFishOS](/img/control-center-monitor.png)

Un graphique par grandeur, chacun avec sa vraie échelle : températures (CPU, GPU, VRM, système, NVMe), fréquences (CPU moyenne, min, max, GPU et son plafond), charge, puissance, tensions, ventilateur et mémoire (RAM, VRAM, GTT), plus une barre par thread. Cliquez sur une entrée de la légende pour masquer une ligne ; survolez pour lire tous les graphiques au même instant. REC écrit un fichier `.sfmon` (CSV) qu'Ouvrir recharge avec un curseur ; CSV l'exporte pour un tableur.

## Jeux

![la section Jeux du Control Center de SkillFishOS](/img/control-center-giochi.png)

- **Pilote Vulkan** : notre Mesa ouvre les files de calcul que le pilote d'origine garde fermées sur ce GPU : +4 % dans Cyberpunk 2077, +12 % avec FSR 4 activé. Sur une BC-250 avec le noyau SkillFishOS, c'est déjà le pilote de toute la machine, lanceurs compris ; d'ici vous pouvez l'éteindre et le rallumer. Sur un autre noyau ces files bloquent le GPU, et l'interrupteur refuse d'y démarrer. Les programmes 32 bits utilisent le pilote de Debian. La carte affiche le noyau en cours.
- **Ordonnanceur** : scx_bpfland, chargé seulement pendant qu'un jeu tourne (GameMode le lance et l'arrête) : dans Cyberpunk, les minimums (1 %) passent de 64 à 74 fps, la moyenne ne change pas. Si le noyau l'éjecte deux fois, le service s'arrête jusqu'à la remise à zéro du compteur : c'est la ligne « Éjecté par le noyau ».
- **FSR 4** : via OptiScaler sur le chemin DLSS du jeu. GE-Proton 11 télécharge OptiScaler tout seul quand il trouve `PROTON_USE_OPTISCALER=1`, le jeu doit être réglé sur DLSS, et la bibliothèque FSR 4 d'AMD (`amdxcffx64.dll`, du pilote Windows d'AMD) va à côté du jeu. XeSS, quand un jeu l'intègre, coûte autant que FSR 3 en 1080p.
- **Proton** : les versions actuelles de GE-Proton ; Installer en télécharge une (environ 500 Mo) dans les dossiers de Steam et Heroic, Par défaut la choisit. Steam doit être fermé pour que son défaut soit écrit. Sur cette carte, les versions de 11-13 à 11-20 peuvent afficher des défauts dans les jeux Direct3D 12, et la page les signale : pour les 11-19 et 11-20, le bouton **Corriger Direct3D 12** crée une copie corrigée, comme `GE-Proton11-20-SkillFish`, à choisir dans Steam ou Heroic pour les jeux qui en ont besoin.
- **Génération d'images** : FreeFG, pour les jeux que vous choisissez. *Télécharger FreeFG*, choisissez le jeu dans la liste, *Installer dans le jeu* ; *Retirer du jeu* l'enlève. Il ajoute des images à l'écran, pas de la réactivité : utilisez-le quand le jeu tourne déjà à 40 ou plus.

## IA

![la section IA du Control Center de SkillFishOS](/img/control-center-ai.png)

Le moteur est **Unsloth Studio** : il fait tourner les modèles GGUF avec llama.cpp sur le backend **Vulkan**, qui sur le gfx1013 de la BC-250 est la seule voie accélérée, car ROCm ne le prend pas en charge. Mesuré sur la carte avec Qwen3-1.7B Q4_K_M : 210 tokens par seconde contre 41 sur le seul CPU.

- **Moteur** : allumé, éteint, au démarrage. Allumé, il garde la mémoire du GPU : éteins-le avant de jouer. À côté se trouvent la version, la vérification des mises à jour et *Mettre à jour*, qui relance l'installateur officiel avec le paquet Vulkan de llama.cpp.
- **Accès** : Unsloth génère un mot de passe au hasard à l'installation, et s'éteint tout seul au bout d'une heure s'il n'est pas changé. La première connexion se fait ici : vous choisissez le mot de passe de Studio, la clé API est créée en même temps et partagée avec le Remote Manager.
- **Modèles** : ceux qui sont sur le disque, avec quantification et taille. Pour en télécharger un, il faut le nom du dépôt sur Hugging Face (par exemple `unsloth/Qwen3-4B-GGUF`) et la variante choisie dans la liste, tailles comprises.
- **Chat** : un essai rapide sur l'API compatible OpenAI (`http://127.0.0.1:8888/v1`), avec les tokens par seconde mesurés. Le chat complet, avec les fichiers et la recherche, est dans Studio.
- **Mémoire** : VRAM, GTT, RAM, swap et le budget du modèle. La limite du GTT est un paramètre du noyau : elle s'applique au redémarrage. D'ici vous fermez aussi le bureau pour donner sa mémoire au modèle, et avec le moteur seul vous choisissez le **Contexte**, *Plus rapide pour modifier du code* et *Garder sur le SSD ce qu'il a déjà lu* (voir [IA sur la machine](/fr/docs/ai-locale)).
- **Réseau** : ouvert sur le réseau local, Studio répond aussi aux autres appareils de la maison, avec son propre utilisateur et mot de passe. Les chats en parallèle sont les slots de llama-server.

## Ventilateur, profils et le reste

La page **Ventilateur** dessine la courbe dans le graphique des capteurs : à cette température le ventilateur tourne ainsi, avec une avance pour que la vitesse monte avant la température. Les **Profils** déplacent le plafond dans la courbe déjà en place et règlent ensemble CPU, preset du ventilateur et ordonnanceur. Les **Instantanés** sont des photos du système, vos fichiers ne sont pas touchés. **IA** garde la mémoire du GPU tant qu'elle est allumée : éteignez-la avant de jouer. **Console** lance Steam Big Picture dans gamescope par-dessus le bureau, ou comme session depuis l'écran de connexion. Le **Remote Manager** reprend les pages Tuner, Jeux et Profils dans un navigateur.

## Les autres sections, en un coup d'œil

Voici à quoi elles ressemblent une fois ouvertes.

![la section Ventilateur du Control Center de SkillFishOS](/img/control-center-ventola.png)

![la section Profils du Control Center de SkillFishOS](/img/control-center-profili.png)

![la section Noyau du Control Center de SkillFishOS](/img/control-center-kernel.png)

![la section Émulateurs du Control Center de SkillFishOS](/img/control-center-emulatori.png)

![la section Console du Control Center de SkillFishOS](/img/control-center-console.png)

![la section ISO du Control Center de SkillFishOS](/img/control-center-iso.png)
