# O que o plano do Google dá por mês

Google AI Pro, conferido nas páginas oficiais em 27/12/2026. Os números mudam, e o que vale é a tela da conta. Para escolher onde criar uma peça, use `google_onde_criar`.

| Onde | O que dá | Na skill |
|---|---|---|
| App Gemini | Foto e vídeo pela janela de 5 h e pela semana, sem número fixo. Um vídeo mediu perto de 15% da janela | `gemini_generate_image`, `gemini_generate_video` |
| Google Vids | [500 segundos de vídeo, 25 avatares, 30 imagens, 50 trilhas de 30 s, 20 músicas e narração sem limite](https://support.google.com/docs/answer/15609411) | `vids_gerar_video`. Avatar, narração, música e imagem em `vids_editar`, sem baixar sozinho |
| Flow | [1.000 créditos](https://gemini.google/br/subscriptions/) e imagens com franquia diária | `flow_frames_video`, `flow_generate_image` e outras |
| Flow Music | [10.000 créditos, perto de 2.000 músicas](https://support.google.com/googleone/answer/14534406) | `flow_music_criar`. A pessoa baixa e `guardar_audio` arquiva |
| Antigravity | Cota própria, em janela de 5 h e semanal. O limite de imagens não aparece | `antigravity_generate_image`, com ok a cada envio |
| NotebookLM | Mais fontes, perguntas e resumos em áudio que o gratuito | `notebooklm_ler`, `notebooklm_perguntar` |
| Colab | [200 unidades de computação](https://gemini.google/br/subscriptions/), com placa de vídeo na nuvem | Sem ligação |
| Google Fotos | Foto em vídeo, com limite por dia | Sem ligação |
| AI Studio | Limites maiores por modelo, sem saldo na tela | `studio_inspecionar`, `studio_prompt` |

A ajuda do Google tem dois números para vídeo no Vids: a tabela de limites diz 500 segundos e [outra página](https://support.google.com/docs/answer/16143507) fala em 50 vídeos por mês. A tela do Vids mostra o saldo em segundos, e é ele que a skill usa.

## Ordem para ligar o que falta

1. **Vídeo no Vids.** É a maior sobra e a única em que dá para escolher a duração. Gerou, baixou e gastou só os 3 segundos do clipe em 27/12/2026, em 720p. Em 1080p ainda não foi testado.
2. **Narração no Vids.** Sem limite no plano, no lugar da voz pela API com chave, que pode cobrar.
3. **Música no Flow Music.** Falta baixar a faixa sozinho.
4. **Imagem no Antigravity.** Boa para rascunho, em cerca de 1K. Gerou uma imagem de 1024x1024 em 27/12/2026. O agy só cria imagem por um subagente: se a pessoa tem regra sobre subagentes, cada imagem é uma exceção que ela autoriza no chat.
5. **Colab.** Pode servir para render em 3D. Antes, conferir nas regras do Colab se esse uso é aceito e quanto cada placa consome.
6. **NotebookLM e Fotos.** Resumo em áudio e foto em vídeo.

## Antigravity: o risco

O [FAQ oficial](https://antigravity.google/docs/faq/) permite chamar `agy -p` como ferramenta de outro agente e proíbe usar o login ou os tokens dele em outro programa. A skill só chama o programa oficial. Mesmo assim há [relatos de suspensão](https://discuss.ai.google.dev/t/account-suspended-for-terms-of-service-violation-after-a-day-of-headless-agy-p-use-can-anyone-see-what-i-did-wrong/212134) por uso automático. Segundo o Google, a suspensão vale só para o Antigravity. Conte isso à pessoa antes do primeiro envio.
