# -*- coding: utf-8 -*-
"""Gera uma moradia de exemplo com 2 pisos (piso0.dxf, piso1.dxf) e projeto.json."""
import json
import os
import sys

import ezdxf

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from gerar_blocos import definir_blocos  # noqa: E402


def novo():
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 6
    definir_blocos(doc)
    return doc


def linhas(msp, layer, *cadeias):
    if layer not in msp.doc.layers:
        msp.doc.layers.add(layer)
    for c in cadeias:
        msp.add_lwpolyline(c, dxfattribs={"layer": layer})


def bloco(msp, nome, pos, **atts):
    r = msp.add_blockref(nome, pos, dxfattribs={"layer": "HID-APAR"})
    r.add_auto_attribs({k: str(v) for k, v in atts.items()})


# ---------------- Piso 0 ----------------
d0 = novo()
m = d0.modelspace()
bloco(m, "HID_PISO", (-2, 5), NOME="Piso 0", COTA="0.00", NIVEL="Piso 0")
bloco(m, "HID_CONT", (0, 0))
bloco(m, "HID_ESQ", (6, -0.5))
bloco(m, "HID_LL", (3, 1)); bloco(m, "HID_MLL", (4, 1)); bloco(m, "HID_MLR", (5, 1))
bloco(m, "HID_LV", (9, 2)); bloco(m, "HID_BR", (10, 2)); bloco(m, "HID_CH", (10, 3))
bloco(m, "HID_CM", (9, 0), ID="CM1", SIS="AF"); bloco(m, "HID_CM", (9.2, -0.5), ID="CM2", SIS="AQ")
bloco(m, "HID_TQ", (11, 1), ID="TQ1", SIS="ESG"); bloco(m, "HID_TQ", (1, 2), ID="TP1", SIS="PLV")
bloco(m, "HID_CV", (12, -2), ID="CR1"); bloco(m, "HID_CV", (12, -3), ID="CP1")
linhas(m, "HID-AF", [(0, 0), (3, 0), (6, 0), (9, 0), (9, 2), (10, 2), (10, 3)],
       [(3, 0), (3, 1), (4, 1), (5, 1)], [(6, 0), (6, -0.5)])
linhas(m, "HID-AQ", [(6, -0.5), (2.8, -0.5), (2.8, 1.0)], [(6, -0.5), (9.2, -0.5), (9.2, 2), (9.2, 3), (10, 3)])
linhas(m, "HID-ESG", [(5, 1.5), (4, 1.5), (3, 1.5), (3, -2)], [(9, 2.3), (10, 2.3)], [(10, 3.2), (10, 2.3), (10, -2)])
linhas(m, "HID-ESGC", [(3, -2), (12, -2)], [(11, 1), (11, -2)])
linhas(m, "HID-PLVC", [(1, 2), (1, -3), (12, -3)])
d0.saveas(os.path.join(AQUI, "piso0.dxf"))

# ---------------- Piso 1 ----------------
d1 = novo()
m = d1.modelspace()
bloco(m, "HID_PISO", (-2, 5), NOME="Piso 1", COTA="3.00", NIVEL="Piso 1")
bloco(m, "HID_LV", (9, 2)); bloco(m, "HID_BD", (9, 3)); bloco(m, "HID_BR", (10, 2)); bloco(m, "HID_BA", (10, 3.5))
bloco(m, "HID_RC", (2, 2), AREA="40", C="1.0")
bloco(m, "HID_PERS1", (6, 2), NOME="Lavatorio duplo", QAF="0.20", QAQ="0.20", QDESC="60", DNDESC="50")
bloco(m, "HID_CM", (9, 0), ID="CM1", SIS="AF"); bloco(m, "HID_CM", (9.2, -0.5), ID="CM2", SIS="AQ")
bloco(m, "HID_TQ", (11, 1), ID="TQ1", SIS="ESG"); bloco(m, "HID_TQ", (1, 2), ID="TP1", SIS="PLV")
linhas(m, "HID-AF", [(9, 0), (9, 2), (9, 3)], [(9, 2), (10, 2), (10, 3.5)], [(9, 0), (6, 0), (6, 2)])
linhas(m, "HID-AQ", [(9.2, -0.5), (9.2, 2), (9.2, 3)], [(9.2, 2), (10.2, 2), (10.2, 3.5)], [(9.2, -0.5), (6.2, -0.5), (6.2, 2)])
linhas(m, "HID-ESG", [(11, 1), (10, 1), (10, 2.3), (9, 2.3), (9, 3)], [(10, 2.3), (10, 3.5)], [(10, 1), (6, 1), (6, 2.3)])
linhas(m, "HID-PLV", [(2, 2), (1, 2)])
d1.saveas(os.path.join(AQUI, "piso1.dxf"))

with open(os.path.join(AQUI, "projeto.json"), "w", encoding="utf-8") as f:
    json.dump({"nome": "Moradia exemplo", "concelho": "Lisboa", "pressao_disponivel_kPa": 300,
               "periodo_retorno": 5, "pisos": ["piso0.dxf", "piso1.dxf"],
               "materiais": {"AF": "MC", "AQ": "MC", "ESG": "PVC", "PLV": "PVC"}}, f, ensure_ascii=False, indent=2)
print("OK")
