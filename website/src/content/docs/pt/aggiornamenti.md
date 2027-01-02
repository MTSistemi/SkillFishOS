---
title: Atualizações e repositório
description: Como o SkillFishOS se atualiza com segurança, sem ser quebrado por uma atualização.
group: Uso
order: 4
---

O SkillFishOS é baseado no **Debian 13** (*stable*), com as suas atualizações de segurança e, para gráficos e áudio, os pacotes mais novos dos *backports*. As imagens até a 26.06.5 eram construídas sobre o Debian sid, o ramo de desenvolvimento: a página **Estado** do Control Center diz em qual base você está e oferece a mudança. Num hardware “exótico” como a BC-250, uma atualização ruim (do Mesa, do firmware ou do kernel) ainda pode quebrar o sistema. O SkillFishOS enfrenta isso com duas ferramentas.

## 1. Componentes próprios, de um repositório dedicado

As partes mais delicadas são compiladas e distribuídas por **nós**, a partir de um **repositório APT próprio e assinado**:

- o **[kernel](/pt/docs/kernel)** otimizado (imagem e cabeçalhos);
- o **governador V/F** e as ferramentas de overclock;
- os **aplicativos próprios** [Control Center](/pt/docs/control-center);
- o **visual steampunk** e a **identidade**;
- a configuração do sistema.

Publicar um componente pelo nosso próprio repositório significa que podemos **testá-lo antes** no hardware real e atualizá-lo **só quando traz benefício**, não toda vez que algo muda lá em cima.

## 2. As partes frágeis não mudam sozinhas

Alguns pacotes que vêm do Debian são sensíveis neste hardware. Cada um é protegido à sua maneira:

- **o kernel**: o nosso fica retido (`apt-mark hold`) e só muda quando publicamos um novo (veja [kernel](/pt/docs/kernel));
- **Mesa e os drivers Vulkan (RADV)**: a nossa fica numa pasta própria, `/opt/skillfish-gfx1013`, por isso uma atualização da Mesa do Debian não a substitui;
- **KDE Plasma**: uma atualização que removeria a área de trabalho é recusada;
- **Discover**: fica de fora (**fixação do APT**, prioridade -1), porque oferecia exatamente esse tipo de atualização. O Hub tomou o lugar dele.

Todo o resto continua chegando do Debian como sempre.

## Como atualizar

Abra o **SkillFishOS Hub** e clique em **Atualizar tudo**: ele cuida de **APT, Flatpak, Snap e firmware** num só lugar. Pelo terminal, como em qualquer sistema Debian:

```bash
sudo apt update && sudo apt full-upgrade
```

Graças aos ganchos do [Snapper](/pt/docs/storage-snapshot), um snapshot Btrfs é criado **antes e depois** de cada atualização. Se algo der errado, abra o Control Center → **Snapshots**, escolha o de antes da atualização e clique em **Voltar para este**.

> Resumindo: **nós** damos um kernel, um driver, aplicativos e temas testados; o **Debian** dá o resto do software atualizado; as partes frágeis são protegidas uma a uma; o **Btrfs** é a rede de segurança.

## O repositório oficial

O repositório APT do SkillFishOS está **no ar**, assinado com GPG e hospedado no **GitHub Pages** (suíte `aetherium`):

```bash
# 1. importar a chave de assinatura
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. acrescentar o repositório
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. instalar ou atualizar o kernel pelo apt
sudo apt update && sudo apt install skillfishos-kernel
```

As compilações recentes do SkillFishOS já vêm com ele **pré-configurado**; caso contrário, os comandos acima resolvem. O [kernel](/pt/docs/kernel) (imagem de 152 MB) é publicado como *release asset* do GitHub: o pequeno pacote `skillfishos-kernel` baixa e instala sozinho, então a atualização continua passando pelo `apt`. O repositório é gerenciado com o **[reprepro](https://salsa.debian.org/debian/reprepro)** e o cliente confere a assinatura pelo *keyring* dedicado.

## Fontes

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [Fixação do APT — manual do Debian](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — gestão do repositório APT
- [Snapper](http://snapper.io/) — snapshots antes e depois do APT
