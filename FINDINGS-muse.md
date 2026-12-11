# Muse (muse.ai) — como funciona por dentro

Mapeado à mão em 11/12/2026, interface em português, plano grátis, no Windows. Nada aqui é API
oficial: são telas e chamadas internas que a Meta pode mudar a qualquer momento.

## Resumo

| Item | O que foi visto |
|---|---|
| Disponível no Brasil | Sim, desde 03/12/2026 (web muse.ai, apps, Mac, WhatsApp) |
| Como se gera | Pedindo ao agente numa conversa. Não há botão de modelo, duração ou formato |
| Vídeo | 8 a 10 s, com som, 9:16 quando pedido; ~2 min do envio ao pronto |
| Cota | Configurações → Geral → Utilização: "Plano gratuito X% usado, redefine em …" e "Tokens adicionais X% usados (restam N tokens)" |
| Gasto medido | 1 vídeo UGC de 10 s = 2–3% do plano grátis semanal (~35–50 vídeos/semana; 2026-12-10: 7% → 10% num vídeo de 51 s de geração). O grátis é gasto antes dos tokens adicionais |
| Verificação anti-robô | Nenhuma vista ao navegar nem ao gerar (sem reCAPTCHA) |
| Recusas | O agente recusa alguns pedidos (ex.: criança gerada, pessoas reais) |
| Edição de um pedaço | Não existe máscara, pincel nem seleção: tudo é pedido por texto e ele refaz a mídia inteira |

## Rotas

| Rota | Tela |
|---|---|
| `/` | Conversa principal + painel da direita (Atividade, Aprovações, Identidade) |
| `/thread/<id>` | Conversa paralela (criada por `Conversas` → `Nova conversa paralela`) |
| `/library/media?view=video` | Biblioteca → Vídeos (`view=image` para imagens). Aceita `&file=/workspace/imagine_media/<nome>.mp4` |
| Configurações (janela) | Geral, Navegador, Conectores, Carteira, Armazenamento seguro, Permissões, Canais, Dispositivos, Dados |

## Rótulos usados pelo módulo

- Caixa de texto: `Mensagem` · anexar: `Anexar arquivo` · ditado: `Ditar uma mensagem`
- Conversa nova: botão `Conversas` → `Nova conversa paralela`
- Mídia pronta na conversa: `Abrir vídeo animado media-generation-…` / `Abrir imagem gerada ….png`
- Visualizador: `Mais opções` (…) → `Salvar` (baixa pelo navegador). Vídeo: Salvar, Excluir, Compartilhar
- Aprovação de conector: cartão com `Criar` / `Sempre permitir` / `Não criar`

## Rede

App Next.js em `https://muse.ai/api/...` (`hatch/vm/wake`, `hatch/token`, `session?vm_state=live`,
`auth/check`). Cada usuário tem uma máquina do agente; os arquivos ficam nela em
`/workspace/imagine_media/` e `/workspace/your_files/`. A mídia chega à página como `blob:`, sem link
mp4 público, por isso o módulo baixa pelo botão `Salvar`, como uma pessoa.

## Levar o vídeo para fora do PC (Google Drive)

1. Configurações → Conectores → Google Drive → `Conectar`. O Google pede acesso a todos os arquivos
   do Drive (ver, editar, criar e apagar). Feito uma vez.
2. Na conversa do vídeo: "Salve este vídeo no meu Google Drive, na pasta X". O agente para em
   `Aprovações` na primeira vez; `Sempre permitir` libera as próximas.
3. Em ~1 min o arquivo aparece no Drive, privado. `drive_folder` em `muse_generate_video` faz isso.

Depois de ligar um conector, o agente pode sugerir tarefas sozinho (vimos uma tarefa aberta sem pedido,
que só preparou opções). Vale olhar a aba Atividade de vez em quando.

## Entrega do arquivo na conversa (2026-12-10)

Um resultado de ferramenta MCP não vira anexo de arquivo no Claude. O cliente mostra
`ImageContent` como imagem; um blob de vídeo (`EmbeddedResource`) é só gravado em disco e chega ao
agente como caminho. Por isso o servidor devolve um `resource_link` por arquivo e o campo `anexar`,
e quem anexa é o agente, com a ferramenta de envio do cliente (`SendUserFile`).

## Roteiro de venda: o que o teste de 2026-12-10 mostrou

Vídeo `20261210-234232` (roteiro padrão, sem fala): o problema durou ~1 s, o antes e depois veio
como movimento de câmera, a análise não percebeu áudio e os rótulos saíram com erros. O pedido
agora: dá 3 s ao problema (gancho 0–2, problema 2–5, solução 5–8, fecho 8–10; o Muse gera no
máximo 10 s), exige câmera parada no mesmo enquadramento com o produto entrando no lugar da
bagunça, pede som ambiente claro e audível (sem fala e sem música) e rótulos em português
correto. Falta confirmar numa geração real.
