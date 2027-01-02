---
title: "Control Center"
description: "Todas as ferramentas do SkillFishOS numa janela: Tuner, Ventoinha, Monitor, Jogos, Perfis, Kernel, Snapshots, IA, Emuladores, Consola, ISO."
group: Uso
order: 4
---

Todas as ferramentas do SkillFishOS estão numa janela. Abre-se pelo menu (SkillFishOS → Control Center) ou com `skillfish-control-center`. Também se conduz com o comando: cruz ou alavanca para mover, A confirma, B volta, LB e RB mudam de secção.

![a secção Estado do Control Center do SkillFishOS](/img/control-center-stato.png)

## As secções

- **Estado**: um número por cartão: frequência e teto da GPU, CPU, unidades de cálculo, ventoinha, kernel, governor, driver Vulkan, se a última inicialização seguiu um encerramento limpo. Em *Ações* você escolhe o **Tema** da área de trabalho.
- **Tuner**: a curva tensão/frequência do governor da GPU, a CPU, os núcleos, as unidades de cálculo, a VRAM.
- **Ventoinha**: a curva da ventoinha com o avanço, os sensores de origem, os limites de segurança, o teste PWM.
- **Monitor**: todas as leituras, um gráfico por unidade, mais as barras de frequência por thread. REC grava, CSV exporta.
- **Jogos**: a nossa Mesa por lançador ou para todo o sistema, o escalonador scx_bpfland, FSR 4, instalação e predefinição do GE-Proton.
- **Perfis**: teto, CPU, ventoinha e escalonador num clique; guarde os seus.
- **Kernel**: os kernels instalados, o predefinido, arrancar uma vez, desinstalar.
- **Snapshots**: os snapshots do sistema e a manutenção btrfs agendada.
- **IA**: Unsloth Studio em Vulkan: motor, atualização, modelos do Hub da Hugging Face, teste de chat, memória e rede.
- **Emuladores**: EmuDeck, ou os emuladores um a um a partir do Flathub.
- **Consola**: Steam Big Picture dentro do gamescope, agora ou a partir do tela de início de sessão.
- **ISO**: imagens de disco montadas através do udisks.

## Tuner

![a secção Tuner do Control Center do SkillFishOS](/img/control-center-tuner.png)

O interruptor **Governor** no topo da página liga o nosso governor de GPU, agora e em cada inicialização: numa instalação nova está desligado, e até lá a GPU fica na frequência do driver. A curva é o gráfico: MHz na horizontal, milivolts na vertical. Arraste um ponto, duplo clique para acrescentar um, clique direito para o retirar, ou escreva os números na tabela ao lado do gráfico (+ e − acrescentam e retiram pontos). A linha vertical a tracejado é o teto, o ponto azul é a GPU neste momento. Três presets: **Cautious 1850** (o ponto ideal com o dissipador de série, quase os mesmos fotogramas e dez graus a menos), **Balanced 2000**, **Performance 2100** (a curva de quinze pontos medida na placa de desenvolvimento, a que enviamos).

**Aplicar é uma prova.** Uma curva que pede pouca tensão bloqueia a placa, e na BC-250 um bloqueio resolve-se a tirar a ficha. Por isso Aplicar arranca a candidata com a curva anterior ainda no disco e conta 25 segundos: carregue em Manter e a candidata fica escrita de vez; não faça nada, ou a placa morre e volta, e arranca a curva anterior.

Os painéis abrem-se quando são precisos:

- **CPU**: frequência, degrau de undervolt (6,25 mV cada) e limite térmico, cada um com um cursor e uma caixa numérica de passo 1. *Sugerir UV* desce o undervolt dois degraus de cada vez com doze segundos de carga por degrau; *Encontrar o máximo* sobe de 3600 a 4000 MHz; *Teste 60 s* carrega os valores atuais. Cada prova mostra uma contagem decrescente e um botão Stop; os valores em prova nunca são escritos no disco, por isso um bloqueio arranca com os anteriores. Acima de 3500 MHz com oito núcleos o ganho é nulo: manda o calor.
- **Núcleos**: que núcleos estão ativos, SMT, o desbloqueio dos 8 núcleos (6c/12t passa a 8c/16t, +20 % medido) e *Antes da inicialização (EFI)*: o desbloqueio feito antes do GRUB em uma só inicialização, em vez do reinício extra do serviço dentro do sistema.
- **CU**: as 40 unidades de cálculo em 20 células (pares): verde ligada, vermelha desligada. Escreva quantas CU quer (de 8 a 40, aos pares) ou clique nas células: qualquer par pode ser desligado, e pelo menos um fica ligado em cada linha. **Manter na inicialização** conserva a escolha depois de reiniciar. *Testar CU* liga os pares extra um a um sob o vkpeak e reporta erros, para a lotaria do silício.
- **VRAM**: a divisão UMA no CMOS, aplicada na próxima inicialização. Com os 512 MB dinâmicos alguns jogos escolhem texturas baixas: se estiverem desfocadas, experimente 4 ou 6 GB fixos. Vai de 512 MB a 12 GB, com as predefinições 512 MB, 1, 2, 4, 6 e 8 GB.
- **Avançado**: os botões do próprio governor: margem a subir, degrau, confirmações a descer, limiares térmicos e de potência, droop.
- **Teste**: vkpeak e o registo do assistente.

## Monitor

![a secção Monitor do Control Center do SkillFishOS](/img/control-center-monitor.png)

Um gráfico por grandeza, cada um com a sua escala real: temperaturas (CPU, GPU, VRM, sistema, NVMe), frequências (CPU média, mínima, máxima, GPU e o seu teto), carga, potência, tensões, ventoinha e memória (RAM, VRAM, GTT), mais uma barra por thread. Clique numa entrada da legenda para esconder uma linha; passe o rato para ler todos os gráficos no mesmo instante. REC escreve um arquivo `.sfmon` (CSV) que Abrir recarrega com um cursor; CSV exporta-o para uma folha de cálculo.

## Jogos

![a secção Jogos do Control Center do SkillFishOS](/img/control-center-giochi.png)

- **Driver Vulkan**: a nossa Mesa abre as filas de cálculo que o driver de série mantém fechadas nesta GPU: +4 % no Cyberpunk 2077, +12 % com FSR 4 ligado. Numa BC-250 com o kernel do SkillFishOS já é o driver de toda a máquina, lançadores incluídos; a partir daqui pode desligá-lo e ligá-lo. Noutro kernel essas filas bloqueiam a GPU, e o interruptor recusa-se a arrancar aí. Os programas de 32 bits usam o driver do Debian. O cartão mostra o kernel em execução.
- **Escalonador**: scx_bpfland, carregado só enquanto corre um jogo (o GameMode lança-o e retira-o): no Cyberpunk os mínimos (1%) sobem de 64 para 74 fps, a média não muda. Se o kernel o expulsar duas vezes, o serviço pára até repor o contador a zero: é a linha «Expulso pelo kernel».
- **FSR 4**: através do OptiScaler no caminho DLSS do jogo. O GE-Proton 11 descarrega o OptiScaler sozinho quando encontra `PROTON_USE_OPTISCALER=1`, o jogo tem de ficar em DLSS, e a biblioteca FSR 4 da AMD (`amdxcffx64.dll`, do driver Windows da AMD) vai ao lado do jogo. O XeSS, onde um jogo o traz de série, custa o mesmo que o FSR 3 a 1080p.
- **Proton**: as versões atuais do GE-Proton; Instalar descarrega uma (cerca de 500 MB) para as pastas do Steam e do Heroic, Predefinida escolhe-a. O Steam tem de estar fechado para que a sua predefinição seja escrita. Nesta placa, da 11-13 à 11-20 podem mostrar defeitos nos jogos Direct3D 12, e a página as assinala: para a 11-19 e a 11-20 o botão **Corrigir Direct3D 12** cria uma cópia corrigida, como `GE-Proton11-20-SkillFish`, a escolher no Steam ou no Heroic para os jogos que precisam dela.
- **Geração de fotogramas**: FreeFG, para os jogos que escolher. *Transferir FreeFG*, escolha o jogo na lista, *Instalar no jogo*; *Remover do jogo* retira-o. Acrescenta fotogramas no tela, não capacidade de resposta: use-o quando o jogo já corre a 40 ou mais.

## IA

![a secção IA do Control Center do SkillFishOS](/img/control-center-ai.png)

O motor é o **Unsloth Studio**: corre modelos GGUF com o llama.cpp sobre o backend **Vulkan**, que na gfx1013 da BC-250 é o único caminho acelerado, porque o ROCm não a suporta. Medido na placa com Qwen3-1.7B Q4_K_M: 210 tokens por segundo contra 41 só com a CPU.

- **Motor**: ligado, desligado, na inicialização. Ligado ocupa memória da GPU, por isso desliga-se antes de jogar. Ao lado estão a versão, a verificação de atualizações e *Atualizar*, que executa de novo o instalador oficial com o pacote Vulkan do llama.cpp.
- **Acesso**: o Unsloth gera uma senha ao acaso quando se instala, e desliga-se sozinho ao fim de uma hora se ela não for mudada. O primeiro acesso faz-se aqui: escolhes a senha do Studio e a chave API é criada com ela, e partilhada com o Remote Manager.
- **Modelos**: os que estão em disco, com quantização e tamanho. Para baixar um é preciso o nome do repositório na Hugging Face (por exemplo `unsloth/Qwen3-4B-GGUF`) e a variante escolhida da lista, com os tamanhos.
- **Chat**: um teste rápido sobre a API compatível com OpenAI (`http://127.0.0.1:8888/v1`), com os tokens por segundo medidos. O chat completo, com arquivos e pesquisa, está dentro do Studio.
- **Memória**: VRAM, GTT, RAM, swap e o orçamento do modelo. O limite do GTT é um parâmetro do kernel: vale a partir da próxima inicialização. A partir daqui também encerra a área de trabalho para dar a memória dela ao modelo, e só com o motor escolhe o **Contexto**, *Mais rápido ao alterar código* e *Lembrar no SSD o que já leu* (veja [IA no aparelho](/pt/docs/ai-locale)).
- **Rede**: aberto na rede local, o Studio responde também aos outros dispositivos de casa, com usuário e senha próprios. Os chats em paralelo são os slots do llama-server.

## Ventoinha, perfis e o resto

A página **Ventoinha** desenha a curva dentro do gráfico dos sensores: a esta temperatura a ventoinha roda assim, com um avanço para que a velocidade suba antes da temperatura. Os **Perfis** movem o teto dentro da curva que já existe e definem em conjunto CPU, preset da ventoinha e escalonador. Os **Snapshots** são fotografias do sistema, os seus arquivos não são tocados. **IA** retém a memória da GPU enquanto está ligada: desligue-a antes de jogar. **Consola** arranca o Steam Big Picture dentro do gamescope por cima da área de trabalho, ou como sessão a partir do tela de início. O **Remote Manager** replica as páginas Tuner, Jogos e Perfis num navegador.

## As outras secções, num relance

É assim que aparecem quando as abres.

![a secção Ventoinha do Control Center do SkillFishOS](/img/control-center-ventola.png)

![a secção Perfis do Control Center do SkillFishOS](/img/control-center-profili.png)

![a secção Kernel do Control Center do SkillFishOS](/img/control-center-kernel.png)

![a secção Emuladores do Control Center do SkillFishOS](/img/control-center-emulatori.png)

![a secção Consola do Control Center do SkillFishOS](/img/control-center-console.png)

![a secção ISO do Control Center do SkillFishOS](/img/control-center-iso.png)
