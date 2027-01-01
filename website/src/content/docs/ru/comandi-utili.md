---
title: Полезные команды
description: Шпаргалка по терминалу для диагностики и настройки SkillFishOS.
group: Справочник
order: 4
---

SkillFishOS сделан так, чтобы терминал **не** требовался: для обычной работы хватает [Tuner](/ru/docs/control-center) и графических приложений. Эта страница — для тех, кто хочет **повозиться** или разобраться в неполадке. Привилегированные команды идут через `sudo`.

> Перед рискованными опытами вспомните про страховку: снимки Btrfs и `skillfish-rollback` (см. [Хранилище и снимки](/ru/docs/storage-snapshot)).

## Система и ядро

```bash
uname -r                      # работающее ядро (должно оканчиваться на -skillfishos)
cat /proc/cmdline             # действующие параметры загрузки
journalctl -b -p err          # ошибки текущей загрузки
sudo skillfish-report         # что не в порядке, и текст, который можно вставить, когда просишь о помощи
inxi -Fxxxz                   # полная сводка по железу (sudo apt install inxi)
```

## Видеоядро, частоты и температуры

```bash
# температура GPU из sysfs драйвера amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# состояние регулятора V/F видеоядра
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # кривая МГц/мВ, потолок, пороги
# наблюдение за GPU в реальном времени
nvtop        # или: radeontop
```

> На BC-250 управление частотой идёт **не** через обычный sysfs amdgpu, а через **регулятор V/F** (`skillfish-vf-governor`). Меняйте значения из [Tuner](/ru/docs/control-center), а не руками.

## Процессор — разгон и снижение напряжения

```bash
systemctl status bc250-smu-oc.service   # выключена, пока вы не нажмёте «Сохранить для загрузки» в Tuner; потом «inactive» — это нормально (одноразовая служба)
cat /etc/bc250-smu-oc.conf              # сохранённые частота и напряжение (файл появляется после «Сохранить для загрузки»)
lscpu | grep MHz                        # текущие частоты ядер
sensors                                 # температуры, напряжения и вентилятор (драйвер nct6687, k10temp)
```

## Вычислительные блоки на ходу (skillfish-cu)

```bash
skillfish-cu get          # состояние в JSON: активные CU и маска по рядам (SE/SH)
sudo skillfish-cu max     # задействовать все CU (40)
sudo skillfish-cu stock   # вернуться к 24 (минимум драйвера)
sudo skillfish-cu set 0x1f   # маска WGP для всех рядов (0x01=8 … 0x07=24 … 0x1f=40)
cat /run/skillfish/cu_active # «40/40» (это же читает HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # видеоядро глазами Vulkan (RADV)
```

Управлять CU удобнее из **сетки** в [Tuner](/ru/docs/control-center) (щелчок и наборы, с «Проверить CU»): от 8 до 40, причём выключить можно любую пару. **Сохранять при загрузке** сохраняет ваш выбор после перезагрузки.

Быстрые тесты:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # те, которых не хватает
vkpeak                # производительность FP32 (GFLOPS)
clpeak                # пропускная способность памяти (ГБ/с)
sysbench cpu run      # нагрузка и тест процессора
```

## Единая память (видеопамять и GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # параметры GTT/TTM
glxinfo | grep -i "memory"                                 # память глазами драйвера (sudo apt install mesa-utils)
skillfish-memcfg get                                       # память, отведённая видеоядру (разделение UMA)
sudo skillfish-memcfg set 4096                             # изменить, в МБ: 512, 1024, 2048, 4096, 6144, 8192…; со следующей загрузки
skillfish-memcfg status                                    # приняла ли прошивка последний запрос
free -h                                                     # общая RAM/GDDR6
```

## Игры

```bash
flatpak list                         # приложения Flatpak (Steam, эмуляторы EmuDeck…)
flatpak update                        # обновить приложения Flatpak
gamescope -- %command%               # (вписать в параметры запуска в Steam)
# геймпады по Bluetooth
bluetoothctl                         # scan on / pair / connect / trust
```

## Локальный ИИ

```bash
# одна родная служба, без контейнеров: Docker не установлен
systemctl status skillfish-unsloth   # состояние движка ИИ
sudo systemctl start skillfish-unsloth   # запустить
sudo systemctl stop skillfish-unsloth    # остановить и освободить видеоядро и память
curl -s localhost:8888/              # окно Unsloth Studio (только петлевой интерфейс)
```

## Снимки и возврат (Btrfs)

```bash
sudo snapper list                    # список снимков
sudo snapper create -d "перед X"     # снимок вручную
sudo btrfs subvolume list /          # подтома (@, @home, @log, @cache, @games)

# вернуться к снимку по-настоящему (вступает в силу при следующей загрузке)
sudo /usr/local/bin/skillfish-rollback --list       # какие снимки есть
sudo /usr/local/bin/skillfish-rollback 12           # сделать снимок 12 работающей системой
sudo /usr/local/bin/skillfish-rollback --undo       # передумали: вернуть прежнюю
sudo /usr/local/bin/skillfish-rollback --clean      # убрать системы, отставленные прошлыми возвратами

# из меню GRUB → «SkillFishOS snapshots» вы получаете тот же снимок
# ТОЛЬКО ДЛЯ ЧТЕНИЯ: годится осмотреться и спасти файлы, затем выполните команду выше

# система не запускается: с загрузочной флешки (live USB)
sudo /usr/local/bin/skillfish-rollback --disks                    # найденные установленные системы
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # их снимки
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # вернуть снимок 12
```

## Обновления и репозиторий

```bash
sudo apt update && sudo apt full-upgrade   # обновить систему
apt-mark showhold                          # закреплённые пакеты (включая ядро)
sudo apt install skillfishos-kernel        # поставить или обновить ядро из репозитория
apt policy <пакет>                          # из какого репозитория и какая версия
```

## Сеть и доступ издалека

```bash
nmcli device status                  # состояние сетевых устройств
ip a                                 # адреса
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (там же удалённый рабочий стол)
hostname -I                          # IP, который нужно набрать в браузере
```

## Изображение (HPD у DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # служба, обходящая сломанный HPD
xrandr                                   # выходы и разрешения (сеанс X11)
```

## Источники

- [Вики Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — справочник по множеству команд Linux
