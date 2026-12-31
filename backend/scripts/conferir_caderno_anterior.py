"""
conferir_caderno_anterior.py — Confere os arquivos do mês anterior do Caderno (gc/ant_<GC>.json). Sem rede; só totais.

    cd backend && python scripts/conferir_caderno_anterior.py DIR [--foto DIR_FOTO] [--flash conferencia/sac/flash_mes_....csv]

(1) macros: o Real de cada gerência x o fechamentos.json da mesma pasta e x o Flash do SAC (CSV digitado);
(2) itens de volume, coberturas e B2B: a BAND na foto x agora (o que o mês andou depois da virada) e item <= macro;
(3) estrutura e metas iguais às da foto, hora de cada bloco e tamanho dos arquivos.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gerador import caderno_anterior as ca, mapeamento as M, saida  # noqa: E402

TOL_FECH, TOL_FLASH = 1.0, 1.0


def somas(arqs: dict[str, dict]) -> tuple[dict, dict]:
    """({(gc, campo, item): Real}, idem Meta), com campo 'i' (indicador do painel), 'v', 'c' ou 'f' (itens)."""
    real, meta = defaultdict(float), defaultdict(float)
    for gc, a in arqs.items():
        ind = {"v": "IND_VOL", "c": "IND_COB", "f": "IND_FAT"}
        for _, d, x, _ in ca._nos(a):
            pares = [("i", k, (b["meta"], b["real"])) for k, b in d["indicators"].items() if not b["unavailable"]]
            for c, t in ind.items():
                pares += [(c, k, p) for k, p in zip(a[M.CHAVE_CADERNO_ITENS][t], (x or {}).get(c) or []) if p]
            for c, k, p in pares:
                meta[gc, c, k] += p[0] or 0
                real[gc, c, k] += p[1] or 0
    return real, meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--foto", type=Path)
    ap.add_argument("--flash", type=Path)
    args = ap.parse_args()
    arqs = ca.ler(args.pasta / "gc")
    if not arqs:
        print("Sem arquivos ant_<GC>.json nesta pasta.")
        return 1
    ref = {a["ANOMES"] for a in arqs.values()}
    print(f"Mês {', '.join(sorted(ref))}, {len(arqs)} gerências; horas {next(iter(arqs.values()))['ATUALIZADO']}")
    velhos = sorted({f"{b} ({gc}, {h})" for gc, x in arqs.items() for b, h in x["ATUALIZADO"].items()
                     if h != max(max(y["ATUALIZADO"].values()) for y in arqs.values())})
    real, meta = somas(arqs)
    ruins = 0
    if velhos:
        ruins += 1
        print(f"BLOCOS NÃO REFEITOS na última rodada: {len(velhos)}, ex.: {', '.join(velhos[:4])}")

    fech = saida.ler(args.pasta / M.ARQ_FECHAMENTOS)
    m1 = next((m for m in (fech or {}).get("MESES", []) if m["ANOMES"] in ref), None)
    if m1:
        difs = [(gc, k, real[gc, "i", k], p[1]) for gc in arqs for k, p in zip(m1["IND"], m1["GC"].get(gc) or []) if p]
        fora = [d for d in difs if abs(d[2] - d[3]) > TOL_FECH]
        ruins += len(fora)
        print(f"(1) macros x fechamentos.json: {len(difs) - len(fora)} de {len(difs)} iguais")
        for gc, k, a, b in fora:
            print(f"    DIVERGE {gc} {k}: caderno {a:,.1f} x fechamentos {b:,.1f}")
    if args.flash:
        with open(args.flash, encoding="utf-8-sig") as fh:
            linhas = list(csv.DictReader((x for x in fh if not x.startswith("#")), delimiter=";"))
        rot = {M.normalizar(v): k for k, v in M.LABELS.items() if k in M.INDICADORES_VOLUME}
        n = ok = 0
        for x in linhas:
            gc, k = x["GC"].replace("GC.", "").strip(), rot.get(M.normalizar(x["Categoria"]))
            if gc not in arqs or not k:
                continue
            flash = float(x["Real"].replace(".", "").replace(",", ".")) if "," in x["Real"] else float(x["Real"])
            n += 1
            if abs(real[gc, "i", k] - flash) <= TOL_FLASH:
                ok += 1
            else:
                print(f"    DIFERENTE DO FLASH {gc} {k}: caderno {real[gc, 'i', k]:,.1f} x Flash {flash:,.1f}")
        print(f"(1) macros x Flash: {ok} de {n} iguais")

    def band(d):
        t = defaultdict(float)
        for (_, c, k), v in d.items():
            t[c, k] += v
        return t
    agora = band(real)
    antes = ({}, {})
    if args.foto:
        foto = ca.ler(args.foto / "gc")
        antes = somas(foto)
        mudou = [k for k in set(meta) | set(antes[1]) if abs(meta.get(k, 0) - antes[1].get(k, 0)) > 0.5]
        ruins += len(mudou)
        rotas = [{(s, r) for s, rs in a["DATA"][gc].items() for r in rs} for gc, a in arqs.items()]
        rotas0 = [{(s, r) for s, rs in a["DATA"][gc].items() for r in rs} for gc, a in foto.items()]
        a, b = set().union(*rotas), set().union(*rotas0)
        print(f"(3) metas diferentes da foto: {len(mudou)}; rotas da foto que sumiram: {len(b - a)}; "
              f"novas: {sorted(r for _, r in a - b)}")
        ruins += len(b - a)
    b0 = band(antes[0]) if args.foto else {}
    print("(2) BAND: campo | item | foto | agora | variação")
    for (c, k), v in sorted(agora.items()):
        f = b0.get((c, k))
        print(f"    {c} | {k} | {'' if f is None else f'{f:,.1f}'} | {v:,.1f} | {'' if not f else f'{(v / f - 1) * 100:+.1f}%'}")
    maior = [(gc, k) for (gc, c, k), v in real.items() if c == "v" and v > real[gc, "i", M.MACRO_DO_ITEM_CADERNO[k]] + 0.5]
    ruins += len(maior)
    print(f"(2) item maior que o macro: {maior or 'nenhum'}")
    pesos = [(args.pasta / "gc" / ca.arquivo(gc)).stat().st_size / 1024 for gc in arqs]
    print(f"(3) arquivos: {min(pesos):.0f} a {max(pesos):.0f} KB, {sum(pesos):.0f} KB ao todo")
    print("RESULTADO:", "OK" if not ruins else f"{ruins} pontos para ver")
    return 0


if __name__ == "__main__":
    sys.exit(main())
