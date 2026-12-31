"""
foto_mes_anterior.py — Monta a foto do mês anterior do Caderno (gc/ant_<GC>.json) a partir de um payload.json daquele mês.

Só é preciso quando nenhuma rodada tirou a foto sozinha (ex.: o código entrou no ar depois da virada). O payload sai do
histórico do repositório, de preferência o último do período de fechamento:

    git log --format="%h %ci" -- frontend/data/payload.json
    git show <commit>:frontend/data/payload.json > /tmp/dez.json
    cd backend && python scripts/foto_mes_anterior.py /tmp/dez.json --saida <pasta de dados>

Sem rede. Os Reais são refeitos na próxima rodada completa.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gerador import caderno_anterior, saida  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("payload", type=Path)
    ap.add_argument("--saida", type=Path, required=True, help="pasta de dados (a que tem o gc/)")
    args = ap.parse_args()
    p = saida.ler(args.payload)
    # a hora da foto = até quando vão os dados daquele payload, nunca a de agora
    arqs = caderno_anterior.foto(p, f"{p['DATA_ONTEM']}T00:00") if p else {}
    if not arqs:
        print("Payload ilegível ou sem a chave CADERNO_ITENS: nada gravado.")
        return 1
    gravados = caderno_anterior.gravar(args.saida / "gc", arqs)
    print(f"{len(gravados)} arquivos de {p['MES_LABEL']} em {args.saida / 'gc'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
