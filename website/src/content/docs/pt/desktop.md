---
title: Área de trabalho, visual e acesso remoto
description: KDE Plasma 6, o visual steampunk, o HUD do sistema, o bloqueio da suspensão e o acesso à distância.
group: Sistema
order: 4
---

O SkillFishOS usa o **[KDE Plasma 6](https://kde.org/plasma-desktop/)** como área de trabalho, vestido com um visual steampunk coerente e um conjunto de ajustes próprios da BC-250.

## Sessões

A tela de acesso (**SDDM**) pede a sua senha, a não ser que você tenha escolhido o login automático durante a instalação. Há várias sessões disponíveis:

- **KDE Plasma X11** — *padrão*;
- **KDE Plasma Wayland** — dá para escolher;
- **SkillFishOS Console (Big Picture)** — uma sessão do [gamescope](https://github.com/ValveSoftware/gamescope) feita para o sofá (veja [Jogos](/pt/docs/gaming)).

## **Atenção:** bloqueio da suspensão (crítico)

A BC-250 tem a **suspensão ACPI quebrada**: se ela dormir, **não acorda** e é preciso um reset (veja [hardware](/pt/docs/hardware-bc250)). Por isso o SkillFishOS desliga a suspensão do sistema a cada boot, só na BC-250:

```bash
systemctl status skillfish-no-sleep.service
```

O Plasma então deixa de oferecer *Suspender* e não suspende uma área de trabalho ociosa. É uma medida **obrigatória**: uma máquina suspensa também fica inalcançável à distância. Num PC comum a suspensão funciona como sempre.

## Visual “SkillFish Steampunk”

O visual é uma paleta combinada de latão e cobre (destaque **`#d8a849`**, superfícies escuras) e se mantém **do boot até a área de trabalho**: tema do GRUB, tela do Plymouth, saudação do SDDM, papel de parede com o peixe. O pacote do visual traz:

- **ícones** (`SkillFishSteampunk`, com `breeze-dark` como reserva) e **cursores** próprios;
- um estilo **Kvantum** para os aplicativos Qt e um **esquema de cores** do KDE;
- um **tema do Plasma**, um tema do **Konsole**, botões de janela e um **aspecto e comportamento** global (`org.skillfish.steampunk`);
- avatares de usuário no mesmo estilo e uma galeria para escolher.

> Os temas **Breeze** de fábrica continuam instalados como reserva estrutural (em especial, são eles que dão a janela de sair e desligar). Não devem ser removidos.

## O tema SkillFish Abyss

Desde a 26.12.7 há um segundo tema: **SkillFish Abyss**, escuro, com a luz das águas profundas e ícones simples para o sistema e para os nossos programas. Os outros programas mantêm o ícone deles.

Para usá-lo: abra o Control Center, página **Estado**, e em *Ações* escolha o **Tema**. Ou abra as **Configurações do Sistema**, depois **Tema global**, escolha **SkillFish Abyss** e clique em **Aplicar**. **SkillFish Steampunk** continua sendo o padrão. O papel de parede, a tela de bloqueio, o HUD, os nossos programas e as páginas do Remote Manager seguem o tema escolhido. Pelo terminal:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

A 26.12.8 traz mais três, escolhidos do mesmo jeito:

- **SkillFish Coral**: preto carvão e vermelho, com a luz das brasas;
- **SkillFish Medusa**: índigo e violeta, como uma medusa à noite;
- **SkillFish Pearl**: claro, branco e azul oceano.

## HUD do sistema (Conky)

No canto superior direito há um **HUD** em latão feito com o **[Conky](https://github.com/brndnmtthws/conky)**, mostrando em tempo real: barras de CPU por núcleo com MHz, °C e watts, frequência, temperatura e VRAM da GPU, memória, disco, ventoinha e os **dispositivos Bluetooth conectados** com o nível de bateria (controles, fones…). Os valores vêm de auxiliares próprios que leem os sensores do hardware diretamente.

## Acesso à distância

A área de trabalho é acessada pelo navegador de outro computador, através do [Remote Manager](/pt/docs/controllo-remoto): ligue-o, ative o módulo **Área de trabalho (KVM)** e abra `https://<ip-da-placa>:8443`. Ele mostra a tela real, sem nada para instalar do outro lado. Mais nada fica escutando na rede: o servidor VNC por trás dele (**[x11vnc](https://github.com/LibVNC/x11vnc)**) responde só à própria máquina, com senha.

## Rede, áudio e aplicativos

- **Rede**: a conexão por cabo é cuidada pelo **NetworkManager**, então aparece e se configura pelas janelas do Plasma.
- **Áudio**: um conjunto completo de **[PipeWire](https://pipewire.org/)** (com suporte a Bluetooth). Atenção: adaptadores DP→HDMI *ativos* podem quebrar o áudio — veja [Solução de problemas](/pt/docs/risoluzione-problemi).
- **Aplicativos básicos**: gerenciador de arquivos Dolphin, terminal Konsole, leitor de PDF Okular, visualizador de imagens Gwenview, compactador Ark, capturas Spectacle. O navegador, a suíte de escritório e os lançadores são escolhidos na janela que se abre na primeira inicialização; todo o resto vem do **SkillFishOS Hub**.
- **Aplicativos próprios do SkillFishOS** (reunidos no menu **“SkillFishOS”**, instaláveis e atualizáveis como `.deb` pelo repositório assinado): o **[Control Center](/pt/docs/control-center)** reúne numa janela só o Tuner (controle de overclock, undervolt, ventoinha e CU da BC-250), Ventoinha, Monitor (gráficos ao vivo de temperatura, frequência, tensão e ventoinha), Jogos, Perfis, Kernel (escolher o kernel de boot e desinstalar os antigos), Snapshots, AI (modelo de linguagem local na GPU integrada, quando você quiser), Emuladores, Console (a sessão “Big Picture” no estilo SteamOS, também pela tela de acesso) e ISO; o **Hub** continua à parte como central de programas no estilo Discover (APT + Flatpak + Snap) com páginas de aplicativo, carrossel de capturas e gestão das fontes; o **Base** é o vigia por hardware e detector de travamentos com aviso na área de trabalho, sempre ativo em segundo plano.
- **Vídeo**: um serviço (`skillfish-dp-hotswap`) cuida da detecção do monitor, necessário porque o HPD do DisplayPort é defeituoso.

## Fontes

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
