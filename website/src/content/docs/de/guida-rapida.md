---
title: Schnellstart
description: Deine ersten 10 Minuten mit SkillFishOS — vom ersten Start bis zum ersten Spiel.
group: Einführung
order: 3
---

Du hast SkillFishOS installiert (siehe [Installation](/de/docs/installazione)) und stehst vor dem ersten Start. Diese Seite ist eine **kurze Liste**, um sofort loszulegen.

## In einer Zeile

> Einschalten → Programme wählen → GPU-Governor einschalten → Controller verbinden → eigene Spiele hinzufügen → spielen. Kein Terminal.

## 1. Erster Start

Beim ersten Start bekommst du einen **KDE-Plasma-6**-Schreibtisch in Steampunk-Gestaltung, unseren Kernel, unseren Grafiktreiber, alle 40 Recheneinheiten und die Schnappschüsse — **bereits aktiv**. Oben rechts zeigt das **HUD** in Echtzeit CPU, GPU, Temperaturen, Arbeitsspeicher, Lüfter und verbundene Bluetooth-Geräte.

Ein Fenster fragt, **welche Programme du willst**: Steam, Heroic, einen Browser und ein paar andere. Die üblichen sind schon angehakt: prüfe die Liste und bestätige. Sie werden aus dem Internet heruntergeladen, verbinde dich also zuerst mit dem Netz (nächster Schritt).

## 2. Mit dem Netzwerk verbinden

Das Kabelnetz übernimmt der NetworkManager, und es ist sofort bereit. Für WLAN und Bluetooth nimm das Netzwerksymbol in der Leiste. Eine Verbindung wird für Steam, Aktualisierungen und die lokale KI gebraucht.

## 3. Einen Controller verbinden

| Controller | Wie |
|---|---|
| **DualShock 4** | Über Bluetooth: **Share + PS** gedrückt halten, bis er blinkt, dann über das Bluetooth-Symbol koppeln. Er hat einen **Lagesensor**. |
| **Beliebiger Controller** | Über **USB** mit einem **Datenkabel** (nicht nur zum Laden): wird als Xbox-360-Controller erkannt. |

Einzelheiten und Fehlersuche → [Spiele](/de/docs/gaming) und [Fehlersuche](/de/docs/risoluzione-problemi).

## 4. Eigene Spiele hinzufügen

- **Steam** und **Epic / GOG** (über [Heroic](/de/docs/gaming)) gehören zu den Programmen des Fensters beim ersten Start. Melde dich an und installiere deine Spiele: Windows-Titel laufen über **Proton**.
- **Emulation** → öffne Control Center → **Emulatoren**, starte **EmuDeck**, wähle deine Emulatoren und spiele dann über die Oberfläche **ES-DE**. ROMs, BIOS-Dateien und Schlüssel bringst du selbst mit (siehe den rechtlichen Hinweis unter [Spiele](/de/docs/gaming)).

## 5. Den GPU-Governor einschalten

Bei einer neuen Installation läuft die GPU mit dem Takt des Treibers, der auf jeder Platine sicher und langsamer als möglich ist. Öffne den **[Tuner](/de/docs/control-center)** im Control Center und schalte **Governor** ein: er benutzt unsere Kurve mit einem Deckel bei 2100 MHz. Ist deine Kühlung bescheiden, wähle eine niedrigere Vorgabe:

**Cautious → Balanced → Performance**

Wenn du die Kurve änderst, **prüft sie der Tuner auf deiner eigenen BC-250** 25 Sekunden lang und **nimmt sie von selbst zurück**, wenn die Platine es nicht mitmacht (siehe [GPU und Übertaktung](/de/docs/gpu-overclock)). Auf derselben Seite bringt **Kerne** → **Die 8 Kerne freischalten** die CPU von 6 auf 8 Kerne.

## 6. (Freiwillig) Die lokale KI einschalten

Wenn du einen Assistenten brauchst, der ohne Internet läuft, öffne Control Center → **AI** und drücke **Installieren**: das lädt [Unsloth Studio](/de/docs/ai-locale) herunter. Denk daran: KI und anspruchsvolle Spiele vertragen sich **nicht** gleichzeitig (dieselbe GPU, derselbe Speicher). Ist der Motor aus, gehört die GPU wieder ganz den Spielen.

## Was du gleich wissen solltest

- **Schalte den Ruhezustand nicht wieder ein**: auf der BC-250 ist er kaputt, und die Platine wacht nicht mehr auf (siehe [Schreibtisch](/de/docs/desktop)).
- Nimm einen Bildschirm mit **DisplayPort** oder einen **passiven** Adapter; **aktive** DP→HDMI-Adapter zerstören den Ton.
- Du hast ein **Sicherheitsnetz**: vor und nach jeder Aktualisierung wird ein Btrfs-Schnappschuss angelegt; geht etwas schief, öffne Control Center → **Schnappschüsse** und drücke **Hierhin zurückkehren** (siehe [Speicher und Schnappschüsse](/de/docs/storage-snapshot)).

## Wie geht es weiter?

- Du willst verstehen, **was** du da benutzt? → [BC-250-Hardware](/de/docs/hardware-bc250)
- Du willst die echten **Zahlen** zur Leistung? → [Leistung und Messungen](/de/docs/prestazioni)
- Du hast eine kurze **Frage**? → [Häufige Fragen](/de/docs/faq)
- Ein **Begriff**, den du nicht kennst? → [Glossar](/de/docs/glossario)
