---
title: Granie i emulacja
description: Steam, gamescope, EmuDeck, ES-DE, Heroic, Android i kontrolery.
group: Używanie
order: 1
---

SkillFishOS powstał do grania. Zestaw do gier jest skonfigurowany; przy pierwszym uruchomieniu okno pyta, które programy chcesz (Steam i Heroic są już zaznaczone), a ty dokładasz **swoje** gry i **swoje** ROM-y.

## Nasza Mesa (sterownik Vulkan)

Na BC-250 z jądrem SkillFishOS nasza kompilacja **Mesa/RADV** jest już sterownikiem całej maszyny, razem z launcherami. Otwiera kolejki compute trzymane zamknięte przez sterownik fabryczny na tej grafice: zmierzone **+4% w Cyberpunk 2077**, **+12% z włączonym FSR 4**. Sekcja **Gry** w [Control Center](/pl/docs/control-center) wyłącza ją i włącza. Na innym jądrze te kolejki compute wieszają grafikę, a przełącznik odmawia tam startu. Programy 32-bitowe zostają na sterowniku Debiana.

## Steam i Proton

**Steam** (przez [Flatpaka](https://flatpak.org/)) jest zintegrowany z **[gamescope](https://github.com/ValveSoftware/gamescope)** (mikrokompozytorem Valve), **[gamemode](https://github.com/FeralInteractive/gamemode)** i **[MangoHud](https://github.com/flightlessmango/MangoHud)**. Przy logowaniu można wybrać osobną **sesję konsolową** (gamescope, w stylu Big Picture). Gry z Windowsa działają przez **Protona**: sekcja Gry w Control Center pokazuje aktualne wydania **GE-Proton**, instaluje je dla Steama i Heroica i ustawia domyślne. W niektórych grach Direct3D 12 wersje od 11-13 do 11-20 powodują na tej płycie zakłócenia obrazu: dla 11-19 i 11-20 naciśnij **Napraw Direct3D 12** i wybierz kopię z końcówką `-SkillFish`.

## Gry spoza Steama: Heroic

**[Heroic Games Launcher](https://heroicgameslauncher.com/)** obsługuje tytuły z **Epic Games** i **GOG**, a gry windowsowe przez **GE-Proton**. Przy pomocy **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** ręcznie zainstalujesz inne wersje Protona i Wine, poza tymi, które instaluje już Control Center. Gry z Heroica można dodać do Steama (razem z okładkami).

## Emulacja: EmuDeck + ES-DE

**[EmuDeck](https://www.emudeck.com/)** w kilku kliknięciach instaluje i konfiguruje komplet emulatorów (jako Flatpaki): **RetroArch, Dolphin, PCSX2, PPSSPP, melonDS, PrimeHack, Ryujinx, ScummVM** i inne. Uruchamiasz go z Control Center → **Emulatory**, gdzie można też instalować pojedyncze emulatory. Nakładką jest **[ES-DE](https://es-de.org/)** (EmulationStation Desktop Edition).

W SkillFishOS katalog `~/Emulation` może wskazywać na sieciowy **NAS** (BIOS-y, ROM-y i zapisy wspólne dla kilku maszyn).

> **Uwaga:** ES-DE nadpisuje swój plik ustawień przy wyjściu: edytuj je, gdy program jest **zamknięty**.
>
> **Uwaga:** W przypadku **Ryujinksa** firmware i klucze musi zaimportować użytkownik: firmware oczekuje każdego NCA jako katalogu. **Gry, ROM-y, BIOS-y i klucze nie są dołączone** do systemu — to świadomy wybór prawny: SkillFishOS daje narzędzia, treść dostarczasz ty.

## Android i reszta

- **[Waydroid](https://waydro.id/)** do aplikacji i gier z Androida: nie jest zainstalowany z góry, ale nasze jądro ma potrzebny mu sterownik binder;
- **[Sober](https://sober.vinegarhq.org/)** jako odtwarzacz Robloxa — nie jest preinstalowany, weź go ze sklepu poleceniem `flatpak install flathub org.vinegarhq.Sober`. To aplikacja na 18 MB, która ciągnie za sobą 1,1 GB środowiska GNOME: trzymanie jej poza obrazem to właśnie to, co utrzymuje ISO w rozsądnym rozmiarze.

> Uwaga: lokalnej AI i Androida nie należy używać razem z wymagającymi grami, bo dzielą tę samą grafikę i pamięć.

## Kontrolery

Zalecana i sprawdzona konfiguracja:

- **2× DualShock 4 przez Bluetooth** — z żyroskopem (przydaje się do sterowania *ruchem* w grach pokroju Mario Kart), podłączone do wbudowanego układu Realtek;
- **pad przez USB** — kabel **do danych** sprawia, że widziany jest jako Xbox 360 (sterownik `xpad`, XInput), bez żyroskopu.

Sterowniki `xpad`, `hid_playstation` i `hid_nintendo` są wbudowane w jądro. Żeby sparować DS4 na nowo: przytrzymaj *Share + PS*, aż zacznie migać, potem sparuj z okna Bluetootha.

## Generowanie klatek

**FreeFG** dodaje klatki między tymi, które rysuje gra. Z Control Center → **Gry** → **Generowanie klatek**: *Pobierz FreeFG*, wybierz grę, *Zainstaluj w grze*. Obraz staje się płynniejszy, ale gra nie reaguje szybciej: używaj, gdy gra już działa w 40 klatkach lub więcej.

## Skalowanie obrazu

Nasza Mesa niesie **FSR 4** przez **[OptiScaler](https://github.com/optiscaler/OptiScaler)** na ścieżce DLSS gry: GE-Proton 11 pobiera OptiScaler sam, gdy znajdzie `PROTON_USE_OPTISCALER=1`, grę trzeba ustawić na DLSS, a bibliotekę FSR 4 od AMD (`amdxcffx64.dll`, wzięta ze sterownika Windows od AMD) trzeba dołożyć obok gry. Zamiennikami są skalowanie w **gamescope** (FSR1/NIS) oraz XeSS, tam gdzie gra ma je wbudowane. W tytułach *ograniczonych procesorem* (np. *Black Myth: Wukong*) obniżanie rozdzielczości ani taktowania grafiki nic nie da — zobacz [GPU i podkręcanie](/pl/docs/gpu-overclock).

## Źródła

- [Steam](https://store.steampowered.com/) · [gamescope](https://github.com/ValveSoftware/gamescope) · [gamemode](https://github.com/FeralInteractive/gamemode) · [MangoHud](https://github.com/flightlessmango/MangoHud)
- [Heroic](https://heroicgameslauncher.com/) · [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt) · [Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)
- [EmuDeck](https://www.emudeck.com/) · [ES-DE](https://es-de.org/) · [RetroArch](https://www.retroarch.com/)
- [Waydroid](https://waydro.id/) · [Sober](https://sober.vinegarhq.org/)
