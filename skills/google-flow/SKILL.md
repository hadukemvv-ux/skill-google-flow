---
name: google-flow
description: >
  Gera e edita imagens e gera vídeos no Google Flow (flow.google.com) usando a
  sessão logada do próprio usuário, por meio de um navegador que o agente controla.
  Use quando pedirem imagem, edição de imagem ou vídeo "pelo Flow", ou vídeo barato
  (o Flow custa muito menos crédito que o Gemini). O agente abre o Flow, escreve o
  prompt, escolhe o modelo, dispara a geração, OLHA o resultado e itera.
---

# Google Flow

Ferramenta **não oficial**: dirige a interface web do Flow com a sessão do usuário.
Não há API nem chave. Gasta a cota do plano do usuário. Pode quebrar quando o Google
mudar o site. Use só na conta do próprio usuário.

## Pré-requisitos

- O agente precisa de um **navegador que ele controle** (ex.: o painel de navegador do
  Claude) e o usuário precisa estar **logado em `gemini.google.com` / `flow.google.com`**
  nesse navegador. Se não estiver, peça para o usuário logar; não digite senha nem código.
- Toda **geração** passa por um reCAPTCHA que a própria página resolve. Por isso isto
  **não funciona por script headless** — tem que ser num navegador real e logado.

## Fluxo geral

1. Abra `https://flow.google.com`. Se cair em `/about`, clique em **"Criar com o Google Flow"**.
2. Abra um projeto: clique em **"Novo projeto"** (ou um projeto existente). A URL vira
   `/project/<id>`.
3. Na barra de baixo há a caixa **"O que quer criar?"**, um botão de **definições**
   (engrenagem) e o botão **"Iniciar geração"**.
4. Escreva o prompt, ajuste as definições, dispare, **espere**, e **olhe a imagem/vídeo**
   gerado antes de dizer que terminou. Itere se não ficou bom.

> **Sempre confira o custo antes de disparar.** O modo (Imagem/Vídeo) e o modelo
> **persistem entre projetos**: se a última geração foi vídeo, um projeto novo abre em
> vídeo. Abra as definições e leia a linha **"A geração vai usar N créditos"**. Para
> imagem tem que estar **0**. Se não estiver, troque para **Imagem** antes de clicar.

## Gerar imagem

- Nas definições, deixe o modo em **Imagem**. Modelo padrão: **Nano Banana 3**.
- Opções: resolução **1K/2K**, nível de raciocínio **Baixo/Médio/Alto**, quantidade
  **x1–x4**, proporção **16:9 / 9:16**.
- **Custo: 0 créditos** no plano PRO (imagem é ilimitada; pode haver limite diário,
  não confirmado).
- Escreva o prompt, clique em **Iniciar geração**. A imagem aparece em ~20–30 s
  (antes disso fica um placeholder borrado; não confunda com o resultado).
- Baixe pelo botão **Transferir** (ícone de download) do item: baixa direto, sem menu,
  para a pasta **Downloads** do usuário, com nome tipo `Ceramic_owl_reading_newspaper_<id>.jpg`
  (JPG, 2720×1530 em 2K 16:9). O arquivo mantém a data de criação da imagem, então
  procure pelo nome, não pela data de modificação.

## Editar imagem (por texto)

1. Abra a imagem (clique nela). A URL vira `/edit/<mediaId>`.
2. Clique em **Editar**. Na caixa **"O que quer alterar?"** descreva a mudança
   (ex.: "make the frog wear a tiny red beanie").
3. **Iniciar geração**. Gera uma nova versão a partir da original. **Custo: 0 créditos.**
4. Saia com **"Edição concluída"**.

## Gerar vídeo (imagem → vídeo / Animar)

1. Abra a imagem e clique em **Animar** (ou mude o modo para **Vídeo** nas definições).
2. Escolha o **modelo** no seletor:
   - **Veo 3.1 - Lite** → **10 créditos**. Recomendado para custo.
   - **Omni 1.2 Flash** → 360p/720p, 8 s → **24 créditos** (720p).
3. Na caixa **"Como é que esta imagem se deve mover?"** descreva o movimento (e peça o
   áudio no prompt, ex.: "a soft ukulele melody plays" — o Veo gera som junto).
4. **Iniciar geração.** O vídeo é **assíncrono**: dispara e fica pronto em ~30–60 s.
   Confira na biblioteca do projeto. Um clipe de 8 s / 720p ficou pronto em ~30–40 s nos testes.

Modos extra de vídeo: **Frames** (imagem inicial/final) e **Ingredientes** (referências).

## Cota de créditos

- No painel da conta (avatar, canto superior): mostra **"N créditos do Google Flow"** e a
  data de reposição (ciclo semanal/mensal, **não diário**).
- Imagem e edição não consomem créditos; vídeo sim.
- **Flow vs Gemini:** o mesmo vídeo custa ~10 créditos no Flow e ~360 na cota do Gemini.
  Para vídeo, prefira o Flow.

## Dicas de prompt

- **Números batem adjetivos:** "lente a 15 cm do rosto", "fisheye 12 mm", em vez de "close".
- **Uma referência por função:** diga para que serve cada imagem.
- **Pose como imagem**, não só em palavras.
- Peça também **o que NÃO quer** (sardas, texto legível, dedos a mais).
- Prompts muito longos às vezes voltam como texto; mantenha focado.

## Segurança

- Nunca imprima, leia em voz alta nem salve os cookies/credenciais da sessão.
- Não torne nada público nem baixe arquivos sem o usuário pedir.
- Links de imagem do Flow (`flow-content.google/...`) são assinados e expiram; não os exponha.

## Referência técnica

As chamadas internas (RPCs `ogiZ0b`, `eb1hJf`, `jwpduf`, `nzlxg`), os custos e o bloqueio
de reCAPTCHA estão documentados em [`../../FINDINGS.md`](../../FINDINGS.md).
