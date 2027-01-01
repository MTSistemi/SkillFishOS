---
title: Início rápido
description: Seus primeiros 10 minutos com o SkillFishOS — do primeiro boot ao primeiro jogo.
group: Introdução
order: 3
---

Você instalou o SkillFishOS (veja [Instalação](/pt/docs/installazione)) e está no primeiro boot. Esta página é uma **lista rápida** para começar já.

## Em uma linha

> Liga → escolhe seus programas → liga o governador da GPU → conecta um controle → adiciona seus jogos → joga. Sem terminal.

## 1. Primeiro boot

No primeiro boot você encontra uma área de trabalho **KDE Plasma 6** com visual steampunk, o nosso kernel, o nosso driver gráfico, as 40 unidades de computação e os snapshots **já ativos**. No canto superior direito, o **HUD** mostra em tempo real CPU, GPU, temperaturas, memória, ventoinha e dispositivos Bluetooth conectados.

Uma janela pergunta **quais programas você quer**: Steam, Heroic, um navegador e mais alguns. Os de costume já vêm marcados: confira a lista e confirme. Eles são baixados da internet, então conecte-se à rede antes (próximo passo).

## 2. Conecte-se à rede

A rede por cabo é gerenciada pelo NetworkManager e já está pronta. Para Wi-Fi e Bluetooth use o ícone de rede no painel. A conexão é necessária para a Steam, as atualizações e a IA local.

## 3. Conecte um controle

| Controle | Como |
|---|---|
| **DualShock 4** | Por Bluetooth: segure **Share + PS** até piscar e pareie pelo ícone do Bluetooth. Ele tem **giroscópio**. |
| **Controle genérico** | Por **USB** com um cabo **de dados** (não só de carga): aparece como um controle de Xbox 360. |

Detalhes e solução de problemas → [Jogos](/pt/docs/gaming) e [Solução de problemas](/pt/docs/risoluzione-problemi).

## 4. Adicione seus jogos

- **Steam** e **Epic / GOG** (pelo [Heroic](/pt/docs/gaming)) estão entre os programas da janela da primeira inicialização. Entre na sua conta e instale seus jogos: os títulos de Windows rodam pelo **Proton**.
- **Emulação** → abra o Control Center → **Emuladores**, inicie o **EmuDeck**, escolha os emuladores e jogue pela interface **ES-DE**. As ROMs, as BIOS e as chaves são você quem coloca (veja a nota legal em [Jogos](/pt/docs/gaming)).

## 5. Ligue o governador da GPU

Numa instalação nova a GPU roda na frequência do driver, que é segura em qualquer placa e mais lenta do que ela pode ser. Abra o **[Tuner](/pt/docs/control-center)** no Control Center e ligue o **Governor**: ele usa a nossa curva, com teto de 2100 MHz. Se a sua refrigeração é modesta, escolha um perfil mais baixo:

**Cautious → Balanced → Performance**

Quando você muda a curva, o Tuner **testa-a na sua própria BC-250** por 25 segundos e **volta atrás sozinho** se a placa não aguentar (veja [GPU e overclock](/pt/docs/gpu-overclock)). Na mesma página, **Núcleos** → **Desbloquear os 8 núcleos** leva a CPU de 6 para 8 núcleos.

## 6. (Opcional) Ligar a IA local

Quando quiser um assistente de IA que funcione sem internet, abra o Control Center → **AI** e clique em **Instalar**: ele baixa o [Unsloth Studio](/pt/docs/ai-locale). Lembre-se: IA e jogos pesados **não** combinam ao mesmo tempo (dividem GPU e memória). Com o motor desligado, a GPU volta inteira para os jogos.

## Coisas para saber desde já

- **Não reative a suspensão**: na BC-250 ela está quebrada e a placa não acorda (veja [Área de trabalho](/pt/docs/desktop)).
- Use um monitor com **DisplayPort** ou um adaptador **passivo**; adaptadores DP→HDMI **ativos** quebram o áudio.
- Você tem uma **rede de segurança**: um snapshot Btrfs é tirado antes e depois de cada atualização; se algo der errado, abra o Control Center → **Snapshots** e clique em **Voltar para este** (veja [Armazenamento e snapshots](/pt/docs/storage-snapshot)).

## E agora?

- Quer entender **o que** está usando? → [Hardware BC-250](/pt/docs/hardware-bc250)
- Quer os **números** reais de desempenho? → [Desempenho e testes](/pt/docs/prestazioni)
- Tem uma **dúvida** rápida? → [Perguntas frequentes](/pt/docs/faq)
- Um **termo** que não conhece? → [Glossário](/pt/docs/glossario)
