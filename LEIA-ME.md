# HID – Redes prediais de água e drenagem: AutoCAD → cálculo DR 23/95 → Revit 2027

```
AutoCAD (traçado + blocos)  →  hid_calc.py (dimensiona / verifica)  →  Excel + DXF anotado + JSON  →  Dynamo  →  tubos nativos Revit
```

## Ficheiros

| Ficheiro | Para quê |
|---|---|
| `HID_Blocos.dxf` | Biblioteca de blocos. Abrir no AutoCAD e gravar como `HID_Blocos.dwg` numa pasta do *Support File Search Path*. |
| `HID_Layers.lsp` | Comandos AutoCAD: `HIDBASE`, `HIDLAYER`, `HIDBLOCOS`, `HIDAPAR`, `HIDSENTIDO`. |
| `hid_calc.py` | Motor de cálculo (usa `hid_dados_pt.py` e `hid_excel.py`). |
| `hid_dados_pt.py` | Valores regulamentares, séries comerciais e concelhos de LVT, com a fonte de cada valor. |
| `HID_Revit_Dynamo.py` | Script para o nó Python do Dynamo. |
| `gerar_blocos.py` | Volta a gerar a biblioteca, se alterar os blocos. |
| `exemplo/` | Moradia de 2 pisos já calculada (DXF, Excel, JSON). |

Uma vez no computador: `pip install ezdxf openpyxl`.

## 1. AutoCAD

1. `APPLOAD` → `HID_Layers.lsp`, depois `HIDBASE` (layers) e `HIDBLOCOS` (blocos).
2. **Um desenho por piso**, em metros, sobre a planta de arquitetura e sempre na mesma origem.
3. Inserir **`HID_PISO`** (com `HIDAPAR` → PISO) e preencher os atributos:
   - NOME, por exemplo Piso 1;
   - COTA, por exemplo 3.00;
   - NIVEL, com o nome do nível no Revit.
4. Traçar as redes com LINE ou PLINE, só com troços retos:

   | Layer | Rede |
   |---|---|
   | `HID-AF` / `HID-AQ` | Água fria / quente |
   | `HID-ESG` | Ramais de descarga |
   | `HID-ESGC` | Coletor predial (mín. DN 110, meia secção) |
   | `HID-PLV` / `HID-PLVC` | Ramais / coletores pluviais |
   | `HID-VNT` | Ventilação (sem cálculo; DN indicado ou 75) |

   - **Sem DN no layer, o programa dimensiona.** Com DN no layer (ex.: `HID-AF-MC-26`), o programa apenas verifica.
   - O material pode ir no layer (`HID-AF-PPR`); se não for, usa-se o do projeto.
   - A pendente também pode ir no layer: `-P1.5` = 1,5 %.
   - O sentido em que as linhas são desenhadas é indiferente: o escoamento é deduzido a partir da caixa de saída.
5. Inserir os aparelhos com **`HIDAPAR`**. O ponto de inserção é o ponto de ligação, e as linhas de cada rede devem terminar a menos de **0,60 m** desse ponto.

   | Bloco | | Bloco | |
   |---|---|---|---|
   | LV | Lavatório | MLL | Máq. lavar louça |
   | BD | Bidé | MLR | Máq. lavar roupa |
   | BR / BRF | Bacia retrete (autoclismo / fluxómetro) | TAN | Tanque |
   | BA | Banheira | TL | Boca de rega/lavagem |
   | CH | Chuveiro | RP | Ralo de pavimento |
   | MI | Mictório | LL | Lava-louça |
   | **CONT** | Contador (origem AF) | **ESQ / TERM** | Esquentador / termoacumulador (consome AF, origem AQ) |
   | **CM** | Coluna montante (ID, SIS=AF/AQ) | **TQ** | Tubo de queda (ID, SIS=ESG/PLV) |
   | **CV** | Caixa de ramal / visita (saída; COTA opcional) | **RC** | Ralo de cobertura (AREA m², C) |
   | **PERS1 / PERS2** | Personalizáveis: NOME, QAF, QAQ, QDESC, DNDESC | | |

   - **Ligação entre pisos:** coloque o mesmo `CM` ou `TQ` (mesmo **ID**) na mesma posição em todos os pisos que atravessa.
   - **Personalizar caudais:** todos os aparelhos têm os atributos invisíveis QAF, QAQ, QDESC e DNDESC. Se ficarem vazios, aplica-se o valor do regulamento; um valor preenchido substitui-o. Edite-os com `EATTEDIT`.
6. Gravar cada piso também em **DXF**. O programa lê DWG diretamente se o ODA File Converter estiver instalado.

## 2. Cálculo

Criar um `projeto.json` na pasta dos desenhos (ver `exemplo/projeto.json`):

```json
{
  "nome": "Moradia X",
  "concelho": "Oeiras",
  "pressao_disponivel_kPa": 300,
  "nivel_conforto": "medio",
  "periodo_retorno": 5,
  "pisos": ["piso0.dxf", "piso1.dxf"],
  "materiais": {"AF": "MC", "AQ": "MC", "ESG": "PVC", "ESGC": "PVC", "PLV": "PVC"}
}
```

- **Pressão disponível:** é a que a entidade gestora declara (art. 92.º), já descontada a perda no contador.
- **Materiais:** `MC`, `PPR`, `PEAD` (água e drenagem), `PVC` (drenagem).

Correr:

```bash
python hid_calc.py projeto.json
```

Resultados:
- **`projeto_calculo.xlsx`**, com as folhas:
  - Resumo;
  - AF / AQ: Qa, Qc, DN, V, J, pressões;
  - ESG / PLV: Qc, DN, i, h/D, taxa de ocupação;
  - Aparelhos;
  - Avisos;
  - Parâmetros, com a fonte de cada valor.

  As linhas com problemas ficam a vermelho.
- **`pisoX_RESULT.dxf`**: cada planta com o layer `HID-RESULT`, que anota diâmetro, material, pendente e a pressão em cada aparelho.
- **`projeto_revit.json`**: o ficheiro que o Revit vai ler.

## 3. Revit 2027

1. Os níveis do Revit devem ter **os mesmos nomes** que o atributo NIVEL dos blocos `HID_PISO`. Os Piping Systems devem chamar-se, por exemplo, Água Fria, Água Quente, Águas Residuais, Águas Pluviais e Ventilação.
2. Abrir **Manage → Dynamo**, criar um nó **Python Script** (motor CPython3 ou PythonNet3) e colar `HID_Revit_Dynamo.py`. Preencher `CAMINHO_JSON` no topo do script e ligar um nó Watch.
3. Carregar em **Run**. O script:
   - cria os Pipe Types `HID - <material>` com as séries comerciais (diâmetro exterior e interior);
   - desenha os tubos nos sistemas certos;
   - coloca curvas, tês e cruzetas. As famílias de acessórios vêm do Pipe Type base do template: confirme as Routing Preferences.
4. **Aparelhos Revit (opcional):** preencher `FAMILIAS` ("Família : Tipo") e pôr `COLOCAR_APARELHOS = True`.
5. Ao voltar a correr, o script apaga o que criou antes (Comentários = `AUTO-HID`) e cria tudo de novo.

## O que o cálculo cumpre (DR 23/95)

**Água**
- Caudais instantâneos do Anexo IV.
- Caudal de cálculo pela curva do Anexo V (conforto médio); os fluxómetros são somados à parte.
- Velocidade entre 0,5 e 2 m/s (art. 94.º).
- Pressão nos aparelhos entre 50 e 600 kPa, recomendado 150–300 (art. 87.º).
- Perda de carga pela fórmula de Flamant, mais 20 % de perdas singulares.
- A pressão no esquentador é a da rede AF menos 30 kPa (configurável).

**Drenagem**
- Caudais de descarga e DN mínimos do Anexo XIV.
- Caudal de cálculo pela curva do Anexo XV, aplicada a partir de 3 aparelhos.
- Pendente entre 1 e 4 %.
- Ramais individuais a secção cheia; ramais coletivos e coletores a meia secção.
- O diâmetro nunca diminui no sentido do escoamento.
- Coletor com DN ≥ 100 e caixas ou bocas de limpeza a no máximo 15 m.
- Tubo de queda: taxa de ocupação do Anexo XVII, DN constante, ≥ maior ramal e no mínimo 50.

**Pluviais**
- Região A (todo o território de LVT), T = 5 anos, 5 min, C = 1.
- Ramais e coletores a secção cheia, com pendente ≥ 0,5 %.

**Ainda por confirmar ou validar pelo projetista**
- Os anexos do DR só existem em imagem, por isso os valores vêm do Manual do LNEC (Pedroso) e de memórias de cálculo publicadas. Estão marcados `[SEC]` em `hid_dados_pt.py`.
- Por confirmar:
  - regra de simultaneidade dos fluxómetros;
  - distâncias sifão–ventilação (Anexo XVI);
  - ventilação secundária (Anexo XXI);
  - tubos de queda pluviais: usada taxa de ocupação de 1/3 (EN 12056-3) em vez do Anexo XIX.
- As séries de tubos são valores típicos de catálogo: confirmar com o fabricante.
- Entidade gestora e regras municipais: confirmar sempre a pressão declarada e o regulamento do concelho.
