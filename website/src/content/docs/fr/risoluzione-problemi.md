---
title: Dépannage
description: Les problèmes les plus courants de la BC-250 et comment SkillFishOS les prend en charge.
group: Référence
order: 1
---

Beaucoup des « problèmes » de la BC-250 sont en réalité des défauts matériels connus que SkillFishOS contourne tout seul. Voici les plus courants.

## L'écran reste noir, l'écran n'est pas détecté

Le **Hot-Plug Detect (HPD) du DisplayPort est cassé** : la carte ne détecte pas le branchement d'un écran. SkillFishOS s'en occupe avec le service `skillfish-dp-hotswap`, qui surveille l'écran et rallume la sortie quand il revient.

Ce qu'il faut vérifier :

- utilisez un **écran DisplayPort** ou un adaptateur DP→HDMI **passif** ;
- évitez les adaptateurs DP→HDMI **actifs** : en plus des soucis de détection, ils **cassent le son** (voir plus bas) ;
- si l'écran a changé, attendez quelques secondes : la détection est automatique mais pas immédiate.

## La carte ne se réveille pas de la veille

La mise en veille est **cassée au niveau matériel**. SkillFishOS la désactive complètement pour cette raison même (voir [Bureau](/fr/docs/desktop)). Si la carte paraît « morte » après un moment d'inactivité et que la gestion de l'énergie avait été modifiée, la seule sortie est une **réinitialisation physique**. Ne réactivez pas les états de veille.

## Pas de son depuis l'écran ou la télé

Le son par DisplayPort fonctionne, mais :

- les **adaptateurs DP→HDMI actifs** cassent le son : prenez des adaptateurs passifs, un écran DP natif, un **convertisseur audio USB** ou du son en **Bluetooth** ;
- la partie son repose sur **PipeWire** : la sortie par défaut se choisit dans les réglages audio de KDE.

## Les manettes ne marchent pas

- Les manettes **DualShock 4** passent en **Bluetooth** (avec le gyroscope). Pour appairer : maintenez *Share + PS* jusqu'au clignotement, puis appairez depuis l'interface Bluetooth.
- Une manette **en USB** doit être branchée avec un câble de **données** (pas seulement de charge) : elle est reconnue comme une Xbox 360.
- Les manettes clones partagent parfois mal l'adaptateur Bluetooth avec les DS4 : dans ce cas, utilisez-les **en USB**.

## Le GPU semble lent, les températures sont hautes

- Vérifiez dans le [Tuner](/fr/docs/control-center) que **Governor** est allumé (sur une nouvelle installation il est éteint) et que les **40 CU** sont actives.
- Rappelez-vous que le refroidissement est juste : le gouverneur baisse la fréquence du GPU à partir de 88 °C. Pour des mesures valables, laissez la carte refroidir entre les essais (voir [GPU](/fr/docs/gpu-overclock)).
- Pour les jeux **limités par le CPU**, baisser la définition ne fera pas monter les images par seconde.

## La carte s'est figée (blocage complet)

La BC-250 peut se **figer complètement**, souvent à cause d'un **undervolt trop agressif** : l'instabilité se manifeste surtout **à faible charge**, si bien qu'un blocage peut survenir même au repos. SkillFishOS s'y attaque de plusieurs façons :

- **Chien de garde matériel** — le compteur **SP5100 TCO** du chipset est actif (`RuntimeWatchdogSec=2min`) : si le système se bloque complètement, la carte **redémarre d'elle-même** en moins de deux minutes, sans avoir à couper le courant.
- **Battement de cœur du disque** — `skillfish-heartbeat.service` écrit sur le disque toutes les dix secondes : si le disque cesse de répondre alors que le reste semble encore vivant, la carte redémarre au bout d'environ trois minutes.
- **Panique du noyau** — `skillfish-panic.service` fait redémarrer la carte après une erreur du noyau au lieu de rester bloquée là.
- **Détecteur de blocage** — au démarrage un service remarque si l'arrêt précédent a été anormal (pas de marque d'arrêt propre) et l'**inscrit** dans `/var/log/skillfish-freeze.log`, avec une notification sur le bureau. La même information apparaît sur la page **État** du [Control Center](/fr/docs/control-center).

Si les blocages reviennent, **baissez le plafond de la courbe** (par exemple de Performance à Balanced ou Cautious) dans le Tuner : la valeur moins agressive est presque toujours la solution. Chaque courbe s'applique avec un **essai automatique et un retour en arrière** — un blocage en plein essai ne laisse jamais la carte sur une courbe instable au redémarrage. Si cela persiste même en Cautious, soupçonnez l'**alimentation**.

## Une mise à jour a cassé quelque chose

Chaque opération sur les paquets prend un instantané avant et après. Ceux du menu **GRUB → « SkillFishOS snapshots »** démarrent **en lecture seule** : utiles pour regarder et récupérer des fichiers, pas pour continuer à travailler. Pour revenir vraiment en arrière, depuis un terminal ou une console texte (Ctrl+Alt+F3) :

```
sudo /usr/local/bin/skillfish-rollback --list
sudo /usr/local/bin/skillfish-rollback <number>
sudo reboot
```

`<number>` est l'instantané « pre » pris juste avant la mauvaise mise à jour ; `sudo /usr/local/bin/skillfish-rollback --undo` annule le retour. Le dossier personnel n'est pas touché. Si le bureau fonctionne encore, Control Center → **Instantanés** → **Revenir à celui-ci** fait la même chose. Voir [Stockage et instantanés](/fr/docs/storage-snapshot).

Si le système ne démarre plus du tout, utilisez une **clé USB live** : voir [Réparer un système qui ne démarre pas](/fr/docs/storage-snapshot).

## Une mise à jour a supprimé le bureau

En septembre 2026, Debian reconstruisait Qt et KDE, et **Discover** a proposé une mise à jour qui supprimait tout le bureau KDE. Depuis, SkillFishOS l'empêche, et le Hub a remplacé Discover. Mettez toujours à jour depuis le **SkillFishOS Hub**.

Si cela vous est arrivé, l'instantané d'avant cette mise à jour est le retour le plus propre (voir plus haut). **Sans instantanés**, depuis une console texte (Ctrl+Alt+F3) :

```
curl -fsSLo repair.sh https://skillfishos.com/repair.sh
sudo bash repair.sh
```

Le script retrouve ce que cette mise à jour a supprimé, montre le plan et demande avant de changer quoi que ce soit. Il ne supprime rien et ne touche pas au dossier personnel. Redémarrez quand il affiche *Done*.

## L'IA ne démarre pas, ou sort n'importe quoi

- L'IA tourne sur Vulkan (pas ROCm) et **ne doit pas s'utiliser en même temps que les jeux** (même GPU, même mémoire).
- Si la sortie est abîmée, laissez le cache KV en **q8_0**, la valeur qu'utilise notre moteur (`q4_0` corrompt la sortie sur RADV). Voir [IA sur la machine](/fr/docs/ai-locale).

## Sources

- [bc250.info](https://bc250.info) · [elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)
- [Arch Wiki — Gamepad](https://wiki.archlinux.org/title/Gamepad)
- [PipeWire — dépannage](https://docs.pipewire.org/)
