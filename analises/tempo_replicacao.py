"""Hipótese E1 (docs/hipoteses-explicacao.md): o tempo de STR e Hilbert em MASJ cresce com a replicação.

    .venv/bin/python -m analises.tempo_replicacao --resultados resultados/lab/final

Para cada caso de PP1 e PP5, cruza o tempo (mediana ÷ baseline da mesma execução) com o fator de
replicação do particionamento.json e com contagens do plano.json:
- sondas: linhas da relação externa que consultam o índice GiST da outra (laços do Index Scan);
- pares do join: pares que passam no ST_Intersects, antes do DISTINCT (cópias incluídas);
- pares finais: resultado da consulta.
Execuções só com o baseline ficam de fora, como em analises/resumo.py.
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics

BASELINE = "SEM_PARTICIONAMENTO"
JOINS = ("Nested Loop", "Hash Join", "Merge Join")


def contar_plano(arquivo):
    """Sondas no índice e pares produzidos pelos joins mais externos do plano."""
    plano = json.loads(arquivo.read_text(encoding="utf-8"))[0]["Plan"]
    sondas = pares = 0
    pilha = [(plano, False)]
    while pilha:
        no, dentro_de_join = pilha.pop()
        tipo = no["Node Type"]
        if tipo in ("Index Scan", "Index Only Scan", "Bitmap Heap Scan"):
            sondas += no["Actual Loops"]
        eh_join = tipo in JOINS
        if eh_join and not dentro_de_join:
            pares += no["Actual Rows"] * no["Actual Loops"]
        for filho in no.get("Plans", []):
            pilha.append((filho, dentro_de_join or eh_join))
    return sondas, pares


def replicacao(arquivo):
    if not arquivo.exists():
        return None
    m = json.loads(arquivo.read_text(encoding="utf-8"))
    copias = sum(o["objetos_a"] + o["objetos_b"] for o in m["ocupacoes"])
    return copias / (m["objetos_a"] + m["objetos_b"])


def casos(raiz, pp):
    arquivo = raiz / pp / "acumulado/consultas_acumulado.csv"
    with arquivo.open(newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    tempos, info = defaultdict(list), {}
    for l in linhas:
        chave = (l[f"{pp}_run_id"], l["dataset"], l["algoritmo"], l.get("particoes_alvo", ""))
        tempos[chave].append(float(l["tempo_cliente_ms"]))
        info[chave] = l
    algoritmos = defaultdict(set)
    for run, _, algoritmo, _ in tempos:
        algoritmos[run].add(algoritmo)
    for (run, dataset, algoritmo, alvo), valores in tempos.items():
        if algoritmos[run] == {BASELINE}:
            continue
        pasta = raiz / pp / run
        if pp == "pp1":
            pasta = pasta / dataset / algoritmo.lower()
        else:
            sub = "sem_particoes" if algoritmo == BASELINE else f"particoes_{alvo}"
            pasta = pasta / info[(run, dataset, algoritmo, alvo)]["workload"] / algoritmo.lower() / sub
        yield {"pp": pp.upper(), "run": run, "regiao": dataset.removesuffix("_mapa"), "algoritmo": algoritmo,
               "particoes_alvo": alvo or "64", "mediana_ms": statistics.median(valores),
               "pares_finais": int(info[(run, dataset, algoritmo, alvo)]["intersecoes"]), "pasta": pasta}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--resultados", type=Path, default=Path("resultados/lab/final"))
    p.add_argument("--saida", type=Path, default=Path("resultados/lab/explicacao/e1_tempo_replicacao.csv"))
    args = p.parse_args()
    linhas = []
    for pp in ("pp1", "pp5"):
        todos = list(casos(args.resultados, pp))
        base = {}
        for c in todos:
            c["sondas"], c["pares_join"] = contar_plano(c["pasta"] / "plano.json")
            if c["algoritmo"] == BASELINE:
                base[(c["run"], c["regiao"])] = c
        # Casos repetidos em várias execuções: fica a mais recente, como em analises/resumo.py.
        recente = {}
        for c in todos:
            chave = (c["regiao"], c["algoritmo"], c["particoes_alvo"])
            recente[chave] = max(recente.get(chave, c["run"]), c["run"])
        for c in todos:
            b = base.get((c["run"], c["regiao"]))
            if c["algoritmo"] == BASELINE or b is None:
                continue
            if c["run"] != recente[(c["regiao"], c["algoritmo"], c["particoes_alvo"])]:
                continue
            r = replicacao(c["pasta"] / "particionamento.json")
            linhas.append({"pp": c["pp"], "regiao": c["regiao"], "algoritmo": c["algoritmo"],
                           "particoes_alvo": c["particoes_alvo"],
                           "replicacao": round(r, 3) if r else "",
                           "tempo_sobre_base": round(c["mediana_ms"] / b["mediana_ms"], 3),
                           "sondas_sobre_base": round(c["sondas"] / b["sondas"], 3),
                           "pares_join_sobre_base": round(c["pares_join"] / b["pares_join"], 3),
                           "pares_iguais": c["pares_finais"] == b["pares_finais"],
                           "mediana_ms": round(c["mediana_ms"], 1), "baseline_ms": round(b["mediana_ms"], 1)})
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(linhas[0]))
        writer.writeheader()
        writer.writerows(linhas)
    for l in linhas:
        print("  ".join(f"{v}" for v in l.values()))
    print(f"\n{len(linhas)} casos em {args.saida}")


if __name__ == "__main__":
    main()
