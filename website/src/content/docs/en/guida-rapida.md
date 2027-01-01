---
title: Quick start
description: Your first 10 minutes with SkillFishOS — from first boot to first game.
group: Introduction
order: 3
---

You've installed SkillFishOS (see [Installation](/en/docs/installazione)) and you're at first boot. This page is a **quick checklist** to get going right away.

## In one line

> Power on → choose your programs → turn on the GPU governor → connect a controller → add your games → play. No terminal.

## 1. First boot

On first boot you get a **KDE Plasma 6** desktop with a steampunk theme, our kernel, our graphics driver, all 40 Compute Units and the snapshots **already active**. Top-right, the **HUD** shows CPU, GPU, temperatures, RAM, fan and connected Bluetooth devices in real time.

A window asks **which programs you want**: Steam, Heroic, a browser and a few others. The usual ones are already ticked: check the list and confirm. They are downloaded from the internet, so connect to the network first (next step).

## 2. Connect to the network

Ethernet is managed by NetworkManager and ready to go. For Wi-Fi/Bluetooth use the network icon in the panel. A connection is needed for Steam, updates and the local AI.

## 3. Connect a controller

| Controller | How |
|---|---|
| **DualShock 4** | Bluetooth: hold **Share + PS** until it flashes, then pair from the Bluetooth icon. It has the **gyro**. |
| **Generic controller** | Over **USB** with a **data** cable (not charge-only): seen as an Xbox 360 pad. |

Details and troubleshooting → [Gaming](/en/docs/gaming) and [Troubleshooting](/en/docs/risoluzione-problemi).

## 4. Add your games

- **Steam** and **Epic / GOG** (through [Heroic](/en/docs/gaming)) are among the programs of the first-start window. Sign in and install your games: Windows titles run via **Proton**.
- **Emulation** → open Control Center → **Emulators**, start **EmuDeck**, pick your emulators, then play from the **ES-DE** frontend. ROMs, BIOS and keys are added by you (see the legal note in [Gaming](/en/docs/gaming)).

## 5. Turn on the GPU governor

On a new installation the GPU runs at the clock of the driver, which is safe on any board and slower than it can be. Open the **[Tuner](/en/docs/control-center)** in the Control Center and turn on **Governor**: it uses our curve, with a 2100 MHz ceiling. If your cooling is modest pick a lower preset:

**Cautious → Balanced → Performance**

When you change the curve, the Tuner **tests it on your own BC-250** for 25 seconds and automatically **rolls back** if the card can't handle it (see [GPU & overclock](/en/docs/gpu-overclock)). In the same page, **Cores** → **Unlock the 8 cores** brings the CPU from 6 to 8 cores.

## 6. (Optional) Turn on local AI

When you want an offline AI assistant, open Control Center → **AI** and press **Install**: it downloads [Unsloth Studio](/en/docs/ai-locale). Remember: AI and heavy games should **not** be used together (same GPU and memory). With the engine off, the GPU goes back fully to gaming.

## Things to know right away

- **Do not re-enable suspend**: on the BC-250 it's broken and the board won't wake up (see [Desktop](/en/docs/desktop)).
- Use a **DisplayPort monitor** or a **passive** adapter; **active** DP→HDMI adapters break audio.
- You have a **safety net**: a Btrfs snapshot is taken before and after every update; if things go wrong, open Control Center → **Snapshots** and press **Go back to this one** (see [Storage & snapshots](/en/docs/storage-snapshot)).

## What next?

- Want to understand **what** you're using? → [BC-250 hardware](/en/docs/hardware-bc250)
- Want the real performance **numbers**? → [Performance & benchmarks](/en/docs/prestazioni)
- Have a quick **question**? → [FAQ](/en/docs/faq)
- A **term** you don't know? → [Glossary](/en/docs/glossario)
