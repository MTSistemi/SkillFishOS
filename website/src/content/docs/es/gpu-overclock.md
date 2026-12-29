---
title: GPU, CPU, overclock y undervolt
description: Cómo SkillFishOS controla las frecuencias, los voltajes y las temperaturas de la BC-250, con las cifras reales medidas en el hardware.
group: Sistema
order: 2
---

En una APU normal las frecuencias se ajustan por el sysfs de `amdgpu`. En la BC-250 **eso no funciona**: el control pasa por la **SMU** (System Management Unit) y necesita herramientas propias. SkillFishOS las trae todas, con una curva medida y una protección térmica, a un interruptor de distancia.

> **Aviso:** **lotería del silicio.** Cada cifra de esta página está **medida en nuestra BC-250**. Cada placa es distinta: una aguanta una curva más agresiva, otra menos. Por eso en una instalación nueva el gobernador está **apagado**. Enciéndelo desde Control Center → [Tuner](/es/docs/control-center) con el interruptor **Governor**: arranca con nuestra curva (el perfil **Performance**, tope de 2100 MHz), y cada curva que cambias se prueba **en tu placa** durante 25 segundos y vuelve atrás sola si no aguanta.

## La curva voltaje/frecuencia y los tres perfiles

![la curva de tensión y frecuencia en el Tuner, con la tabla de puntos y los tres perfiles](/img/control-center-tuner.png)

El [Tuner](/es/docs/control-center) gobierna la GPU con una **curva voltaje/frecuencia**: MHz en horizontal, milivoltios en vertical, puntos que arrastras en la gráfica o escribes en la tabla de al lado. Tres perfiles mueven el **tope** de la curva:

| Perfil | Tope de GPU | Notas |
|---|---|---|
| **Cautious** | 1850 MHz | El punto dulce con la refrigeración de serie: casi los mismos fotogramas, diez grados menos |
| **Balanced** | 2000 MHz | Equilibrio entre frecuencia y calor |
| **Performance** | 2100 MHz | La curva de quince puntos medida en la placa de desarrollo: la que enviamos por defecto |

**Aplicar es una prueba, no una escritura inmediata.** Una curva que pide muy poco voltaje cuelga la placa, y en la BC-250 un cuelgue solo se resuelve cortando la corriente. Por eso Aplicar deja la curva anterior en el disco, prueba la candidata durante **25 segundos** y espera confirmación: pulsa Mantener y se escribe de verdad; si no —o si la placa se cuelga y arranca sola de nuevo— al iniciar vuelve la curva anterior.

## El gobernador V/F de la GPU

Una vez encendido, las frecuencias de la GPU las lleva **skillfish-vf-governor**, nuestro servicio que le quita el reloj y el voltaje al gobernador de fábrica y los maneja directamente por la SMU, manteniendo un **tope de frecuencia** que el calor y el consumo pueden bajar y, cuando la placa se calma, devolver. Un proceso aparte, **skillfish-vf-watchdog**, toma el control si el gobernador se cae con el reloj forzado.

Medido en *Black Myth: Wukong*, misma sesión, mismos 84 °C en ambas pasadas: **+4,5 %** con la placa fría, **+11 %** con la placa caliente, frente al gobernador de fábrica. La ventaja crece con la temperatura porque el gobernador de fábrica pierde reloj al calentarse la placa, y el nuestro no.

> El sysfs estándar de amdgpu (`power_dpm_force_performance_level`, `pp_dpm_sclk`) **no** controla la BC-250: solo lo hace skillfish-vf-governor. La GPU solo sube al tope con **saturación gráfica** real.

El voltaje tiene un límite: desde la 26.12.7 el gobernador no pasa de **1075 mV**. A 1110 mV nuestra placa se colgaba; a 1060 y a 1075 mV no. Si tu curva pide más, la frecuencia se queda en el último nodo que cabe.

## Overclock y undervolt de la CPU

La CPU tiene **6 núcleos / 12 hilos** Zen 2 «Oberon» tal como la presenta la placa, y **8 / 16** después de Control Center → Tuner → **Núcleos** → **Desbloquear los 8 núcleos** (**Antes del arranque (EFI)** lo hace sin el reinicio extra). Funciona a la frecuencia de fábrica hasta que pulses **Guardar al arranque** en el panel de la CPU: eso escribe `/etc/bc250-smu-oc.conf` y activa el servicio de una sola pasada **`bc250-smu-oc.service`**, que aplica los valores en cada arranque mediante el proyecto [bc250_smu_oc](https://github.com/bc250-collective/bc250_smu_oc). Después de aplicarlos aparece como *inactive*: es normal (es de una sola pasada).

Lo que hemos medido apretando **nuestra** placa:

- **3700 MHz** con undervolt a unos **1106 mV** (`scale −16`);
- **3900 MHz** a unos **1199 mV** (`scale −24`);
- **4,0 GHz** validados a unos **1224 mV** (`scale −36`) durante 120 s de esfuerzo sostenido, con pico de **83 °C**: el máximo utilizable en este ejemplar;
- **techo duro de Vid: 1,325 V** (nunca superado).

El **undervolt** no va de «apretar», sino de hacer el mismo trabajo con **menos calor y menos consumo**: a una frecuencia dada, bajar el voltaje hasta el límite de estabilidad reduce la temperatura y deja margen térmico para el resto de la APU.

### Acoplamiento térmico CPU↔GPU

CPU y GPU comparten el **mismo chip** y el **mismo presupuesto de potencia**. Con carga **mixta** (un juego exigente: CPU y GPU a la vez) la APU se protege y la CPU baja sola a unos **3450 MHz** para quedarse dentro del presupuesto. **No es un defecto**: el chip se protege soltando los megahercios menos útiles. Por lo mismo, un undervolt en la CPU deja más «sitio» térmico a la GPU, y al revés.

## Las 40 unidades de cómputo, en caliente

La BC-250 tiene **40 CU** (20 parejas), pero el controlador habilita **24** por defecto. SkillFishOS las lleva a 40 **al arrancar, sin pasos extra**; desde el [Tuner](/es/docs/control-center) ajustas el número **en vivo**, de 8 a 40, escribiendo la cifra que quieras o pulsando las 20 casillas emparejadas. Se puede apagar cualquier pareja, también una de las primeras 24. **Mantener al arranque** conserva tu elección tras un reinicio.

Con las 40 CU la GPU mide **11385 GFLOPS** FP32 (vkpeak) en frío, frente a unos **6141** con las 24 de partida: **+85 %**. Bajo esfuerzo sostenido (en caliente) se asienta en torno a **10214 GFLOPS**. El ancho de banda de memoria medido (clpeak) es de **~350–367 GB/s**.

> **Lotería del silicio.** En chips recuperados o de «descarte» algunas CU pueden ser flojas. El [Tuner](/es/docs/control-center) trae una **«Prueba de CU»** que esfuerza cada pareja con vkpeak y señala fallos o cuelgues de la GPU, para confirmar que tu chip aguanta las 40. (Mecanismo con `umr`, escribiendo las máscaras WGP; crédito a [bc250-cu-live-manager](https://github.com/WinnieLV/bc250-cu-live-manager), reimplementación propia.)

## Protección térmica

Dos protecciones, una por cada lado del chip:

1. **GPU**: el gobernador baja el tope de frecuencia a partir de **88 °C** (`gradi_max` en `/etc/skillfish-vf-governor.json`) o por encima del límite de potencia (`watt_max`, el nuestro, no el del firmware), con fuerza a **93 °C**, y lo devuelve cuando la placa se ha calmado. **skillfish-vf-watchdog**, un proceso aparte, toma el control si el gobernador se cae con el reloj forzado;
2. **CPU**: el límite es de **95 °C**. Si quieres uno más bajo, fíjalo en el Tuner, panel de la CPU: desde entonces un pequeño servicio lo vigila y baja la frecuencia.

Cosas que conviene saber sobre la refrigeración de serie (ver también [Hardware BC-250](/es/docs/hardware-bc250) para **cajas imprimibles en 3D y ventiladores recomendados**):

- el disipador de serie va **justo**: comparar pruebas «seguidas» falsea los resultados por el *calor acumulado*; deja enfriar la placa unos minutos entre pasadas;
- la GDDR6 no tiene un sensor que Linux lea por sí solo, pero la SMU conoce la temperatura de sus ocho chips: Control Center → **Monitor** → **Leer la memoria** las muestra mientras las pides;
- el ancho de banda de memoria es bueno, pero `mclk` **no** se puede tocar.

## Un caso real: juegos limitados por CPU

Algunos títulos —como *Black Myth: Wukong* en **partida**— están limitados por la **CPU y las llamadas de dibujo**: los FPS apenas dependen de la resolución ni de la frecuencia de la GPU. Ahí ayudan el overclock de **CPU** y una buena refrigeración. Para el reescalado, FSR 4 pasa por [OptiScaler](https://github.com/optiscaler/OptiScaler) en la ruta DLSS del juego (ver [Juegos](/es/docs/gaming)).

Cuando la carga **sí** está limitada por la GPU (por ejemplo el *vuelo de cámara* del benchmark de Wukong), el tope de la curva cuenta: en el [Tuner](/es/docs/control-center) sube el perfil de Cautious o Balanced a **Performance** (2100 MHz), o escribe tu propia curva. La ventaja medida en Wukong frente al viejo gobernador de fábrica es de **+4,5 % con la placa fría y +11 % con la placa caliente**: el gobernador V/F no pierde reloj al calentarse, cosa que sí hace el de fábrica. El gobernador nunca pasa de **1075 mV**, diga lo que diga la curva.

## Todo esto, sin terminal

Frecuencias, la curva de la GPU, ventilador y unidades de cómputo se ajustan desde la interfaz del **Tuner**, con los tres perfiles de la GPU listos y una **prueba automática de 25 segundos que vuelve a la curva anterior** si tu placa no la aguanta; ver [Control Center](/es/docs/control-center). Es la vía recomendada: empieza en Cautious, sube a Balanced o Performance, y el Tuner lo valida todo en **tu** BC-250.

## Fuentes

- skillfish-vf-governor — nuestro gobernador V/F de la GPU, control directo por SMU con tope configurable
- [bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc) — overclock y undervolt de la CPU por la SMU
- [bc250.info](https://bc250.info) — puntos seguros y notas térmicas de la comunidad
- [vkpeak](https://github.com/nihui/vkpeak) · [clpeak](https://github.com/krrishnarraj/clpeak) — pruebas de FP32 y de ancho de banda de memoria
