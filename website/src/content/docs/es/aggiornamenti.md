---
title: Actualizaciones y repositorio
description: Cómo se actualiza SkillFishOS sin que una actualización lo rompa.
group: Uso
order: 4
---

SkillFishOS se basa en **Debian 13** (*stable*), con sus actualizaciones de seguridad y, para los gráficos y el audio, los paquetes más nuevos de sus *backports*. Las imágenes hasta la 26.06.5 se construían sobre Debian sid, la rama de desarrollo: la página **Estado** del Control Center dice sobre qué base estás y ofrece el paso. En hardware «exótico» como la BC-250, una actualización mala (de Mesa, del firmware o del núcleo) puede romper el sistema igualmente. SkillFishOS lo aborda con dos herramientas.

## 1. Componentes propios, desde un repositorio dedicado

Las partes más delicadas las compilamos y distribuimos **nosotros**, desde un **repositorio APT propio y firmado**:

- el **[núcleo](/es/docs/kernel)** optimizado (imagen y cabeceras);
- el **gobernador V/F** y las herramientas de overclock;
- las **aplicaciones propias** [Control Center](/es/docs/control-center);
- la **estética steampunk** y la **identidad visual**;
- la configuración del sistema.

Publicar un componente desde nuestro propio repositorio significa que podemos **probarlo antes** en el hardware real y actualizarlo **solo cuando aporta algo**, no cada vez que cambia algo aguas arriba.

## 2. Las piezas frágiles no se mueven solas

Algunos paquetes que vienen de Debian son delicados en este hardware. Cada uno está protegido a su manera:

- **el núcleo**: el nuestro está retenido (`apt-mark hold`) y solo cambia cuando publicamos uno nuevo (ver [núcleo](/es/docs/kernel));
- **Mesa y los controladores Vulkan (RADV)**: la nuestra vive en una carpeta propia, `/opt/skillfish-gfx1013`, así que una actualización de la Mesa de Debian no la sustituye;
- **KDE Plasma**: una actualización que quitaría el escritorio se rechaza;
- **Discover**: se queda fuera (**fijado de APT**, prioridad -1), porque ofrecía justo ese tipo de actualización. El Hub ocupó su lugar.

Todo lo demás sigue llegando de Debian como siempre.

## Cómo actualizar

Abre el **SkillFishOS Hub** y pulsa **Actualizar todo**: se encarga de **APT, Flatpak, Snap y el firmware** en un solo sitio. Desde la terminal, como en cualquier sistema Debian:

```bash
sudo apt update && sudo apt full-upgrade
```

Gracias a los enganches de [Snapper](/es/docs/storage-snapshot), se crea una instantánea Btrfs **antes y después** de cada actualización. Si algo sale mal, abre Control Center → **Instantáneas**, elige la de antes de la actualización y pulsa **Volver a esta**.

> En resumen: **nosotros** damos un núcleo, un controlador, unas aplicaciones y unos temas probados; **Debian** da el resto del software actualizado; las piezas frágiles están protegidas una a una; **Btrfs** es la red de seguridad.

## El repositorio oficial

El repositorio APT de SkillFishOS está **en marcha**, firmado con GPG y alojado en **GitHub Pages** (suite `aetherium`):

```bash
# 1. importar la clave de firma
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. añadir el repositorio
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. instalar o actualizar el núcleo con apt
sudo apt update && sudo apt install skillfishos-kernel
```

Las compilaciones recientes de SkillFishOS lo traen **ya configurado**; si no, las órdenes de arriba lo dejan listo. El [núcleo](/es/docs/kernel) (imagen de 152 MB) se publica como *release asset* de GitHub: el diminuto paquete `skillfishos-kernel` lo descarga e instala solo, así que la actualización sigue pasando por `apt`. El repositorio se gestiona con **[reprepro](https://salsa.debian.org/debian/reprepro)** y el cliente comprueba la firma con el *keyring* dedicado.

## Fuentes

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [Fijado de APT — manual de Debian](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — gestión del repositorio APT
- [Snapper](http://snapper.io/) — instantáneas antes y después de APT
