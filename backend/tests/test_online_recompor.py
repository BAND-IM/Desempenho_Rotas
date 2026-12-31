"""
Cobertura online vazia na virada da carga do Datasphere (31/12/2026): a medida FX_COBERTURA_WF_ONLINE some numa
gerência com o volume online normal. `online.recompor` refaz os clientes com os dados da própria rodada, e o zero
verdadeiro continua zero.
"""
import copy
import unittest
from datetime import datetime

from gerador import itens_online, mapeamento as M
from gerador.fontes import carregar_vendas
from gerador.online import montar_online, recompor
from gerador.tipos import Online

CM = M.ColMeta
AGORA = datetime(2026, 12, 31, 9, 20)
AG_CERV, AG_KAPO, AG_KS = "Cervejas", "Kapo", "Ks Tt"
P = {"FECHAMENTO": False, "MES_LABEL": "Dezembro/26",
     "DATA": {"G1": {"SV.G1.1": {"111": {}, "112": {}}}, "AP": {"SV.AP.1": {"A31": {}}}},
     "COBERTOS": {"111": {"CERVEJAS": [1, 2]}, "A31": {"CERVEJAS": [50]}},
     "COBERTOS_CADERNO": {"111": {"SPRITE INDIVIDUAL": [1], "B2B": [2]}}}


class Falsa:
    def __init__(self, linhas):
        self.dados = linhas

    def colunas(self, _):
        return [v for k, v in vars(CM).items() if isinstance(v, str) and not k.startswith("_")]

    def tipo(self, *_):
        return "Edm.String"

    def em_paralelo(self, tarefas):
        return {k: self.dados for k in tarefas}


def _l(rota, pv, ag=AG_CERV, vol=2.0, cob=None, mes=None):
    return {CM.ROTA: rota, CM.CLIENTE: pv, CM.AGRUPADOR: ag, CM.VOL_ONLINE: vol, CM.COB_ONLINE: cob,
            CM.COB_ONLINE_GERAL: 1, CM.COB_MES: mes}


def _online(linhas):
    o = Online(atualizado_em=AGORA)
    carregar_vendas(Falsa(linhas), "202612", [], None, o, so_pedidos_hoje=True)
    return o


# 111: 1 e 2 já cobertos (vazio normal); 10 a 15 ainda não cobertos
G1 = [_l("111", pv) for pv in (1, 2)] + [_l("111", pv, cob=1) for pv in range(10, 16)]
AP = [_l("A31", 50), _l("A31", 60, cob=1), _l("A31", 61, cob=1)]


def _some(linhas):
    return [dict(l, **{CM.COB_ONLINE: None}) for l in linhas]


class TestRecompor(unittest.TestCase):
    def test_rodada_normal_nao_muda(self):
        o = _online(G1 + AP)
        novo, avisos = recompor(o, P)
        self.assertEqual((novo.clientes, avisos), (o.clientes, []))

    def test_gerencia_vazia_volta_igual_a_rodada_boa(self):
        boa, ruim = _online(G1 + AP), _online(_some(G1) + AP)
        self.assertNotIn("111", ruim.clientes)
        novo, avisos = recompor(ruim, P)
        self.assertEqual(montar_online(novo), montar_online(boa))
        self.assertEqual(len(avisos), 1)
        self.assertIn("G1 (6 pares", avisos[0])
        self.assertNotIn("111", ruim.clientes)      # a entrada não é alterada

    def test_so_parte_das_rotas_da_gerencia(self):
        outra = [_l("112", pv, cob=1) for pv in range(20, 24)]
        novo, avisos = recompor(_online(_some(G1) + outra), P)
        self.assertEqual(novo.clientes, _online(G1 + outra).clientes)
        self.assertEqual(len(avisos), 1)

    def test_zero_verdadeiro_continua_zero(self):
        for linhas in ([], [_l("111", 1), _l("111", 2)], [_l("111", pv, vol=0) for pv in range(10, 20)],
                       [_l("111", pv, ag="Agua Mineral") for pv in range(10, 20)]):
            novo, avisos = recompor(_online(linhas), P)
            self.assertEqual((novo.clientes, avisos), ({}, []))

    def test_poucos_pares_soltos_ficam_como_a_fonte_mandou(self):
        self.assertEqual(recompor(_online(_some(G1[:6])), P)[1], [])                  # 4 pares: abaixo do mínimo
        muitos = [_l("112", pv, cob=1) for pv in range(100, 140)]
        self.assertEqual(recompor(_online(_some(G1) + muitos), P)[1], [])             # 6 de 46: abaixo dos 20%

    def test_ks_tt_nao_dispara_mas_e_refeito_junto(self):
        ks = [_l("111", pv, ag=AG_KS) for pv in range(30, 40)]
        self.assertEqual(recompor(_online(G1 + ks), P)[1], [])
        novo, _ = recompor(_online(_some(G1) + ks), P)
        self.assertEqual(novo.clientes["111"]["KS TT"], set(range(30, 40)))

    def test_fechamento_e_sem_payload_nao_mexem(self):
        for p in (None, dict(P, FECHAMENTO=True), dict(P, COBERTOS={})):
            o = _online(_some(G1))
            self.assertIs(recompor(o, p)[0], o)
        o = _online(_some(G1))
        o.fechamento_mes = "Dezembro/26"
        self.assertIs(recompor(o, P)[0], o)


class TestItensDaPlanilha(unittest.TestCase):
    def test_sprite_e_b2b(self):
        sprite = next(a for a in itens_online.AGRUPADORES if M.item_caderno_cobertura(a) == "SPRITE INDIVIDUAL")
        itens = [_l("111", pv, ag=sprite) for pv in (1, *range(10, 16))]
        b2b = [{CM.ROTA: "111", CM.CLIENTE: pv, CM.COB_ONLINE: None, CM.FATURAMENTO_ONLINE: 9.0} for pv in (2, 70, 71)]
        d = itens_online.Dados(volume={}, clientes={"111": {"SKYY": {5}}},
                               sem_medida=itens_online.sem_medida(itens, b2b, True))
        o = Online(atualizado_em=AGORA, itens=d)
        novo, avisos = recompor(o, copy.deepcopy(P))
        self.assertEqual(novo.itens.clientes, {"111": {"SKYY": {5}, "SPRITE INDIVIDUAL": set(range(10, 16)),
                                                       "B2B": {70, 71}}})
        self.assertEqual(len(avisos), 1)
        self.assertEqual(d.clientes, {"111": {"SKYY": {5}}})

    def test_com_a_medida_nada_fica_pendente(self):
        self.assertEqual(itens_online.sem_medida([_l("111", 1, ag="Sprite", cob=1)], [], True), {})


if __name__ == "__main__":
    unittest.main()
