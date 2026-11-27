# -*- coding: utf-8 -*-
"""
HID -> tubagens nativas do Revit 2027 (no "Python Script" do Dynamo, motor CPython3/PythonNet3).

Le o ficheiro <projeto>_revit.json criado pelo hid_calc.py (geometria 3D ja dimensionada)
e cria: Pipe Segments e Pipe Types com as series comerciais (MC, PPR, PEAD, PVC),
tubos com sistema/tipo/diametro, curvas/tes/cruzetas e, opcionalmente, aparelhos.

Voltar a correr apaga o que foi criado antes (Comentarios = MARCA).
"""
import json
import math

# ============================ CONFIGURACAO ============================
CAMINHO_JSON = r"C:\Projetos\Moradia\projeto_revit.json"
DESLOC_XY = (0.0, 0.0)       # m - deslocamento em planta DWG -> Revit
ALINHAR_NIVEIS = True        # cota do piso no JSON = cota do nivel Revit com o mesmo nome
TOL = 0.005
MARCA = "AUTO-HID"
CRIAR_TIPOS = True           # cria Pipe Segments/Types "HID - <material>" com as series comerciais
CRIAR_ACESSORIOS = True
COLOCAR_APARELHOS = False    # precisa de FAMILIAS preenchido

SISTEMAS = {  # nomes procurados no projeto (contem, sem maiusculas) e classificacao alternativa
    "AF":  (["agua fria", "água fria", "domestic cold water", "cold water"], "DomesticColdWater"),
    "AQ":  (["agua quente", "água quente", "domestic hot water", "hot water"], "DomesticHotWater"),
    "ESG": (["residua", "esgoto", "sanitary", "sanit"], "Sanitary"),
    "PLV": (["pluvia", "storm"], "Sanitary"),
    "VNT": (["ventila", "vent"], "Vent"),
}
TIPOS = {  # material -> nomes de Pipe Type procurados se CRIAR_TIPOS=False ou falhar
    "MC": ["hid - mc", "multicamada", "pex-al", "pex al"],
    "PPR": ["hid - ppr", "ppr", "pp-r"],
    "PEAD": ["hid - pead", "pead", "pe100", "hdpe"],
    "PVC": ["hid - pvc", "pvc"],
}
FAMILIAS = {  # bloco -> "Familia : Tipo" ja carregado no projeto (vazio = nao colocar)
    "LV": "", "BD": "", "BR": "", "BRF": "", "BA": "", "CH": "", "MI": "", "LL": "",
    "MLL": "", "MLR": "", "TAN": "", "TL": "", "RP": "", "ESQ": "", "TERM": "", "PERS1": "", "PERS2": "",
}
# =====================================================================

FT = 0.3048


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _d(a, b): return math.sqrt(_dot(_sub(a, b), _sub(a, b)))


def _norm(v):
    l = math.sqrt(_dot(v, v))
    return (v[0] / l, v[1] / l, v[2] / l) if l > 0 else v


def construir_nos(segs):
    nos, grelha = [], {}

    def achar(p, fam):
        k = tuple(int(math.floor(c / TOL)) for c in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for i in grelha.get((fam, k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if _d(nos[i]["pt"], p) <= TOL:
                            return i
        nos.append({"pt": p, "ends": []})
        grelha.setdefault((fam,) + k, []).append(len(nos) - 1)
        return len(nos) - 1

    for i, s in enumerate(segs):
        s["na"], s["nb"] = achar(s["a"], s["fam"]), achar(s["b"], s["fam"])
        nos[s["na"]]["ends"].append((i, "a"))
        nos[s["nb"]]["ends"].append((i, "b"))
    return nos


def fundir_colineares(segs):
    while True:
        nos = construir_nos(segs)
        feito, usados = False, set()
        for n in nos:
            if len(n["ends"]) != 2:
                continue
            (i, ei), (j, ej) = n["ends"]
            if i == j or i in usados or j in usados or ei == ej:
                continue
            si, sj = segs[i], segs[j]
            if (si["dn"], si["mat"], si["sis"]) != (sj["dn"], sj["mat"], sj["sis"]):
                continue
            if ei == "a":
                i, j, si, sj = j, i, sj, si
            if _dot(_norm(_sub(si["b"], si["a"])), _norm(_sub(sj["b"], sj["a"]))) < 0.9999:
                continue
            novo = dict(si)
            novo["b"] = sj["b"]
            segs[i], segs[j] = novo, None
            usados.update((i, j))
            feito = True
        segs = [s for s in segs if s]
        if not feito:
            return segs, nos


def classificar_no(dirs):
    n = len(dirs)
    if n == 2:
        return ("reto" if _dot(dirs[0], dirs[1]) < -0.999 else "curva"), [0, 1]
    if n in (3, 4):
        best, par = 2.0, (0, 1)
        for i in range(n):
            for j in range(i + 1, n):
                d = _dot(dirs[i], dirs[j])
                if d < best:
                    best, par = d, (i, j)
        return ("te" if n == 3 else "cruzeta"), list(par) + [k for k in range(n) if k not in par]
    return None, []


# =============================== REVIT ===============================
try:
    import clr
    clr.AddReference("RevitServices")
    clr.AddReference("RevitAPI")
    clr.AddReference("System")
    from System.Collections.Generic import List
    from RevitServices.Persistence import DocumentManager
    from RevitServices.Transactions import TransactionManager
    from Autodesk.Revit.DB import (FilteredElementCollector, Level, XYZ, BuiltInParameter, BuiltInCategory,
                                   MEPSystemClassification, Material, MEPSize, FamilySymbol,
                                   RoutingPreferenceRule, RoutingPreferenceRuleGroupType, PrimarySizeCriterion)
    from Autodesk.Revit.DB.Plumbing import Pipe, PipeType, PipingSystemType, PipeSegment, PipeScheduleType
    from Autodesk.Revit.DB.Structure import StructuralType
    EM_REVIT = True
except Exception:
    EM_REVIT = False


def correr_revit():
    doc = DocumentManager.Instance.CurrentDBDocument
    rel, av = [], []
    with open(CAMINHO_JSON, encoding="utf-8") as f:
        dados = json.load(f)

    nome = lambda e: (e.Name or "").lower()
    psts = list(FilteredElementCollector(doc).OfClass(PipingSystemType).ToElements())
    if not psts or not list(FilteredElementCollector(doc).OfClass(PipeType).ToElements()):
        return ["ERRO: o projeto nao tem Piping System Types / Pipe Types. Use um template de canalizacao."]
    niveis = sorted(FilteredElementCollector(doc).OfClass(Level).ToElements(), key=lambda l: l.ProjectElevation)
    por_nome = {l.Name.strip().lower(): l for l in niveis}

    # --- alinhamento vertical: cota JSON -> elevacao do nivel Revit ---
    dz = 0.0
    if ALINHAR_NIVEIS:
        pares = [(n["cota"], por_nome[n["nome"].strip().lower()].ProjectElevation * FT)
                 for n in dados["niveis"] if n["nome"].strip().lower() in por_nome]
        if pares:
            dz = pares[0][1] - pares[0][0]
            for c, e in pares[1:]:
                if abs(e - c - dz) > 0.01:
                    av.append("Nivel com cota %.2f no DWG nao coincide com o Revit (%.2f)" % (c, e - dz))
        else:
            av.append("Nenhum nivel do JSON existe no Revit com o mesmo nome - usadas as cotas do DWG")
    dx, dy = DESLOC_XY

    def nivel_para(nome_nivel, z_m):
        l = por_nome.get((nome_nivel or "").strip().lower())
        if l is not None:
            return l
        esc = niveis[0]
        for l in niveis:
            if l.ProjectElevation * FT <= z_m + 0.01:
                esc = l
        return esc

    def sistema_para(sis):
        chaves, classe = SISTEMAS[sis]
        for c in chaves:
            for p in psts:
                if c in nome(p):
                    return p
        cl = getattr(MEPSystemClassification, classe, None)
        for p in psts:
            if p.SystemClassification == cl:
                av.append("%s: sem sistema com nome esperado, usado '%s'" % (sis, p.Name))
                return p
        return psts[0]

    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        # --- apagar execucao anterior ---
        velhos = []
        for cat in (BuiltInCategory.OST_PipeCurves, BuiltInCategory.OST_PipeFitting, BuiltInCategory.OST_PlumbingFixtures):
            for e in FilteredElementCollector(doc).OfCategory(cat).WhereElementIsNotElementType():
                p = e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
                if p is not None and p.AsString() == MARCA:
                    velhos.append(e.Id)
        for eid in velhos:
            doc.Delete(eid)
        if velhos:
            rel.append("Apagados %d elementos da execucao anterior." % len(velhos))

        # --- pipe types com series comerciais ---
        tipos = {}
        base_tipo = list(FilteredElementCollector(doc).OfClass(PipeType).ToElements())[0]
        for mat, info in dados.get("materiais", {}).items():
            pt = None
            if CRIAR_TIPOS and info.get("serie"):
                try:
                    pt = criar_tipo(doc, mat, info, base_tipo)
                except Exception as ex:
                    av.append("Nao foi possivel criar o Pipe Type %s: %s" % (mat, ex))
            if pt is None:
                todos = list(FilteredElementCollector(doc).OfClass(PipeType).ToElements())
                pt = next((t for c in TIPOS.get(mat, []) for t in todos if c in nome(t)), base_tipo)
            tipos[mat] = pt

        # --- tubos ---
        segs = [{"sis": "ESG" if s["sis"] == "ESGC" else ("PLV" if s["sis"] == "PLVC" else s["sis"]),
                 "fam": s["fam"], "mat": s["mat"], "dn": s["dn"], "nivel": s["nivel"],
                 "a": (s["a"][0] + dx, s["a"][1] + dy, s["a"][2] + dz),
                 "b": (s["b"][0] + dx, s["b"][1] + dy, s["b"][2] + dz)} for s in dados["tubos"]]
        segs, nos = fundir_colineares(segs)
        cache_sis = {}
        tubos = [None] * len(segs)
        for i, s in enumerate(segs):
            if s["sis"] not in cache_sis:
                cache_sis[s["sis"]] = sistema_para(s["sis"])
            pt = tipos.get(s["mat"], base_tipo)
            try:
                lv = nivel_para(s["nivel"], min(s["a"][2], s["b"][2]))
                t = Pipe.Create(doc, cache_sis[s["sis"]].Id, pt.Id, lv.Id,
                                XYZ(s["a"][0] / FT, s["a"][1] / FT, s["a"][2] / FT),
                                XYZ(s["b"][0] / FT, s["b"][1] / FT, s["b"][2] / FT))
                t.get_Parameter(BuiltInParameter.RBS_PIPE_DIAMETER_PARAM).Set(s["dn"] / 1000.0 / FT)
                t.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set(MARCA)
                tubos[i] = t
            except Exception as ex:
                av.append("Tubo %s %s DN%s em (%.2f; %.2f) nao criado: %s" % (s["sis"], s["mat"], s["dn"], s["a"][0], s["a"][1], ex))
        rel.append("Tubos criados: %d de %d" % (sum(1 for t in tubos if t), len(segs)))
        for s, p in cache_sis.items():
            rel.append("  %s -> sistema '%s'" % (s, p.Name))
        for m, p in tipos.items():
            rel.append("  %s -> tipo '%s'" % (m, p.Name))

        # --- acessorios ---
        if CRIAR_ACESSORIOS:
            doc.Regenerate()
            cont, falhas = {"curva": 0, "te": 0, "cruzeta": 0, "reto": 0}, 0
            for n in nos:
                ends = [(i, e) for i, e in n["ends"] if tubos[i] is not None]
                if len(ends) < 2:
                    continue
                pt = XYZ(n["pt"][0] / FT, n["pt"][1] / FT, n["pt"][2] / FT)
                cons, dirs = [], []
                for i, e in ends:
                    best, bd = None, 1e9
                    for c in tubos[i].ConnectorManager.Connectors:
                        d = c.Origin.DistanceTo(pt)
                        if d < bd:
                            best, bd = c, d
                    cons.append(best)
                    s = segs[i]
                    dirs.append(_norm(_sub(s["b"] if e == "a" else s["a"], n["pt"])))
                tipo, ordem = classificar_no(dirs)
                if tipo is None or any(c is None or c.IsConnected for c in cons):
                    continue
                c = [cons[k] for k in ordem]
                try:
                    if tipo == "curva":
                        f = doc.Create.NewElbowFitting(c[0], c[1])
                    elif tipo == "reto":
                        f = doc.Create.NewTransitionFitting(c[0], c[1])
                    elif tipo == "te":
                        f = doc.Create.NewTeeFitting(c[0], c[1], c[2])
                    else:
                        f = doc.Create.NewCrossFitting(c[0], c[1], c[2], c[3])
                    pm = f.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
                    if pm is not None:
                        pm.Set(MARCA)
                    cont[tipo] += 1
                except Exception:
                    falhas += 1
            rel.append("Acessorios: %d curvas, %d tes, %d cruzetas, %d reducoes (falhas: %d)"
                       % (cont["curva"], cont["te"], cont["cruzeta"], cont["reto"], falhas))
            if falhas:
                rel.append("  Falhas: verifique as Routing Preferences (curva/te/reducao) dos Pipe Types.")

        # --- aparelhos ---
        if COLOCAR_APARELHOS:
            simbolos = {}
            for fs in FilteredElementCollector(doc).OfClass(FamilySymbol).ToElements():
                simbolos[("%s : %s" % (fs.Family.Name, fs.Name)).lower()] = fs
            n_ap = 0
            for ap in dados.get("aparelhos", []):
                chave = (FAMILIAS.get(ap["tipo"]) or "").lower()
                fs = simbolos.get(chave)
                if not chave:
                    continue
                if fs is None:
                    av.append("Familia '%s' para HID_%s nao carregada" % (FAMILIAS[ap["tipo"]], ap["tipo"]))
                    continue
                if not fs.IsActive:
                    fs.Activate()
                lv = nivel_para(ap["nivel"], ap["pos"][2] + dz)
                inst = doc.Create.NewFamilyInstance(
                    XYZ((ap["pos"][0] + dx) / FT, (ap["pos"][1] + dy) / FT, (ap["pos"][2] + dz) / FT),
                    fs, lv, StructuralType.NonStructural)
                pm = inst.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
                if pm is not None:
                    pm.Set(MARCA)
                n_ap += 1
            rel.append("Aparelhos colocados: %d" % n_ap)
    finally:
        TransactionManager.Instance.TransactionTaskDone()
    return rel + (["AVISOS:"] + av if av else [])


def criar_tipo(doc, mat, info, base_tipo):
    """Pipe Type 'HID - <mat>' com segmento proprio (material + serie comercial)."""
    nome_tipo = "HID - %s" % info["desc"]
    for t in FilteredElementCollector(doc).OfClass(PipeType).ToElements():
        if t.Name == nome_tipo:
            return t
    nome_mat = "HID %s" % mat
    m = next((x for x in FilteredElementCollector(doc).OfClass(Material).ToElements() if x.Name == nome_mat), None)
    mat_id = m.Id if m is not None else Material.Create(doc, nome_mat)
    sch = next((x for x in FilteredElementCollector(doc).OfClass(PipeScheduleType).ToElements() if x.Name == "HID"), None)
    sch_id = sch.Id if sch is not None else PipeScheduleType.Create(doc, "HID").Id
    seg = next((x for x in FilteredElementCollector(doc).OfClass(PipeSegment).ToElements()
                if x.MaterialId == mat_id and x.ScheduleTypeId == sch_id), None)
    if seg is None:
        tam = List[MEPSize]()
        for dn, di in info["serie"]:
            tam.Add(MEPSize(dn / 1000.0 / FT, di / 1000.0 / FT, dn / 1000.0 / FT, True, True))
        seg = PipeSegment.Create(doc, mat_id, sch_id, tam)
    nt = base_tipo.Duplicate(nome_tipo)
    rpm = nt.RoutingPreferenceManager
    grp = RoutingPreferenceRuleGroupType.Segments
    while rpm.GetNumberOfRules(grp) > 0:
        rpm.RemoveRule(grp, 0)
    regra = RoutingPreferenceRule(seg.Id, "HID")
    regra.AddCriterion(PrimarySizeCriterion.All())
    rpm.AddRule(grp, regra)
    return nt


if EM_REVIT:
    try:
        OUT = correr_revit()
    except Exception as ex:
        import traceback
        OUT = ["ERRO: %s" % ex, traceback.format_exc()]
