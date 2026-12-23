"""Offline discovery. No launch, authentication or generation."""
import shutil

LABS = {
    "Pomelli": ("restaurantes e campanhas", "Fotos aprovadas em vídeo vertical de marca, destaques de clipes e animação de fotos. Rever termos, treinamento e direitos antes de enviar material.", "https://blog.google/innovation-and-ai/models-and-research/google-labs/pomelli-features-update/"),
    "Flow Music": ("trilhas e música", "Criar e ajustar um jingle por trechos. Confirmar cota e licença comercial. Não confundir com Lyria no Studio.", "https://www.flowmusic.app/"),
    "Stitch": ("sites e vitrines", "Prototipar página móvel e preservar identidade em DESIGN.md. Aprovar antes de usar o MCP externo.", "https://stitch.google.com/"),
    "Stax": ("avaliação de prompts", "Definir critérios para fidelidade de produto e texto. Uma avaliação real pode chamar vários modelos.", "https://labs.google/"),
    "Gemini Notebook": ("pesquisa de roteiro", "Organizar fontes do roteiro e rastrear afirmações antes de gerar cenas.", "https://notebooklm.google/"),
    "Tabletop": ("planejamento", "Organizar material de campanha sem compartilhar automaticamente.", "https://labs.google/"),
    "Pillowfort": ("jogos", "Prototipar um minijogo original de comunidade caso solicitado.", "https://labs.google/"),
    "Project Genie": ("ambientes", "Conceitos de mundos exploráveis. Verificar acesso e limites antes de experimentar.", "https://labs.google/"),
}
NOVIDADES = {
    "Nano Banana 3": dict(uso="Imagem no Flow e no Gemini. Fundo transparente, cor por código e até 10 variações por envio no AI Pro.",
        limite="Flow no AI Pro: 150 por dia em 1K ou 75 em 2K. Nano Banana 2.1 e 2 Lite: 1.000 por dia. No Gemini gasta a janela de 5 h e a semanal.",
        ferramentas=["flow_generate_image", "flow_edit_image", "gemini_generate_image", "google_estilos"],
        fonte="https://support.google.com/flow/answer/16729550"),
    "Nano Banana Pro": dict(uso="Aposentado no Flow em 22/12/2026. Use o Nano Banana 3.", limite="—", ferramentas=[],
        fonte="https://support.google.com/flow/answer/16729550"),
    "Google Vids com Omni 1.2 Flash": dict(uso="Clipes de até 15 s com imagens de referência, ampliação para 1080p.",
        limite="Conta comum: 25 vídeos por mês até 31/01/2027. AI Pro: 500 segundos por mês segundo levantamento de terceiros, confirme no painel do Vids.",
        ferramentas=["vids_criar", "vids_editar", "vids_exportar"],
        fonte="https://blog.google/innovation-and-ai/technology/ai/google-ai-tips-2026/"),
    "Google Sheets, Preencher com Gemini": dict(uso="Preenche, classifica ou pesquisa células e cita a fonte de cada uma.",
        limite="Até 3.000 células por pedido, no AI Pro e Ultra. Sem integração neste MCP: abra a planilha no navegador.",
        ferramentas=[], fonte="https://workspaceupdates.googleblog.com/2026/10/fill-with-gemini-now-provides-cell-level-citations-for-web-sources-and-supports-larger-requests.html"),
    "Arquivos .md no Drive": dict(uso="Abrem, editam e recebem comentários direto no Drive, sem converter.",
        limite="Sem integração neste MCP. Use o conector do Google Drive do cliente.",
        ferramentas=[], fonte="https://blog.google/innovation-and-ai/technology/ai/google-ai-tips-2026/"),
}
CLI = {
    "agy": "Antigravity CLI. Consulte google_barras com fonte antigravity. Não inicie agente ou use excedentes.",
    "gemini": "Gemini CLI legado. Login Google de consumidor descontinuado. Não ativar API como substituto.",
    "gwscli": "CLI oficial do Workspace. Drive, Docs e Sheets. Preferir conectores já autenticados.",
    "gws": "CLI da comunidade, distinta de gwscli.",
    "clasp": "Versionar Google Apps Script de planilhas e rotinas. Publicação exige autorização.",
    "gcloud": "Projetos e serviços Cloud. Verificar cobrança e projeto antes de qualquer alteração.",
    "firebase": "Emuladores e testes locais de sites. Não publicar automaticamente.",
    "bq": "BigQuery para análises. Consultas podem cobrar por processamento.",
    "adb": "Android Platform Tools para conferir layouts em aparelho autorizado.",
}


def register(mcp):
    @mcp.tool()
    def google_recursos(tipo:str="todos")->dict:
        """Catálogo consultivo e inventário CLI no PATH, sem executar programas. todos, novidades, labs ou cli."""
        if tipo not in ("todos","novidades","labs","cli"):
            raise ValueError("Tipo desconhecido")
        result={"envios":0,"aviso":"Catálogo informativo. Não garante acesso, gratuidade nem saldo."}
        if tipo in ("todos","novidades"):
            result["novidades"]={"conferido_em":"2026-12-23",**NOVIDADES}
        if tipo in ("todos","labs"):
            result["ai_studio"] = {
                "anuncio": "Gemini Helium (gemini-helium), 18/12/2026",
                "fonte": "https://aistudio.google.com/docs/changelog#12-18-2026",
                "verificacao": "Use studio_inspecionar(catalogo=True). Confirme acesso, cota e chave no perfil antes de propor uso. Sem troca automática.",
            }
            result["edge"]={"Pomelli":"pomelli_perfil","Gemini Notebook":"notebooklm_ler","Stitch":"stitch_projeto","Flow Music":"flow_music_biblioteca"}
            result["labs"]={k:dict(uso=v[0],exemplo=v[1],fonte=v[2]) for k,v in LABS.items()}
        if tipo in ("todos","cli"):
            result["cli"]={k:dict(no_path=bool(shutil.which(k)),uso=v) for k,v in CLI.items()}
        return result
