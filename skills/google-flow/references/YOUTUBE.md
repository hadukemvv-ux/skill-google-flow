# YouTube: publicar pelo chat

Usa a API oficial do YouTube. Não abre navegador e não pede senha. Escrito e testado em simulação em 30/12/2026, ainda sem publicação de verdade.

## Regras

1. Cada vídeo tem o próprio ok. Mostre canal, título, descrição, visibilidade, hora e arquivo, e espere a pessoa dizer sim para aquele vídeo.
2. O padrão é **privado**. Público só quando a pessoa pedir.
3. Pergunte, não responda por ela: é conteúdo para crianças? Tem cena realista feita ou mudada com IA? Tem publicidade paga?
4. Se a resposta disser para conferir o YouTube Studio, não repita. O mesmo arquivo não é enviado duas vezes.

## Ligar uma vez, umas 10 etapas curtas

A pessoa faz isto na conta Google do canal. O agente explica e espera, não faz por ela.

1. Abra [o console do Google Cloud](https://console.cloud.google.com/projectcreate) e crie um projeto. É grátis, sem cartão.
2. Em **APIs e serviços > Biblioteca**, ative **YouTube Data API v3**.
3. Em **Tela de permissão OAuth**, escolha **Externo** e preencha o nome do app e o e-mail.
4. Na mesma tela, em **Público-alvo**, clique em **Publicar app**. Em modo de teste, o login vence a cada 7 dias.
5. Em **Credenciais > Criar credenciais > ID do cliente OAuth**, escolha **TVs e dispositivos de entrada limitada**.
6. Baixe o arquivo JSON e salve como `.google-flow-mcp\youtube_client.json`, na pasta do usuário do computador. Não mande o arquivo no chat.
7. Peça `youtube_conectar(acao="iniciar")`. A pessoa abre o link no celular, digita o código e escolhe a conta do canal.
8. O Google avisa que o app não foi verificado, porque é um app só dela. Ela confere o nome e segue em **Avançado**.
9. Peça `youtube_conectar(acao="concluir")` e confira o nome do canal com ela.

A permissão pedida é a de gerenciar o YouTube, porque o login pelo celular não oferece uma menor que envie vídeo. A skill só lê o nome do canal, envia vídeo e põe capa.
Para desligar: `youtube_conectar(acao="desligar")`, ou [as conexões da conta Google](https://myaccount.google.com/connections).

## Legendas

`legendas_da_voz(file)` devolve o texto com o tempo de cada palavra, as legendas para o `video_compose` e um `.srt`.
Envia só o som para a API do Google. **Na faixa gratuita, o Google usa o áudio para melhorar os produtos dele.** Avise antes e não mande conversa particular.
