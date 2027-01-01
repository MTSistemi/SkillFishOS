---
title: Instalacja
description: Jak wypalić obraz ISO, uruchomić instalator i dokończyć konfigurację.
group: Instalacja
order: 1
---

SkillFishOS instaluje się z **obrazu live ISO**, który zawiera graficzny instalator [Calamares](https://calamares.io/). Cały proces przechodzi się myszą, terminal nie jest potrzebny.

> Obraz **26.06.5 «Aetherium»** jest dostępny — pobierz go ze strony [Pobieranie](/pl/download). Startuje po **angielsku**, żeby był uniwersalny, a język i układ klawiatury wybierasz podczas instalacji.

## Czego potrzebujesz

- płyty **AMD BC-250** (zobacz [sprzęt](/pl/docs/hardware-bc250));
- dysku **SSD/NVMe** do instalacji;
- monitora podłączonego przez **DisplayPort** (*pasywna* przejściówka DP→HDMI może działać, ale przeczytaj uwagi o obrazie i dźwięku w [Rozwiązywaniu problemów](/pl/docs/risoluzione-problemi));
- **pendrive'a o pojemności co najmniej 8 GB** na instalator;
- klawiatury i myszy na czas instalacji.

## 1. Wypal obraz na pendrive

Pobierz ISO ze strony [Pobieranie](/pl/download) i wypal je na pendrive jednym z narzędzi:

- **[balenaEtcher](https://etcher.balena.io/)** (Windows/macOS/Linux, graficzny, zalecany);
- **[Ventoy](https://www.ventoy.net/)** (pozwala trzymać kilka obrazów ISO na jednym pendrivie);
- z terminala Linuksa poleceniem `dd`:

```bash
sudo dd if=SkillFishOS_amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

> Zamień `/dev/sdX` na właściwe urządzenie twojego pendrive'a. **Uwaga**: `dd` pisze bez pytania i kasuje wszystko na urządzeniu docelowym.

## 2. Uruchom BC-250 z pendrive'a

Włóż pendrive, włącz płytę i wejdź do menu startowego / UEFI, żeby wybrać USB jako urządzenie startowe. Uruchomi się środowisko **live** SkillFishOS (KDE Plasma): możesz obejrzeć system, zanim go zainstalujesz.

## 3. Zainstaluj przez Calamares

Z pulpitu live uruchom instalator (ikona *Install SkillFishOS*). Calamares prowadzi krok po kroku:

1. **Język i strefa czasowa.**
2. **Klawiatura.**
3. **Podział dysku.** SkillFishOS używa **Btrfs** z osobnymi podwoluminami: `@` (system), `@home` (twoje dane), `@cache` i `@log` (trzymane poza migawkami), `@games` (biblioteka gier). Dzięki temu można *cofnąć* system, nie ruszając swoich plików. Układ dopełnia mała partycja **EFI**, a wymiana jest **plikiem**, nie partycją. Większości osób wystarczy instalacja automatyczna („Wymaż dysk”).
4. **Użytkownik.** Utwórz swoje konto (trafi do właściwych grup: granie, dźwięk, render itd.).
5. **Podsumowanie i instalacja.**

Po zakończeniu instalacji uruchom ponownie i wyjmij pendrive.

## 4. Pierwsze uruchomienie

Przy pierwszym uruchomieniu jądro, sterownik graficzny, motyw i migawki są gotowe, a okno pyta, które programy chcesz. Regulator GPU i podkręcanie CPU są **wyłączone**, dopóki nie włączysz ich w [Tunerze](/pl/docs/control-center): [Szybki start](/pl/docs/guida-rapida) prowadzi przez to krok po kroku.

Stąd możesz:

- sparować swoje [kontrolery](/pl/docs/gaming) (DualShock 4 przez Bluetooth albo pada przez USB);
- dodać swoje gry do [Steama/EmuDeck](/pl/docs/gaming);
- zainstalować silnik [lokalnej AI](/pl/docs/ai-locale), kiedy będzie potrzebny;
- dostroić sprzęt [Tunerem](/pl/docs/control-center), jeśli chcesz.

## Układ dysku

| Partycja | System plików | Zawartość |
|---|---|---|
| `nvme0n1p1` | FAT32 (EFI) | program rozruchowy GRUB |
| `nvme0n1p2` | **Btrfs** | `@` (system) · `@home` (dane) · `@cache` · `@log` · `@games` · `@swap` |

Nie ma partycji wymiany: wymiana to **plik** w podwoluminie `@swap`. Na Btrfs zmienia się jego rozmiar bez ruszania tablicy partycji, a sam plik zostaje poza migawkami.

## Źródła

- [Calamares](https://calamares.io/) — uniwersalny instalator
- [balenaEtcher](https://etcher.balena.io/) · [Ventoy](https://www.ventoy.net/)
- [Wiki Btrfs](https://btrfs.readthedocs.io/) — podwoluminy i migawki
