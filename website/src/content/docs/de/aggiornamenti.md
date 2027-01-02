---
title: Aktualisierungen und Paketquelle
description: Wie sich SkillFishOS sicher aktualisiert, ohne von einer Aktualisierung zerlegt zu werden.
group: Benutzung
order: 4
---

SkillFishOS baut auf **Debian 13** (*stable*) auf, mit dessen Sicherheitsaktualisierungen und, für Grafik und Ton, den neueren Paketen aus den *Backports*. Die Abbilder bis 26.06.5 beruhten auf Debian sid, dem Entwicklungszweig: Die Seite **Status** im Control Center zeigt, auf welcher Basis du bist, und bietet den Umstieg an. Auf ungewöhnlicher Hardware wie der BC-250 kann eine schlechte Aktualisierung (von Mesa, der Firmware oder des Kernels) das System trotzdem zerlegen. SkillFishOS begegnet dem mit zwei Mitteln.

## 1. Eigene Bestandteile aus einer eigenen Paketquelle

Die heikelsten Teile bauen und verteilen **wir selbst**, aus einer **eigenen, signierten APT-Paketquelle**:

- den optimierten **[Kernel](/de/docs/kernel)** (Abbild und Header);
- den **V/F-Governor** und die Werkzeuge zur Übertaktung;
- die **eigenen Anwendungen** [Control Center](/de/docs/control-center);
- die **Steampunk-Gestaltung** und das **Erscheinungsbild**;
- die Systemkonfiguration.

Einen Bestandteil aus der eigenen Paketquelle auszuliefern heißt, dass wir ihn **vorher prüfen** können, auf der echten Hardware, und ihn **nur dann aktualisieren, wenn es etwas bringt** — nicht immer dann, wenn sich flussaufwärts etwas ändert.

## 2. Die empfindlichen Teile bewegen sich nicht von selbst

Einige Pakete, die von Debian kommen, sind auf dieser Hardware heikel. Jedes wird auf seine eigene Weise geschützt:

- **der Kernel**: unserer wird festgehalten (`apt-mark hold`) und ändert sich nur, wenn wir einen neuen veröffentlichen (siehe [Kernel](/de/docs/kernel));
- **Mesa / Vulkan-Treiber (RADV)**: unserer liegt in einem eigenen Ordner, `/opt/skillfish-gfx1013`, eine Aktualisierung der Debian-Mesa ersetzt ihn also nicht;
- **KDE Plasma**: eine Aktualisierung, die den Schreibtisch entfernen würde, wird abgelehnt;
- **Discover**: es bleibt draußen (**APT-Pinning**, Priorität -1), weil es genau diese Art von Aktualisierung angeboten hat. Der Hub hat seinen Platz übernommen.

Alles andere kommt weiterhin wie gewohnt von Debian.

## Wie man aktualisiert

Öffne den **SkillFishOS Hub** und drücke **Alles aktualisieren**: er kümmert sich an einer Stelle um **APT, Flatpak, Snap und die Firmware**. Aus dem Terminal, wie bei jedem Debian-System:

```bash
sudo apt update && sudo apt full-upgrade
```

Dank der Haken von [Snapper](/de/docs/storage-snapshot) entsteht **vor und nach** jeder Aktualisierung ein Btrfs-Schnappschuss. Geht etwas schief, öffne Control Center → **Schnappschüsse**, wähle den von vor der Aktualisierung und drücke **Hierhin zurückkehren**.

> Kurz gesagt: **wir** liefern einen geprüften Kernel, Treiber, Anwendungen und Gestaltung; **Debian** liefert die übrige aktuelle Software; die empfindlichen Teile werden einzeln geschützt; **Btrfs** ist das Sicherheitsnetz.

## Die offizielle Paketquelle

Die APT-Paketquelle von SkillFishOS ist **in Betrieb**, mit GPG signiert und auf **GitHub Pages** untergebracht (Suite `aetherium`):

```bash
# 1. den Signaturschlüssel holen
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. die Paketquelle eintragen
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. den Kernel über apt installieren oder aktualisieren
sudo apt update && sudo apt install skillfishos-kernel
```

Neuere SkillFishOS-Abbilder bringen sie **fertig eingerichtet** mit; sonst richten die Befehle oben alles ein. Der [Kernel](/de/docs/kernel) (Abbild von 152 MB) wird als *release asset* auf GitHub veröffentlicht: das winzige Paket `skillfishos-kernel` lädt und installiert ihn von selbst, die Aktualisierung läuft also weiterhin über `apt`. Verwaltet wird die Paketquelle mit **[reprepro](https://salsa.debian.org/debian/reprepro)**, und der Client prüft die Signatur über den eigenen *keyring*.

## Quellen

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [APT-Pinning — Debian-Handbuch](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — Verwaltung der APT-Paketquelle
- [Snapper](http://snapper.io/) — Schnappschüsse vor und nach APT
