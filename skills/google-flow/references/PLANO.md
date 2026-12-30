# O que o plano do Google dá por mês

Google AI Pro, conferido nas páginas oficiais em 27 e 28/12/2026. Os números mudam, e o que vale é a tela da conta. Para escolher onde criar uma peça, use `google_onde_criar`.

| Onde | O que dá | Na skill |
|---|---|---|
| App Gemini | Foto e vídeo pela janela de 5 h e pela semana, sem número fixo. Um vídeo mediu perto de 15% da janela | `gemini_generate_image`, `gemini_generate_video` |
| Google Vids | [500 segundos de vídeo, 25 avatares, 30 imagens, 50 trilhas de 30 s, 20 músicas e narração sem limite](https://support.google.com/docs/answer/15609411) | `vids_gerar_video`, `vids_gerar_narracao`, `vids_gerar_musica` e `vids_gerar_imagem`. Avatar em `vids_editar`, sem baixar sozinho |
| Flow | [1.000 créditos](https://gemini.google/br/subscriptions/) e imagens com franquia diária | `flow_frames_video`, `flow_generate_image` e outras |
| Flow Music | [10.000 créditos, perto de 2.000 músicas](https://support.google.com/googleone/answer/14534406) | `flow_music_criar` cria e baixa, `flow_music_baixar` só baixa |
| Antigravity | Cota própria, em janela de 5 h e semanal. O limite de imagens não aparece | `antigravity_generate_image`, com ok a cada envio |
| NotebookLM | Mais fontes, perguntas e resumos em áudio que o gratuito | `notebooklm_ler`, `notebooklm_perguntar` |
| Colab | [200 unidades de computação](https://gemini.google/br/subscriptions/), com placa de vídeo na nuvem | Sem ligação |
| Google Fotos | Foto em vídeo, com limite por dia | Sem ligação |
| AI Studio | Limites maiores por modelo, sem saldo na tela | `studio_inspecionar`, `studio_prompt` |

A ajuda do Google tem dois números para vídeo no Vids: a tabela de limites diz 500 segundos e [outra página](https://support.google.com/docs/answer/16143507) fala em 50 vídeos por mês. A tela do Vids mostra o saldo em segundos, e é ele que a skill usa.

## O que já funciona e o que falta testar

| Motor | Gera e baixa sozinho | Prova |
|---|---|---|
| Vídeo no Vids | sim | conta real em 27/12/2026, 3 s em 720p e 8 s em 1080p |
| Imagem no Gemini | sim | conta real |
| Imagem no Antigravity | sim, em cerca de 1K e com ok a cada imagem | conta real, 1024x1024. O agy só cria por um subagente: se a pessoa tem regra sobre isso, cada imagem é uma exceção que ela autoriza |
| Vídeo no Gemini | quando demora, a ferramenta avisa e recupera depois | um vídeo saiu em 23/12/2026. Outro saiu em 27/12/2026. Cinco falharam entre 27 e 30/12/2026, quatro por erro passageiro do Google |
| Narração no Vids | sim | conta real em 29/12/2026, voz Mata, WAV de 2,6 s |
| Música no Vids | sim | conta real em 29/12/2026, clipe de 30 s instrumental, WAV de 28,9 s. A música completa não foi testada |
| Imagem no Vids | gera e fica no documento, sem arquivo | conta real em 29/12/2026, em 16:9. O Google diz que ela é para uso [apenas no Slides e no Vids](https://support.google.com/docs/answer/16091479) |
| Vídeo no Flow em 360p com ampliação para 1080p, ou 720p quando o Flow só oferecer isso | conta real em 30/12/2026: 3 s por 3 créditos, ampliado para 720p sem custo. 1080p não foi oferecido | 1 crédito por segundo em vez de 3, e a ampliação é gratuita até 10 s, segundo a [ajuda](https://support.google.com/flow/answer/16526234). Não fica igual ao 720p nativo |
| Flow Music | baixa sozinho. Criar pela skill não foi testado | conta real em 29/12/2026, WAV de uma música que já existia |

## O que vale ligar depois

1. **Música no app Gemini. Vale, é o próximo.** A tela já é a que a skill dirige, e a [ajuda oficial](https://support.google.com/gemini/answer/16901237) mostra o botão de baixar em MP4 ou MP3.
2. **NotebookLM, resumo em áudio e vídeo. Vale.** O áudio tem [botão Download](https://support.google.com/notebooklm/answer/16212820) e sai em mais de 80 idiomas. É conversa sobre um material, não locução de anúncio. O limite por dia não aparece na página que li.
3. **Voz no AI Studio. Só como reserva.** Os modelos de voz têm [uso gratuito](https://ai.google.dev/gemini-api/docs/pricing), mas o Google usa o conteúdo gratuito para melhorar os produtos dele, e a narração do Vids não tem limite. Imagem não é gratuita lá.
4. **Colab. Não agora.** Serve para render e modelos próprios, não para criar mídia pronta. O [programa de terminal](https://github.com/googlecolab/google-colab-cli) não roda no Windows, e há [relato de conta bloqueada](https://github.com/googlecolab/colabtools/issues/6455) depois de uma repetição automática dele. As [regras](https://research.google.com/colaboratory/faq.html) dão prioridade ao uso interativo.
5. **Google Fotos. Não vale.** A foto em vídeo aparece na [ajuda do celular](https://support.google.com/photos/answer/16763021), e não achei caminho pelo computador. O limite por dia não é informado e não vale em todas as regiões. O Gemini e o Vids já fazem isso.

## Antigravity: o risco

O [FAQ oficial](https://antigravity.google/docs/faq/) permite chamar `agy -p` como ferramenta de outro agente e proíbe usar o login ou os tokens dele em outro programa. A skill só chama o programa oficial. Mesmo assim há [relatos de suspensão](https://discuss.ai.google.dev/t/account-suspended-for-terms-of-service-violation-after-a-day-of-headless-agy-p-use-can-anyone-see-what-i-did-wrong/212134) por uso automático. Segundo o Google, a suspensão vale só para o Antigravity. Conte isso à pessoa antes do primeiro envio.
