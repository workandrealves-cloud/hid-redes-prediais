# -*- coding: utf-8 -*-
"""Folha de calculo justificativa (xlsx) a partir da rede calculada em hid_calc."""
import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import hid_dados_pt as D

AZUL = PatternFill("solid", fgColor="1F4E78")
CINZA = PatternFill("solid", fgColor="F2F2F2")
VERM = PatternFill("solid", fgColor="F8CBAD")
FINO = Side(style="thin", color="BFBFBF")
BORDA = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)


def _tabela(ws, linha, cab, linhas, larguras, marcar=None):
    for j, c in enumerate(cab, 1):
        cel = ws.cell(row=linha, column=j, value=c)
        cel.font, cel.fill, cel.border = Font(bold=True, color="FFFFFF"), AZUL, BORDA
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[linha].height = 32
    for i, l in enumerate(linhas, linha + 1):
        for j, v in enumerate(l, 1):
            cel = ws.cell(row=i, column=j, value=v)
            cel.border = BORDA
            if marcar and marcar(l):
                cel.fill = VERM
    for j, w in enumerate(larguras, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(row=linha + 1, column=1)
    ws.auto_filter.ref = "A%d:%s%d" % (linha, get_column_letter(len(cab)), linha + max(len(linhas), 1))


def _id(rede, t):
    a, b = t.get("montante", t["a"]), t.get("jusante", t["b"])
    return "N%d-N%d" % (a, b)


def _r(x, n=2):
    return None if x is None else round(x, n)


def escrever(rede, caminho):
    wb = Workbook()
    pj = rede.pj
    ws = wb.active
    ws.title = "Resumo"
    reg = pj.get("regiao_pluviometrica") or D.regiao_concelho(pj.get("concelho", ""))
    ent = D.entidade_concelho(pj.get("concelho", ""))
    linhas = [
        ("Projeto", pj.get("nome", "")),
        ("Concelho", pj.get("concelho", "")),
        ("Entidade gestora (confirmar)", ent),
        ("Pressao disponivel no contador (kPa)", pj.get("pressao_disponivel_kPa", D.PRESSAO_DEFEITO)),
        ("Regiao pluviometrica", reg),
        ("Periodo de retorno (anos) / duracao (min)", "%s / %s" % (pj.get("periodo_retorno", D.T_RETORNO), D.DURACAO_MIN)),
        ("Intensidade de precipitacao (mm/h)", round(rede.intensidade(), 1)),
        ("Materiais", ", ".join("%s: %s" % (k, D.MATERIAIS[v]["desc"]) for k, v in
                               sorted({**D.MATERIAL_DEFEITO, **pj.get("materiais", {})}.items()))),
        ("Pisos", ", ".join("%s (%.2f)" % (p["nome"], p["cota"]) for p in rede.pisos)),
        ("Troços calculados", sum(1 for t in rede.troços if "dn" in t)),
        ("Troços com observacoes", sum(1 for t in rede.troços if t.get("ok"))),
        ("Avisos", len(rede.av)),
        ("Data", datetime.date.today().isoformat()),
        ("Base regulamentar", D.REFERENCIA),
    ]
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 42, 90
    ws["A1"] = "Calculo de redes prediais de agua e drenagem"
    ws["A1"].font = Font(bold=True, size=14)
    for i, (k, v) in enumerate(linhas, 3):
        ws.cell(row=i, column=1, value=k).font = Font(bold=True)
        ws.cell(row=i, column=2, value=v).alignment = Alignment(wrap_text=True)

    nome_piso = lambda t: rede.pisos[t["piso"]]["nome"]
    obs = lambda t: "; ".join(t.get("ok", [])) or "OK"

    for fam, titulo in (("AF", "Agua fria"), ("AQ", "Agua quente")):
        ws = wb.create_sheet(fam)
        ws["A1"] = "%s - Qc = f(Qa) DR 23/95 Anexo V; perdas de carga Flamant + %d%% singulares" % (
            titulo, round(D.PERDAS_SINGULARES * 100))
        ws["A1"].font = Font(bold=True)
        cab = ["Troço", "Piso", "Tipo", "Material", "L (m)", "Qa (l/s)", "Qc (l/s)", "DN (mm)", "Di (mm)",
               "V (m/s)", "J (m/m)", "ΔH (m)", "P mont. (kPa)", "P jus. (kPa)", "Modo", "Observacoes"]
        ls = [[_id(rede, t), nome_piso(t), "Coluna" if t["tipo"] == "v" else "Horizontal", t["mat"], _r(t["L"]),
               _r(t["Qa"], 3), _r(t["Qc"], 3), t["dn"], _r(t["di"], 1), _r(t["V"]), _r(t["J"], 4), _r(t["dH"], 3),
               _r(t.get("P0"), 0), _r(t.get("P1"), 0), t["modo"], obs(t)]
              for t in rede.troços if t["fam"] == fam and "Qc" in t]
        _tabela(ws, 3, cab, ls, [12, 12, 11, 9, 8, 9, 9, 8, 8, 8, 9, 9, 10, 10, 12, 40], lambda l: l[-1] != "OK")

    for fam, titulo in (("ESG", "Aguas residuais domesticas"), ("PLV", "Aguas pluviais")):
        ws = wb.create_sheet(fam)
        ws["A1"] = "%s - %s" % (titulo, "Q = C·I·A" if fam == "PLV" else "Qc = f(Qa) DR 23/95; Manning-Strickler; tubos de queda por taxa de ocupacao")
        ws["A1"].font = Font(bold=True)
        cab = ["Troço", "Piso", "Classe", "Material", "L (m)", "Qa (l/min)", "Qc (l/min)", "DN (mm)", "Di (mm)",
               "i (%)", "h/D", "h/D max", "ts", "V (m/s)", "Modo", "Observacoes"]
        ls = [[_id(rede, t), nome_piso(t), t["classe"], t["mat"], _r(t["L"]), _r(t["Qa"], 1), _r(t["Qc"], 1),
               t["dn"], _r(t["di"], 1), t.get("pend") if t["tipo"] == "h" else None, _r(t.get("hD")),
               t.get("hD_lim"), _r(t.get("ts"), 3), _r(t.get("V")), t["modo"], obs(t)]
              for t in rede.troços if t["fam"] == fam and "Qc" in t]
        _tabela(ws, 3, cab, ls, [12, 12, 16, 9, 8, 10, 10, 8, 8, 7, 7, 8, 7, 8, 12, 40], lambda l: l[-1] != "OK")

    ws = wb.create_sheet("Aparelhos")
    cab = ["Piso", "Bloco", "Designacao", "X", "Y", "Qaf (l/s)", "Qaq (l/s)", "Qdesc (l/min)", "DN ramal (mm)",
           "Ligado a"]
    ls = [[rede.pisos[a["piso"]]["nome"], "HID_" + a["tipo"], a["nome"], _r(a["pos"][0]), _r(a["pos"][1]),
           a["qaf"] or None, a["qaq"] or None, _r(a["qdesc"], 1) or None, a["dn"] or None,
           ", ".join(sorted(a["nos"])) or "SEM LIGACAO"] for a in rede.aparelhos]
    _tabela(ws, 1, cab, ls, [12, 12, 30, 9, 9, 9, 9, 11, 11, 14], lambda l: l[-1] == "SEM LIGACAO")

    ws = wb.create_sheet("Avisos")
    _tabela(ws, 1, ["#", "Aviso"], [[i + 1, a] for i, a in enumerate(rede.av)], [5, 120])

    ws = wb.create_sheet("Parametros")
    _tabela(ws, 1, ["Parametro", "Valor", "Fonte"], [[k, str(v), f] for k, v, f in D.parametros()], [40, 30, 60])
    wb.save(caminho)
