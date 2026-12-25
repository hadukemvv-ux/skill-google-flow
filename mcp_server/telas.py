"""Leitura das telas do Google sem expor nada da pessoa: nem títulos de chats, nem arquivos, nem e-mail.

Só passam nomes de botões que esta lista conhece. O resto vira uma contagem. O mais útil é `faltando`:
os botões de que a skill depende e que não apareceram.
"""
from __future__ import annotations

import re

# Tela -> {função na skill: nome do botão}. Conferido ao vivo em 23/12/2026, interface em português.
PRECISA = {
    "gemini_imagens": {
        "caixa de comando": r"Introduzir um comando|Introduza um comando|Insira um comando|Enter a prompt",
        "anexar referência": r"Carregamento e ferramentas|Upload (and|&) tools"},
    "gemini_estilos": {
        "nome do estilo": r"Editar nome do estilo|Edit style name", "referências": r"Adicion(e|ar) referências|Add references",
        "cores": r"Editar cores|Edit colou?rs", "fontes": r"Editar tipos de letra|Editar fontes|Edit fonts",
        "diretrizes": r"Editar diretrizes|Edit guidelines"},
    "flow": {
        "caixa de comando": r"O que (você )?quer criar|What do you want to create", "definições": r"Acionador de defini|[Ss]ettings trigger",
        "modo imagem": r"\b(Imagem|Image)$", "modelo": r"Selecionar a família do modelo|[Mm]odel family|Nano Banana",
        "formato": r"^(Formato|Format|Aspect ratio):", "1K": r"^1K$", "2K": r"^2K$", "x1": r"^x1$",
        "gerar": r"Iniciar geração|Start generation|Generate"},
}
RESOLUCAO = re.compile(r"^[\w ]{0,12}\b[1248]K\b[\w ×]{0,16}$")
MODELO = re.compile(r"Nano Banana( [\d.]+)?( (Lite|Pro))?", re.I)
# Interface fixa que pode ser mostrada. Nada aqui aceita texto livre no fim.
INTERFACE = re.compile(r"""^(?:
    Pesquisar(\ chats)? | Fechar\ barra\ lateral | Mais\ opções | Definições | Configurações | Em\ destaque | Feriado | Aplicar\ novo\ estilo |
    Design | Visualizar | Criadores | Animar | Carregar\ uma\ foto | Desmarcar\ Imagens | Voltar\ à\ biblioteca | Configurar\ no\ chat |
    Adicionar\ recursos | Página\ inicial | Imagens | Vídeos | Personagens | Cenas | Carregamentos | Filtros\ avançados | Agente\ de\ Flow |
    Criar\ ferramenta | Criar\ coleção | Transferir | Baixar | Editar | Selecionar | Extrair | Cor | Remover | Camadas | Ingrediente |
    Baixo | Médio | Alto | x[1-4] | [1248]K | (Formato|Format|Aspect\ ratio):\ \d+:\d+ |
    Nano\ Banana\ [\d.]+(\ (Lite|Pro))? | (image\ )?(Imagem|Image) | (videocam\ )?(Vídeo|Video) |
    Search | Settings | More\ options | Edit | Select | Extract | Color | Remove | Download | Low | Medium | High )$""", re.X)


def limpar(tela: str, controles: list[str], modelo: str = "") -> dict:
    """Known interface names, what the skill needs and did not find, and how many names were withheld."""
    precisa = {k: re.compile(v) for k, v in PRECISA[tela].items()}
    vistos, achados, ocultos = [], {}, 0
    for item in controles:
        papel, _, nome = item.partition(": ")
        funcao = next((k for k, rx in precisa.items() if rx.search(nome)), None)
        # A required label may carry the person's text after a colon ("Editar nome do estilo: ..."): show only the match.
        # Buttons with free text can contain a required word by chance, so only short names count.
        if funcao and len(nome) <= 90 and "@" not in nome:
            achados[funcao] = precisa[funcao].search(nome).group(0)
        elif INTERFACE.match(nome) or (papel == "radio" and RESOLUCAO.match(nome)):
            vistos.append(f"{papel}: {nome}")
        else:
            ocultos += 1
    faltando = [k for k in precisa if k not in achados]
    modelo = m.group(0) if (m := MODELO.search(modelo)) else ""
    aviso = ""
    if modelo and not re.search(r"Banana 3\b", modelo) and {"1K", "2K"} & set(faltando):
        # The panel shows the options of the model picked last. The skill always picks the model first.
        faltando = [k for k in faltando if k not in ("1K", "2K")]
        aviso = f" 1K e 2K não aparecem com {modelo} escolhido. Confira de novo com o Nano Banana 3."
    return {"tela": tela, **({"modelo_na_tela": modelo} if modelo else {}), "envios": 0, "pronta": not faltando, "encontrados": achados, "faltando": faltando,
            "outros_botoes": sorted(set(vistos)), "nomes_ocultados": ocultos,
            "aviso": "Nomes fora da interface conhecida ficam ocultos, porque podem ser títulos de chats, arquivos ou a conta." + aviso}
