---
title: Prise en main
description: Vos 10 premières minutes avec SkillFishOS — du premier démarrage à la première partie.
group: Introduction
order: 3
---

Vous avez installé SkillFishOS (voir [Installation](/fr/docs/installazione)) et vous en êtes au premier démarrage. Cette page est une **liste rapide** pour partir tout de suite.

## En une ligne

> On allume → on choisit ses programmes → on allume le gouverneur GPU → on branche une manette → on ajoute ses jeux → on joue. Pas de terminal.

## 1. Le premier démarrage

Au premier démarrage vous arrivez sur un bureau **KDE Plasma 6** en thème steampunk, avec notre noyau, notre pilote graphique, les 40 unités de calcul et les instantanés **déjà actifs**. En haut à droite, l'**affichage système** montre en temps réel le CPU, le GPU, les températures, la mémoire, le ventilateur et les appareils Bluetooth connectés.

Une fenêtre demande **quels programmes vous voulez** : Steam, Heroic, un navigateur et quelques autres. Les plus courants sont déjà cochés : vérifiez la liste et confirmez. Ils sont téléchargés depuis internet, connectez-vous donc d'abord au réseau (étape suivante).

## 2. Se connecter au réseau

L'Ethernet est géré par NetworkManager et fonctionne tout de suite. Pour le Wi-Fi et le Bluetooth, passez par l'icône du réseau dans le panneau. Une connexion est nécessaire pour Steam, les mises à jour et l'IA locale.

## 3. Brancher une manette

| Manette | Comment |
|---|---|
| **DualShock 4** | En Bluetooth : maintenez **Share + PS** jusqu'au clignotement, puis appairez depuis l'icône Bluetooth. Elle a le **gyroscope**. |
| **Manette générique** | En **USB** avec un câble de **données** (pas un câble de charge seule) : vue comme une manette Xbox 360. |

Détails et dépannage → [Jeu](/fr/docs/gaming) et [Dépannage](/fr/docs/risoluzione-problemi).

## 4. Ajouter vos jeux

- **Steam** et **Epic / GOG** (par [Heroic](/fr/docs/gaming)) font partie des programmes de la fenêtre du premier démarrage. Connectez-vous et installez vos jeux : les titres Windows tournent avec **Proton**.
- **Émulation** → ouvrez Control Center → **Émulateurs**, lancez **EmuDeck**, choisissez vos émulateurs, puis jouez depuis l'interface **ES-DE**. Les ROM, les BIOS et les clés, c'est vous qui les ajoutez (voir la note légale dans [Jeu](/fr/docs/gaming)).

## 5. Allumer le gouverneur GPU

Sur une nouvelle installation, le GPU tourne à la fréquence du pilote, sûre sur n'importe quelle carte et plus lente que ce qu'elle pourrait être. Ouvrez le **[Tuner](/fr/docs/control-center)** dans le Control Center et allumez **Governor** : il utilise notre courbe, avec un plafond à 2100 MHz. Si votre refroidissement est modeste, choisissez un profil plus bas :

**Cautious → Balanced → Performance**

Quand vous changez la courbe, le Tuner **l'essaie sur votre propre BC-250** pendant 25 secondes et **revient en arrière** tout seul si la carte ne tient pas (voir [GPU et overclock](/fr/docs/gpu-overclock)). Sur la même page, **Cœurs** → **Débloquer les 8 cœurs** fait passer le CPU de 6 à 8 cœurs.

## 6. (Facultatif) Allumer l'IA locale

Quand vous avez besoin d'un assistant d'IA hors ligne, ouvrez Control Center → **AI** et cliquez sur **Installer** : cela télécharge [Unsloth Studio](/fr/docs/ai-locale). À retenir : l'IA et les jeux lourds ne s'utilisent **pas** en même temps (même GPU, même mémoire). Le moteur éteint, le GPU repart entièrement au jeu.

## À savoir tout de suite

- **Ne réactivez pas la mise en veille** : sur la BC-250 elle est cassée et la carte ne se réveille pas (voir [Bureau](/fr/docs/desktop)).
- Utilisez un écran **DisplayPort** ou un adaptateur **passif** ; les adaptateurs DP→HDMI **actifs** cassent le son.
- Vous avez un **filet de sécurité** : un instantané Btrfs est pris avant et après chaque mise à jour ; si les choses tournent mal, ouvrez Control Center → **Instantanés** et cliquez sur **Revenir à celui-ci** (voir [Stockage et instantanés](/fr/docs/storage-snapshot)).

## Et ensuite ?

- Envie de comprendre **ce que** vous utilisez ? → [Matériel BC-250](/fr/docs/hardware-bc250)
- Envie des **chiffres** réels de performance ? → [Performances et mesures](/fr/docs/prestazioni)
- Une **question** rapide ? → [FAQ](/fr/docs/faq)
- Un **terme** inconnu ? → [Glossaire](/fr/docs/glossario)
