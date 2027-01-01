---
title: Almacenamiento e instantáneas Btrfs
description: "La red de seguridad de SkillFishOS: instantáneas automáticas y vuelta atrás desde el arranque."
group: Sistema
order: 3
---

Una de las ideas centrales de SkillFishOS es poder **trastear sin miedo**. Lo hace posible el sistema de archivos **[Btrfs](https://btrfs.readthedocs.io/)** con instantáneas automáticas: cada cambio en el software instalado queda capturado, y si algo se rompe vuelves atrás desde el Control Center.

## Subvolúmenes separados

El disco tiene una sola partición Btrfs, repartida en subvolúmenes distintos:

- **`@`** — el sistema operativo;
- **`@home`** — los datos del usuario;
- **`@cache`** y **`@log`** — cachés y registros, dejados fuera de las instantáneas para que una vuelta atrás no arrastre consigo los registros de ayer;
- **`@games`** — la biblioteca de juegos, que si no haría enorme cada instantánea;
- **`@swap`** — el archivo de intercambio.

Mantenerlos separados es esencial: volver atrás el sistema **no toca los archivos personales**. Puedes regresar a un sistema de «ayer» conservando los documentos, las partidas guardadas y los ajustes de hoy.

## Instantáneas automáticas con Snapper

SkillFishOS usa **[Snapper](http://snapper.io/)** con una configuración `root` y **enganches antes y después en APT**: cada vez que instalas o actualizas paquetes se crea una instantánea automáticamente *antes* y *después*, y otra más en cada arranque. Así, si una actualización da problemas, la instantánea de «antes» ya está ahí.

Las gestionas desde la sección **Instantáneas** del [Control Center](/es/docs/control-center): la lista dice cuándo se hizo cada una y por qué, **Hacer una instantánea ahora** añade una tuya y **Volver a esta** devuelve el sistema a ese punto.

## Cuántas se guardan

Las automáticas son pocas a propósito: se quedan las más recientes y las más
antiguas se borran solas para que el disco no se llene. Por encima está el punto
*«SkillFishOS - clean install»*, que no caduca nunca: el camino de vuelta al
sistema tal como salió de fábrica.

La línea horaria está **desactivada**. En una consola de casa solo se come disco
sin que nadie mire nunca esas instantáneas. Las instantáneas que creas **a mano**
no se borran solas: si hiciste una a propósito, se queda hasta que la quites.
Antes de un cambio del que no estés seguro, haz una.

## Vuelta atrás desde el menú de arranque

Gracias a **[grub-btrfs](https://github.com/Antynea/grub-btrfs)**, las instantáneas aparecen directamente en el menú de **GRUB**, bajo *«SkillFishOS snapshots»*. Reinicia, elige la instantánea de antes del problema y estarás dentro de ella.

Dos cosas que conviene saber antes de confiar en esto:

- **Lo que arrancas es de solo lectura.** Es un entorno de rescate: mira alrededor, comprueba si el estado anterior estaba realmente bien, saca los archivos que necesites. Algunos servicios darán error al arrancar — simplemente no pueden escribir. Es lo esperado, no un fallo.
- **El menú de arranque se refresca tras cada operación de `apt`**, así que la instantánea tomada *antes* de una actualización está en la lista justo cuando la necesitas.

## Cómo hacer permanente la vuelta atrás

La forma más sencilla es Control Center → **Instantáneas** → **Volver a esta** y
después reiniciar. Desde la terminal es `skillfish-rollback`. Arrancar una
instantánea no cambia nada por sí solo, y `snapper rollback` aquí no ayuda:
cambia el subvolumen por defecto, mientras que nuestra entrada de GRUB fija
`subvol=@` y gana.

```bash
sudo /usr/local/bin/skillfish-rollback --list    # qué instantáneas hay
sudo /usr/local/bin/skillfish-rollback 12        # la instantánea 12 pasa a ser el sistema desde el próximo arranque
```

Aparta el sistema actual — no lo borra, lo convierte en `@-rotto-<fecha>` — y construye a partir de la instantánea elegida un `@` nuevo y escribible, llevándose consigo todo el historial de instantáneas. Si resulta que el estado anterior tampoco era la solución, `sudo /usr/local/bin/skillfish-rollback --undo` lo devuelve todo, y `--clean` libera el espacio cuando ya estés seguro.

Funciona desde el sistema normal y desde dentro de una instantánea arrancada en solo lectura.

## Reparar un sistema que no arranca

Si no arrancan ni el sistema ni sus instantáneas, usa la memoria USB desde la que
instalaste:

1. arranca la placa desde la memoria, hasta el escritorio live;
2. abre Control Center → **Instantáneas**: junto a *Sistema a reparar* elige tu disco;
3. elige la instantánea de antes del problema y pulsa **Volver a esta**;
4. apaga, saca la memoria y enciende la placa.

Desde la terminal es la misma herramienta:

```bash
sudo /usr/local/bin/skillfish-rollback --disks                    # los sistemas instalados que encuentra
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # sus instantáneas
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # recuperar la instantánea 12
```

> **Tu carpeta personal no se toca nunca.** `@home` es un subvolumen aparte: el sistema viaja al pasado, tus archivos se quedan como están. Conviene saberlo, y recordarlo antes de contar con una vuelta atrás para recuperar un documento que borraste — no lo hará.

> Esta es la red de seguridad que permite que hasta los más pequeños exploren el sistema sin miedo a romperlo sin remedio.

## Por qué Btrfs y no Timeshift

SkillFishOS eligió **Btrfs + Snapper + grub-btrfs** frente a soluciones como Timeshift porque:

- la integración con APT es automática (una instantánea en cada operación de paquetes);
- las instantáneas son nativas del sistema de archivos (instantáneas de verdad, *copy-on-write*, baratas);
- la vuelta atrás funciona aunque el sistema ya no arranque de forma normal: desde una instantánea o desde la memoria USB live.

## Fuentes

- [Documentación de Btrfs](https://btrfs.readthedocs.io/)
- [Snapper](http://snapper.io/)
- [grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)
