;;; HID_Layers.lsp - tracado de redes prediais (agua e drenagem) para calculo e Revit
;;;
;;; Layers:  HID-<SIS>[-<MAT>][-<DN>][-P<pendente %>]
;;;   SIS : AF agua fria | AQ agua quente | ESG ramal de descarga | ESGC coletor predial
;;;         PLV ramal pluvial | PLVC coletor pluvial | VNT ventilacao
;;;   MAT : MC | PPR | PEAD | PVC        (opcional - vazio = material do projeto)
;;;   DN  : diametro exterior em mm      (opcional - vazio = dimensionamento automatico)
;;;   Ex.: HID-AF   HID-AF-PPR   HID-AF-MC-26   HID-ESG   HID-ESGC-PVC-125-P1.5
;;;
;;; Comandos:
;;;   HIDBASE    cria os layers base (sem DN = dimensionamento automatico)
;;;   HIDLAYER   cria e ativa um layer (com material/DN/pendente opcionais)
;;;   HIDBLOCOS  importa as definicoes de blocos de HID_Blocos.dwg
;;;   HIDAPAR    insere um aparelho/acessorio HID_ no layer HID-APAR
;;;   HIDSENTIDO mostra o sentido das linhas selecionadas

(vl-load-com)

(setq *hid-cores* '(("AF" . 5) ("AQ" . 1) ("ESG" . 30) ("ESGC" . 32) ("PLV" . 4) ("PLVC" . 140) ("VNT" . 3)))

(defun hid:criar (nome sis / cor)
  (setq cor (cdr (assoc sis *hid-cores*)))
  (if (not (tblsearch "LAYER" nome))
    (command "_.-LAYER" "_N" nome "_C" (itoa cor) nome "")
  )
  nome
)

(defun c:HIDBASE ()
  (foreach s *hid-cores* (hid:criar (strcat "HID-" (car s)) (car s)))
  (if (not (tblsearch "LAYER" "HID-APAR")) (command "_.-LAYER" "_N" "HID-APAR" "_C" "7" "HID-APAR" ""))
  (princ "\nLayers HID criados (dimensionamento automatico).")
  (princ)
)

(defun c:HIDLAYER (/ sis mat dn pend nome)
  (initget 1 "AF AQ ESG ESGC PLV PLVC VNT")
  (setq sis (getkword "\nSistema [AF/AQ/ESG/ESGC/PLV/PLVC/VNT]: "))
  (initget "MC PPR PEAD PVC")
  (setq mat (getkword "\nMaterial [MC/PPR/PEAD/PVC] <do projeto>: "))
  (initget 6)
  (setq dn (getint "\nDN exterior em mm <automatico>: "))
  (setq pend "")
  (if (member sis '("ESG" "ESGC" "PLV" "PLVC"))
    (setq pend (vl-string-translate "," "." (getstring "\nPendente % <por defeito>: ")))
  )
  (setq nome (strcat "HID-" sis
                     (if mat (strcat "-" mat) "")
                     (if dn (strcat "-" (itoa dn)) "")
                     (if (/= pend "") (strcat "-P" pend) "")))
  (hid:criar nome sis)
  (setvar "CLAYER" nome)
  (princ (strcat "\nLayer atual: " nome))
  (princ)
)

(defun c:HIDBLOCOS (/ f)
  (setq f (findfile "HID_Blocos.dwg"))
  (if (not f) (setq f (getfiled "Biblioteca de blocos HID" "HID_Blocos" "dwg" 0)))
  (if f
    (progn
      (command "_.-INSERT" f "0,0" "1" "1" "0")
      (entdel (entlast))  ; fica so com as definicoes dos blocos
      (princ "\nBlocos HID importados.")
    )
  )
  (princ)
)

(defun c:HIDAPAR (/ tipo)
  (if (not (tblsearch "BLOCK" "HID_LV")) (c:HIDBLOCOS))
  (initget 1 "LV BD BR BRF BA CH MI LL MLL MLR TAN TL RP CONT ESQ TERM CM TQ CV RC PISO PERS1 PERS2")
  (setq tipo (getkword
    "\nAparelho [LV/BD/BR/BRF/BA/CH/MI/LL/MLL/MLR/TAN/TL/RP/CONT/ESQ/TERM/CM/TQ/CV/RC/PISO/PERS1/PERS2]: "))
  (if (not (tblsearch "LAYER" "HID-APAR")) (command "_.-LAYER" "_N" "HID-APAR" "_C" "7" "HID-APAR" ""))
  (setvar "CLAYER" "HID-APAR")
  (setvar "ATTREQ" 1)
  (setvar "ATTDIA" 1)
  (command "_.-INSERT" (strcat "HID_" tipo) pause "1" "1" pause)
  (princ)
)

(defun c:HIDSENTIDO (/ ss i obj p1 p2 ang dist)
  (princ "\nSelecione linhas/polilinhas: ")
  (if (setq ss (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE"))))
    (progn
      (redraw)
      (setq i 0)
      (repeat (sslength ss)
        (setq obj (vlax-ename->vla-object (ssname ss i)))
        (setq p1 (vlax-curve-getStartPoint obj)
              p2 (vlax-curve-getPointAtParam obj
                   (min (+ (vlax-curve-getStartParam obj) 1.0) (vlax-curve-getEndParam obj))))
        (setq ang (angle p1 p2) dist (* 0.04 (getvar "VIEWSIZE")))
        (grvecs (list 2 p1 (polar p1 ang dist)
                      (polar p1 ang dist) (polar (polar p1 ang dist) (+ ang 2.6) (* 0.4 dist))
                      (polar p1 ang dist) (polar (polar p1 ang dist) (- ang 2.6) (* 0.4 dist))))
        (setq i (1+ i))
      )
      (princ "\nREDRAW limpa as setas.")
    )
  )
  (princ)
)

(princ "\nHID carregado: HIDBASE, HIDLAYER, HIDBLOCOS, HIDAPAR, HIDSENTIDO")
(princ)
