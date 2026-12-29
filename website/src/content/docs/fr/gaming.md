---
title: Jeu et émulation
description: Steam, gamescope, EmuDeck, ES-DE, Heroic, Android et manettes.
group: Utilisation
order: 1
---

SkillFishOS est né pour jouer. Le nécessaire est configuré ; au premier démarrage, une fenêtre demande quels programmes vous voulez (Steam et Heroic sont déjà cochés), et vous ajoutez **vos** jeux et **vos** ROM.

## Notre Mesa (pilote Vulkan)

Sur une BC-250 avec le noyau SkillFishOS, notre build **Mesa/RADV** est déjà le pilote de toute la machine, lanceurs compris. Il ouvre les files de calcul que le pilote d'origine garde fermées sur ce GPU : mesuré **+4 % dans Cyberpunk 2077**, **+12 % avec FSR 4 activé**. La section **Jeux** du [Control Center](/fr/docs/control-center) l'éteint et le rallume. Sur un autre noyau ces files de calcul bloquent le GPU, et là l'interrupteur refuse de démarrer. Les programmes 32 bits restent sur le pilote de Debian.

## Steam et Proton

**Steam** (en [Flatpak](https://flatpak.org/)) est relié à **[gamescope](https://github.com/ValveSoftware/gamescope)** (le micro-compositeur de Valve), **[gamemode](https://github.com/FeralInteractive/gamemode)** et **[MangoHud](https://github.com/flightlessmango/MangoHud)**. Une **session console** dédiée (gamescope, façon Big Picture) se choisit à la connexion. Les jeux Windows passent par **Proton** : la section Jeux du Control Center liste les versions actuelles de **GE-Proton**, les installe pour Steam et Heroic et définit celle par défaut. Dans certains jeux Direct3D 12, les versions de 11-13 à 11-20 affichent des défauts sur cette carte : pour les 11-19 et 11-20, cliquez sur **Corriger Direct3D 12** et choisissez la copie qui se termine par `-SkillFish`.

## Les jeux hors Steam : Heroic

**[Heroic Games Launcher](https://heroicgameslauncher.com/)** gère les titres **Epic Games** et **GOG**, et les jeux Windows par **GE-Proton**. Avec **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** on installe à la main d'autres versions de Proton ou de Wine, en plus de celles que le Control Center installe déjà. Les jeux d'Heroic peuvent être ajoutés à Steam (avec leurs jaquettes).

## L'émulation : EmuDeck + ES-DE

**[EmuDeck](https://www.emudeck.com/)** installe et configure, en quelques clics, tout un ensemble d'émulateurs (en Flatpak) : **RetroArch, Dolphin, PCSX2, PPSSPP, melonDS, PrimeHack, Ryujinx, ScummVM** et d'autres. Vous le lancez depuis Control Center → **Émulateurs**, où l'on peut aussi installer des émulateurs un par un. L'interface est **[ES-DE](https://es-de.org/)** (EmulationStation Desktop Edition).

Sur SkillFishOS le dossier `~/Emulation` peut pointer vers un **NAS** du réseau (BIOS, ROM et sauvegardes partagés entre plusieurs machines).

> **Attention :** ES-DE réécrit son fichier de réglages en quittant : modifiez-le pendant que le programme est **fermé**.
>
> **Attention :** pour **Ryujinx**, le micrologiciel et les clés doivent être importés par l'utilisateur : le micrologiciel attend chaque NCA sous forme de dossier. **Les jeux, les ROM, les BIOS et les clés ne sont pas fournis** avec le système — c'est un choix légal assumé : SkillFishOS fournit les outils, vous fournissez le contenu.

## Android et le reste

- **[Waydroid](https://waydro.id/)** pour les applications et les jeux Android : pas préinstallé, mais notre noyau a le pilote binder qu'il lui faut ;
- **[Sober](https://sober.vinegarhq.org/)** comme lecteur Roblox — pas préinstallé, prenez-le dans la logithèque avec `flatpak install flathub org.vinegarhq.Sober`. C'est une application de 18 Mo qui traîne derrière elle 1,1 Go d'environnement GNOME : la garder hors de l'image, c'est ce qui garde l'ISO petite.

> À noter : l'IA locale et Android ne s'utilisent pas en même temps que les jeux lourds, puisqu'ils se partagent le même GPU et la même mémoire.

## Les manettes

La configuration conseillée, celle que nous avons essayée :

- **2 DualShock 4 en Bluetooth** — avec le gyroscope (utile pour le *motion* dans des jeux comme Mario Kart), reliées à l'adaptateur Realtek intégré ;
- **une manette en USB** — avec un câble de **données** elle apparaît comme une Xbox 360 (pilote `xpad`, XInput), sans gyroscope.

Les pilotes `xpad`, `hid_playstation` et `hid_nintendo` sont dans le noyau. Pour réappairer une DS4 : maintenez *Share + PS* jusqu'au clignotement, puis appairez depuis l'interface Bluetooth.

## La génération d'images

**FreeFG** ajoute des images entre celles que dessine le jeu. Depuis Control Center → **Jeux** → **Génération d'images** : *Télécharger FreeFG*, choisissez le jeu, *Installer dans le jeu*. Il rend l'image plus fluide, pas le jeu plus réactif : utilisez-le quand le jeu tourne déjà à 40 images ou plus.

## Le rehaussement de définition

Notre Mesa apporte **FSR 4** via **[OptiScaler](https://github.com/optiscaler/OptiScaler)** sur le chemin DLSS du jeu : GE-Proton 11 télécharge OptiScaler tout seul quand il trouve `PROTON_USE_OPTISCALER=1`, le jeu doit être réglé sur DLSS, et la bibliothèque FSR 4 d'AMD (`amdxcffx64.dll`, prise dans le pilote Windows d'AMD) doit être placée à côté du jeu. Les solutions de rechange restent le rehaussement de **gamescope** (FSR1/NIS) et XeSS, là où un jeu l'a d'origine. Pour les titres *limités par le CPU* (par exemple *Black Myth: Wukong*), baisser la définition ou la fréquence du GPU n'y changera rien — voir [GPU et overclock](/fr/docs/gpu-overclock).

## Sources

- [Steam](https://store.steampowered.com/) · [gamescope](https://github.com/ValveSoftware/gamescope) · [gamemode](https://github.com/FeralInteractive/gamemode) · [MangoHud](https://github.com/flightlessmango/MangoHud)
- [Heroic](https://heroicgameslauncher.com/) · [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt) · [Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)
- [EmuDeck](https://www.emudeck.com/) · [ES-DE](https://es-de.org/) · [RetroArch](https://www.retroarch.com/)
- [Waydroid](https://waydro.id/) · [Sober](https://sober.vinegarhq.org/)
