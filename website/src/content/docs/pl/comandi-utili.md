---
title: Przydatne polecenia
description: Ściągawka z terminala do diagnozowania i strojenia SkillFishOS.
group: Materiały
order: 4
---

SkillFishOS jest pomyślany tak, żeby terminal **nie** był potrzebny: do normalnego używania wystarczają [Tuner](/pl/docs/control-center) i pozostałe aplikacje graficzne. Ta strona jest dla tych, którzy chcą **pogrzebać** albo zdiagnozować problem. Polecenia wymagające uprawnień używają `sudo`.

> Przed ryzykownymi eksperymentami pamiętaj o siatce bezpieczeństwa: migawki Btrfs i `skillfish-rollback` (zobacz [Dyski i migawki](/pl/docs/storage-snapshot)).

## System i jądro

```bash
uname -r                      # działające jądro (powinno kończyć się na -skillfishos)
cat /proc/cmdline             # aktywne parametry startowe
journalctl -b -p err          # błędy z bieżącego uruchomienia
sudo skillfish-report         # co jest nie w porządku, oraz tekst do wklejenia, gdy prosisz o pomoc
inxi -Fxxxz                   # pełne podsumowanie sprzętu (sudo apt install inxi)
```

## Grafika, taktowanie i temperatury

```bash
# temperatura grafiki z sysfs amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# stan regulatora V/F dla grafiki
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # krzywa MHz/mV, sufit, progi
# podgląd grafiki w czasie rzeczywistym
nvtop        # albo: radeontop
```

> Na BC-250 sterowanie częstotliwością **nie** idzie przez standardowe sysfs amdgpu, tylko przez **regulator V/F** (`skillfish-vf-governor`). Wartości zmieniaj [Tunerem](/pl/docs/control-center), a nie ręcznie.

## Procesor — podkręcanie i obniżanie napięcia

```bash
systemctl status bc250-smu-oc.service   # wyłączona, dopóki nie naciśniesz „Zapisz przy starcie” w Tunerze; potem „inactive” to normalne (usługa jednorazowa)
cat /etc/bc250-smu-oc.conf              # zapisane taktowanie i napięcie (plik pojawia się po „Zapisz przy starcie”)
lscpu | grep MHz                        # bieżące częstotliwości rdzeni
sensors                                 # temperatury, napięcia i wentylator (sterownik nct6687, k10temp)
```

## Jednostki obliczeniowe na żywo (skillfish-cu)

```bash
skillfish-cu get          # stan w JSON: aktywne CU + maska na wiersz (SE/SH)
sudo skillfish-cu max     # włącz wszystkie jednostki (40)
sudo skillfish-cu stock   # z powrotem do 24 (wartość bazowa sterownika)
sudo skillfish-cu set 0x1f   # maska WGP dla wszystkich wierszy (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # „40/40” (odczytuje to również HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # grafika widziana przez Vulkana (RADV)
```

Jednostkami najwygodniej zarządzać z **siatki** w [Tunerze](/pl/docs/control-center) (klikanie + profile, z „Testem CU”): od 8 do 40, a każdą parę można wyłączyć. **Zachowaj przy starcie** utrzymuje twój wybór po restarcie.

Szybkie testy:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # te, których ci brakuje
vkpeak                # przepustowość FP32 (GFLOPS)
clpeak                # przepustowość pamięci (GB/s)
sysbench cpu run      # obciążenie i test procesora
```

## Pamięć wspólna (VRAM/GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # parametry GTT/TTM
glxinfo | grep -i "memory"                                 # pamięć widziana przez sterownik (sudo apt install mesa-utils)
skillfish-memcfg get                                       # pamięć zarezerwowana dla GPU (podział UMA)
sudo skillfish-memcfg set 4096                             # zmienia ją, w MB: 512, 1024, 2048, 4096, 6144, 8192…; od następnego uruchomienia
skillfish-memcfg status                                    # czy firmware przyjął ostatnie żądanie
free -h                                                     # dzielona pamięć RAM/GDDR6
```

## Granie

```bash
flatpak list                         # aplikacje Flatpak (Steam, emulatory z EmuDeck…)
flatpak update                        # zaktualizuj aplikacje Flatpak
gamescope -- %command%               # (wpisz to w opcjach uruchamiania w Steamie)
# kontrolery Bluetooth
bluetoothctl                         # scan on / pair / connect / trust
```

## Lokalna AI

```bash
# jedna natywna usługa — bez kontenerów: Docker nie jest zainstalowany
systemctl status skillfish-unsloth   # stan silnika AI
sudo systemctl start skillfish-unsloth   # uruchom
sudo systemctl stop skillfish-unsloth    # zatrzymaj i zwolnij grafikę oraz pamięć
curl -s localhost:8888/              # interfejs Unsloth Studio (tylko lokalnie)
```

## Migawki i cofanie zmian (Btrfs)

```bash
sudo snapper list                    # wypisz migawki
sudo snapper create -d "przed X"     # migawka ręczna
sudo btrfs subvolume list /          # podwoluminy (@, @home, @log, @cache, @games)

# naprawdę wróć do migawki (obowiązuje od następnego uruchomienia)
sudo /usr/local/bin/skillfish-rollback --list       # które migawki są dostępne
sudo /usr/local/bin/skillfish-rollback 12           # ustaw migawkę 12 jako działający system
sudo /usr/local/bin/skillfish-rollback --undo       # zmiana zdania: przywróć poprzedni
sudo /usr/local/bin/skillfish-rollback --clean      # usuń systemy odłożone przez wcześniejsze cofnięcia

# z menu GRUB → „SkillFishOS snapshots” dostajesz tę samą migawkę
# TYLKO DO ODCZYTU: dobre, żeby się rozejrzeć i uratować pliki, a potem użyć polecenia wyżej

# system nie startuje: z pendrive'a w trybie live
sudo /usr/local/bin/skillfish-rollback --disks                    # zainstalowane systemy, które znajdzie
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # ich migawki
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # przywraca migawkę 12
```

## Aktualizacje i repozytorium

```bash
sudo apt update && sudo apt full-upgrade   # zaktualizuj system
apt-mark showhold                          # zablokowane pakiety (w tym jądro)
sudo apt install skillfishos-kernel        # zainstaluj/zaktualizuj jądro z repozytorium
apt policy <pakiet>                         # z jakiego repozytorium i w jakiej wersji pochodzi pakiet
```

## Sieć i dostęp zdalny

```bash
nmcli device status                  # stan interfejsów sieciowych
ip a                                 # adresy IP
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (także zdalny pulpit)
hostname -I                          # adres IP do wpisania w przeglądarce
```

## Obraz (HPD w DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # demon obchodzący zepsute HPD
xrandr                                   # wyjścia i rozdzielczości (sesja X11)
```

## Źródła

- [Wiki Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — źródło wiedzy o wielu poleceniach Linuksa
