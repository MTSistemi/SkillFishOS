---
title: GPU, CPU, overclock et undervolt
description: Comment SkillFishOS pilote les fréquences, les tensions et les températures de la BC-250 — avec les vrais chiffres mesurés sur le matériel.
group: Système
order: 2
---

Sur un APU ordinaire on règle les fréquences par le sysfs d'`amdgpu`. Sur la BC-250 **cela ne marche pas** : la commande passe par la **SMU** (System Management Unit) et demande des outils dédiés. SkillFishOS les rassemble tous, avec une courbe mesurée et une protection thermique, à un interrupteur de distance.

> **Attention :** **loterie du silicium.** Chaque chiffre de cette page est **mesuré sur notre BC-250**. Chaque carte est différente : l'une acceptera une courbe plus poussée, l'autre moins. C'est pourquoi sur une nouvelle installation le gouverneur est **éteint**. Allumez-le depuis Control Center → [Tuner](/fr/docs/control-center) avec l'interrupteur **Governor** : il démarre avec notre courbe (profil **Performance**, plafond à 2100 MHz), et chaque courbe que vous changez est essayée **sur votre carte** pendant 25 secondes et annulée toute seule si elle ne tient pas.

## La courbe tension/fréquence et les trois profils

![la courbe tension/fréquence dans le Tuner, avec le tableau des points et les trois profils](/img/control-center-tuner.png)

Le [Tuner](/fr/docs/control-center) pilote le GPU avec une **courbe tension/fréquence** : MHz à l'horizontale, millivolts à la verticale, des points qu'on tire sur le graphique ou qu'on saisit dans le tableau à côté. Trois profils déplacent le **plafond** de la courbe :

| Profil | Plafond GPU | Notes |
|---|---|---|
| **Cautious** | 1850 MHz | Le point d'équilibre avec le refroidissement d'origine : presque les mêmes images, dix degrés de moins |
| **Balanced** | 2000 MHz | Compromis entre fréquence et chaleur |
| **Performance** | 2100 MHz | La courbe à quinze points mesurée sur la carte de développement — celle que nous livrons par défaut |

**Appliquer est un essai, pas une écriture immédiate.** Une courbe qui demande trop peu de tension bloque la carte, et sur la BC-250 un blocage ne se résout qu'en coupant l'alimentation. C'est pourquoi Appliquer garde l'ancienne courbe sur le disque, essaie la candidate pendant **25 secondes** et attend une confirmation : appuyez sur Garder pour l'écrire pour de bon ; sinon — ou si la carte se bloque et redémarre toute seule — l'ancienne courbe revient au démarrage.

## Le gouverneur V/F du GPU

Une fois allumé, les fréquences du GPU sont conduites par **skillfish-vf-governor**, notre service qui retire l'horloge et la tension au gouverneur d'usine et les pilote directement par la SMU, en tenant un **plafond de fréquence** que la chaleur et la consommation peuvent abaisser et, une fois la carte calmée, rendre. Un processus à part, **skillfish-vf-watchdog**, prend la main si le gouverneur plante avec l'horloge forcée.

Mesuré sur *Black Myth: Wukong*, même session, mêmes 84 °C dans les deux passages : **+4,5 %** sur carte froide, **+11 %** sur carte chaude, face au gouverneur d'usine. L'avantage grandit avec la température parce que le gouverneur d'usine cède de l'horloge en chauffant, et le nôtre non.

> Le sysfs habituel d'amdgpu (`power_dpm_force_performance_level`, `pp_dpm_sclk`) ne commande **rien** sur la BC-250 — seul skillfish-vf-governor le fait. Le GPU ne monte au plafond que sous une vraie **saturation graphique**.

La tension a une limite : depuis la 26.12.7, le gouverneur ne dépasse pas **1075 mV**. À 1110 mV notre carte se figeait ; à 1060 et à 1075 mV, non. Si votre courbe demande plus, la fréquence s'arrête au dernier nœud possible.

## Overclock et undervolt du CPU

Le CPU a **6 cœurs / 12 fils** Zen 2 « Oberon » tel que la carte se présente, et **8 / 16** après Control Center → Tuner → **Cœurs** → **Débloquer les 8 cœurs** (**Avant le démarrage (EFI)** le fait sans le redémarrage en plus). Il tourne à la fréquence d'usine jusqu'à ce que vous cliquiez sur **Enregistrer au démarrage** dans le panneau CPU : cela écrit `/etc/bc250-smu-oc.conf` et active le service à passage unique **`bc250-smu-oc.service`**, qui applique les valeurs à chaque démarrage grâce au projet [bc250_smu_oc](https://github.com/bc250-collective/bc250_smu_oc). Après application il apparaît comme *inactive* — c'est normal (il ne passe qu'une fois).

Ce que nous avons mesuré en poussant **notre** carte :

- **3700 MHz** avec undervolt à environ **1106 mV** (`scale −16`) ;
- **3900 MHz** à environ **1199 mV** (`scale −24`) ;
- **4,0 GHz** validés à environ **1224 mV** (`scale −36`) sur 120 s de charge continue, avec une pointe à **83 °C** — le maximum utilisable sur cet exemplaire ;
- **plafond dur de Vid : 1,325 V** (jamais dépassé).

L'**undervolt** n'est pas une manière de « pousser » : c'est faire le même travail avec **moins de chaleur et moins de consommation**. À une fréquence donnée, baisser la tension jusqu'à la limite de la stabilité fait tomber la température et laisse de la marge thermique au reste de l'APU.

### Le couplage thermique entre CPU et GPU

Le CPU et le GPU partagent le **même morceau de silicium** et le **même budget de puissance**. Sous une charge **mixte** (un jeu exigeant : CPU et GPU ensemble) l'APU se protège et le CPU redescend de lui-même vers **3450 MHz** pour rester dans le budget. **Ce n'est pas un défaut** : la puce se protège en abandonnant les mégahertz les moins utiles. Pour la même raison, un undervolt du CPU laisse plus de « place » thermique au GPU, et réciproquement.

## Les 40 unités de calcul — à chaud

La BC-250 a **40 CU** (20 paires), mais le pilote n'en active que **24** par défaut. SkillFishOS les mène à 40 **au démarrage, sans étape en plus** ; depuis le [Tuner](/fr/docs/control-center) vous ajustez le nombre **en direct**, de 8 à 40, en tapant la valeur voulue ou en cliquant sur les 20 cases appariées. N'importe quelle paire peut être éteinte, même l'une des 24 premières. **Garder au démarrage** conserve votre choix après un redémarrage.

Avec les 40 CU actives le GPU mesure **11385 GFLOPS** FP32 (vkpeak) à froid, contre environ **6141** avec les 24 de départ : **+85 %**. Sous charge continue (à chaud) il se stabilise vers **10214 GFLOPS**. La bande passante mémoire mesurée (clpeak) est d'environ **350–367 Go/s**.

> **Loterie du silicium.** Sur des puces récupérées ou « d'écart de tri », certaines CU peuvent être fragiles. Le [Tuner](/fr/docs/control-center) a un **« Test des CU »** qui met chaque paire sous charge avec vkpeak et signale les erreurs et les blocages du GPU, pour que vous soyez sûr que votre puce tient bien les 40. (Le mécanisme passe par `umr` et l'écriture des masques WGP — merci à [bc250-cu-live-manager](https://github.com/WinnieLV/bc250-cu-live-manager), notre réécriture est indépendante.)

## La protection thermique

Deux protections, une pour chaque côté de la puce :

1. **GPU** : le gouverneur baisse le plafond de fréquence à partir de **88 °C** (`gradi_max` dans `/etc/skillfish-vf-governor.json`) ou au-dessus de la limite de puissance (`watt_max`, la nôtre, pas celle du micrologiciel), fortement à **93 °C**, et le rend une fois la carte calmée. **skillfish-vf-watchdog**, un processus à part, prend la main si le gouverneur plante avec l'horloge forcée ;
2. **CPU** : la limite est de **95 °C**. Si vous en voulez une plus basse, réglez-la dans le Tuner, panneau CPU : à partir de là un petit service la surveille et baisse la fréquence.

Ce qu'il faut savoir sur le refroidissement d'origine (voir aussi [Matériel BC-250](/fr/docs/hardware-bc250) pour les **boîtiers imprimables en 3D et les ventilateurs conseillés**) :

- le dissipateur d'origine est **juste** : comparer des mesures faites « à la suite » est faussé par la *chaleur accumulée* — laissez la carte refroidir quelques minutes entre les essais ;
- la GDDR6 n'a aucun capteur que Linux lise de lui-même, mais la SMU connaît la température de ses huit puces : Control Center → **Monitor** → **Lire la mémoire** les affiche tant que vous les demandez ;
- la bande passante mémoire est bonne, mais le `mclk` n'est **pas** réglable.

## Un cas réel : les jeux limités par le CPU

Certains titres — comme *Black Myth: Wukong* **en jeu** — sont limités par le **CPU et les appels de dessin** : les images par seconde ne dépendent presque ni de la définition ni de la fréquence du GPU. Là, ce qui aide c'est l'overclock du **CPU** et un bon refroidissement. Pour le rehaussement de définition, FSR 4 passe par [OptiScaler](https://github.com/optiscaler/OptiScaler) sur le chemin DLSS du jeu (voir [Jeux](/fr/docs/gaming)).

Quand la charge est **vraiment** limitée par le GPU (par exemple le *survol de caméra* de la mesure Wukong), le plafond de la courbe compte : dans le [Tuner](/fr/docs/control-center) montez le profil de Cautious ou Balanced vers **Performance** (2100 MHz), ou saisissez votre propre courbe. L'avantage mesuré sur Wukong face à l'ancien gouverneur d'usine est de **+4,5 % sur carte froide et +11 % sur carte chaude** : le gouverneur V/F ne cède pas d'horloge en chauffant, contrairement à celui d'usine. Le gouverneur ne dépasse jamais **1075 mV**, quoi que dise la courbe.

## Tout cela, sans terminal

Les fréquences, la courbe du GPU, le ventilateur et les unités de calcul se règlent depuis la fenêtre du **Tuner**, avec les trois profils du GPU prêts et un **essai automatique de 25 secondes qui revient à la courbe précédente** si votre carte ne la tient pas — voir [Control Center](/fr/docs/control-center). C'est la voie conseillée : commencez en Cautious, passez à Balanced ou Performance, et le Tuner vérifie tout sur **votre** BC-250.

## Sources

- skillfish-vf-governor — notre gouverneur V/F pour le GPU, commande SMU directe avec plafond réglable
- [bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc) — overclock et undervolt du CPU par la SMU
- [bc250.info](https://bc250.info) — les points sûrs et les notes thermiques de la communauté
- [vkpeak](https://github.com/nihui/vkpeak) · [clpeak](https://github.com/krrishnarraj/clpeak) — mesures de FP32 et de bande passante mémoire
