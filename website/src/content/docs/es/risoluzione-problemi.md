---
title: Solución de problemas
description: Los fallos más habituales de la BC-250 y cómo los sortea SkillFishOS.
group: Referencia
order: 1
---

Muchos de los «problemas» de la BC-250 son en realidad defectos conocidos del hardware que SkillFishOS sortea por su cuenta. Estos son los más habituales.

## La pantalla se queda en negro / no detecta el monitor

El **Hot-Plug Detect (HPD) del DisplayPort está averiado**: la placa no se entera de que has conectado un monitor. SkillFishOS lo resuelve con el servicio `skillfish-dp-hotswap`, que vigila el monitor y vuelve a encender la salida cuando regresa.

Qué comprobar:

- usa un **monitor con DisplayPort** o un adaptador DP→HDMI **pasivo**;
- evita los adaptadores DP→HDMI **activos**: además de dar problemas de detección, **rompen el audio** (ver más abajo);
- si has cambiado de monitor, espera unos segundos: la detección es automática pero no instantánea.

## La placa no despierta de la suspensión

La suspensión está **rota a nivel de hardware**. Por eso mismo SkillFishOS la desactiva del todo (ver [Escritorio](/es/docs/desktop)). Si la placa parece «muerta» tras un rato inactiva y se había tocado la gestión de energía, la única salida es un **reinicio físico**. No vuelvas a activar los estados de reposo.

## No hay audio por el monitor o el televisor

El audio por DisplayPort funciona, pero:

- los adaptadores DP→HDMI **activos** rompen el audio: usa adaptadores pasivos, un monitor DP nativo, una **tarjeta de sonido USB** o audio por **Bluetooth**;
- del sonido se encarga **PipeWire**: la salida por defecto se elige en los ajustes de audio de KDE.

## Los mandos no funcionan

- Los mandos **DualShock 4** van por **Bluetooth** (con giroscopio). Para emparejarlos: mantén *Share + PS* hasta que parpadeen y empareja desde la ventana de Bluetooth.
- Un mando **por USB** hay que conectarlo con un cable **de datos** (no solo de carga): se reconoce como un Xbox 360.
- Los mandos clónicos a veces no conviven bien con los DS4 en el mismo adaptador Bluetooth: en ese caso úsalos **por USB**.

## La GPU parece lenta / las temperaturas son altas

- Comprueba en el [Tuner](/es/docs/control-center) que **Governor** esté encendido (en una instalación nueva está apagado) y que estén activas las **40 CU**.
- Recuerda que la refrigeración va justa: el gobernador baja la frecuencia de la GPU a partir de 88 °C. Para pruebas válidas, deja enfriar la placa entre pasadas (ver [GPU](/es/docs/gpu-overclock)).
- En juegos que dependen de la **CPU**, bajar la resolución no sube los FPS.

## La placa se ha colgado del todo

La BC-250 puede sufrir un **cuelgue total**, a menudo por un **undervolt demasiado agresivo**: la inestabilidad aparece sobre todo con **poca carga**, así que un cuelgue puede darse incluso en reposo. SkillFishOS lo ataca de varias maneras:

- **Vigilante por hardware** — el temporizador **SP5100 TCO** del chipset está activo (`RuntimeWatchdogSec=2min`): si el sistema se bloquea por completo, la placa **se reinicia sola** en menos de dos minutos, sin quitar la corriente.
- **Latido del disco** — `skillfish-heartbeat.service` escribe en el disco cada diez segundos: si el disco deja de responder mientras el resto aún parece vivo, la placa se reinicia a los tres minutos aproximadamente.
- **Kernel panic** — `skillfish-panic.service` hace que la placa se reinicie tras un error del núcleo en vez de quedarse ahí.
- **Detector de cuelgues** — al arrancar, un servicio nota si el apagado anterior fue anormal (falta la marca de apagado limpio) y lo **anota** en `/var/log/skillfish-freeze.log`, con un aviso en el escritorio. Lo mismo aparece en la página **Estado** del [Control Center](/es/docs/control-center).

Si los cuelgues se repiten, **baja el tope de la curva** (por ejemplo de Performance a Balanced o Cautious) en el Tuner: el valor menos agresivo casi siempre lo arregla. Cada curva se aplica con **prueba automática y vuelta atrás**: un bloqueo a mitad de la prueba nunca deja la placa con una curva inestable al reiniciar. Si persisten incluso con Cautious, sospecha de la **fuente de alimentación**.

## Una actualización ha roto algo

Cada operación con paquetes hace una instantánea antes y otra después. Las del menú **GRUB → «SkillFishOS snapshots»** arrancan **en solo lectura**: sirven para mirar y copiar archivos, no para seguir trabajando. Para volver atrás de verdad, desde un terminal o una consola de texto (Ctrl+Alt+F3):

```
sudo /usr/local/bin/skillfish-rollback --list
sudo /usr/local/bin/skillfish-rollback <number>
sudo reboot
```

`<number>` es la instantánea «pre» de justo antes de la actualización mala; `sudo /usr/local/bin/skillfish-rollback --undo` deshace la vuelta atrás. La carpeta personal no se toca. Con el escritorio aún en marcha, Control Center → **Instantáneas** → **Volver a esta** hace lo mismo. Ver [Almacenamiento e instantáneas](/es/docs/storage-snapshot).

Si el sistema no arranca en absoluto, usa una **memoria USB live**: ver [Reparar un sistema que no arranca](/es/docs/storage-snapshot).

## Una actualización quitó el escritorio

En septiembre de 2026 Debian estaba recompilando Qt y KDE, y **Discover** propuso una actualización que eliminaba todo el escritorio KDE. Desde entonces SkillFishOS lo impide, y el Hub ha sustituido a Discover. Actualizad siempre desde el **SkillFishOS Hub**.

Si os ha pasado, la instantánea de antes de esa actualización es el camino más limpio (ver arriba). **Sin instantáneas**, desde una consola de texto (Ctrl+Alt+F3):

```
curl -fsSLo repair.sh https://skillfishos.com/repair.sh
sudo bash repair.sh
```

El script averigua qué quitó esa actualización, muestra el plan y pregunta antes de cambiar nada. No elimina nada y no toca la carpeta personal. Reiniciad cuando diga *Done*.

## La IA no arranca o devuelve cosas raras

- La IA va sobre Vulkan (no ROCm) y **no debe usarse a la vez que los juegos** (comparten GPU y memoria).
- Si la salida sale corrupta, deja la caché KV en **q8_0**, el valor que usa nuestro motor (`q4_0` corrompe la salida en RADV). Ver [IA en el equipo](/es/docs/ai-locale).

## Fuentes

- [bc250.info](https://bc250.info) · [elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)
- [Arch Wiki — Gamepad](https://wiki.archlinux.org/title/Gamepad)
- [PipeWire — solución de problemas](https://docs.pipewire.org/)
