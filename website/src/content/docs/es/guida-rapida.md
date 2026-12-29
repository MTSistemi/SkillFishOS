---
title: Inicio rápido
description: Tus primeros 10 minutos con SkillFishOS — del primer arranque al primer juego.
group: Introducción
order: 3
---

Has instalado SkillFishOS (ver [Instalación](/es/docs/installazione)) y estás en el primer arranque. Esta página es una **lista rápida** para empezar enseguida.

## En una línea

> Enciendes → eliges tus programas → enciendes el gobernador de GPU → conectas un mando → añades tus juegos → juegas. Sin terminal.

## 1. Primer arranque

En el primer arranque encuentras un escritorio **KDE Plasma 6** con estética steampunk, nuestro núcleo, nuestro controlador gráfico, las 40 unidades de cómputo y las instantáneas **ya activas**. Arriba a la derecha, el **HUD** muestra en tiempo real CPU, GPU, temperaturas, memoria, ventilador y dispositivos Bluetooth conectados.

Una ventana pregunta **qué programas quieres**: Steam, Heroic, un navegador y algunos más. Los habituales ya están marcados: revisa la lista y confirma. Se descargan de internet, así que conéctate antes a la red (siguiente paso).

## 2. Conéctate a la red

La red por cable la gestiona NetworkManager y está lista. Para Wi-Fi y Bluetooth usa el icono de red en el panel. Hace falta conexión para Steam, las actualizaciones y la IA local.

## 3. Conecta un mando

| Mando | Cómo |
|---|---|
| **DualShock 4** | Por Bluetooth: mantén **Share + PS** hasta que parpadee y empareja desde el icono de Bluetooth. Tiene **giroscopio**. |
| **Mando genérico** | Por **USB** con un cable **de datos** (no solo de carga): se ve como un mando de Xbox 360. |

Detalles y solución de problemas → [Juegos](/es/docs/gaming) y [Solución de problemas](/es/docs/risoluzione-problemi).

## 4. Añade tus juegos

- **Steam** y **Epic / GOG** (mediante [Heroic](/es/docs/gaming)) están entre los programas de la ventana del primer arranque. Inicia sesión e instala tus juegos: los títulos de Windows funcionan con **Proton**.
- **Emulación** → abre Control Center → **Emuladores**, inicia **EmuDeck**, elige los emuladores y juega desde la interfaz **ES-DE**. Las ROMs, las BIOS y las claves las pones tú (ver la nota legal en [Juegos](/es/docs/gaming)).

## 5. Enciende el gobernador de GPU

En una instalación nueva la GPU funciona a la frecuencia del controlador, que es segura en cualquier placa y más lenta de lo que puede ir. Abre el **[Tuner](/es/docs/control-center)** en el Control Center y enciende **Governor**: usa nuestra curva, con un tope de 2100 MHz. Si tu refrigeración es modesta, elige un perfil más bajo:

**Cautious → Balanced → Performance**

Cuando cambias la curva, el Tuner la **prueba en tu propia BC-250** durante 25 segundos y **vuelve atrás solo** si la placa no aguanta (ver [GPU y overclock](/es/docs/gpu-overclock)). En la misma página, **Núcleos** → **Desbloquear los 8 núcleos** lleva la CPU de 6 a 8 núcleos.

## 6. (Opcional) Encender la IA local

Cuando quieras un asistente de IA que funcione sin internet, abre Control Center → **AI** y pulsa **Instalar**: descarga [Unsloth Studio](/es/docs/ai-locale). Recuerda: la IA y los juegos pesados **no** conviven (comparten GPU y memoria). Con el motor apagado, la GPU vuelve entera a los juegos.

## Cosas que conviene saber ya

- **No vuelvas a activar la suspensión**: en la BC-250 está rota y la placa no despierta (ver [Escritorio](/es/docs/desktop)).
- Usa un monitor con **DisplayPort** o un adaptador **pasivo**; los adaptadores DP→HDMI **activos** rompen el audio.
- Tienes una **red de seguridad**: se toma una instantánea Btrfs antes y después de cada actualización; si algo sale mal, abre Control Center → **Instantáneas** y pulsa **Volver a esta** (ver [Almacenamiento e instantáneas](/es/docs/storage-snapshot)).

## ¿Y ahora qué?

- ¿Quieres entender **qué** estás usando? → [Hardware BC-250](/es/docs/hardware-bc250)
- ¿Quieres los **números** reales de rendimiento? → [Rendimiento y pruebas](/es/docs/prestazioni)
- ¿Tienes una **duda** rápida? → [Preguntas frecuentes](/es/docs/faq)
- ¿Un **término** que no conoces? → [Glosario](/es/docs/glossario)
