"""Fechamento do mês anterior no Caderno (gerador/caderno_anterior.py): a foto congelada e os Reais refeitos."""
import copy
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from gerador import caderno, caderno_anterior as CA, caderno_itens as CI, mapeamento as M, saida

CM = M.ColMeta
AGORA = datetime(2027, 1, 5, 9, 30)
DEZ = date(2026, 12, 1)
MACROS = M.INDICADORES_FECHAMENTOS
KS = [k for k in dict.fromkeys(k for g in M.GROUPS.values() for k in g)]
IV, IC, IF = M.INDICADORES_CADERNO_ITENS_VOL, M.INDICADORES_CADERNO_ITENS_COB, M.INDICADORES_CADERNO_ITENS_FAT


def no(meta, real):
    return {"meta": meta, "real": real, "pct": 1, "tendencia": 9, "unavailable": False}


def rota(consultor, m=100, vazio=False):
    ind = {k: {"meta": None, "real": None, "unavailable": True} if vazio or k in CA.FORA else no(m, 50 if k in MACROS else 4) for k in KS}
    return {"consultor": consultor, "baseTotal": 3, "indicators": ind}


def itens(vazio=False):
    if vazio:
        return {"v": [None] * len(IV), "c": [None] * len(IC), "f": [None]}
    return {"v": [[10, 5, 1, 2, 3] for _ in IV], "c": [[8, 4] for _ in IC], "f": [[1000, 500.5]]}


def payload(mes="Dezembro/26", fech=True, com_itens=True):
    p = {"MES_LABEL": mes, "DATA_ONTEM": "2026-12-31", "TOTAL_DIAS_UTEIS": 22, "FECHAMENTO": fech, "DIA_ONTEM": 22,
         "GROUPS": copy.deepcopy(M.GROUPS), "NEUTRALIZA_ROTAS": ["151"], "VIRTUAIS_ROTAS": ["G1-EV"],
         "EVENTUAIS_ROTAS": ["G1-EV"], "SEGS": ["BOTECO", "MERCADO"],
         "NOME_SUPERVISOR": {"SV.G1.1": "FULANO", "SV.AP.1": "BELTRANO"},
         "DATA": {"G1": {"SV.G1.1": {"111": rota("A"), "112": rota("B")}, "SV.G1.EV": {"G1-EV": rota("", vazio=True)}},
                  "AP": {"SV.AP.1": {"A11": rota("C")}}},
         "CLIENT_ROSTER": {"111": [[1, "X", 0, 0, 0], [2, "Y", 1, 0, 0]]}}
    if com_itens:
        p["CADERNO_ITENS"] = {"IND_VOL": list(IV), "IND_COB": list(IC), "IND_FAT": list(IF),
                              "ROTAS": {"111": itens(), "112": itens(), "G1-EV": itens(True), "A11": itens()}}
    return p


def fech(**muda):
    par = {"111": [[120, 200]] * 5, "112": [[100, 90]] * 4 + [None], "A11": [[100, 60]] * 5, "G1-EV": [None] * 4 + [[0, 3]]}
    par.update(muda)
    gc = {r: "AP" if r.startswith("A") else "G1" for r in par}
    sv = {r: f"SV.{gc[r]}.EV" if r.endswith("EV") else f"SV.{gc[r]}.1" for r in par}
    return {"MESES": [{"ANOMES": "202612", "IND": list(MACROS), "ROTAS": par, "GC_DA_ROTA": gc, "SV_DA_ROTA": sv}]}


def linha_vol(r, k, v, status="Acertado", gc="Gc. G1"):
    return {CM.META_ROTA: r, CM.AGRUPADOR: M.ITENS_CADERNO_VOL[k], CM.NF_STATUS: status, CM.VOL_MES: v,
            CM.GC_COMERCIAL: gc}


def linha_b2b(r, pv, cob, fat):
    return {CM.ROTA: r, CM.CLIENTE: str(pv), CM.COB_MES: cob, CM.FATURAMENTO: fat, CM.GC_COMERCIAL: "Gc. G1"}


class Cons:
    """Responde às duas consultas próprias do módulo."""

    def __init__(self, vol, b2b, falha=()):
        self.vol, self.b2b, self.falha, self.filtros = vol, b2b, falha, []

    def colunas(self, objeto):
        return [v for k, v in vars(CM).items() if not k.startswith("_") and isinstance(v, str)]

    def tipo(self, objeto, coluna):
        return "Edm.String"

    def linhas(self, objeto, select, filtro=None, **kw):
        self.filtros.append(filtro)
        nome = "b2b" if CM.FATURAMENTO in select else "vol"
        if nome in self.falha:
            raise RuntimeError("HTTP 500 (simulado)")
        return getattr(self, nome)


VOL = [linha_vol(r, k, 7.04) for r in ("111", "112", "A11") for k in IV]
VOL += [linha_vol("111", "SUCOS", 1), linha_vol("111", "SUCOS", 99, "Cancelada"), linha_vol("--", "SUCOS", 50)]
B2B = [linha_b2b("111", 1, 1, 700.25), linha_b2b("111", 2, 1, -100), linha_b2b("112", 3, 0, 10), linha_b2b("112", 4, 1, 1),
       linha_b2b("A11", 5, 1, 300), linha_b2b("A11", 6, 1, 0), linha_b2b("EV1", 7, 1, 20)]


def dados(erro=None, sem_real=frozenset()):
    pvs = {1, 2, 9}
    cob = {r: {k: set(pvs) for k in M.AGRUPADORES_COBERTURA} for r in ("111", "112", "A11")}
    ci = {r: {k: set(pvs) for k in M.ITENS_CADERNO_COB} for r in ("111", "112", "A11")}
    ev = {"G1": {"CERVEJAS": {20}, "INC HEINEKEN": {20}}}
    painel = caderno.Bloco(cob=cob, cob_ev=ev, segmentos={9: "MERCADO"}, erro=erro)
    di = CI.Dados(cheio=caderno.Bloco(cob=ci, cob_ev={"G1": {"FINI": {20}}}), cheio_sem_real=set(sem_real))
    return SimpleNamespace(caderno=caderno.Dados(None, DEZ, 22, cheio=painel), caderno_itens=di, segmento_venda={})


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "gc").mkdir()

    def ler(self, gc="G1"):
        return saida.ler(self.dir / "gc" / CA.arquivo(gc))

    def gerar(self, p, publicado=None, f=None, cons=None, fe=None, agora=AGORA):
        self.cons = cons or Cons(VOL, B2B)
        return CA.gerar(self.cons, f or dados(), p, publicado, fech() if fe is None else fe, self.dir, agora)


class TestFoto(Base):
    def test_rodada_do_fechamento_tira_a_foto_sem_consultar(self):
        gravados, avisos = self.gerar(payload())
        self.assertEqual((sorted(gravados), avisos, self.cons.filtros), (["ant_AP.json", "ant_G1.json"], [], []))
        a = self.ler()
        self.assertEqual((a["ANOMES"], a["FECHAMENTO"], a["DIA_ONTEM"], a["DIA_HOJE"]), ("202612", True, 22, 22))
        self.assertEqual(list(a["DATA"]), ["G1"])
        self.assertEqual(a["DATA"]["G1"]["SV.G1.1"]["111"]["indicators"]["CERVEJAS"],
                         {"meta": 100, "real": 4, "unavailable": False})
        self.assertEqual(a["DATA"]["G1"]["SV.G1.1"]["111"]["indicators"].get("VENDAZERO"), None)
        self.assertEqual(a["CADERNO_ITENS"]["ROTAS"]["111"]["v"][0], [10, 5, None, None, None])
        self.assertNotIn("CLIENT_ROSTER", a)
        self.assertNotIn("A11", json.dumps(a))

    def test_fechamento_igual_nao_regrava(self):
        self.gerar(payload())
        self.assertEqual(self.gerar(payload(), agora=datetime(2027, 1, 4, 10, 0)), ([], []))

    def test_fechamento_sem_itens_mantem_a_foto(self):
        self.gerar(payload())
        antes = self.ler()
        gravados, avisos = self.gerar(payload(com_itens=False))
        self.assertEqual((gravados, len(avisos), self.ler()), ([], 1, antes))

    def test_payload_de_mes_mais_antigo_nao_passa_por_cima(self):
        self.gerar(payload())
        self.assertEqual(self.gerar(payload("Novembro/26"))[0], [])
        self.assertEqual(self.ler()["ANOMES"], "202612")

    def test_virada_sem_foto_usa_o_publicado(self):
        gravados, avisos = self.gerar(payload("Janeiro/27", fech=False), publicado=payload(fech=False))
        self.assertEqual((sorted(gravados), avisos), (["ant_AP.json", "ant_G1.json"], []))
        self.assertEqual(self.ler()["MES_LABEL"], "Dezembro/26")

    def test_sem_foto_e_publicado_de_outro_mes_avisa(self):
        gravados, avisos = self.gerar(payload("Janeiro/27", fech=False), publicado=payload("Janeiro/27", fech=False))
        self.assertEqual(gravados, [])
        self.assertIn("sem a foto de Dezembro/26", avisos[0])

    def test_grupos_novos_de_janeiro_nao_entram(self):
        self.gerar(payload())
        jan = payload("Janeiro/27", fech=False)
        jan["GROUPS"]["ICS_GC"] = ["ITEM NOVO"]
        self.gerar(jan)
        self.assertEqual(self.ler()["GROUPS"], M.GROUPS)


class TestReais(Base):
    def setUp(self):
        super().setUp()
        self.gerar(payload(), agora=datetime(2027, 1, 4, 18, 0))
        self.jan = payload("Janeiro/27", fech=False)

    def nos(self, a, sv="SV.G1.1"):
        return {r: d["indicators"] for r, d in a["DATA"]["G1"][sv].items()}

    def test_cada_bloco(self):
        gravados, avisos = self.gerar(self.jan)
        self.assertEqual((len(gravados), avisos), (2, []))
        a, i = self.ler(), self.ler()["CADERNO_ITENS"]
        n = self.nos(a)
        self.assertEqual(n["111"][MACROS[0]], {"meta": 120, "real": 200, "unavailable": False})
        self.assertEqual(n["112"][MACROS[4]], {"meta": 100, "real": 0, "unavailable": False})     # sem par: Real 0
        # cobertura: 3 clientes; no KS TT só o do segmento foco (roster) — o 9 é MERCADO na venda
        self.assertEqual((n["111"]["CERVEJAS"], n["111"]["KS TT"]["real"]), ({"meta": 100, "real": 3, "unavailable": False}, 1))
        # itens de volume pela rota da meta; cancelada e sem chave de meta fora
        self.assertEqual(i["ROTAS"]["111"]["v"][IV.index("SUCOS")], [10, 8.0, None, None, None])
        self.assertEqual(i["ROTAS"]["112"]["v"][IV.index("SUCOS")], [10, 7.0, None, None, None])
        self.assertEqual(i["ROTAS"]["111"]["c"][IC.index("FINI")], [8, 3])
        # B2B: clientes distintos com cobertura e R$ com devolução
        self.assertEqual((i["ROTAS"]["111"]["c"][IC.index("B2B")], i["ROTAS"]["111"]["f"][0]), ([8, 2], [1000, 600.25]))
        self.assertEqual(set(a["ATUALIZADO"].values()), {"2027-01-05T09:30"})
        self.assertTrue(all("202612" in f for f in self.cons.filtros))

    def test_rota_oculta_das_eventuais(self):
        self.gerar(self.jan)
        a = self.ler()
        n = self.nos(a, "SV.G1.EV")["G1-EV"]
        self.assertEqual(n[MACROS[4]], {"meta": 0, "real": 3, "unavailable": False})
        self.assertEqual(n["CERVEJAS"], {"meta": 0, "real": 1, "unavailable": False})
        self.assertTrue(n["INC HEINEKEN"]["unavailable"])           # a regra do inc_da_gc é a da foto
        x = a["CADERNO_ITENS"]["ROTAS"]["G1-EV"]
        self.assertEqual((x["c"][IC.index("FINI")], x["c"][IC.index("B2B")], x["f"][0]), ([0, 1], [0, 1], [0, 20.0]))

    def test_rota_que_so_existe_no_fechamento_entra(self):
        self.gerar(self.jan, fe=fech(**{"119": [[0, 5]] * 5, "AP-EV": [[0, 2]] * 5}))
        n = self.nos(self.ler())
        self.assertEqual((n["119"][MACROS[0]]["real"], n["119"]["CERVEJAS"]), (5, {"unavailable": True}))
        ap = self.ler("AP")
        self.assertIn("AP-EV", ap["EVENTUAIS_ROTAS"])
        self.assertIn("AP-EV", ap["DATA"]["AP"]["SV.AP.EV"])

    def test_metas_e_estrutura_ficam_congeladas(self):
        self.jan["DATA"]["G1"]["SV.G1.1"]["111"]["consultor"] = "OUTRO"
        self.jan["CADERNO_ITENS"]["ROTAS"]["111"]["v"][0][0] = 999
        self.gerar(self.jan)
        a = self.ler()
        self.assertEqual(a["DATA"]["G1"]["SV.G1.1"]["111"]["consultor"], "A")
        self.assertEqual(a["CADERNO_ITENS"]["ROTAS"]["111"]["v"][0][0], 10)

    def test_bloco_que_falha_fica_como_estava(self):
        antes = self.ler()
        _, avisos = self.gerar(self.jan, cons=Cons(VOL, B2B, falha=("vol", "b2b")), f=dados(erro="x"), fe={})
        self.assertEqual(self.ler(), antes)
        self.assertEqual(len(avisos), 6)
        _, avisos = self.gerar(self.jan, cons=Cons(VOL, B2B, falha=("b2b",)))
        a = self.ler()
        self.assertEqual((a["ATUALIZADO"]["b2b"], a["ATUALIZADO"]["cob"]), ("2027-01-04T18:00", "2027-01-05T09:30"))
        self.assertEqual(a["CADERNO_ITENS"]["ROTAS"]["111"]["f"][0], [1000, 500.5])

    def test_leitura_pela_metade_nao_entra(self):
        _, avisos = self.gerar(self.jan, cons=Cons([l for l in VOL if l[CM.META_ROTA] != "111"][:3] + [linha_vol("A11", k, 7) for k in IV], []))
        self.assertEqual(sum("menos da metade" in a for a in avisos), 2)
        a = self.ler()
        self.assertEqual(a["CADERNO_ITENS"]["ROTAS"]["111"]["v"][0][1], 5)
        self.assertEqual(a["ATUALIZADO"]["volume"], "2027-01-04T18:00")

    def test_item_sem_real_proprio_fica_com_o_anterior(self):
        self.gerar(self.jan, f=dados(sem_real={"ARTD 3 SKUS"}))
        c = self.ler()["CADERNO_ITENS"]["ROTAS"]["111"]["c"]
        self.assertEqual((c[IC.index("ARTD 3 SKUS")], c[IC.index("SKYY")]), ([8, 4], [8, 3]))


class TestAnomes(unittest.TestCase):
    def test_rotulos(self):
        self.assertEqual([CA.anomes(x) for x in ("Dezembro/26", "Março/27", "", None, "Dez/26", "/26")],
                         ["202612", "202703", None, None, None, None])


if __name__ == "__main__":
    unittest.main()
