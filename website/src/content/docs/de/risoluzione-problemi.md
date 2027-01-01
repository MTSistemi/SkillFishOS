---
title: Fehlersuche
description: Die häufigsten Schwierigkeiten mit der BC-250 und wie SkillFishOS sie umgeht.
group: Nachschlagen
order: 1
---

Viele „Probleme“ der BC-250 sind in Wahrheit bekannte Hardware-Macken, die SkillFishOS von selbst umgeht. Hier die häufigsten.

## Der Bildschirm bleibt schwarz / der Monitor wird nicht erkannt

Beim DisplayPort ist die **Hot-Plug-Erkennung (HPD) defekt**: die Platine merkt nicht, dass ein Bildschirm angeschlossen wurde. SkillFishOS löst das mit dem Dienst `skillfish-dp-hotswap`, der den Bildschirm überwacht und den Ausgang wieder einschaltet, wenn er zurückkommt.

Was zu prüfen ist:

- nimm einen **DisplayPort-Bildschirm** oder einen **passiven** DP→HDMI-Adapter;
- meide **aktive** DP→HDMI-Adapter: neben Erkennungsproblemen **zerstören sie den Ton** (siehe unten);
- wenn der Bildschirm gewechselt wurde, warte ein paar Sekunden: die Erkennung läuft von selbst, aber nicht sofort.

## Die Platine wacht aus dem Ruhezustand nicht auf

Der Ruhezustand ist **auf Hardware-Ebene kaputt**. Genau deshalb schaltet SkillFishOS ihn vollständig ab (siehe [Schreibtisch](/de/docs/desktop)). Wirkt die Platine nach einer Pause „tot“ und wurde an der Energieverwaltung gedreht, hilft nur noch ein **harter Neustart**. Schalte die Schlafzustände nicht wieder ein.

## Kein Ton über Bildschirm oder Fernseher

Ton über DisplayPort funktioniert, aber:

- **aktive DP→HDMI-Adapter** zerstören den Ton: nimm passive Adapter, einen echten DP-Bildschirm, eine **USB-Soundkarte** oder Ton über **Bluetooth**;
- um den Ton kümmert sich **PipeWire**: das Standardausgabegerät wird in den Toneinstellungen von KDE gewählt.

## Die Controller funktionieren nicht

- **DualShock-4**-Controller laufen über **Bluetooth** (mit Lagesensor). Zum Koppeln: *Share + PS* gedrückt halten, bis sie blinken, dann im Bluetooth-Fenster koppeln.
- Ein Controller **über USB** braucht ein **Datenkabel** (nicht nur ein Ladekabel): er wird als Xbox 360 erkannt.
- Nachbau-Controller vertragen sich manchmal schlecht mit den DS4 am selben Bluetooth-Adapter: dann nimm sie **über USB**.

## Die GPU wirkt langsam / die Temperaturen sind hoch

- Prüfe im [Tuner](/de/docs/control-center), ob **Governor** eingeschaltet ist (bei einer neuen Installation ist er aus) und die **40 CU** aktiv sind.
- Denk daran, dass die Kühlung knapp ist: ab 88 °C senkt der Governor den GPU-Takt. Für aussagekräftige Messungen lass die Platine zwischen den Durchläufen abkühlen (siehe [GPU](/de/docs/gpu-overclock)).
- Bei Spielen, die an der **CPU** hängen, bringt eine niedrigere Auflösung keine zusätzlichen Bilder.

## Die Platine ist komplett eingefroren

Die BC-250 kann **komplett einfrieren**, oft im Zusammenhang mit **zu beherztem Undervolting**: die Unruhe zeigt sich vor allem bei **geringer Last**, ein Einfrieren kann also sogar im Leerlauf zuschlagen. SkillFishOS geht das auf mehreren Wegen an:

- **Hardware-Wachhund** — der **SP5100-TCO**-Zeitgeber des Chipsatzes ist aktiv (`RuntimeWatchdogSec=2min`): steht das System vollständig, **startet sich die Platine innerhalb von zwei Minuten selbst neu**, ohne den Stecker zu ziehen.
- **Herzschlag der Platte** — `skillfish-heartbeat.service` schreibt alle zehn Sekunden auf die Platte: antwortet die Platte nicht mehr, während der Rest noch zu leben scheint, startet die Platine nach etwa drei Minuten neu.
- **Kernel-Panik** — `skillfish-panic.service` sorgt dafür, dass die Platine nach einem Kernel-Fehler neu startet, statt stehen zu bleiben.
- **Einfrier-Melder** — beim Start merkt ein Dienst, ob das vorherige Herunterfahren unsauber war (die Markierung für sauberes Beenden fehlt), und **schreibt** das nach `/var/log/skillfish-freeze.log`, mit einer Meldung auf dem Schreibtisch. Dieselbe Angabe steht auch auf der Seite **Status** im [Control Center](/de/docs/control-center).

Häufen sich die Aussetzer, senk im Tuner **den Deckel der Kurve** (etwa von Performance auf Balanced oder Cautious): der weniger beherzte Wert ist fast immer die Lösung. Jede Kurve wird mit **selbsttätiger Prüfung und Rücknahme** angewendet — ein Einfrieren mitten in der Probe lässt die Platine beim Neustart nie auf einer unruhigen Kurve stehen. Bleiben die Aussetzer selbst bei Cautious, verdächtige das **Netzteil**.

## Eine Aktualisierung hat etwas kaputt gemacht

Jede Paketoperation legt vorher und nachher einen Schnappschuss an. Die Schnappschüsse im Menü **GRUB → „SkillFishOS snapshots“** starten **schreibgeschützt**: gut zum Nachsehen und Herauskopieren von Dateien, nicht zum Weiterarbeiten. Um wirklich zurückzugehen, in einem Terminal oder einer Textkonsole (Strg+Alt+F3):

```
sudo /usr/local/bin/skillfish-rollback --list
sudo /usr/local/bin/skillfish-rollback <number>
sudo reboot
```

`<number>` ist der „pre“-Schnappschuss direkt vor der fehlerhaften Aktualisierung; `sudo /usr/local/bin/skillfish-rollback --undo` macht die Rückkehr rückgängig. Der persönliche Ordner bleibt unberührt. Läuft der Schreibtisch noch, erledigt Control Center → **Schnappschüsse** → **Hierhin zurückkehren** dasselbe. Siehe [Speicher und Schnappschüsse](/de/docs/storage-snapshot).

Startet das System gar nicht, nimm einen **Live-USB-Stick**: siehe [Ein System reparieren, das nicht startet](/de/docs/storage-snapshot).

## Eine Aktualisierung hat den Desktop entfernt

Im September 2026 baute Debian Qt und KDE neu, und **Discover** bot eine Aktualisierung an, die den ganzen KDE-Desktop entfernte. Seitdem verhindert SkillFishOS das, und der Hub hat Discover ersetzt. Aktualisiert immer über den **SkillFishOS Hub**.

Wenn es euch passiert ist, ist der Schnappschuss von vor dieser Aktualisierung der sauberste Weg zurück (siehe oben). **Ohne Schnappschüsse**, in einer Textkonsole (Strg+Alt+F3):

```
curl -fsSLo repair.sh https://skillfishos.com/repair.sh
sudo bash repair.sh
```

Das Skript findet, was diese Aktualisierung entfernt hat, zeigt den Plan und fragt, bevor es etwas ändert. Es entfernt nichts und rührt den persönlichen Ordner nicht an. Neu starten, wenn es *Done* schreibt.

## Die KI startet nicht oder liefert Unsinn

- Die KI läuft über Vulkan (nicht ROCm) und **sollte nicht zusammen mit Spielen** benutzt werden (dieselbe GPU, derselbe Speicher).
- Kommt verstümmelter Text heraus, lass den KV-Zwischenspeicher auf **q8_0**, dem Wert, den unser Motor benutzt (`q4_0` verstümmelt die Ausgabe auf RADV). Siehe [KI auf dem Gerät](/de/docs/ai-locale).

## Quellen

- [bc250.info](https://bc250.info) · [elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)
- [Arch Wiki — Gamepad](https://wiki.archlinux.org/title/Gamepad)
- [PipeWire — Fehlersuche](https://docs.pipewire.org/)
