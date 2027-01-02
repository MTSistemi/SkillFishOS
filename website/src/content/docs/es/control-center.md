---
title: "Control Center"
description: "Todas las herramientas de SkillFishOS en una ventana: Tuner, Ventilador, Monitor, Juegos, Perfiles, Kernel, Instantáneas, IA, Emuladores, Consola, ISO."
group: Uso
order: 4
---

Todas las herramientas de SkillFishOS están en una ventana. Se abre desde el menú (SkillFishOS → Control Center) o con `skillfish-control-center`. También se maneja con el mando: cruceta o palanca para moverse, A confirma, B vuelve atrás, LB y RB cambian de sección.

![la sección Estado del Control Center de SkillFishOS](/img/control-center-stato.png)

## Las secciones

- **Estado**: un número por tarjeta: frecuencia y techo de la GPU, CPU, unidades de cálculo, ventilador, kernel, governor, driver Vulkan, si el último arranque siguió a un apagado limpio. En *Acciones* eliges el **Tema** del escritorio.
- **Tuner**: la curva tensión/frecuencia del governor de la GPU, la CPU, los núcleos, las unidades de cálculo, la VRAM.
- **Ventilador**: la curva del ventilador con su adelanto, los sensores fuente, los límites de seguridad, la prueba PWM.
- **Monitor**: todas las lecturas, un gráfico por unidad, más las barras de frecuencia por hilo. REC graba, CSV exporta.
- **Juegos**: nuestra Mesa por lanzador o para todo el sistema, el planificador scx_bpfland, FSR 4, instalación y predeterminado de GE-Proton.
- **Perfiles**: techo, CPU, ventilador y planificador en un clic; guarda los tuyos.
- **Kernel**: los kernels instalados, el predeterminado, arrancar una vez, desinstalar.
- **Instantáneas**: las instantáneas del sistema y el mantenimiento btrfs programado.
- **IA**: Unsloth Studio sobre Vulkan: motor, actualización, modelos del Hub de Hugging Face, prueba de chat, memoria y red.
- **Emuladores**: EmuDeck, o los emuladores uno a uno desde Flathub.
- **Consola**: Steam Big Picture dentro de gamescope, ahora o desde la pantalla de inicio de sesión.
- **ISO**: imágenes de disco montadas a través de udisks.

## Tuner

![la sección Tuner del Control Center de SkillFishOS](/img/control-center-tuner.png)

El interruptor **Governor** de la parte superior de la página enciende nuestro governor de GPU, ahora y en cada arranque: en una instalación nueva está apagado, y hasta entonces la GPU se queda en la frecuencia del driver. La curva es el gráfico: MHz en horizontal, milivoltios en vertical. Arrastra un punto, doble clic para añadir uno, clic derecho para quitarlo, o escribe los números en la tabla junto al gráfico (+ y − añaden y quitan puntos). La línea vertical discontinua es el techo, el punto azul es la GPU ahora mismo. Tres presets: **Cautious 1850** (el punto dulce con el disipador de serie, casi los mismos fotogramas y diez grados menos), **Balanced 2000**, **Performance 2100** (la curva de quince puntos medida en la placa de desarrollo, la que enviamos).

**Aplicar es una prueba.** Una curva que pide muy poca tensión cuelga la placa, y en la BC-250 un cuelgue se arregla desenchufando. Por eso Aplicar arranca la candidata con la curva anterior todavía en disco y cuenta 25 segundos: pulsa Mantener y la candidata se escribe de verdad; no hagas nada, o la placa muere y vuelve, y arranca la curva anterior.

Los paneles se abren cuando hacen falta:

- **CPU**: frecuencia, escalón de undervolt (6,25 mV cada uno) y límite térmico, cada uno con un deslizador y una casilla numérica de paso 1. *Sugerir UV* baja el undervolt de dos en dos escalones con doce segundos de carga por escalón; *Buscar mi máximo* sube de 3600 a 4000 MHz; *Test 60 s* carga los valores actuales. Cada prueba muestra una cuenta atrás y un botón Stop; los valores en prueba nunca se escriben en disco, así que un cuelgue arranca con los anteriores. Por encima de 3500 MHz con ocho núcleos la ganancia es nula: manda el calor.
- **Núcleos**: qué núcleos están activos, SMT, el desbloqueo de los 8 núcleos (6c/12t pasa a 8c/16t, +20 % medido) y *Antes del arranque (EFI)*: el desbloqueo hecho antes de GRUB en un solo arranque, en vez del reinicio extra del servicio dentro del sistema.
- **CU**: las 40 unidades de cálculo como 20 celdas (pares): verde encendida, roja apagada. Escribe cuántas CU quieres (de 8 a 40, en pares) o pulsa las celdas: se puede apagar cualquier par, y al menos uno queda encendido en cada fila. **Mantener al arranque** conserva la elección tras un reinicio. *Probar CU* enciende los pares extra uno a uno bajo vkpeak e informa de errores, para la lotería del silicio.
- **VRAM**: el reparto UMA en la CMOS, aplicado en el próximo arranque. Con los 512 MB dinámicos algunos juegos eligen texturas bajas: si se ven borrosas, prueba 4 o 6 GB fijos. De 512 MB a 12 GB, con los preajustes 512 MB, 1, 2, 4, 6 y 8 GB.
- **Avanzado**: los mandos propios del governor: margen en subida, escalón, confirmaciones en bajada, umbrales térmicos y de potencia, droop.
- **Test**: vkpeak y el registro del asistente.

## Monitor

![la sección Monitor del Control Center de SkillFishOS](/img/control-center-monitor.png)

Un gráfico por magnitud, cada uno con su escala real: temperaturas (CPU, GPU, VRM, sistema, NVMe), frecuencias (CPU media, mínima, máxima, GPU y su techo), carga, potencia, tensiones, ventilador y memoria (RAM, VRAM, GTT), más una barra por hilo. Clic en una entrada de la leyenda para ocultar una línea; pasa el ratón para leer todos los gráficos en el mismo instante. REC escribe un archivo `.sfmon` (CSV) que Abrir recarga con un deslizador; CSV lo exporta para una hoja de cálculo.

## Juegos

![la sección Juegos del Control Center de SkillFishOS](/img/control-center-giochi.png)

- **Driver Vulkan**: nuestra Mesa abre las colas de cómputo que el driver de serie mantiene cerradas en esta GPU: +4 % en Cyberpunk 2077, +12 % con FSR 4 activado. En una BC-250 con el kernel de SkillFishOS ya es el driver de toda la máquina, lanzadores incluidos; desde aquí puedes apagarlo y encenderlo. En otro kernel esas colas cuelgan la GPU, y el interruptor se niega a arrancar ahí. Los programas de 32 bits usan el driver de Debian. La tarjeta muestra el kernel en ejecución.
- **Planificador**: scx_bpfland, cargado solo mientras corre un juego (GameMode lo levanta y lo retira): en Cyberpunk los mínimos (1 %) suben de 64 a 74 fps, la media no cambia. Si el kernel lo expulsa dos veces, el servicio se para hasta que pongas a cero el contador: es la fila «Expulsado por el kernel».
- **FSR 4**: a través de OptiScaler en la ruta DLSS del juego. GE-Proton 11 descarga OptiScaler solo cuando encuentra `PROTON_USE_OPTISCALER=1`, el juego debe ponerse en DLSS, y la biblioteca FSR 4 de AMD (`amdxcffx64.dll`, del driver Windows de AMD) va junto al juego. XeSS, donde un juego lo trae de serie, cuesta lo mismo que FSR 3 a 1080p.
- **Proton**: las versiones actuales de GE-Proton; Instalar descarga una (unos 500 MB) en las carpetas de Steam y Heroic, Predeterminada la elige. Steam debe estar cerrado para que se escriba su predeterminada. En esta placa, de la 11-13 a la 11-20 pueden mostrar defectos en los juegos Direct3D 12, y la página las señala: para la 11-19 y la 11-20 el botón **Corregir Direct3D 12** crea una copia corregida, como `GE-Proton11-20-SkillFish`, que se elige en Steam o Heroic para los juegos que la necesitan.
- **Generación de fotogramas**: FreeFG, para los juegos que elijas. *Descargar FreeFG*, elige el juego en la lista, *Instalar en el juego*; *Quitar del juego* lo retira. Añade fotogramas en pantalla, no capacidad de respuesta: úsalo cuando el juego ya vaya a 40 o más.

## IA

![la sección IA del Control Center de SkillFishOS](/img/control-center-ai.png)

El motor es **Unsloth Studio**: ejecuta modelos GGUF con llama.cpp sobre el backend **Vulkan**, que en la gfx1013 de la BC-250 es el único camino acelerado, porque ROCm no la soporta. Medido en la placa con Qwen3-1.7B Q4_K_M: 210 tokens por segundo frente a 41 solo con la CPU.

- **Motor**: encendido, apagado, al arrancar. Encendido retiene memoria de la GPU, así que se apaga antes de jugar. Al lado están la versión, la comprobación de actualizaciones y *Actualizar*, que vuelve a ejecutar el instalador oficial con el paquete Vulkan de llama.cpp.
- **Acceso**: Unsloth genera una contraseña al azar al instalarse, y se apaga solo al cabo de una hora si no se cambia. El primer acceso se hace aquí: eliges la contraseña de Studio y la clave API se crea a la vez, y se comparte con el Remote Manager.
- **Modelos**: los que hay en disco, con cuantización y tamaño. Para descargar uno hace falta el nombre del repositorio en Hugging Face (por ejemplo `unsloth/Qwen3-4B-GGUF`) y la variante elegida de la lista, con los tamaños.
- **Chat**: una prueba rápida sobre la API compatible con OpenAI (`http://127.0.0.1:8888/v1`), con los tokens por segundo medidos. El chat completo, con archivos y búsqueda, está dentro de Studio.
- **Memoria**: VRAM, GTT, RAM, swap y el presupuesto del modelo. El límite del GTT es un parámetro del kernel: vale desde el siguiente arranque. Desde aquí también apagas el escritorio para dar su memoria al modelo, y con solo el motor eliges el **Contexto**, *Más rápido al modificar código* y *Recordar en el SSD lo que ya ha leído* (ver [IA en el equipo](/es/docs/ai-locale)).
- **Red**: abierto en la red local, Studio responde también a los demás dispositivos de casa, con su propio usuario y contraseña. Los chats en paralelo son los slots de llama-server.

## Ventilador, perfiles y el resto

La página **Ventilador** dibuja la curva dentro del gráfico de los sensores: a esta temperatura el ventilador gira así, con un adelanto para que la velocidad suba antes que la temperatura. Los **Perfiles** mueven el techo dentro de la curva que ya está y ajustan juntos CPU, preset del ventilador y planificador. Las **Instantáneas** son fotos del sistema, tus archivos no se tocan. **IA** retiene la memoria de la GPU mientras está encendida: apágala antes de jugar. **Consola** arranca Steam Big Picture dentro de gamescope sobre el escritorio, o como sesión desde la pantalla de inicio. El **Remote Manager** replica las páginas Tuner, Juegos y Perfiles en un navegador.

## Las demás secciones, de un vistazo

Así se ven cuando las abres.

![la sección Ventilador del Control Center de SkillFishOS](/img/control-center-ventola.png)

![la sección Perfiles del Control Center de SkillFishOS](/img/control-center-profili.png)

![la sección Kernel del Control Center de SkillFishOS](/img/control-center-kernel.png)

![la sección Emuladores del Control Center de SkillFishOS](/img/control-center-emulatori.png)

![la sección Consola del Control Center de SkillFishOS](/img/control-center-console.png)

![la sección ISO del Control Center de SkillFishOS](/img/control-center-iso.png)
