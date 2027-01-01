---
title: Bureau, thème et accès à distance
description: KDE Plasma 6, le thème steampunk, l'affichage système, la veille désactivée et l'accès à distance.
group: Système
order: 4
---

SkillFishOS utilise **[KDE Plasma 6](https://kde.org/plasma-desktop/)** comme environnement de bureau, habillé d'un thème steampunk cohérent et d'une série de réglages propres à la BC-250.

## Les sessions

L'écran de connexion (**SDDM**) demande votre mot de passe, sauf si vous avez choisi la connexion automatique pendant l'installation. Plusieurs sessions sont disponibles :

- **KDE Plasma X11** — *par défaut* ;
- **KDE Plasma Wayland** — au choix ;
- **SkillFishOS Console (Big Picture)** — une session [gamescope](https://github.com/ValveSoftware/gamescope) pensée pour le canapé (voir [Jeu](/fr/docs/gaming)).

## **Attention :** veille désactivée (essentiel)

La BC-250 a une **mise en veille ACPI cassée** : si elle s'endort, elle **ne se réveille pas** et il faut la réinitialiser (voir [matériel](/fr/docs/hardware-bc250)). C'est pourquoi SkillFishOS désactive la mise en veille du système à chaque démarrage, sur la BC-250 uniquement :

```bash
systemctl status skillfish-no-sleep.service
```

Plasma ne propose alors plus *Mettre en veille* et ne met pas en veille un bureau inactif. C'est une mesure **obligatoire** : une machine en veille est aussi une machine injoignable à distance. Sur un PC ordinaire, la veille fonctionne comme d'habitude.

## Le thème « SkillFish Steampunk »

L'allure est une palette coordonnée de laiton et de cuivre (accent **`#d8a849`**, surfaces sombres), cohérente **du démarrage au bureau** : thème GRUB, écran Plymouth, accueil SDDM, fond d'écran au poisson. Le paquet du thème contient :

- des **icônes** (`SkillFishSteampunk`, avec `breeze-dark` en secours) et des **curseurs** dédiés ;
- un style **Kvantum** pour les applications Qt et un jeu de **couleurs** KDE ;
- un **thème plasma**, un thème **Konsole**, des boutons de fenêtre et une **apparence globale** (`org.skillfish.steampunk`) ;
- des avatars assortis et une galerie au choix.

> Les thèmes **Breeze** d'origine restent installés comme secours porteur (ils fournissent notamment la fenêtre de déconnexion et d'extinction). Il ne faut pas les retirer.

## Le thème SkillFish Abyss

Depuis la 26.12.7 il existe un second thème : **SkillFish Abyss**, sombre, avec la lumière des eaux profondes et des icônes simples pour le système et pour nos programmes. Les autres programmes gardent leur icône.

Pour l'utiliser : ouvrez le Control Center, page **État**, et sous *Actions* choisissez le **Thème**. Ou ouvrez la **Configuration du système**, puis **Thème global**, choisissez **SkillFish Abyss** et cliquez sur **Appliquer**. **SkillFish Steampunk** reste le thème par défaut. Le fond d'écran, l'écran de verrouillage, le HUD, nos programmes et les pages du Remote Manager suivent le thème choisi. Dans un terminal :

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

La 26.12.8 en ajoute trois, à choisir de la même façon :

- **SkillFish Coral**: noir charbon et rouge, avec la lumière des braises;
- **SkillFish Medusa**: indigo et violet, comme une méduse la nuit;
- **SkillFish Pearl**: clair, blanc et bleu océan.

## L'affichage système (Conky)

En haut à droite se trouve un **affichage** en laiton bâti avec **[Conky](https://github.com/brndnmtthws/conky)**, qui montre en temps réel : des barres par cœur du CPU avec les MHz, les °C et les watts, les MHz, la température et la mémoire du GPU, la mémoire vive, le disque, le ventilateur et les **appareils Bluetooth connectés** avec leur niveau de batterie (manettes, casques…). Les valeurs viennent d'assistants dédiés qui lisent directement les capteurs du matériel.

## L'accès à distance

On atteint le bureau depuis le navigateur d'un autre ordinateur, avec le [Remote Manager](/fr/docs/controllo-remoto) : allumez-le, activez le module **Bureau (KVM)** et ouvrez `https://<adresse-de-la-carte>:8443`. Il montre le vrai écran, sans rien à installer de l'autre côté. Rien d'autre n'écoute sur le réseau : le serveur VNC derrière (**[x11vnc](https://github.com/LibVNC/x11vnc)**) ne répond qu'à la machine elle-même, avec un mot de passe.

## Réseau, son et applications

- **Réseau** : l'ethernet est géré par **NetworkManager**, donc visible et réglable depuis l'interface de Plasma.
- **Son** : toute la chaîne **[PipeWire](https://pipewire.org/)** (avec le Bluetooth). À noter : les adaptateurs DP→HDMI *actifs* peuvent casser le son — voir [Dépannage](/fr/docs/risoluzione-problemi).
- **Applications de base** : le gestionnaire de fichiers Dolphin, le terminal Konsole, le lecteur de PDF Okular, la visionneuse Gwenview, l'archiveur Ark, les captures Spectacle. Le navigateur, la suite bureautique et les lanceurs se choisissent dans la fenêtre qui s'ouvre au premier démarrage ; tout le reste vient du **SkillFishOS Hub**.
- **Applications natives de SkillFishOS** (regroupées sous le menu **« SkillFishOS »**, installables et actualisables en `.deb` depuis le dépôt signé) : le **[Control Center](/fr/docs/control-center)** réunit dans une seule fenêtre le Tuner (overclock, undervolt, ventilateur et CU de la BC-250), le Ventilateur, le Monitor (courbes de température, fréquence, tension et ventilateur en direct), les Jeux, les Profils, le Kernel (choisir le noyau de démarrage et désinstaller les anciens), les Instantanés, l'IA (LLM local à la demande sur le GPU intégré), les Émulateurs, la Console (la session « Big Picture » façon SteamOS, aussi depuis l'écran de connexion) et l'ISO ; le **Hub** reste à part comme logithèque façon Discover (APT + Flatpak + Snap) avec fiches d'applications, carrousel de captures et gestion des sources ; **Base** est le chien de garde matériel et le détecteur de blocage avec notification, toujours actif en arrière-plan.
- **Affichage** : un service (`skillfish-dp-hotswap`) s'occupe de la détection de l'écran, nécessaire parce que le HPD du DisplayPort est cassé.

## Sources

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
