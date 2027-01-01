---
title: Корисні команди
description: Шпаргалка для термінала, щоб діагностувати й налаштовувати SkillFishOS.
group: Довідка
order: 4
---

SkillFishOS задумано так, щоб термінал **не** був потрібен: для звичайного користування вистачає [Tuner](/uk/docs/control-center) і решти графічних програм. Ця сторінка — для тих, хто хоче **покопирсатися** чи щось діагностувати. Команди, що потребують прав, використовують `sudo`.

> Перед ризикованими дослідами згадайте про сітку безпеки: знімки Btrfs і `skillfish-rollback` (див. [Диски та знімки](/uk/docs/storage-snapshot)).

## Система і ядро

```bash
uname -r                      # чинне ядро (має закінчуватися на -skillfishos)
cat /proc/cmdline             # активні параметри завантаження
journalctl -b -p err          # помилки з поточного запуску
sudo skillfish-report         # що не гаразд, і текст, який можна вставити, коли просиш про допомогу
inxi -Fxxxz                   # повний огляд заліза (sudo apt install inxi)
```

## Графіка, частоти й температури

```bash
# температура графіки з sysfs amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# стан регулятора V/F для графіки
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # крива МГц/мВ, стеля, пороги
# спостереження за графікою в реальному часі
nvtop        # або: radeontop
```

> На BC-250 керування частотою йде **не** через звичайний sysfs amdgpu, а через **регулятор V/F** (`skillfish-vf-governor`). Значення змінюйте через [Tuner](/uk/docs/control-center), а не вручну.

## Процесор — розгін і зниження напруги

```bash
systemctl status bc250-smu-oc.service   # вимкнена, доки не натиснете «Зберегти для завантаження» в Tuner; потім «inactive» — це нормально (служба одноразова)
cat /etc/bc250-smu-oc.conf              # збережені частота й напруга (файл з'являється після «Зберегти для завантаження»)
lscpu | grep MHz                        # поточні частоти ядер
sensors                                 # температури, напруги й вентилятор (драйвер nct6687, k10temp)
```

## Обчислювальні блоки наживо (skillfish-cu)

```bash
skillfish-cu get          # стан у JSON: активні CU + маска на рядок (SE/SH)
sudo skillfish-cu max     # увімкнути всі блоки (40)
sudo skillfish-cu stock   # назад до 24 (базове значення драйвера)
sudo skillfish-cu set 0x1f   # маска WGP для всіх рядків (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # «40/40» (це читає й HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # графіка, як її бачить Vulkan (RADV)
```

Блоками найзручніше керувати із **сітки** в [Tuner](/uk/docs/control-center) (клацання + набори, з «Тест CU»): від 8 до 40, і вимкнути можна будь-яку пару. **Зберігати при завантаженні** зберігає ваш вибір після перезавантаження.

Швидкі тести:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # ті, яких бракує
vkpeak                # пропускна здатність FP32 (GFLOPS)
clpeak                # пропускна здатність пам'яті (ГБ/с)
sysbench cpu run      # навантаження й тест процесора
```

## Спільна пам'ять (VRAM/GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # параметри GTT/TTM
glxinfo | grep -i "memory"                                 # пам'ять, яку бачить драйвер (sudo apt install mesa-utils)
skillfish-memcfg get                                       # пам'ять, виділена для графіки (поділ UMA)
sudo skillfish-memcfg set 4096                             # змінити, у МБ: 512, 1024, 2048, 4096, 6144, 8192…; від наступного запуску
skillfish-memcfg status                                    # чи прийняла мікропрограма останній запит
free -h                                                     # спільна RAM/GDDR6
```

## Ігри

```bash
flatpak list                         # програми Flatpak (Steam, емулятори з EmuDeck…)
flatpak update                        # оновити програми Flatpak
gamescope -- %command%               # (впишіть це в параметри запуску у Steam)
# контролери Bluetooth
bluetoothctl                         # scan on / pair / connect / trust
```

## Локальний ШІ

```bash
# одна нативна служба — без контейнерів: Docker не встановлено
systemctl status skillfish-unsloth   # стан рушія ШІ
sudo systemctl start skillfish-unsloth   # запустити
sudo systemctl stop skillfish-unsloth    # спинити й звільнити графіку та пам'ять
curl -s localhost:8888/              # інтерфейс Unsloth Studio (лише локально)
```

## Знімки й повернення назад (Btrfs)

```bash
sudo snapper list                    # перелік знімків
sudo snapper create -d "перед X"     # знімок вручну
sudo btrfs subvolume list /          # підтоми (@, @home, @log, @cache, @games)

# справді повернутися до знімка (діє від наступного запуску)
sudo /usr/local/bin/skillfish-rollback --list       # які знімки доступні
sudo /usr/local/bin/skillfish-rollback 12           # зробити знімок 12 чинною системою
sudo /usr/local/bin/skillfish-rollback --undo       # передумали: повернути попередню
sudo /usr/local/bin/skillfish-rollback --clean      # прибрати системи, відкладені минулими поверненнями

# з меню GRUB → «SkillFishOS snapshots» ви отримуєте той самий знімок
# ЛИШЕ ДЛЯ ЧИТАННЯ: добре, щоб роздивитися і врятувати файли, а тоді виконати команду вище

# система не запускається: із завантажувальної флешки (live USB)
sudo /usr/local/bin/skillfish-rollback --disks                    # знайдені встановлені системи
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # їхні знімки
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # повернути знімок 12
```

## Оновлення й репозиторій

```bash
sudo apt update && sudo apt full-upgrade   # оновити систему
apt-mark showhold                          # закріплені пакунки (зокрема ядро)
sudo apt install skillfishos-kernel        # встановити/оновити ядро з репозиторію
apt policy <пакунок>                        # з якого репозиторію і якої версії походить пакунок
```

## Мережа й віддалений доступ

```bash
nmcli device status                  # стан мережевих інтерфейсів
ip a                                 # адреси IP
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (там же й віддалена стільниця)
hostname -I                          # IP, який треба набрати в браузері
```

## Зображення (HPD у DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # служба, що обходить зламане HPD
xrandr                                   # виходи й роздільності (сеанс X11)
```

## Джерела

- [Вікі Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — довідка з багатьох команд Linux
