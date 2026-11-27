# -*- coding: utf-8 -*-
"""
Dados regulamentares (DR 23/95 - RGSPPDADAR) e comerciais (Portugal) usados por hid_calc.

Fontes:
  [DR]   texto consolidado do DR 23/95 (artigos confirmados no texto)
  [SEC]  anexos do DR 23/95 reproduzidos em fontes secundarias (os anexos so existem em imagem):
         Pedroso, Manual dos Sistemas Prediais, LNEC 2007; memorias de calculo CYPE; teses IST/ISEL/FEUP
  [PRAT] pratica corrente, nao regulamentar
  [CAT]  valores tipicos de catalogo - confirmar com o fabricante escolhido
"""

REFERENCIA = ("Decreto Regulamentar n.º 23/95 (RGSPPDADAR), ret. Decl. 153/95; "
              "Pedroso, Manual dos Sistemas Prediais (LNEC); NP EN 806 / NP EN 12056 (complementar)")

# ---------------- aparelhos ----------------
# qaf/qaq: caudal instantaneo (l/s) Anexo IV [SEC] (mesmo valor AF e AQ)
# qdesc: caudal de descarga (l/min) e dn: DN minimo do ramal individual (mm) Anexo XIV [SEC]
# flux: aparelho com fluxometro (somado a parte, art. 91.º-5)
APARELHOS = {
    "LV":  {"desc": "Lavatorio individual",          "qaf": 0.10, "qaq": 0.10, "qdesc": 30, "dn": 40},
    "BD":  {"desc": "Bide",                          "qaf": 0.10, "qaq": 0.10, "qdesc": 30, "dn": 40},
    "BR":  {"desc": "Bacia de retrete c/ autoclismo", "qaf": 0.10, "qaq": 0.0, "qdesc": 90, "dn": 90},
    "BRF": {"desc": "Bacia de retrete c/ fluxometro", "qaf": 1.50, "qaq": 0.0, "qdesc": 90, "dn": 90, "flux": True},
    "BA":  {"desc": "Banheira",                      "qaf": 0.25, "qaq": 0.25, "qdesc": 60, "dn": 40},
    "CH":  {"desc": "Chuveiro individual",           "qaf": 0.15, "qaq": 0.15, "qdesc": 30, "dn": 40},
    "MI":  {"desc": "Mictorio suspenso",             "qaf": 0.15, "qaq": 0.0, "qdesc": 60, "dn": 50},
    "LL":  {"desc": "Pia lava-louca",                "qaf": 0.20, "qaq": 0.20, "qdesc": 30, "dn": 50},
    "MLL": {"desc": "Maquina de lavar louca",        "qaf": 0.15, "qaq": 0.0, "qdesc": 60, "dn": 50},
    "MLR": {"desc": "Maquina de lavar roupa",        "qaf": 0.20, "qaq": 0.0, "qdesc": 60, "dn": 50},
    "TAN": {"desc": "Tanque",                        "qaf": 0.20, "qaq": 0.0, "qdesc": 60, "dn": 50},
    "TL":  {"desc": "Boca de rega/lavagem 15 mm",    "qaf": 0.30, "qaq": 0.0, "qdesc": 0, "dn": 0},
    "RP":  {"desc": "Ralo de pavimento",             "qaf": 0.0, "qaq": 0.0, "qdesc": 30, "dn": 40},  # [PRAT]
    "ESQ": {"desc": "Esquentador / caldeira",        "qaf": 0.0, "qaq": 0.0, "qdesc": 0, "dn": 0},
    "TERM": {"desc": "Termoacumulador / bomba de calor", "qaf": 0.0, "qaq": 0.0, "qdesc": 0, "dn": 0},
    "RC":  {"desc": "Ralo de cobertura",             "qaf": 0.0, "qaq": 0.0, "qdesc": 0, "dn": 0},
}

# ---------------- simultaneidade agua (art. 91.º, Anexo V) - ajustes CYPE a curva [SEC] ----------------
CONFORTO = {
    "baixo":   [(3.5, 0.5099, 0.5092), (25, 0.4944, 0.5278), (500, 0.2230, 0.7561)],
    "medio":   [(3.5, 0.5469, 0.5137), (25, 0.5226, 0.5364), (500, 0.2525, 0.7587)],
    "elevado": [(3.5, 0.6015, 0.5825), (25, 0.5834, 0.5872), (500, 0.3100, 0.7750)],
}
NIVEL_CONFORTO = "medio"  # regulamentar para habitacao corrente


def qc_agua(qa, nivel=None):
    """caudal de calculo (l/s), sem fluxometros"""
    if qa <= 0:
        return 0.0
    for lim, a, b in CONFORTO[nivel or NIVEL_CONFORTO]:
        if qa <= lim:
            return min(qa, a * qa ** b)
    _, a, b = CONFORTO[nivel or NIVEL_CONFORTO][-1]
    return min(qa, a * qa ** b)


# fluxometros: art. 91.º-5 manda somar segundo o Anexo V (regra nao confirmada em texto) ->
# por seguranca soma-se o caudal de FLUX_SIMULTANEOS fluxometros
FLUX_SIMULTANEOS = 1


# ---------------- simultaneidade drenagem (art. 209.º, Anexo XV) [SEC] ----------------
def qc_esgoto(qa, ndev):
    """caudal de calculo (l/min); ajuste aplicado a partir de 3 aparelhos"""
    if qa <= 0:
        return 0.0
    return qa if ndev < 3 else min(qa, 7.3497 * qa ** 0.5352)


# ---------------- agua ----------------
V_MIN_AGUA, V_MAX_AGUA = 0.5, 2.0                     # art. 94.º-1 b) [DR]
P_MIN_KPA, P_REC_MIN_KPA, P_REC_MAX_KPA, P_MAX_KPA = 50, 150, 300, 600   # art. 87.º-2 [DR]
PERDAS_SINGULARES = 0.20                              # [PRAT] Pedroso
PERDA_AQUECEDOR_KPA = 30                              # [PRAT] confirmar na ficha do aparelho
PRESSAO_DEFEITO = 250                                 # usar o valor declarado pela entidade gestora (art. 92.º)


def flamant(v, d, b):
    """perda de carga unitaria (m/m), Flamant [SEC]"""
    return 4 * b * v ** 1.75 / d ** 1.25 if v > 0 else 0.0


# ---------------- drenagem ----------------
PEND_MIN, PEND_MAX = 1.0, 4.0                         # art. 214.º-1 b) e 246.º [DR]
PEND_MIN_PLUVIAL = 0.5                                # art. 214.º-5 e 246.º [DR]
PEND_DEFEITO = {"RAMAL": 2.0, "COL": 2.0, "PLV": 1.0}
ALTURA_RAMAL_INDIVIDUAL = 1.0  # sec. cheia se distancia sifao-ventilacao cumprir Anexo XVI (art. 214.º-2) [DR]
ALTURA_RAMAL = 0.5             # ramais nao individuais: meia secao (art. 214.º-3/4) [DR]
ALTURA_COLETOR = 0.5           # art. 246.º [DR]
ALTURA_PLUVIAL = 1.0           # ramais e coletores pluviais: secao cheia (art. 214.º-6, 246.º) [DR]
DN_MIN_COLETOR = 100           # art. 247.º [DR] (PVC: 110)
DN_MIN_TQ = 50                 # art. 232.º [DR]
DN_MIN_RAMAL_PLUVIAL = 40      # art. 215.º-2 [DR] (50 com ralo de pinha)
DIST_MAX_CAIXAS = 15.0         # art. 249.º-4 [DR]
V_MIN_COLETOR = 0.6            # [PRAT] autolimpeza
V_MAX_COLETOR = 3.0            # [PRAT] limite das redes publicas (art. 133.º)
DN_VENTILACAO = 75
RECOBRIMENTO_MIN = 0.05


def taxa_ocupacao(d_mm):
    """Anexo XVII [SEC] - tubos de queda sem ventilacao secundaria"""
    if d_mm <= 50:
        return 1 / 3
    if d_mm <= 75:
        return 1 / 4
    if d_mm <= 100:
        return 1 / 5
    if d_mm <= 125:
        return 1 / 6
    return 1 / 7


TS_TQ_PLUVIAL = 1 / 3          # [PRAT] EN 12056-3 (o DR usa Anexo XIX com altura de agua)


def diam_tubo_queda(qc_lmin, ts):
    """diametro interior minimo (mm) [SEC]"""
    return 4.4205 * qc_lmin ** (3 / 8) * ts ** (-5 / 8) if qc_lmin > 0 else 0.0


# ---------------- pluviais (art. 210.º/211.º, Anexo IX) ----------------
C_COBERTURA = 1.0              # art. 211.º [DR]
T_RETORNO = 5                  # minimo art. 210.º-2 [DR]
DURACAO_MIN = 5                # art. 210.º-2 [DR]
IDF = {  # regiao: {T: (a, b)}  I = a·t^b (mm/h, t em min) [SEC]
    "A": {2: (202.72, -0.577), 5: (259.26, -0.562), 10: (290.68, -0.549), 20: (317.74, -0.538)},
    "B": {2: (162.18, -0.577), 5: (207.41, -0.562), 10: (232.54, -0.549), 20: (254.19, -0.538)},
    "C": {2: (243.26, -0.577), 5: (311.11, -0.562), 10: (348.82, -0.549), 20: (381.29, -0.538)},
}

# ---------------- cotas (m, relativas ao piso) [PRAT] ----------------
OFFSET = {"AF": 0.30, "AQ": 0.35, "ESG": -0.25, "PLV": -0.30, "COL": -0.60, "VNT": 2.50}
RAIO_LIGACAO = 0.60

# ---------------- materiais (DN exterior, Di interior em mm) [CAT] ----------------
# b: coeficiente de Flamant (plasticos 0.000134 [SEC]); ks: Manning-Strickler (PVC 120 [SEC])
MATERIAIS = {
    "MC": {"desc": "Multicamada PEX-Al-PEX", "b": 0.000134, "ks": 120,
           "serie": [(16, 12.0), (20, 16.0), (26, 20.0), (32, 26.0), (40, 33.0), (50, 42.0), (63, 54.0)],
           "serie_dren": []},
    "PPR": {"desc": "PP-R PN20 (SDR 6)", "b": 0.000134, "ks": 120,
            "serie": [(20, 13.2), (25, 16.6), (32, 21.2), (40, 26.6), (50, 33.4), (63, 42.0), (75, 50.0), (90, 60.0)],
            "serie_dren": []},
    "PEAD": {"desc": "PEAD PE100 (agua PN16 SDR11 / drenagem)", "b": 0.000134, "ks": 120,
             "serie": [(20, 16.0), (25, 20.4), (32, 26.0), (40, 32.6), (50, 40.8), (63, 51.4), (75, 61.4),
                       (90, 73.6), (110, 90.0)],
             "serie_dren": [(40, 34.0), (50, 44.0), (56, 50.0), (63, 57.0), (75, 69.0), (90, 83.0), (110, 101.4),
                            (125, 115.2), (160, 147.6), (200, 187.6), (250, 234.4), (315, 295.4)]},
    "PVC": {"desc": "PVC-U (EN 1329 interior / EN 1401 SN4 enterrado)", "b": 0.000134, "ks": 120,
            "serie": [],
            "serie_dren": [(32, 26.0), (40, 34.0), (50, 44.0), (75, 69.0), (90, 84.0), (110, 103.6), (125, 118.6),
                           (160, 153.6), (200, 192.2), (250, 240.2), (315, 302.6)]},
}
MATERIAL_DEFEITO = {"AF": "MC", "AQ": "MC", "ESG": "PVC", "PLV": "PVC", "VNT": "PVC"}
DN_MIN_AGUA = {"MC": 16, "PPR": 20, "PEAD": 20}

# ---------------- Lisboa e Vale do Tejo: todos na regiao pluviometrica A [SEC] ----------------
# entidade gestora de agua/saneamento - CONFIRMAR sempre a pressao declarada (art. 92.º) e o regulamento municipal
_ENT = {
    "lisboa": "EPAL (agua) - a confirmar", "oeiras": "SIMAS de Oeiras e Amadora",
    "amadora": "SIMAS de Oeiras e Amadora", "loures": "SIMAR de Loures e Odivelas",
    "odivelas": "SIMAR de Loures e Odivelas", "cascais": "Aguas de Cascais", "mafra": "SMAS de Mafra",
    "torres vedras": "SMAS de Torres Vedras", "vila franca de xira": "SMAS de Vila Franca de Xira",
    "alenquer": "Aguas de Alenquer", "azambuja": "Aguas da Azambuja", "lourinha": "CM Lourinha",
    "almada": "SMAS de Almada", "setubal": "SM de Setubal", "barreiro": "CM Barreiro", "moita": "CM Moita",
    "alcochete": "CM Alcochete", "sesimbra": "CM Sesimbra", "santarem": "Aguas de Santarem",
    "ourem": "Aguas de Ourem", "golega": "CM Golega",
    "sintra": "SMAS de Sintra - a confirmar", "seixal": "a confirmar", "palmela": "a confirmar",
    "montijo": "a confirmar",
}
_LVT = ["alcobaca", "alenquer", "almada", "almeirim", "alpiarca", "amadora", "arruda dos vinhos", "azambuja",
        "barreiro", "benavente", "bombarral", "cadaval", "caldas da rainha", "cartaxo", "cascais", "chamusca",
        "coruche", "entroncamento", "ferreira do zezere", "golega", "lisboa", "loures", "lourinha", "mafra",
        "moita", "montijo", "nazare", "obidos", "odivelas", "oeiras", "ourem", "palmela", "peniche", "rio maior",
        "salvaterra de magos", "santarem", "sardoal", "seixal", "sesimbra", "setubal", "sintra",
        "sobral de monte agraco", "tomar", "torres novas", "torres vedras", "vila franca de xira", "alcochete",
        "abrantes", "constancia", "macao", "mação", "vila nova da barquinha", "alcanena"]
CONCELHOS = {c: {"regiao": "A", "entidade": _ENT.get(c, "a confirmar com o municipio")} for c in _LVT}


def _chave(c):
    import unicodedata
    s = unicodedata.normalize("NFKD", (c or "").strip().lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def regiao_concelho(c):
    return CONCELHOS.get(_chave(c), {}).get("regiao", "A")


def entidade_concelho(c):
    return CONCELHOS.get(_chave(c), {}).get("entidade", "concelho fora de LVT - confirmar")


def parametros():
    return [
        ("Velocidade agua", "%.1f-%.1f m/s" % (V_MIN_AGUA, V_MAX_AGUA), "DR 23/95 art. 94.º-1 b)"),
        ("Pressao nos dispositivos", "%d-%d kPa (recom. %d-%d)" % (P_MIN_KPA, P_MAX_KPA, P_REC_MIN_KPA, P_REC_MAX_KPA),
         "DR 23/95 art. 87.º-2"),
        ("Caudais instantaneos", "Anexo IV", "DR 23/95 art. 90.º; valores via Pedroso/CYPE"),
        ("Caudal de calculo agua", "ajuste a curva Anexo V, conforto %s" % NIVEL_CONFORTO, "DR 23/95 art. 91.º; ajuste CYPE"),
        ("Fluxometros", "soma de %d fluxometro(s) ao caudal de calculo" % FLUX_SIMULTANEOS,
         "art. 91.º-5 - regra do Anexo V a confirmar"),
        ("Perda de carga", "Flamant + %d%% singulares" % round(PERDAS_SINGULARES * 100), "Pratica (Pedroso)"),
        ("Caudais de descarga / DN ramais", "Anexo XIV", "DR 23/95 art. 208.º e 215.º"),
        ("Caudal de calculo drenagem", "Qc = 7.3497·Qa^0.5352 (>=3 aparelhos)", "DR 23/95 art. 209.º, Anexo XV; ajuste"),
        ("Pendente ramais/coletores", "%g-%g %% (pluviais >= %g %%)" % (PEND_MIN, PEND_MAX, PEND_MIN_PLUVIAL),
         "DR 23/95 art. 214.º e 246.º"),
        ("Ramal individual", "secao cheia", "art. 214.º-2 (confirmar distancia sifao-ventilacao, Anexo XVI)"),
        ("Ramais coletivos / coletores", "meia secao", "DR 23/95 art. 214.º-3/4 e 246.º"),
        ("Coletor predial DN min", "%d mm" % DN_MIN_COLETOR, "DR 23/95 art. 247.º"),
        ("Tubo de queda", "taxa de ocupacao Anexo XVII; DN >= maior ramal, min %d" % DN_MIN_TQ,
         "DR 23/95 art. 231.º-232.º"),
        ("Distancia max. entre caixas", "%g m" % DIST_MAX_CAIXAS, "DR 23/95 art. 249.º-4"),
        ("Pluviais", "T >= %d anos, t = %d min, C = %.1f" % (T_RETORNO, DURACAO_MIN, C_COBERTURA),
         "DR 23/95 art. 210.º-211.º, Anexo IX"),
        ("Manning-Strickler Ks", "120 (PVC/PEAD)", "Pedroso"),
        ("Series de tubos", "valores tipicos de catalogo", "Confirmar com o fabricante"),
    ]
