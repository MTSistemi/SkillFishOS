---
title: Mises à jour et dépôt
description: Comment SkillFishOS se met à jour sans se faire casser par une mise à jour.
group: Utilisation
order: 4
---

SkillFishOS repose sur **Debian 13** (*stable*), avec ses mises à jour de sécurité et, pour le graphisme et le son, les paquets plus récents de ses *backports*. Les images jusqu'à la 26.06.5 étaient construites sur Debian sid, la branche de développement : la page **État** du Control Center indique sur quelle base vous êtes et propose le passage. Sur un matériel aussi particulier que la BC-250, une mauvaise mise à jour (de Mesa, du micrologiciel ou du noyau) peut tout de même casser le système. SkillFishOS répond à cela avec deux outils.

## 1. Nos propres composants, depuis un dépôt dédié

Les parties les plus délicates sont construites et distribuées par **nous**, depuis **notre propre dépôt APT signé** :

- le **[noyau](/fr/docs/kernel)** optimisé (image et en-têtes) ;
- le **gouverneur V/F** et les outils d'overclock ;
- les **applications natives** [Control Center](/fr/docs/control-center) ;
- le **thème steampunk** et l'identité visuelle ;
- la configuration du système.

Publier un composant depuis notre dépôt veut dire que nous pouvons l'**essayer d'abord** sur le vrai matériel et ne le mettre à jour **que lorsqu'il apporte quelque chose** — pas chaque fois qu'il change en amont.

## 2. Les parties fragiles ne bougent pas toutes seules

Certains paquets qui viennent de Debian sont délicats sur ce matériel. Chacun est protégé à sa manière :

- **le noyau** : le nôtre est retenu (`apt-mark hold`) et ne change que lorsque nous en publions un nouveau (voir [noyau](/fr/docs/kernel)) ;
- **Mesa et les pilotes Vulkan (RADV)** : le nôtre vit dans un dossier à part, `/opt/skillfish-gfx1013`, si bien qu'une mise à jour de la Mesa de Debian ne le remplace pas ;
- **KDE Plasma** : une mise à jour qui retirerait le bureau est refusée ;
- **Discover** : il reste à l'écart (**épinglage APT**, priorité -1), parce qu'il proposait exactement ce genre de mise à jour. Le Hub a pris sa place.

Tout le reste continue d'arriver de Debian comme d'habitude.

## Comment mettre à jour

Ouvrez le **SkillFishOS Hub** et cliquez sur **Tout mettre à jour** : il s'occupe au même endroit d'**APT, Flatpak, Snap et du micrologiciel**. Depuis un terminal, comme sur n'importe quel système Debian :

```bash
sudo apt update && sudo apt full-upgrade
```

Grâce aux accrochages de [Snapper](/fr/docs/storage-snapshot), un instantané Btrfs est créé **avant et après** chaque mise à jour. Si quelque chose tourne mal, ouvrez Control Center → **Instantanés**, choisissez celui d'avant la mise à jour et cliquez sur **Revenir à celui-ci**.

> En résumé : **nous** vous donnons un noyau, un pilote, des applications et des thèmes essayés ; **Debian** vous donne le reste des logiciels à jour ; les parties fragiles sont protégées une par une ; **Btrfs** est le filet.

## Le dépôt officiel

Le dépôt APT de SkillFishOS est **en ligne**, signé en GPG et hébergé sur **GitHub Pages** (suite `aetherium`) :

```bash
# 1. importer la clé de signature
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. ajouter le dépôt
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. installer ou mettre à jour le noyau par apt
sudo apt update && sudo apt install skillfishos-kernel
```

Les versions récentes de SkillFishOS l'apportent **déjà configuré** ; sinon les commandes ci-dessus le mettent en place. Le [noyau](/fr/docs/kernel)
(une image de 152 Mo) est publié comme *release asset* sur GitHub : le tout petit paquet
`skillfishos-kernel` le télécharge et l'installe tout seul, si bien que la mise à jour passe
quand même par `apt`. Le dépôt est géré avec **[reprepro](https://salsa.debian.org/debian/reprepro)**
et le client vérifie la signature grâce au *trousseau* dédié.

## Sources

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [L'épinglage APT — manuel Debian](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — gestion du dépôt APT
- [Snapper](http://snapper.io/) — instantanés avant et après APT
