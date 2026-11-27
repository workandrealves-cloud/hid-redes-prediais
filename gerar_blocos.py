# -*- coding: utf-8 -*-
"""Gera HID_Blocos.dxf - biblioteca de blocos de aparelhos e acessorios (unidades: metros).

Todos os blocos tem atributos opcionais para substituir os valores regulamentares:
  QAF (l/s), QAQ (l/s), QDESC (l/min), DNDESC (mm)
Vazio = valor por defeito do DR 23/95 (tabela em hid_dados_pt.py).
O ponto de insercao e o ponto de ligacao das tubagens.

Uso:  python gerar_blocos.py [saida.dxf]
"""
import sys
import ezdxf
from ezdxf.enums import TextEntityAlignment

H = 0.06  # altura de texto (m)

# nome: (descricao, desenho, atributos extra)
BLOCOS = {
    # --- aparelhos sanitarios ---
    "HID_LV":   ("Lavatorio", "lv", []),
    "HID_BD":   ("Bide", "bd", []),
    "HID_BR":   ("Bacia de retrete c/ autoclismo", "br", []),
    "HID_BRF":  ("Bacia de retrete c/ fluxometro", "br", []),
    "HID_BA":   ("Banheira", "ba", []),
    "HID_CH":   ("Chuveiro / base de duche", "ch", []),
    "HID_MI":   ("Mictorio", "mi", []),
    "HID_LL":   ("Lava-louca", "ll", []),
    "HID_MLL":  ("Maquina de lavar louca", "maq:MLL", []),
    "HID_MLR":  ("Maquina de lavar roupa", "maq:MLR", []),
    "HID_TAN":  ("Tanque", "tan", []),
    "HID_TL":   ("Torneira de servico / lavagem", "tl", []),
    "HID_RP":   ("Ralo de pavimento", "rp", []),
    # --- producao / origem ---
    "HID_CONT": ("Contador (origem AF)", "cont", []),
    "HID_ESQ":  ("Esquentador / caldeira mural (consome AF, origem AQ)", "esq:E", []),
    "HID_TERM": ("Termoacumulador / bomba de calor (consome AF, origem AQ)", "term", []),
    # --- ligacoes entre pisos / saidas ---
    "HID_CM":   ("Coluna montante (AF/AQ)", "cm", [("ID", "Identificador da coluna", "CM1"),
                                                   ("SIS", "Sistema AF/AQ", "AF")]),
    "HID_TQ":   ("Tubo de queda (ESG/PLV)", "tq", [("ID", "Identificador do tubo de queda", "TQ1"),
                                                  ("SIS", "Sistema ESG/PLV", "ESG")]),
    "HID_CV":   ("Caixa de ramal / caixa de visita (saida)", "cv", [("ID", "Identificador", "CR1"),
                                                                   ("COTA", "Cota de soleira de saida (m), opcional", "")]),
    "HID_RC":   ("Ralo de cobertura / terraco (pluvial)", "rc", [("AREA", "Area drenada em planta (m2)", "20"),
                                                                ("C", "Coeficiente de escoamento", "1.0")]),
    # --- piso ---
    "HID_PISO": ("Definicao do piso (inserir 1 por desenho)", "piso", [("NOME", "Nome do piso", "Piso 0"),
                                                                      ("COTA", "Cota do piso (m)", "0.00"),
                                                                      ("NIVEL", "Nome do nivel no Revit", "Piso 0")]),
    # --- personalizaveis ---
    "HID_PERS1": ("Aparelho personalizavel 1", "pers:P1", [("NOME", "Designacao", "Aparelho P1")]),
    "HID_PERS2": ("Aparelho personalizavel 2", "pers:P2", [("NOME", "Designacao", "Aparelho P2")]),
}

ATT_CAUDAIS = [("QAF", "Caudal AF (l/s) - vazio=regulamento", ""),
               ("QAQ", "Caudal AQ (l/s) - vazio=regulamento", ""),
               ("QDESC", "Caudal de descarga (l/min) - vazio=regulamento", ""),
               ("DNDESC", "DN do ramal de descarga (mm) - vazio=regulamento", "")]
SEM_CAUDAIS = {"HID_CONT", "HID_CM", "HID_TQ", "HID_CV", "HID_RC", "HID_PISO"}


def rect(b, x0, y0, x1, y1):
    b.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True)


def txt(b, s, x, y, h=H):
    b.add_text(s, height=h).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)


def desenhar(b, d):
    k, _, rot = d.partition(":")
    if k == "lv":
        rect(b, -0.275, 0, 0.275, 0.45); b.add_ellipse((0, 0.24), (0.20, 0), 0.75)
    elif k == "bd":
        rect(b, -0.19, 0, 0.19, 0.12); b.add_ellipse((0, 0.33), (0, 0.22), 0.73)
    elif k == "br":
        rect(b, -0.20, 0, 0.20, 0.18); b.add_ellipse((0, 0.42), (0, 0.24), 0.75)
    elif k == "ba":
        rect(b, -0.35, 0, 0.35, 1.70); rect(b, -0.28, 0.07, 0.28, 1.63); b.add_circle((0, 0.20), 0.03)
    elif k == "ch":
        rect(b, -0.40, -0.40, 0.40, 0.40); b.add_line((-0.4, -0.4), (0.4, 0.4)); b.add_line((-0.4, 0.4), (0.4, -0.4))
        b.add_circle((0, 0), 0.04)
    elif k == "mi":
        b.add_arc((0, 0), 0.20, 180, 360); b.add_line((-0.2, 0), (0.2, 0))
    elif k == "ll":
        rect(b, -0.50, 0, 0.50, 0.55); rect(b, -0.45, 0.05, 0.0, 0.50); rect(b, 0.05, 0.05, 0.45, 0.50)
    elif k == "maq":
        rect(b, -0.30, 0, 0.30, 0.60); b.add_circle((0, 0.30), 0.20); txt(b, rot, 0, 0.30)
    elif k == "tan":
        rect(b, -0.30, 0, 0.30, 0.50); rect(b, -0.25, 0.05, 0.25, 0.45)
    elif k == "tl":
        b.add_circle((0, 0), 0.05); b.add_line((-0.08, 0), (0.08, 0)); b.add_line((0, 0), (0, 0.10))
    elif k == "rp":
        rect(b, -0.075, -0.075, 0.075, 0.075)
        for t in (-0.025, 0.025):
            b.add_line((t, -0.075), (t, 0.075)); b.add_line((-0.075, t), (0.075, t))
    elif k == "cont":
        rect(b, -0.15, -0.10, 0.15, 0.10); txt(b, "C", 0, 0)
    elif k == "esq":
        rect(b, -0.20, 0, 0.20, 0.25); txt(b, rot, 0, 0.125)
    elif k == "term":
        b.add_circle((0, 0.25), 0.25); txt(b, "T", 0, 0.25)
    elif k == "cm":
        b.add_circle((0, 0), 0.06); b.add_line((-0.06, 0), (0.06, 0)); b.add_line((0, -0.06), (0, 0.06))
    elif k == "tq":
        b.add_circle((0, 0), 0.08); b.add_circle((0, 0), 0.04)
    elif k == "cv":
        rect(b, -0.30, -0.30, 0.30, 0.30); b.add_line((-0.3, -0.3), (0.3, 0.3)); b.add_line((-0.3, 0.3), (0.3, -0.3))
    elif k == "rc":
        b.add_circle((0, 0), 0.10); b.add_circle((0, 0), 0.05)
    elif k == "piso":
        b.add_line((-0.3, 0), (0.3, 0)); b.add_line((0, 0), (-0.1, 0.15)); b.add_line((0, 0), (0.1, 0.15))
        b.add_line((-0.1, 0.15), (0.1, 0.15))
    elif k == "pers":
        rect(b, -0.25, 0, 0.25, 0.40); b.add_line((-0.25, 0), (0.25, 0.40)); txt(b, rot, 0.12, 0.10)


def definir_blocos(doc):
    if "HID-APAR" not in doc.layers:
        doc.layers.add("HID-APAR", color=7)
    for nome, (desc, d, extra) in BLOCOS.items():
        b = doc.blocks.new(nome, base_point=(0, 0))
        b.block.dxf.description = desc
        desenhar(b, d)
        atts = list(extra) + ([] if nome in SEM_CAUDAIS else ATT_CAUDAIS)
        y = -0.12
        for tag, prompt, defeito in atts:
            a = b.add_attdef(tag, (0.0, y), dxfattribs={"height": H * 0.8, "prompt": prompt})
            a.dxf.text = defeito
            # visivel so a identificacao (ID/NOME/AREA); caudais ficam invisiveis
            a.is_invisible = tag not in ("ID", "NOME", "AREA")
            y -= H


def criar(caminho):
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 6  # metros
    definir_blocos(doc)
    # folha de amostra com todos os blocos
    msp = doc.modelspace()
    for i, (nome, (desc, _, _)) in enumerate(BLOCOS.items()):
        x, y = (i % 6) * 2.5, -(i // 6) * 3.0
        msp.add_blockref(nome, (x, y), dxfattribs={"layer": "HID-APAR"}).add_auto_attribs({})
        msp.add_text(nome, height=0.12, dxfattribs={"layer": "0"}).set_placement((x, y - 0.7), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_text(desc[:40], height=0.07, dxfattribs={"layer": "0"}).set_placement((x, y - 0.9), align=TextEntityAlignment.MIDDLE_CENTER)
    doc.saveas(caminho)


if __name__ == "__main__":
    criar(sys.argv[1] if len(sys.argv) > 1 else "HID_Blocos.dxf")
    print("OK")
