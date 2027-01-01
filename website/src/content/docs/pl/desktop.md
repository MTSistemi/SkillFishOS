---
title: Pulpit, motyw i dostęp zdalny
description: KDE Plasma 6, motyw steampunk, systemowy HUD, blokada wstrzymywania i dostęp zdalny.
group: System
order: 4
---

SkillFishOS używa **[KDE Plasma 6](https://kde.org/plasma-desktop/)** jako środowiska pulpitu, ubranego w spójny motyw steampunk i zestaw poprawek pisanych pod BC-250.

## Sesje

Ekran logowania (**SDDM**) pyta o hasło, chyba że podczas instalacji wybrałeś automatyczne logowanie. Dostępnych jest kilka sesji:

- **KDE Plasma X11** — *domyślna*;
- **KDE Plasma Wayland** — do wyboru;
- **SkillFishOS Console (Big Picture)** — sesja [gamescope](https://github.com/ValveSoftware/gamescope) zrobiona pod kanapę (zobacz [Granie](/pl/docs/gaming)).

## **Uwaga:** blokada wstrzymywania (krytyczna)

BC-250 ma **zepsute wstrzymywanie ACPI**: jeśli zaśnie, **nie obudzi się** i będzie wymagać resetu (zobacz [sprzęt](/pl/docs/hardware-bc250)). Dlatego SkillFishOS wyłącza uśpienie systemu przy każdym starcie, tylko na BC-250:

```bash
systemctl status skillfish-no-sleep.service
```

Plasma przestaje wtedy proponować *Uśpij* i nie usypia bezczynnego pulpitu. To środek **obowiązkowy**: wstrzymana maszyna jest też nieosiągalna zdalnie. Na zwykłym pececie uśpienie działa jak zwykle.

## Motyw „SkillFish Steampunk”

Wygląd to zestrojona paleta mosiądzu i miedzi (kolor wiodący **`#d8a849`**, ciemne powierzchnie), spójna **od uruchomienia po pulpit**: motyw GRUB-a, ekran powitalny Plymouth, ekran logowania SDDM, tapeta z rybim motywem. Pakiet motywu zawiera:

- **ikony** (`SkillFishSteampunk`, z `breeze-dark` jako zapasowym zestawem) i własne **kursory**;
- styl **Kvantum** dla aplikacji Qt oraz **zestaw kolorów** KDE;
- **motyw plazmy**, motyw **Konsole**, przyciski okien i globalny **wygląd** (`org.skillfish.steampunk`);
- awatary użytkownika w tym samym stylu i galerię do wyboru.

> Domyślne motywy **Breeze** zostają zainstalowane jako nośna podstawa (w szczególności dostarczają okno wylogowania i wyłączania). Nie wolno ich usuwać.

## Motyw SkillFish Abyss

Od wersji 26.12.7 jest drugi motyw: **SkillFish Abyss**, ciemny, ze światłem głębokiej wody i prostymi ikonami systemu oraz naszych programów. Pozostałe programy zachowują swoje ikony.

Aby go użyć: otwórz Control Center, stronę **Stan**, i w sekcji *Akcje* wybierz **Motyw**. Albo otwórz **Ustawienia systemowe**, potem **Motyw globalny**, wybierz **SkillFish Abyss** i naciśnij **Zastosuj**. **SkillFish Steampunk** pozostaje domyślny. Tapeta, ekran blokady, HUD, nasze programy i strony Remote Managera podążają za wybranym motywem. Z terminala:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

W 26.12.8 dochodzą trzy kolejne, wybierane tak samo:

- **SkillFish Coral**: czerń węgla i czerwień, ze światłem żaru;
- **SkillFish Medusa**: indygo i fiolet, jak meduza nocą;
- **SkillFish Pearl**: jasny, biel i błękit oceanu.

## Systemowy HUD (Conky)

W prawym górnym rogu jest **HUD** w mosiężnym stylu, zbudowany na **[Conky](https://github.com/brndnmtthws/conky)**, pokazujący w czasie rzeczywistym: słupki obciążenia rdzeni z MHz/°C/W, MHz, temperaturę i VRAM grafiki, pamięć, dysk, wentylator oraz **podłączone urządzenia Bluetooth** z poziomem baterii (pady, słuchawki…). Wartości pochodzą z osobnych pomocników, które czytają czujniki wprost ze sprzętu.

## Dostęp zdalny

Do pulpitu dostaniesz się z przeglądarki na innym komputerze, przez [Remote Manager](/pl/docs/controllo-remoto): włącz go, włącz moduł **Pulpit (KVM)** i otwórz `https://<ip-płyty>:8443`. Pokazuje prawdziwy ekran, bez instalowania czegokolwiek po drugiej stronie. Nic innego nie nasłuchuje w sieci: serwer VNC stojący za tym (**[x11vnc](https://github.com/LibVNC/x11vnc)**) odpowiada tylko samej maszynie, i to po haśle.

## Sieć, dźwięk i aplikacje

- **Sieć**: ethernetem zarządza **NetworkManager**, więc widać go i konfiguruje z okien Plazmy.
- **Dźwięk**: pełny stos **[PipeWire](https://pipewire.org/)** (z obsługą Bluetootha). Uwaga: *aktywne* przejściówki DP→HDMI potrafią popsuć dźwięk — zobacz [Rozwiązywanie problemów](/pl/docs/risoluzione-problemi).
- **Aplikacje podstawowe**: menedżer plików Dolphin, terminal Konsole, czytnik PDF Okular, przeglądarka obrazów Gwenview, archiwizator Ark, zrzuty ekranu Spectacle. Przeglądarkę, pakiet biurowy i launchery wybierasz w oknie, które otwiera się przy pierwszym uruchomieniu; cała reszta pochodzi z **SkillFishOS Hub**.
- **Własne aplikacje SkillFishOS** (zebrane w menu **„SkillFishOS”**, instalowane i aktualizowane jako `.deb` z podpisanego repozytorium): **[Control Center](/pl/docs/control-center)** łączy w jednym oknie Tuner (podkręcanie, napięcia, wentylator i CU dla BC-250), Wentylator, Monitor (wykresy temperatury, częstotliwości, napięcia i wentylatora na żywo), Gry, Profile, Kernel (wybór jądra do uruchomienia i usuwanie starych), Migawki, AI (lokalny model na zintegrowanej grafice, na żądanie), Emulatory, Console (sesja „Big Picture” w stylu SteamOS, także z ekranu logowania) i ISO; **Hub** zostaje osobno jako centrum oprogramowania w stylu Discovera (APT + Flatpak + Snap) ze stronami aplikacji, karuzelą zrzutów ekranu i zarządzaniem źródłami; **Base** to sprzętowy watchdog i wykrywacz zawieszeń z powiadomieniem na pulpicie, zawsze działający w tle.
- **Obraz**: demon (`skillfish-dp-hotswap`) zajmuje się wykrywaniem monitora, co jest konieczne, bo HPD w DisplayPort jest zepsute.

## Źródła

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
