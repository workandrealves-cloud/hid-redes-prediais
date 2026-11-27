# -*- coding: utf-8 -*-
"""
HID - dimensionamento e verificacao de redes prediais (DR 23/95) a partir de DXF.

    python hid_calc.py projeto.json

Le os DXF dos pisos (layers HID-..., blocos HID_...), monta as redes de agua fria,
agua quente, aguas residuais e pluviais, dimensiona os troços sem DN indicado,
verifica os troços com DN indicado e escreve:
  <projeto>_calculo.xlsx   folha de calculo justificativa
  <projeto>_revit.json     geometria 3D com diametros para o script Dynamo
  <piso>_RESULT.dxf        desenho de cada piso anotado com os diametros
"""
import json
import math
import os
import re
import sys
from collections import defaultdict, deque

import ezdxf
from ezdxf.enums import TextEntityAlignment

import hid_dados_pt as D

RE_LAYER = re.compile(r"^HID-(AF|AQ|ESGC|ESG|PLVC|PLV|VNT)(?:-(MC|PPR|PEAD|PVC))?(?:-(\d+))?(?:-P(\d+(?:\.\d+)?))?$")
FAMILIA = {"AF": "AF", "AQ": "AQ", "ESG": "ESG", "ESGC": "ESG", "PLV": "PLV", "PLVC": "PLV", "VNT": "VNT"}
TOL = 0.005  # m
G = 9.81


def num(s, defeito=None):
    try:
        return float(str(s).replace(",", ".").strip())
    except (TypeError, ValueError):
        return defeito


# ============================== LEITURA DXF ==============================
def abrir(caminho):
    """DXF diretamente; DWG atraves do ODA File Converter (gratuito), se instalado."""
    if caminho.lower().endswith(".dwg"):
        from ezdxf.addons import odafc
        if not odafc.is_installed():
            raise SystemExit("Para ler DWG instale o ODA File Converter, ou grave o piso em DXF: %s" % caminho)
        return odafc.readfile(caminho)
    return ezdxf.readfile(caminho)


def ler_piso(caminho, avisos):
    doc = abrir(caminho)
    f = {4: 0.001, 5: 0.01, 6: 1.0}.get(doc.header.get("$INSUNITS", 6), 1.0)
    base = os.path.splitext(os.path.basename(caminho))[0]
    piso = {"ficheiro": caminho, "nome": base, "cota": 0.0, "nivel": base, "segs": [], "blocos": []}
    tem_piso = False
    for e in doc.modelspace():
        t = e.dxftype()
        lay = e.dxf.layer.upper()
        if t in ("LINE", "LWPOLYLINE", "POLYLINE"):
            m = RE_LAYER.match(lay)
            if not m:
                continue
            if t == "LINE":
                pts = [e.dxf.start, e.dxf.end]
            elif t == "LWPOLYLINE":
                if any(abs(p[0]) > 1e-9 for p in e.get_points("b")):
                    avisos.append("%s: polilinha com arcos no layer %s - arcos tratados como retos" % (base, lay))
                pts = list(e.vertices_in_wcs())
                if e.closed:
                    pts.append(pts[0])
            else:
                pts = [v.dxf.location for v in e.vertices]
                if e.is_closed:
                    pts.append(pts[0])
            for p, q in zip(pts, pts[1:]):
                a, b = (p[0] * f, p[1] * f), (q[0] * f, q[1] * f)
                if math.dist(a, b) < 0.02:
                    continue
                piso["segs"].append({"sis": m.group(1), "mat": m.group(2),
                                     "dn": int(m.group(3)) if m.group(3) else None,
                                     "pend": num(m.group(4)), "a": a, "b": b, "layer": lay})
        elif t in ("ARC", "CIRCLE") and RE_LAYER.match(lay):
            avisos.append("%s: %s no layer %s ignorado (use troços retos)" % (base, t, lay))
        elif t == "INSERT":
            nome = e.dxf.name.upper()
            if not nome.startswith("HID_"):
                continue
            atts = {a.dxf.tag.upper(): a.dxf.text.strip() for a in e.attribs}
            pos = (e.dxf.insert[0] * f, e.dxf.insert[1] * f)
            if nome == "HID_PISO":
                tem_piso = True
                piso["nome"] = atts.get("NOME") or base
                piso["cota"] = num(atts.get("COTA"), 0.0)
                piso["nivel"] = atts.get("NIVEL") or piso["nome"]
            else:
                piso["blocos"].append({"tipo": nome[4:], "pos": pos, "atts": atts})
    if not tem_piso:
        avisos.append("%s: sem bloco HID_PISO - assumido piso '%s' a cota 0.00" % (base, base))
    return piso


# ============================== GRAFO ==============================
def partir_em_T(segs):
    pontas = defaultdict(list)
    for s in segs:
        pontas[FAMILIA[s["sis"]]] += [s["a"], s["b"]]
    out = []
    for s in segs:
        ax, ay = s["a"]
        ux, uy = s["b"][0] - ax, s["b"][1] - ay
        L = math.hypot(ux, uy)
        ts = []
        for p in pontas[FAMILIA[s["sis"]]]:
            t = ((p[0] - ax) * ux + (p[1] - ay) * uy) / (L * L)
            if t * L <= TOL or (1 - t) * L <= TOL:
                continue
            if math.dist((ax + ux * t, ay + uy * t), p) <= TOL:
                ts.append(t)
        cortes = []
        for t in sorted(ts):
            if not cortes or (t - cortes[-1]) * L > TOL:
                cortes.append(t)
        pts = [s["a"]] + [(ax + ux * t, ay + uy * t) for t in cortes] + [s["b"]]
        for p, q in zip(pts, pts[1:]):
            n = dict(s)
            n["a"], n["b"] = p, q
            out.append(n)
    return out


class Rede:
    def __init__(self, projeto, pisos, avisos):
        self.pj, self.pisos, self.av = projeto, pisos, avisos
        self.nos, self.troços, self.aparelhos = [], [], []
        self._grelha = {}
        self.adj = defaultdict(list)

    # --- nos ---
    def no(self, ip, fam, xy, criar=True):
        k = (ip, fam, round(xy[0] / TOL), round(xy[1] / TOL))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in self._grelha.get((ip, fam, k[2] + dx, k[3] + dy), ()):
                    if math.dist(self.nos[i]["xy"], xy) <= TOL:
                        return i
        if not criar:
            return None
        self.nos.append({"id": len(self.nos), "piso": ip, "fam": fam, "xy": xy, "dev": [],
                         "riser": None, "raiz": None, "z": None, "P": None})
        self._grelha.setdefault(k, []).append(len(self.nos) - 1)
        return len(self.nos) - 1

    def mais_proximo(self, ip, fam, xy, raio):
        best, bd = None, raio
        for n in self.nos:
            if n["piso"] == ip and n["fam"] == fam:
                d = math.dist(n["xy"], xy)
                if d <= bd:
                    best, bd = n["id"], d
        return best

    def ligar(self, t):
        t["id"] = len(self.troços)
        self.troços.append(t)
        self.adj[t["a"]].append(t["id"])
        self.adj[t["b"]].append(t["id"])

    def material(self, sis):
        m = self.pj.get("materiais", {})
        return m.get(sis) or m.get(FAMILIA[sis]) or D.MATERIAL_DEFEITO[FAMILIA[sis]]

    # --- construcao ---
    def construir(self):
        for ip, p in enumerate(self.pisos):
            for s in partir_em_T(p["segs"]):
                fam = FAMILIA[s["sis"]]
                a, b = self.no(ip, fam, s["a"]), self.no(ip, fam, s["b"])
                if a == b:
                    continue
                self.ligar({"fam": fam, "sis": s["sis"], "piso": ip, "a": a, "b": b, "tipo": "h",
                            "L": math.dist(s["a"], s["b"]), "mat": s["mat"] or self.material(s["sis"]),
                            "dn_fixo": s["dn"], "pend": s["pend"], "layer": s["layer"]})
        for ip, p in enumerate(self.pisos):
            for b in p["blocos"]:
                self.colocar_bloco(ip, b)
        self.ligar_prumadas()

    def colocar_bloco(self, ip, b):
        tipo, atts, pos = b["tipo"], b["atts"], b["pos"]
        R = D.RAIO_LIGACAO
        piso = self.pisos[ip]["nome"]
        if tipo in ("CM", "TQ"):
            fam = (atts.get("SIS") or ("AF" if tipo == "CM" else "ESG")).upper()
            if fam not in ("AF", "AQ", "ESG", "PLV"):
                self.av.append("%s: %s com SIS='%s' invalido" % (piso, tipo, fam))
                return
            n = self.mais_proximo(ip, fam, pos, R)
            if n is None:
                n = self.no(ip, fam, pos)
            self.nos[n]["riser"] = (tipo, (atts.get("ID") or tipo).upper())
            return
        if tipo == "CV":
            lig = False
            for fam in ("ESG", "PLV"):
                n = self.mais_proximo(ip, fam, pos, R)
                if n is not None:
                    self.nos[n]["raiz"] = {"tipo": "CV", "id": atts.get("ID", "CV"), "cota": num(atts.get("COTA"))}
                    lig = True
            if not lig:
                self.av.append("%s: caixa %s sem tubagem ESG/PLV a menos de %.2f m" % (piso, atts.get("ID", ""), R))
            return
        if tipo == "CONT":
            n = self.mais_proximo(ip, "AF", pos, R)
            if n is None:
                self.av.append("%s: contador sem tubagem AF a menos de %.2f m" % (piso, R))
            else:
                self.nos[n]["raiz"] = {"tipo": "CONT", "id": "Contador"}
            return
        ref = D.APARELHOS.get(tipo)
        if ref is None and tipo not in ("PERS1", "PERS2"):
            self.av.append("%s: bloco HID_%s desconhecido - ignorado" % (piso, tipo))
            return
        ref = ref or {"desc": "Personalizavel", "qaf": 0, "qaq": 0, "qdesc": 0, "dn": 0}
        ap = {"tipo": tipo, "nome": atts.get("NOME") or ref["desc"], "piso": ip, "pos": pos,
              "qaf": num(atts.get("QAF"), ref["qaf"]), "qaq": num(atts.get("QAQ"), ref["qaq"]),
              "qdesc": num(atts.get("QDESC"), ref["qdesc"]), "dn": num(atts.get("DNDESC"), ref["dn"]),
              "flux": ref.get("flux", False), "nos": {}}
        if tipo == "RC":
            area, c = num(atts.get("AREA"), 0.0), num(atts.get("C"), D.C_COBERTURA)
            ap["qdesc"] = c * self.intensidade() * area / 60.0  # l/min
            ap["area"] = area
        if tipo in ("PERS1", "PERS2") and not (ap["qaf"] or ap["qaq"] or ap["qdesc"]):
            self.av.append("%s: %s '%s' sem caudais nos atributos" % (piso, tipo, ap["nome"]))
        fams = []
        if tipo in ("ESQ", "TERM"):
            fams = ["AF", "AQ"]
        else:
            if ap["qaf"]: fams.append("AF")
            if ap["qaq"]: fams.append("AQ")
            if ap["qdesc"]: fams.append("PLV" if tipo == "RC" else "ESG")
        for fam in fams:
            n = self.mais_proximo(ip, fam, pos, R)
            if n is None:
                self.av.append("%s: %s em (%.2f; %.2f) sem tubagem %s a menos de %.2f m"
                               % (piso, ap["nome"], pos[0], pos[1], fam, R))
                continue
            ap["nos"][fam] = n
            self.nos[n]["dev"].append(len(self.aparelhos))
            if tipo in ("ESQ", "TERM") and fam == "AQ":
                self.nos[n]["raiz"] = {"tipo": tipo, "id": ap["nome"]}
        self.aparelhos.append(ap)

    def ligar_prumadas(self):
        grupos = defaultdict(list)
        for n in self.nos:
            if n["riser"]:
                grupos[(n["fam"], n["riser"][1])].append(n["id"])
        for (fam, rid), ids in grupos.items():
            ids.sort(key=lambda i: self.pisos[self.nos[i]["piso"]]["cota"])
            if len(ids) == 1:
                self.av.append("%s %s so existe num piso" % (fam, rid))
            for a, b in zip(ids, ids[1:]):
                dz = self.pisos[self.nos[b]["piso"]]["cota"] - self.pisos[self.nos[a]["piso"]]["cota"]
                if math.dist(self.nos[a]["xy"], self.nos[b]["xy"]) > D.RAIO_LIGACAO:
                    self.av.append("%s %s desalinhada entre pisos (%.2f m)" %
                                   (fam, rid, math.dist(self.nos[a]["xy"], self.nos[b]["xy"])))
                sis = {"AF": "AF", "AQ": "AQ", "ESG": "ESG", "PLV": "PLV"}[fam]
                self.ligar({"fam": fam, "sis": sis, "piso": self.nos[a]["piso"], "a": a, "b": b, "tipo": "v",
                            "L": abs(dz), "mat": self.material(sis), "dn_fixo": None, "pend": None,
                            "layer": rid, "rid": rid})

    def intensidade(self):
        reg = self.pj.get("regiao_pluviometrica") or D.regiao_concelho(self.pj.get("concelho", ""))
        a, b = D.IDF[reg][int(self.pj.get("periodo_retorno", D.T_RETORNO))]
        return a * D.DURACAO_MIN ** b  # mm/h

    # --- arvores ---
    def arvore(self, fam):
        """BFS a partir das raizes; devolve ordem (raiz->folhas) e preenche pai/troço_pai."""
        raizes = [n["id"] for n in self.nos if n["fam"] == fam and n["raiz"]]
        ordem, visto = [], set()
        fila = deque()
        for r in raizes:
            self.nos[r]["pai"], self.nos[r]["tpai"], self.nos[r]["origem"] = None, None, r
            visto.add(r)
            fila.append(r)
        while fila:
            u = fila.popleft()
            ordem.append(u)
            for tid in self.adj[u]:
                t = self.troços[tid]
                v = t["b"] if t["a"] == u else t["a"]
                if v in visto:
                    if self.nos[u]["tpai"] != tid and t.get("_ciclo") is None:
                        t["_ciclo"] = True
                        self.av.append("%s: rede em anel perto de (%.2f; %.2f) - calculo em arvore"
                                       % (fam, *self.nos[v]["xy"]))
                    continue
                visto.add(v)
                self.nos[v]["pai"], self.nos[v]["tpai"], self.nos[v]["origem"] = u, tid, self.nos[u]["origem"]
                t["montante"], t["jusante"] = (u, v) if fam in ("AF", "AQ") else (v, u)
                t["filho"] = v
                fila.append(v)
        soltos = [t for t in self.troços if t["fam"] == fam and "filho" not in t and not t.get("_ciclo")]
        if soltos:
            pisos = sorted(set(self.pisos[t["piso"]]["nome"] for t in soltos))
            o = {"AF": "contador (HID_CONT)", "AQ": "esquentador/termoacumulador", "ESG": "caixa (HID_CV)",
                 "PLV": "caixa (HID_CV)"}.get(fam, "origem")
            self.av.append("%s: %d troços sem ligacao a %s (pisos: %s) - nao calculados"
                           % (fam, len(soltos), o, ", ".join(pisos)))
        filhos = defaultdict(list)
        for v in ordem:
            if self.nos[v]["tpai"] is not None:
                filhos[self.nos[v]["pai"]].append(v)
        return ordem, filhos

    # ============================ AGUA ============================
    def caudais_agua(self, fam, ordem, filhos):
        k = D.FLUX_SIMULTANEOS
        for v in reversed(ordem):
            n = self.nos[v]
            q, flux = 0.0, []
            for i in n["dev"]:
                ap = self.aparelhos[i]
                qi = ap["qaq"] if fam == "AQ" else (ap["qaf"] if ap["tipo"] not in ("ESQ", "TERM") else ap.get("qaf_aq", 0.0))
                if ap.get("flux") and fam == "AF":
                    flux.append(qi)  # fluxometros somados a parte (art. 91.º-5)
                else:
                    q += qi
            for c in filhos[v]:
                q += self.nos[c]["Qa"]
                flux += self.nos[c]["Qflux"]
            n["Qa"], n["Qflux"] = q, sorted(flux, reverse=True)[:k]
            n["nflux"] = sum(1 for i in n["dev"] if self.aparelhos[i].get("flux")) + sum(self.nos[c].get("nflux", 0) for c in filhos[v])

    def dimensionar_agua(self, fam, ordem, filhos):
        for v in reversed(ordem):
            n = self.nos[v]
            if n["tpai"] is None:
                continue
            t = self.troços[n["tpai"]]
            qa = n["Qa"] + sum(n["Qflux"])
            qc = D.qc_agua(n["Qa"], self.pj.get("nivel_conforto")) + sum(n["Qflux"])
            dn_min = max([self.troços[self.nos[c]["tpai"]]["dn"] for c in filhos[v]] + [D.DN_MIN_AGUA.get(t["mat"], 0)])
            serie = D.MATERIAIS[t["mat"]]["serie"]
            if t["dn_fixo"]:
                e = next((x for x in serie if x[0] == t["dn_fixo"]), None)
                if e is None:
                    self.av.append("%s %s DN%d nao existe na serie comercial %s" % (fam, t["mat"], t["dn_fixo"], t["mat"]))
                    e = (t["dn_fixo"], t["dn_fixo"] * 0.8)
                t["modo"] = "verificado"
            else:
                e = next((x for x in serie if x[0] >= dn_min and vel(qc, x[1]) <= D.V_MAX_AGUA), serie[-1])
                t["modo"] = "dimensionado"
            t.update(Qa=qa, Qc=qc, dn=e[0], di=e[1])
            t["V"] = vel(qc, e[1])
            t["J"] = D.flamant(t["V"], e[1] / 1000.0, D.MATERIAIS[t["mat"]]["b"])
            t["dH"] = t["J"] * t["L"] * (1 + D.PERDAS_SINGULARES)
            t["ok"] = []
            if t["V"] > D.V_MAX_AGUA + 1e-9:
                t["ok"].append("V > %.1f m/s" % D.V_MAX_AGUA)
            if qc > 0 and t["V"] < D.V_MIN_AGUA:
                t["ok"].append("V < %.1f m/s" % D.V_MIN_AGUA)

    def pressoes(self, fam, ordem):
        for v in ordem:
            n = self.nos[v]
            if n["tpai"] is None:
                if n["raiz"]["tipo"] == "CONT":
                    n["P"] = float(self.pj.get("pressao_disponivel_kPa", D.PRESSAO_DEFEITO))
                else:  # aquecedor: pressao AF no aparelho - perda no aparelho
                    paf = None
                    for i in n["dev"]:
                        naf = self.aparelhos[i]["nos"].get("AF")
                        if naf is not None and self.nos[naf]["P"] is not None:
                            paf = self.nos[naf]["P"]
                    if paf is None:
                        self.av.append("AQ: aquecedor '%s' sem alimentacao AF calculada - assumida pressao do contador"
                                       % n["raiz"]["id"])
                        paf = float(self.pj.get("pressao_disponivel_kPa", D.PRESSAO_DEFEITO))
                    n["P"] = paf - D.PERDA_AQUECEDOR_KPA
                continue
            t = self.troços[n["tpai"]]
            dz = n["z"] - self.nos[n["pai"]]["z"]
            n["P"] = self.nos[n["pai"]]["P"] - G * (t["dH"] + dz)
            t["P0"], t["P1"] = self.nos[n["pai"]]["P"], n["P"]
            if n["dev"]:
                if n["P"] < D.P_MIN_KPA:
                    t["ok"].append("P < %d kPa no aparelho" % D.P_MIN_KPA)
                elif n["P"] < D.P_REC_MIN_KPA:
                    t["ok"].append("P abaixo do recomendado (%d-%d kPa)" % (D.P_REC_MIN_KPA, D.P_REC_MAX_KPA))
            if n["P"] > D.P_MAX_KPA:
                t["ok"].append("P > %d kPa (redutor de pressao)" % D.P_MAX_KPA)

    # ============================ DRENAGEM ============================
    def caudais_dren(self, fam, ordem, filhos):
        for v in reversed(ordem):
            n = self.nos[v]
            n["Qa"] = sum(self.aparelhos[i]["qdesc"] for i in n["dev"]) + sum(self.nos[c]["Qa"] for c in filhos[v])
            n["ndev"] = len(n["dev"]) + sum(self.nos[c]["ndev"] for c in filhos[v])
            n["dnap"] = max([self.aparelhos[i]["dn"] or 0 for i in n["dev"]] + [0])

    def dimensionar_dren(self, fam, ordem, filhos):
        pluvial = fam == "PLV"
        for v in reversed(ordem):
            n = self.nos[v]
            if n["tpai"] is None:
                continue
            t = self.troços[n["tpai"]]
            qa = n["Qa"]
            qc = qa if pluvial else D.qc_esgoto(qa, n["ndev"])
            serie = D.MATERIAIS[t["mat"]]["serie_dren"]
            if not serie:
                self.av.append("%s: material %s nao tem serie de drenagem - usado PVC" % (fam, t["mat"]))
                t["mat"] = "PVC"
                serie = D.MATERIAIS["PVC"]["serie_dren"]
            dn_min = max([self.troços[self.nos[c]["tpai"]]["dn"] for c in filhos[v]] + [n["dnap"]])
            if t["tipo"] == "v":
                t["classe"] = "Tubo de queda"
                dn_min = max(dn_min, D.DN_MIN_TQ)
                tsf = (lambda d: D.TS_TQ_PLUVIAL) if pluvial else D.taxa_ocupacao
                cumpre = lambda x: x[1] >= D.diam_tubo_queda(qc, tsf(x[1]))
            else:
                coletor = t["sis"] in ("ESGC", "PLVC")
                individual = n["ndev"] <= 1 and not coletor
                t["classe"] = "Coletor predial" if coletor else ("Ramal individual" if individual else "Ramal coletivo")
                if coletor:
                    dn_min = max(dn_min, D.DN_MIN_COLETOR)
                    if t["L"] > D.DIST_MAX_CAIXAS:
                        self.av.append("%s: coletor com %.1f m sem caixa/boca de limpeza (max %g m, art. 249.º)"
                                       % (self.pisos[t["piso"]]["nome"], t["L"], D.DIST_MAX_CAIXAS))
                if pluvial:
                    dn_min = max(dn_min, D.DN_MIN_RAMAL_PLUVIAL)
                if t["pend"] is None:
                    t["pend"] = D.PEND_DEFEITO["PLV" if pluvial else ("COL" if coletor else "RAMAL")]
                hd = (D.ALTURA_PLUVIAL if pluvial else D.ALTURA_COLETOR if coletor
                      else D.ALTURA_RAMAL_INDIVIDUAL if individual else D.ALTURA_RAMAL)
                cumpre = lambda x: manning(x[1] / 1000.0, t["pend"] / 100.0, D.MATERIAIS[t["mat"]]["ks"], hd) >= qc
                t["hD_lim"] = hd
            if t["dn_fixo"]:
                e = next((x for x in serie if x[0] == t["dn_fixo"]), None)
                if e is None:
                    self.av.append("%s %s DN%d nao existe na serie comercial" % (fam, t["mat"], t["dn_fixo"]))
                    e = (t["dn_fixo"], t["dn_fixo"] * 0.92)
                t["modo"] = "verificado"
            else:
                e = next((x for x in serie if x[0] >= dn_min and cumpre(x)), serie[-1])
                t["modo"] = "dimensionado"
            t.update(Qa=qa, Qc=qc, dn=e[0], di=e[1], ok=[])
            if not cumpre(e):
                t["ok"].append("capacidade insuficiente")
            if e[0] < dn_min:
                t["ok"].append("DN inferior a montante/aparelho (%d)" % dn_min)
            if t["tipo"] == "h":
                i = t["pend"]
                pmin = D.PEND_MIN_PLUVIAL if pluvial else D.PEND_MIN
                if i < pmin or i > D.PEND_MAX:
                    t["ok"].append("pendente fora de %g-%g %%" % (pmin, D.PEND_MAX))
                h = altura_relativa(qc, e[1] / 1000.0, i / 100.0, D.MATERIAIS[t["mat"]]["ks"])
                t["hD"] = h
                t["V"] = vel_parcial(qc, e[1] / 1000.0, h)
                if t["classe"] == "Coletor predial" and qc > 0 and not (D.V_MIN_COLETOR <= t["V"] <= D.V_MAX_COLETOR):
                    t["ok"].append("V fora de %.1f-%.1f m/s" % (D.V_MIN_COLETOR, D.V_MAX_COLETOR))
            else:
                t["ts"] = tsf(e[1])
        # tubo de queda com diametro constante (o maior) - art. 231.º-2
        por_rid = defaultdict(list)
        for t in self.troços:
            if t["fam"] == fam and t["tipo"] == "v" and "dn" in t:
                por_rid[t["rid"]].append(t)
        for lst in por_rid.values():
            emax = max(lst, key=lambda t: t["dn"])
            for t in lst:
                t["dn"], t["di"] = emax["dn"], emax["di"]

    def cotas(self, fam, ordem):
        off = D.OFFSET[fam]
        for v in ordem:
            n = self.nos[v]
            cota_piso = self.pisos[n["piso"]]["cota"]
            if fam in ("AF", "AQ", "VNT"):
                n["z"] = cota_piso + off
                continue
            if n["tpai"] is None:
                c = n["raiz"].get("cota")
                n["z"] = c if c is not None else cota_piso + D.OFFSET["COL"]
            elif self.troços[n["tpai"]]["tipo"] == "v":
                n["z"] = cota_piso + off  # chegada do ramal ao tubo de queda
            else:
                t = self.troços[n["tpai"]]
                i = t["pend"] if t["pend"] is not None else D.PEND_DEFEITO["RAMAL"]
                n["z"] = self.nos[n["pai"]]["z"] + t["L"] * i / 100.0
                if n["z"] > cota_piso - D.RECOBRIMENTO_MIN:
                    t.setdefault("ok", []).append("cota acima do pavimento - ramal longo")

    # ============================ CICLO ============================
    def calcular(self):
        res = {}
        # AQ primeiro (caudais), para saber a procura dos aquecedores na rede AF
        arv = {f: self.arvore(f) for f in ("AQ", "AF", "ESG", "PLV")}
        self.caudais_agua("AQ", *arv["AQ"])
        for n in self.nos:
            if n["fam"] == "AQ" and n["raiz"] and n["tpai"] is None:
                for i in n["dev"]:
                    self.aparelhos[i]["qaf_aq"] = n.get("Qa", 0.0)
        self.caudais_agua("AF", *arv["AF"])
        for f in ("AF", "AQ"):
            self.dimensionar_agua(f, *arv[f])
            self.cotas(f, arv[f][0])
            self.pressoes(f, arv[f][0])
        for f in ("ESG", "PLV"):
            self.caudais_dren(f, *arv[f])
            for t in self.troços:  # pendente por defeito antes das cotas
                if t["fam"] == f and t["tipo"] == "h" and t["pend"] is None:
                    t["pend"] = D.PEND_DEFEITO["PLV" if f == "PLV" else ("COL" if t["sis"] == "ESGC" else "RAMAL")]
            self.dimensionar_dren(f, *arv[f])
            self.cotas(f, arv[f][0])
        # ventilacao: sem calculo, so geometria
        for n in self.nos:
            if n["fam"] == "VNT":
                n["z"] = self.pisos[n["piso"]]["cota"] + D.OFFSET["VNT"]
        for t in self.troços:
            if t["fam"] == "VNT":
                t.update(dn=t["dn_fixo"] or D.DN_VENTILACAO, modo="indicado", ok=[], classe="Ventilacao")
        return res


# ============================== HIDRAULICA ==============================
def vel(q_ls, di_mm):
    a = math.pi * (di_mm / 1000.0) ** 2 / 4
    return q_ls / 1000.0 / a if a else 0.0


def _secao(d, hd):
    th = 2 * math.acos(1 - 2 * hd)
    A = d * d / 8 * (th - math.sin(th))
    P = d * th / 2
    return A, (A / P if P else 0)


def manning(d, i, ks, hd):
    """caudal (l/min) para altura relativa hd"""
    A, R = _secao(d, min(hd, 0.999))
    return ks * A * R ** (2 / 3) * math.sqrt(i) * 60000.0


def altura_relativa(q_lmin, d, i, ks):
    if q_lmin <= 0:
        return 0.0
    lo, hi = 1e-4, 0.999
    if manning(d, i, ks, hi) < q_lmin:
        return 1.0
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if manning(d, i, ks, m) < q_lmin else (lo, m)
    return hi


def vel_parcial(q_lmin, d, hd):
    if q_lmin <= 0 or hd <= 0:
        return 0.0
    A, _ = _secao(d, min(hd, 0.999))
    return q_lmin / 60000.0 / A


# ============================== SAIDAS ==============================
def xyz(rede, n):
    no = rede.nos[n]
    return [round(no["xy"][0], 4), round(no["xy"][1], 4), round(no["z"], 4)]


def exportar_revit(rede, caminho):
    segs = []
    for t in rede.troços:
        if "dn" not in t or rede.nos[t["a"]]["z"] is None or rede.nos[t["b"]]["z"] is None:
            continue
        a, b = (t.get("montante", t["a"]), t.get("jusante", t["b"]))
        segs.append({"sis": t["sis"], "fam": t["fam"], "mat": t["mat"], "dn": t["dn"],
                     "classe": t.get("classe", ""), "a": xyz(rede, a), "b": xyz(rede, b),
                     "nivel": rede.pisos[t["piso"]]["nivel"], "pend": t.get("pend")})
    aps = [{"tipo": ap["tipo"], "nome": ap["nome"], "nivel": rede.pisos[ap["piso"]]["nivel"],
            "pos": [round(ap["pos"][0], 4), round(ap["pos"][1], 4), rede.pisos[ap["piso"]]["cota"]]}
           for ap in rede.aparelhos]
    niveis = [{"nome": p["nivel"], "cota": p["cota"]} for p in rede.pisos]
    mats = {}
    for m in sorted(set(s["mat"] for s in segs)):
        info = D.MATERIAIS[m]
        serie = dict(info["serie_dren"])
        serie.update(dict(info["serie"]))  # PEAD: agua e esgoto no mesmo segmento
        mats[m] = {"desc": info["desc"], "serie": sorted(serie.items())}
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump({"niveis": niveis, "materiais": mats, "tubos": segs, "aparelhos": aps}, f, ensure_ascii=False, indent=1)


def anotar_dxf(rede):
    saidas = []
    for ip, p in enumerate(rede.pisos):
        doc = abrir(p["ficheiro"])
        f = {4: 0.001, 5: 0.01, 6: 1.0}.get(doc.header.get("$INSUNITS", 6), 1.0)
        if "HID-RESULT" not in doc.layers:
            doc.layers.add("HID-RESULT", color=6)
        msp = doc.modelspace()
        for t in rede.troços:
            if t["piso"] != ip or t["tipo"] != "h" or "dn" not in t:
                continue
            A, B = rede.nos[t["a"]]["xy"], rede.nos[t["b"]]["xy"]
            ang = math.degrees(math.atan2(B[1] - A[1], B[0] - A[0]))
            if ang > 90 or ang <= -90:
                ang -= 180 * (1 if ang > 0 else -1)
            txt = "%s %s %%%%c%d" % (t["sis"], t["mat"], t["dn"])
            if t["fam"] in ("ESG", "PLV") and t.get("pend") is not None:
                txt += " i=%g%%" % t["pend"]
            if t.get("ok"):
                txt += " (!)"
            m = ((A[0] + B[0]) / 2 / f, (A[1] + B[1]) / 2 / f)
            msp.add_text(txt, height=0.08 / f, rotation=ang, dxfattribs={"layer": "HID-RESULT"}) \
               .set_placement(m, align=TextEntityAlignment.BOTTOM_CENTER)
        for n in rede.nos:
            if n["piso"] == ip and n["dev"] and n.get("P") is not None:
                msp.add_text("P=%.0f kPa" % n["P"], height=0.06 / f, dxfattribs={"layer": "HID-RESULT", "color": 1}) \
                   .set_placement((n["xy"][0] / f + 0.1 / f, n["xy"][1] / f - 0.1 / f))
        out = os.path.splitext(p["ficheiro"])[0] + "_RESULT.dxf"
        doc.saveas(out)
        saidas.append(out)
    return saidas


def main(caminho_projeto):
    with open(caminho_projeto, encoding="utf-8") as f:
        pj = json.load(f)
    pasta = os.path.dirname(os.path.abspath(caminho_projeto))
    avisos = []
    pisos = [ler_piso(os.path.join(pasta, p), avisos) for p in pj["pisos"]]
    pisos.sort(key=lambda p: p["cota"])
    rede = Rede(pj, pisos, avisos)
    rede.construir()
    rede.calcular()
    base = os.path.join(pasta, os.path.splitext(os.path.basename(caminho_projeto))[0])
    import hid_excel
    hid_excel.escrever(rede, base + "_calculo.xlsx")
    exportar_revit(rede, base + "_revit.json")
    dxfs = anotar_dxf(rede)
    n_falhas = sum(1 for t in rede.troços if t.get("ok"))
    print("Trocos: %d | com observacoes: %d | avisos: %d" % (len(rede.troços), n_falhas, len(avisos)))
    print("Escrito:", base + "_calculo.xlsx", base + "_revit.json", *dxfs, sep="\n  ")
    return rede


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
