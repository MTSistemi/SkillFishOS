---
title: Preguntas frecuentes
description: Las dudas más habituales sobre SkillFishOS y la BC-250, con respuestas cortas.
group: Referencia
order: 2
---

Respuestas rápidas a las preguntas más habituales. Para profundizar, cada respuesta enlaza con la página adecuada.

## General

**¿Qué es SkillFishOS?**
Una distribución de Linux (Debian + KDE Plasma 6) diseñada y ajustada para la placa **AMD BC-250**: juegos, emulación, IA local y uso de escritorio, todo preconfigurado. Ver [Introducción](/es/docs/introduzione).

**¿En qué hardware funciona?**
La placa para la que está hecho es la **AMD BC-250** (APU Zen 2 + RDNA 2 «gfx1013», 16 GB GDDR6), y ahí hace todo lo que sabe hacer: 40 unidades de cómputo, gobernador V/F, ocho núcleos con un clic. También hay una edición **Generic x86-64** que funciona en cualquier PC o máquina virtual — un núcleo normal, con las partes propias de la placa escondiéndose en vez de fallar. Ver [Hardware BC-250](/es/docs/hardware-bc250).

**¿Cuánto cuesta? ¿Es de código abierto?**
Es **gratuito**. Integra software libre de muchas comunidades; el código del proyecto está en [GitHub](https://github.com/MTSistemi/SkillFishOS). Ver [Fuentes](/es/docs/fonti).

**¿Incluye juegos, ROMs o BIOS?**
No. SkillFishOS pone las **herramientas** (Steam, EmuDeck, emuladores, interfaces); el contenido lo añades tú, legalmente. Ver [Juegos](/es/docs/gaming).

## Instalación

**¿Cómo se instala?**
Graba la ISO en una memoria USB y arranca el instalador gráfico **Calamares**. Todo con el ratón. Ver [Instalación](/es/docs/installazione).

**¿Puedo probarlo sin instalar?**
Sí: la ISO es **en vivo**, puedes recorrer el escritorio antes de instalar.

**¿Me borra el disco?**
La instalación automática («Borrar disco») sí. Para conservar datos existentes, usa el particionado manual. SkillFishOS usa **Btrfs** con subvolúmenes separados: `@` para el sistema, `@home` para tus datos, y además `@cache`, `@log` y `@games`.

**¿Necesito conexión a internet?**
Para instalar no; luego hará falta para Steam, las actualizaciones y la IA.

## Rendimiento y overclock

**¿Por qué arranca «prudente»?**
Por seguridad: cada BC-250 es distinta (*lotería del silicio*). Una instalación nueva arranca con la frecuencia del driver. Para ir más rápido abre Control Center → **Tuner** y enciende **Governor**: usa nuestra curva con un tope de 2100 MHz, y cada curva que cambias se prueba antes en tu placa. Ver [GPU y overclock](/es/docs/gpu-overclock).

**¿Es peligroso el overclock?**
El Tuner aplica una curva, la **prueba** durante 25 segundos y vuelve atrás sola si la placa no aguanta. Mientras está en marcha, el gobernador baja la frecuencia de la GPU a partir de 88 °C y no pasa de 1075 mV. Está pensado para ser seguro, pero ningún overclock está libre de riesgo.

**¿Cuántos FPS en el juego X?**
Depende: algunos juegos dependen de la **CPU** (por ejemplo *Black Myth: Wukong*) y no mejoran con una GPU más rápida. Ver [Rendimiento y pruebas](/es/docs/prestazioni).

**¿Puedo usar FSR 4?**
Sí: nuestra Mesa lo lleva a través de OptiScaler en la ruta DLSS del juego. Además, gamescope ofrece FSR1/NIS. Ver [Juegos](/es/docs/gaming).

## Uso diario

**¿Por qué a veces la pantalla se queda en negro?**
El **HPD del DisplayPort está averiado** en la BC-250: SkillFishOS lo sortea con un servicio propio. Usa un monitor DP o un adaptador **pasivo**. Ver [Solución de problemas](/es/docs/risoluzione-problemi).

**¿Por qué no hay audio por el televisor?**
Suele ser un adaptador DP→HDMI **activo**: usa uno pasivo, un monitor DP, una tarjeta de sonido USB o audio por Bluetooth.

**¿Puedo suspender el PC?**
No. **La suspensión está rota** a nivel de hardware y la placa no despierta: SkillFishOS la desactiva a propósito. **No la vuelvas a activar.** Ver [Escritorio](/es/docs/desktop).

**¿Puedo usarlo desde otro ordenador?**
Sí, desde el navegador: enciende el **Remote Manager**, activa el módulo **Escritorio (KVM)** y abre `https://<ip-de-la-placa>:8443`. Ver [Control remoto](/es/docs/controllo-remoto).

## IA local

**¿Qué modelo de IA puedo usar?**
El motor es **Unsloth Studio** sobre **Vulkan** (no ROCm, que no está soportado en gfx1013), y los modelos son archivos GGUF descargados de Hugging Face. Medido en la placa: **210,7 tok/s** generando frente a 41,5 en CPU. Ver [IA en el equipo](/es/docs/ai-locale).

**¿Puedo jugar con la IA encendida?**
No: la IA y los juegos pesados comparten GPU y memoria. Apaga la IA antes de jugar.

## Actualizaciones

**¿Cómo actualizo el sistema?**
Desde el **SkillFishOS Hub**, con **Actualizar todo**, o con `sudo apt update && sudo apt full-upgrade`. Se toma una instantánea automáticamente antes y después de cada actualización. Ver [Actualizaciones](/es/docs/aggiornamenti).

**Una actualización ha roto algo, ¿y ahora?**
Abre Control Center → **Instantáneas**, elige la de antes de la actualización, pulsa **Volver a esta** y reinicia. Si el escritorio ha desaparecido: `sudo /usr/local/bin/skillfish-rollback --list` y luego `sudo /usr/local/bin/skillfish-rollback <número>`. Ver [Almacenamiento e instantáneas](/es/docs/storage-snapshot).

**¿Debian actualiza el núcleo?**
No: el núcleo de SkillFishOS está **retenido** (`apt-mark hold`) y solo se actualiza desde nuestro repositorio probado. Ver [Núcleo](/es/docs/kernel).

## Proyecto

**¿Puedo contribuir o informar de un fallo?**
Sí, con las **Issues** en [GitHub](https://github.com/MTSistemi/SkillFishOS/issues).

**¿Dónde descargo la ISO?**
En la página de [Descarga](/es/download) (alojada en SourceForge).
