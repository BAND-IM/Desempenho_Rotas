"""
caderno_anterior.py — O fechamento do mês ANTERIOR no Caderno de Vendas (pedido do Fernandes, 31/12/2026).

Quando o mês vira, o comercial ainda baixa o caderno do mês que passou para ver cancelamentos e como ficam os Reais até o
fechamento oficial do Flash de Vendas. Estes arquivos são o que o botão "Fechamento de <mês>" da aba Caderno lê: um por
gerência, em `frontend/data/gc/ant_<GC>.json`, FORA do payload (perto do limite de tamanho), baixado só no clique.

Duas metades, com regras diferentes de propósito:

- **a FOTO** (congelada): gerências, supervisões, rotas, nomes, metas, listas de itens (GROUPS) e quais itens cada rota
  tem, como estavam no payload DAQUELE mês. É ela que impede que os itens novos do mês atual mexam no caderno do mês
  passado. É tirada a cada rodada do período de fechamento (o payload inteiro já é do mês anterior, R-MES-08) e, se nunca
  houve uma, do payload publicado que esta rodada está substituindo na virada;
- **os REAIS** (refeitos a cada rodada completa do mês atual, sem congelar, como a tela "Fechamentos"):
    macros  Meta e Real do `fechamentos.json` (regra do Flash: rota da META), então Caderno = tela Fechamentos;
    volume  itens de volume da planilha, pela rota da META (consulta própria: a rota atual do cliente muda na virada);
    cob     coberturas, do mês anterior inteiro que a rodada já consultou (caderno.Dados.cheio e caderno_itens.Dados.cheio);
    b2b     clientes e faturamento do B2B (consulta própria: o B2B não está no mês anterior inteiro).
  Cada bloco é independente: o que falhou (ou voltou, numa gerência, com menos da metade do que ela já tinha, sintoma
  de base em carga) fica com os números da rodada anterior, com aviso, e a hora dele em ATUALIZADO não muda.

O arquivo tem a FORMA de um payload em fechamento (só as chaves que o montaCaderno lê), então a folha é desenhada pela
mesma função de sempre. Nada aqui muda o payload, o online ou os arquivos por gerência; roda depois de tudo gravado.
"""
from __future__ import annotations

import copy
import logging
import time
from datetime import date, datetime
from pathlib import Path

from . import caderno, caderno_itens as ci, calendario, fontes, modelo, saida
from . import mapeamento as M
from .consulta import Consulta
from .payload import _filtra_ks_tt, _indices_ks_tt

log = logging.getLogger(__name__)
CM = M.ColMeta
PREFIXO = "ant"
BLOCOS = ("macros", "volume", "cob", "b2b")
# copiadas do payload daquele mês como estão (as listas de rotas e os grupos de itens são os DELE)
COPIA = ("MES_LABEL", "DATA_ONTEM", "TOTAL_DIAS_UTEIS", "GROUPS", "NEUTRALIZA_ROTAS", "VIRTUAIS_ROTAS", "EVENTUAIS_ROTAS")
FORA = ("VENDAZERO", "IMPERDOAVEIS")       # sem fechamento por rota (R-MES-08): continuam indisponíveis
MINIMO = 0.5                               # bloco novo com menos disto do anterior = leitura incompleta


def arquivo(gc: str) -> str:
    return f"{PREFIXO}_{gc}.json"


def anomes(mes_label: object) -> str | None:
    """'Dezembro/26' -> '202612' (None fora do formato)."""
    nome, _, ano = str(mes_label or "").partition("/")
    if nome not in calendario.MESES[1:] or not (ano.isdigit() and len(ano) == 2):
        return None
    return f"20{ano}{calendario.MESES.index(nome):02d}"


# ------------------------------------------------------------------ a foto
def _no(b: dict) -> dict:
    if b.get("unavailable") or b.get("real") is None:
        return {"unavailable": True}
    return {"meta": b.get("meta") or 0, "real": b["real"], "unavailable": False}


def foto(payload: dict, quando: str) -> dict[str, dict]:
    """{gerência: arquivo} de um payload do mês (em fechamento ou aberto). Só o que a folha de GC e SV lê: sem cliente."""
    itens = payload.get(M.CHAVE_CADERNO_ITENS)
    mes = anomes(payload.get("MES_LABEL"))
    if not mes or not itens:
        return {}
    macros = payload["GROUPS"]["VOLUME"]
    ks = [k for k in dict.fromkeys(k for g in payload["GROUPS"].values() for k in g) if k not in FORA]
    total = payload["TOTAL_DIAS_UTEIS"]
    out = {}
    for gc, por_sv in payload["DATA"].items():
        rotas = [r for rs in por_sv.values() for r in rs]
        do_gc = {}
        for r in rotas:
            x = itens["ROTAS"].get(r)
            if x:
                do_gc[r] = {"v": [p and [p[0], p[1], None, None, None] for p in x["v"]], "c": x["c"], "f": x["f"]}
        out[gc] = {
            "ANOMES": mes, **{k: payload.get(k) for k in COPIA}, "FECHAMENTO": True, "DIA_HOJE": total, "DIA_ONTEM": total,
            "PACE_ONTEM_PCT": 100, "VOLUME_EXTRA": {}, "ATUALIZADO": dict.fromkeys(BLOCOS, quando),
            "NOME_SUPERVISOR": {s: payload["NOME_SUPERVISOR"].get(s, "") for s in por_sv},
            "DATA": {gc: {s: {r: {"consultor": d.get("consultor") or "", "indicators": {
                k: _no(d["indicators"].get(k) or {"unavailable": True}) for k in dict.fromkeys(macros + ks)}}
                for r, d in rs.items()} for s, rs in por_sv.items()}},
            M.CHAVE_CADERNO_ITENS: {**{k: itens[k] for k in ("IND_VOL", "IND_COB", "IND_FAT")}, "ROTAS": do_gc}}
    return out


# ------------------------------------------------------------------ os Reais
def _nos(arq: dict):
    """(rota, nó, itens da rota, sigla se a rota é a oculta das EV*)."""
    gc = next(iter(arq["DATA"]))
    ev = set(arq.get("EVENTUAIS_ROTAS") or [])
    for rs in arq["DATA"][gc].values():
        for r, d in rs.items():
            yield r, d, arq[M.CHAVE_CADERNO_ITENS]["ROTAS"].get(r), gc if r in ev else None


def aplicar_macros(arq: dict, mes: dict) -> None:
    """Meta e Real dos 5 macros do fechamentos.json; a rota que só existe lá entra na supervisão daquele mês."""
    gc = next(iter(arq["DATA"]))
    tem = {r for r, *_ in _nos(arq)}
    ks = list(dict.fromkeys(k for g in arq["GROUPS"].values() for k in g if k not in FORA))
    ci_ = arq[M.CHAVE_CADERNO_ITENS]
    for r, g in mes["GC_DA_ROTA"].items():
        if g != gc or r in tem or not any(mes["ROTAS"].get(r) or []):
            continue
        sv = mes["SV_DA_ROTA"].get(r) or M.sv_eventuais(gc)
        arq["DATA"][gc].setdefault(sv, {})[r] = {"consultor": "", "indicators": {k: {"unavailable": True} for k in ks}}
        ci_["ROTAS"][r] = {c: [None] * len(ci_[t]) for c, t in (("v", "IND_VOL"), ("c", "IND_COB"), ("f", "IND_FAT"))}
        if r == M.rota_eventuais(gc):
            for k in ("VIRTUAIS_ROTAS", "EVENTUAIS_ROTAS"):
                if r not in arq[k]:
                    arq[k].append(r)
    for r, d, _, _ in _nos(arq):
        pares = mes["ROTAS"].get(r) or [None] * len(mes["IND"])
        for k, par in zip(mes["IND"], pares):
            b = d["indicators"].get(k)
            if b is None:
                continue
            if par is not None:
                d["indicators"][k] = {"meta": par[0], "real": par[1], "unavailable": False}
            elif not b["unavailable"]:
                b["real"] = 0


def aplicar_volume(arq: dict, por_rota: dict, por_ev: dict) -> None:
    ind = arq[M.CHAVE_CADERNO_ITENS]["IND_VOL"]
    for r, _, x, ev in _nos(arq):
        if x is None:
            continue
        reais = por_ev.get(ev, {}) if ev else por_rota.get(r, {})
        for i, k in enumerate(ind):
            if k not in M.ITENS_CADERNO_VOL:
                continue
            real = modelo._r1(reais.get(k, 0.0))
            if x["v"][i] is not None:
                x["v"][i][1] = real
            elif real:
                x["v"][i] = [0, real, None, None, None]


def aplicar_cob(arq: dict, painel: caderno.Bloco, itens: caderno.Bloco, sem_real: set, filtra) -> None:
    """Coberturas do painel e dos itens. Item cuja consulta própria falhou (`sem_real`) fica com o número anterior."""
    ind = arq[M.CHAVE_CADERNO_ITENS]["IND_COB"]
    for r, d, x, ev in _nos(arq):
        cru = painel.cob_ev.get(ev, {}) if ev else painel.cob.get(r, {})
        cob = filtra(r, cru, painel.segmentos)
        for k, b in d["indicators"].items():
            if k not in M.AGRUPADORES_COBERTURA:
                continue
            n = len(cob.get(k, ()))
            if not b["unavailable"]:
                b["real"] = n
            elif ev and n and k not in M.INDICADORES_INCENTIVO:
                d["indicators"][k] = {"meta": 0, "real": n, "unavailable": False}
        if x is None:
            continue
        cob = itens.cob_ev.get(ev, {}) if ev else itens.cob.get(r, {})
        for i, k in enumerate(ind):
            if k == M.ITEM_CADERNO_B2B or k not in M.ITENS_CADERNO_COB or k in sem_real:
                continue
            n = len(cob.get(k, ()))
            if x["c"][i] is not None:
                x["c"][i] = [x["c"][i][0], n]
            elif ev and n:
                x["c"][i] = [0, n]


def aplicar_b2b(arq: dict, cob: dict, cob_ev: dict, fat: dict, fat_ev: dict) -> None:
    c = arq[M.CHAVE_CADERNO_ITENS]
    ic = c["IND_COB"].index(M.ITEM_CADERNO_B2B) if M.ITEM_CADERNO_B2B in c["IND_COB"] else -1
    jf = c["IND_FAT"].index(M.ITEM_CADERNO_B2B) if M.ITEM_CADERNO_B2B in c["IND_FAT"] else -1
    for r, _, x, ev in _nos(arq):
        if x is None:
            continue
        n = len(cob_ev.get(ev, ()) if ev else cob.get(r, ()))
        v = round(fat_ev.get(ev, 0.0) if ev else fat.get(r, 0.0), 2)
        for campo, i, real in (("c", ic, n), ("f", jf, v)):
            if i < 0:
                continue
            if x[campo][i] is not None:
                x[campo][i] = [x[campo][i][0], real]
            elif ev and real:
                x[campo][i] = [0, real]


def _total(a: dict, bloco: str) -> float:
    """A soma dos Reais de um bloco num arquivo: só diz se a leitura veio inteira (no b2b, clientes e R$ juntos)."""
    macros, c, tot = a["GROUPS"]["VOLUME"], a[M.CHAVE_CADERNO_ITENS], 0.0
    for _, d, x, _ in _nos(a):
        if bloco in ("macros", "cob"):
            tot += sum(b.get("real") or 0 for k, b in d["indicators"].items() if (k in macros) == (bloco == "macros"))
        for campo, tab in (("v", "IND_VOL"), ("c", "IND_COB"), ("f", "IND_FAT")) if x else ():
            for k, par in zip(c[tab], x[campo]):
                dono = "volume" if campo == "v" else "b2b" if k == M.ITEM_CADERNO_B2B else "cob"
                tot += par[1] or 0 if par and dono == bloco else 0
    return tot


def consultar(cons: Consulta, mes: date, gcs: list[str], limite_s: float | None = None) -> dict:
    """{'volume' | 'b2b': (linhas, erro)} do mês inteiro, em threads daemon com limite próprio."""
    ref = f"{mes:%Y%m}"
    prazo = time.monotonic() + (M.CADERNO_ANTERIOR_LIMITE_S if limite_s is None else limite_s)
    return caderno._tolerante({
        "volume": lambda: caderno.consulta_volume(cons, ref, gcs, CM.META_ROTA,
                                                  agrupadores=M.AGRUPADORES_CADERNO_ITENS_VOL),
        "b2b": lambda: ci.consulta_b2b(cons, ref, gcs, None)}, prazo)


def atualizar(arqs: dict[str, dict], quando: str, mes: date, *, fech: dict | None, f, payload: dict,
              bruto: dict) -> tuple[dict[str, dict], list[str]]:
    """Os arquivos com os Reais desta rodada. Puro: o que não veio (ou veio pela metade) fica como estava."""
    arqs = dict(arqs)
    ref, avisos = f"{mes:%Y%m}", []
    passos: dict[str, object] = {}
    m1 = next((x for x in (fech or {}).get("MESES") or [] if x.get("ANOMES") == ref), None)
    if m1:
        passos["macros"] = lambda a: aplicar_macros(a, m1)
    if bruto["volume"][1] is None:
        vol = caderno.real_por_rota(bruto["volume"][0], CM.META_ROTA, M.item_caderno_volume, ci.VOL)
        passos["volume"] = lambda a: aplicar_volume(a, *vol)
    painel = getattr(getattr(f, "caderno", None), "cheio", None)
    di = getattr(f, "caderno_itens", None)
    itens = getattr(di, "cheio", None)
    if (painel and itens and not painel.erro and not itens.erro and not getattr(di, "erro", None)
            and f.caderno.mes_ant == mes):
        ks_tt = _indices_ks_tt(payload["SEGS"])

        def filtra(r, por_ind, segs):
            return _filtra_ks_tt(por_ind, {c[0]: c[2] for c in payload["CLIENT_ROSTER"].get(r, [])}, ks_tt,
                                 {**segs, **(f.segmento_venda or {})})
        passos["cob"] = lambda a: aplicar_cob(a, painel, itens, di.cheio_sem_real, filtra)
    if bruto["b2b"][1] is None:
        b2b = ci.b2b_por_rota(bruto["b2b"][0])
        passos["b2b"] = lambda a: aplicar_b2b(a, *b2b)
    for bloco in BLOCOS:
        aplica = passos.get(bloco)
        if aplica is None:
            avisos.append(f"caderno do mês anterior: {bloco} não veio nesta rodada; ficam os números de antes")
            continue
        ruins = []
        for gc, antes in arqs.items():
            novo = copy.deepcopy(antes)
            aplica(novo)
            if _total(novo, bloco) < MINIMO * _total(antes, bloco):
                ruins.append(gc)
                continue
            novo["ATUALIZADO"][bloco] = quando
            arqs[gc] = novo
        if ruins:
            avisos.append(f"caderno do mês anterior: {bloco} veio com menos da metade do que já havia em "
                          f"{', '.join(ruins)} (base em carga?); ficam os números de antes")
    return arqs, avisos


# ------------------------------------------------------------------ a rodada
def ler(pasta: Path) -> dict[str, dict]:
    achados = {gc: saida.ler(pasta / arquivo(gc)) for gc in M.GC_NOMES}
    return {gc: a for gc, a in achados.items() if a}


def gravar(pasta: Path, arqs: dict[str, dict]) -> list[str]:
    """Grava os arquivos e apaga os de gerência que não faz parte da foto (senão ficaria um mês misturado)."""
    out = [arquivo(gc) for gc, a in arqs.items() if saida.gravar(pasta / arquivo(gc), a)]
    for gc in M.GC_NOMES:
        if gc not in arqs and (pasta / arquivo(gc)).exists():
            (pasta / arquivo(gc)).unlink()
            out.append(arquivo(gc))
    return out


def gerar(cons: Consulta, f, payload: dict, publicado: dict | None, fech: dict | None, destino: Path, agora: datetime,
          limite_s: float | None = None) -> tuple[list[str], list[str]]:
    """(gravados, avisos). No fechamento, a foto; fora dele, os Reais do mês anterior.

    `publicado` = o payload que estava no ar antes desta rodada (é dele a foto quando não houve nenhuma no fechamento);
    `fech` = o fechamentos.json desta rodada ou o publicado."""
    pasta, quando = destino / "gc", agora.strftime("%Y-%m-%dT%H:%M")
    atuais = ler(pasta)
    mes_atual = next(iter(atuais.values()))["ANOMES"] if atuais else ""
    if payload.get("FECHAMENTO"):
        novos = foto(payload, quando)
        if not novos:
            return [], ["caderno do mês anterior: payload do fechamento sem os itens da planilha; fica a foto de antes"]
        if mes_atual > next(iter(novos.values()))["ANOMES"]:
            return [], ["caderno do mês anterior: o fechamento desta rodada é de um mês mais antigo que o publicado; "
                        "nada mudou"]
        # a hora sozinha não é mudança: sem isto, cada rodada do fechamento regravaria os 16 arquivos iguais
        sem_hora = {gc: {**a, "ATUALIZADO": None} for gc, a in novos.items()}
        if sem_hora == {gc: {**a, "ATUALIZADO": None} for gc, a in atuais.items()}:
            return [], []
        return gravar(pasta, novos), []
    mes = calendario.mes_anterior(datetime.strptime(anomes(payload["MES_LABEL"]), "%Y%m").date())
    ref, avisos = f"{mes:%Y%m}", []
    if {a["ANOMES"] for a in atuais.values()} != {ref}:
        atuais = foto(publicado, quando) if publicado and anomes(publicado.get("MES_LABEL")) == ref else {}
        if not atuais:
            return [], [f"caderno do mês anterior: sem a foto de {calendario.rotulo_mes(mes)}; o botão fica indisponível "
                        "(scripts/foto_mes_anterior.py a monta de um payload daquele mês)"]
    bruto = consultar(cons, mes, list(M.GC_ORIGEM), limite_s)
    for nome, (_, erro) in bruto.items():
        if erro is not None:
            avisos.append(f"caderno do mês anterior: a consulta de {nome} falhou ({type(erro).__name__}: {erro})")
    novos, mais = atualizar(atuais, quando, mes, fech=fech, f=f, payload=payload, bruto=bruto)
    return gravar(pasta, novos), avisos + mais
