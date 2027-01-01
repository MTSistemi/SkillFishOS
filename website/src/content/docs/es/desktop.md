---
title: Escritorio, estética y acceso remoto
description: KDE Plasma 6, la estética steampunk, el HUD del sistema, el bloqueo de la suspensión y el acceso a distancia.
group: Sistema
order: 4
---

SkillFishOS usa **[KDE Plasma 6](https://kde.org/plasma-desktop/)** como entorno de escritorio, vestido con una estética steampunk coherente y un conjunto de ajustes propios de la BC-250.

## Sesiones

La pantalla de acceso (**SDDM**) pide tu contraseña, salvo que hayas elegido la entrada automática durante la instalación. Hay varias sesiones disponibles:

- **KDE Plasma X11** — *por defecto*;
- **KDE Plasma Wayland** — se puede elegir;
- **SkillFishOS Console (Big Picture)** — una sesión de [gamescope](https://github.com/ValveSoftware/gamescope) pensada para el sofá (ver [Juegos](/es/docs/gaming)).

## **Atención:** bloqueo de la suspensión (crítico)

La BC-250 tiene la **suspensión ACPI rota**: si se duerme, **no despierta** y hace falta un reinicio físico (ver [hardware](/es/docs/hardware-bc250)). Por eso SkillFishOS apaga la suspensión del sistema en cada arranque, solo en la BC-250:

```bash
systemctl status skillfish-no-sleep.service
```

Plasma entonces ya no ofrece *Suspender* y no duerme un escritorio inactivo. Es una medida **obligatoria**: una máquina suspendida además queda inalcanzable a distancia. En un PC normal la suspensión funciona como siempre.

## Estética «SkillFish Steampunk»

El aspecto es una paleta coordinada de latón y cobre (acento **`#d8a849`**, superficies oscuras) y se mantiene **del arranque al escritorio**: tema de GRUB, pantalla de Plymouth, saludo de SDDM, fondo con el pez. El paquete de estética incluye:

- **iconos** (`SkillFishSteampunk`, con `breeze-dark` como respaldo) y **cursores** propios;
- un estilo **Kvantum** para las aplicaciones Qt y un **esquema de color** de KDE;
- un **tema de Plasma**, un tema de **Konsole**, botones de ventana y un **aspecto y comportamiento** global (`org.skillfish.steampunk`);
- avatares de usuario con la misma estética y una galería para elegir.

> Los temas **Breeze** de serie siguen instalados como respaldo estructural (en particular aportan el diálogo de cierre de sesión y apagado). No se deben quitar.

## El tema SkillFish Abyss

Desde la 26.12.7 hay un segundo tema: **SkillFish Abyss**, oscuro, con la luz de las aguas profundas e iconos sencillos para el sistema y para nuestros programas. Los demás programas conservan su icono.

Para usarlo: abre el Control Center, página **Estado**, y en *Acciones* elige el **Tema**. O abre **Preferencias del sistema**, luego **Tema global**, elige **SkillFish Abyss** y pulsa **Aplicar**. **SkillFish Steampunk** sigue siendo el predeterminado. El fondo, la pantalla de bloqueo, el HUD, nuestros programas y las páginas del Remote Manager siguen al tema elegido. Desde un terminal:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

Con la 26.12.8 hay otros tres, que se eligen igual:

- **SkillFish Coral**: negro carbón y rojo, con la luz de las brasas;
- **SkillFish Medusa**: índigo y violeta, como una medusa de noche;
- **SkillFish Pearl**: claro, blanco y azul océano.

## HUD del sistema (Conky)

Arriba a la derecha hay un **HUD** de latón hecho con **[Conky](https://github.com/brndnmtthws/conky)** que muestra en tiempo real: barras de CPU por núcleo con MHz, °C y vatios, frecuencia, temperatura y VRAM de la GPU, memoria, disco, ventilador y los **dispositivos Bluetooth conectados** con su nivel de batería (mandos, auriculares…). Los valores vienen de ayudantes propios que leen los sensores del hardware directamente.

## Acceso a distancia

Al escritorio se llega desde el navegador de otro ordenador, a través del [Remote Manager](/es/docs/controllo-remoto): enciéndelo, activa el módulo **Escritorio (KVM)** y abre `https://<ip-de-la-placa>:8443`. Muestra la pantalla real, sin nada que instalar al otro lado. No hay nada más escuchando en la red: el servidor VNC que hay detrás (**[x11vnc](https://github.com/LibVNC/x11vnc)**) solo responde a la propia máquina, y con contraseña.

## Red, audio y aplicaciones

- **Red**: de la conexión por cable se encarga **NetworkManager**, así que se ve y se configura desde las ventanas de Plasma.
- **Audio**: un conjunto completo de **[PipeWire](https://pipewire.org/)** (con soporte de Bluetooth). Ojo: los adaptadores DP→HDMI *activos* pueden romper el audio — ver [Solución de problemas](/es/docs/risoluzione-problemi).
- **Aplicaciones base**: gestor de archivos Dolphin, terminal Konsole, visor de PDF Okular, visor de imágenes Gwenview, archivador Ark, capturas Spectacle. El navegador, la suite ofimática y los lanzadores se eligen en la ventana que se abre en el primer arranque; todo lo demás llega desde el **SkillFishOS Hub**.
- **Aplicaciones propias de SkillFishOS** (agrupadas en el menú **«SkillFishOS»**, instalables y actualizables como `.deb` desde el repositorio firmado): el **[Control Center](/es/docs/control-center)** reúne en una sola ventana Tuner (control de overclock, undervolt, ventilador y CU de la BC-250), Ventilador, Monitor (gráficas en vivo de temperatura, frecuencia, voltaje y ventilador), Juegos, Perfiles, Kernel (elegir el núcleo de arranque y desinstalar los viejos), Instantáneas, AI (modelo de lenguaje local en la GPU integrada, bajo demanda), Emuladores, Console (la sesión «Big Picture» al estilo SteamOS, también desde la pantalla de acceso) e ISO; el **Hub** sigue aparte como centro de software al estilo Discover (APT + Flatpak + Snap) con páginas de aplicación, carrusel de capturas y gestión de las fuentes; **Base** es el vigilante por hardware y detector de cuelgues con aviso en el escritorio, siempre activo en segundo plano.
- **Pantalla**: un servicio (`skillfish-dp-hotswap`) se ocupa de detectar el monitor, necesario porque el HPD del DisplayPort está averiado.

## Fuentes

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
