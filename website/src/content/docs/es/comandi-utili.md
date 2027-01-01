---
title: Órdenes útiles
description: Una chuleta de terminal para diagnosticar y ajustar SkillFishOS.
group: Referencia
order: 4
---

SkillFishOS está pensado para **no** necesitar la terminal: para el uso normal bastan el [Tuner](/es/docs/control-center) y las aplicaciones gráficas. Esta página es para quien quiere **trastear** o diagnosticar. Las órdenes con privilegios usan `sudo`.

> Antes de experimentos arriesgados, recuerda la red de seguridad: instantáneas Btrfs y `skillfish-rollback` (ver [Almacenamiento e instantáneas](/es/docs/storage-snapshot)).

## Sistema y núcleo

```bash
uname -r                      # núcleo en marcha (debe acabar en -skillfishos)
cat /proc/cmdline             # parámetros de arranque activos
journalctl -b -p err          # errores del arranque actual
sudo skillfish-report         # qué no está en su sitio, y un texto para pegar cuando pides ayuda
inxi -Fxxxz                   # resumen completo del hardware (sudo apt install inxi)
```

## GPU, frecuencias y temperaturas

```bash
# temperatura de la GPU desde el sysfs de amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# estado del gobernador V/F
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # curva MHz/mV, tope, umbrales
# vigilancia de la GPU en tiempo real
nvtop        # o: radeontop
```

> En la BC-250 el control de la frecuencia **no** pasa por el sysfs estándar de amdgpu, sino por el **gobernador V/F** (`skillfish-vf-governor`). Cambia los valores desde el [Tuner](/es/docs/control-center), no a mano.

## CPU — overclock y undervolt

```bash
systemctl status bc250-smu-oc.service   # apagado hasta que pulses "Guardar al arranque" en el Tuner; después "inactive" es normal (es de una sola pasada)
cat /etc/bc250-smu-oc.conf              # frecuencia y voltaje guardados (el archivo aparece con "Guardar al arranque")
lscpu | grep MHz                        # frecuencias actuales de los núcleos
sensors                                 # temperaturas, voltajes y ventilador (controlador nct6687, k10temp)
```

## Unidades de cómputo en caliente (skillfish-cu)

```bash
skillfish-cu get          # estado en JSON: CU activas y máscara por fila (SE/SH)
sudo skillfish-cu max     # poner en marcha todas las CU (40)
sudo skillfish-cu stock   # volver a 24 (mínimo del controlador)
sudo skillfish-cu set 0x1f   # máscara WGP para todas las filas (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # «40/40» (también lo lee el HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # la GPU tal como la ve Vulkan (RADV)
```

Las CU se manejan mejor desde la **rejilla** del [Tuner](/es/docs/control-center) (clic y perfiles, con «Probar CU»): de 8 a 40, y se puede apagar cualquier pareja. **Mantener al arranque** conserva tu elección tras un reinicio.

Mediciones rápidas:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # los que te falten
vkpeak                # rendimiento FP32 (GFLOPS)
clpeak                # ancho de banda de memoria (GB/s)
sysbench cpu run      # carga y medición de la CPU
```

## Memoria unificada (VRAM y GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # parámetros de GTT/TTM
glxinfo | grep -i "memory"                                 # memoria vista por el controlador (sudo apt install mesa-utils)
skillfish-memcfg get                                       # memoria reservada para la GPU (reparto UMA)
sudo skillfish-memcfg set 4096                             # cambiarla, en MB: 512, 1024, 2048, 4096, 6144, 8192…; desde el próximo arranque
skillfish-memcfg status                                    # si el firmware aceptó la última petición
free -h                                                     # RAM/GDDR6 compartida
```

## Juegos

```bash
flatpak list                         # aplicaciones Flatpak (Steam, emuladores de EmuDeck…)
flatpak update                        # actualizar las aplicaciones Flatpak
gamescope -- %command%               # (ponerlo en las opciones de lanzamiento de Steam)
# mandos por Bluetooth
bluetoothctl                         # scan on / pair / connect / trust
```

## IA local

```bash
# un solo servicio propio, sin contenedores: Docker no está instalado
systemctl status skillfish-unsloth   # estado del motor de IA
sudo systemctl start skillfish-unsloth   # arrancarlo
sudo systemctl stop skillfish-unsloth    # pararlo y liberar GPU y memoria
curl -s localhost:8888/              # la interfaz de Unsloth Studio (solo loopback)
```

## Instantáneas y vuelta atrás (Btrfs)

```bash
sudo snapper list                    # listar instantáneas
sudo snapper create -d "antes de X"  # instantánea a mano
sudo btrfs subvolume list /          # subvolúmenes (@, @home, @log, @cache, @games)

# volver a una instantánea de verdad (surte efecto en el siguiente arranque)
sudo /usr/local/bin/skillfish-rollback --list       # qué instantáneas hay
sudo /usr/local/bin/skillfish-rollback 12           # hacer que la instantánea 12 sea el sistema
sudo /usr/local/bin/skillfish-rollback --undo       # te has arrepentido: devolver el anterior
sudo /usr/local/bin/skillfish-rollback --clean      # quitar los sistemas apartados por vueltas atrás previas

# desde el menú de GRUB → «SkillFishOS snapshots» obtienes la misma instantánea
# EN SOLO LECTURA: sirve para mirar y rescatar archivos; luego ejecuta la orden de arriba

# el sistema no arranca: desde una memoria USB live
sudo /usr/local/bin/skillfish-rollback --disks                    # los sistemas instalados que encuentra
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # sus instantáneas
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # recuperar la instantánea 12
```

## Actualizaciones y repositorio

```bash
sudo apt update && sudo apt full-upgrade   # actualizar el sistema
apt-mark showhold                          # paquetes retenidos (incluido el núcleo)
sudo apt install skillfishos-kernel        # instalar o actualizar el núcleo desde el repositorio
apt policy <paquete>                        # de qué repositorio y versión viene un paquete
```

## Red y acceso remoto

```bash
nmcli device status                  # estado de las interfaces de red
ip a                                 # direcciones IP
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (también el escritorio remoto)
hostname -I                          # IP que escribir en el navegador
```

## Pantalla (HPD del DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # servicio que sortea el HPD averiado
xrandr                                   # salidas y resoluciones (sesión X11)
```

## Fuentes

- [Wiki de Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — referencia de muchas órdenes de Linux
