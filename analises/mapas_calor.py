"""Mapas de calor da distribuição dos objetos nas regiões escolhidas.

    .venv/bin/python -m analises.mapas_calor --histograma resultados/lab/regioes/histograma.csv \
        --saida resultados/lab/final/resumo --artigo artigo/4-metodologia/figuras

Usa o histograma do medir_regioes.py (linhas + polígonos por célula de 2 km, pelo centro do retângulo
de cada objeto) e as janelas de experimentos/regioes/criar_regioes.sql. Cada região é desenhada em
uma grade de 24 × 24 células, colorida pela porcentagem dos objetos da região, para que regiões de
tamanhos diferentes usem a mesma escala. As linhas marcam os 8 × 8 blocos usados no cálculo do CV.
"""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
CELULA_M = 2000
LADO = 24  # células desenhadas por eixo; 8 blocos do CV de 3 × 3 células
# Pares da metodologia: (faixa, região mais uniforme, região com skew).
PARES = [("~60 mil objetos", "es_sul", "ms_campo_grande"), ("~560 mil objetos", "pr_centro", "pr_curitiba")]
NOMES = {"es_sul": "Sul do Espírito Santo", "ms_campo_grande": "Entorno de Campo Grande",
         "pr_centro": "Centro do Paraná", "pr_curitiba": "Região de Curitiba"}
# Rampa sequencial azul da paleta de referência (claro = pouco, escuro = muito).
RAMPA = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
LIMITES = [0, 0.05, 0.1, 0.2, 0.5, 1, 2, 100]  # % dos objetos da região por célula
VAZIO, TINTA, TINTA_2, GRADE = "#fcfcfb", "#0b0b0b", "#52514e", "#ffffff"


def janelas(sql):
    padrao = r"regioes\.(\w+)_line AS .*?ST_MakeEnvelope\((-?\d+), (-?\d+), (-?\d+), (-?\d+), 3857\)"
    return {nome: tuple(int(v) for v in coords) for nome, *coords in re.findall(padrao, Path(sql).read_text())}


def contagens(histograma):
    celulas = defaultdict(int)
    with open(histograma, newline="", encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            if linha["tipo"] in ("l", "p"):
                celulas[(int(linha["x"]), int(linha["y"]))] += int(linha["n"])
    return celulas


def grade(celulas, janela):
    """Agrupa as células de 2 km da janela em LADO × LADO células e devolve % e CV dos 8 × 8 blocos."""
    x0, y0, x1, y1 = (v // CELULA_M for v in janela)
    passo = (x1 - x0) // LADO
    matriz = [[0] * LADO for _ in range(LADO)]
    for (x, y), n in celulas.items():
        if x0 <= x < x1 and y0 <= y < y1:
            matriz[(y - y0) // passo][(x - x0) // passo] += n
    total = sum(map(sum, matriz))
    blocos = [sum(matriz[by * 3 + i][bx * 3 + j] for i in range(3) for j in range(3))
              for by in range(8) for bx in range(8)]
    cv = statistics.pstdev(blocos) / statistics.mean(blocos)
    return [[100 * v / total for v in linha] for linha in matriz], total, cv, (x1 - x0) * CELULA_M / 1000


def desenhar(celulas, regioes, destino, com_titulo):
    mapa = ListedColormap(RAMPA)
    mapa.set_under(VAZIO)
    norma = BoundaryNorm(LIMITES, mapa.N)
    fig, eixos = plt.subplots(2, 2, figsize=(7.2, 7.6), layout="constrained")
    for linha, (faixa, uniforme, concentrada) in zip(eixos, PARES):
        for ax, nome in zip(linha, (uniforme, concentrada)):
            matriz, total, cv, lado_km = grade(celulas, regioes[nome])
            # Células sem objetos ficam abaixo do primeiro limite e recebem a cor de "vazio".
            valores = [[v if v > 0 else -1 for v in l] for l in matriz]
            imagem = ax.imshow(valores, origin="lower", cmap=mapa, norm=norma, interpolation="nearest")
            for k in range(0, LADO + 1, 3):
                ax.axhline(k - 0.5, color=GRADE, linewidth=0.6)
                ax.axvline(k - 0.5, color=GRADE, linewidth=0.6)
            ax.set_xticks([]); ax.set_yticks([])
            for lado in ax.spines.values():
                lado.set_color("#c3c2b7"); lado.set_linewidth(0.8)
            perfil = "mais uniforme" if nome == uniforme else "com skew"
            ax.set_title(f"{NOMES[nome]} ({perfil})", fontsize=9, color=TINTA)
            ax.set_xlabel(f"{faixa} · lado de {lado_km:.0f} km · CV = {cv:.2f}".replace(".", ","),
                          fontsize=8, color=TINTA_2)
    barra = fig.colorbar(imagem, ax=eixos, location="bottom", shrink=0.7, aspect=40, extend="min",
                         ticks=LIMITES[:-1])
    barra.ax.set_xticklabels([f"{v:g}".replace(".", ",") for v in LIMITES[:-1]])
    barra.set_label("% dos objetos da região em cada célula (último tom: 2% ou mais; branco: sem objetos)", fontsize=8, color=TINTA_2)
    barra.ax.tick_params(labelsize=8, colors=TINTA_2, length=0)
    barra.outline.set_visible(False)
    if com_titulo:
        fig.suptitle("Distribuição de linhas e polígonos nas regiões", x=0.02, ha="left", fontsize=11,
                     fontweight="bold", color=TINTA)
        fig.text(0.02, -0.01, "Cada mapa tem 24 × 24 células; as linhas brancas marcam os 8 × 8 blocos usados no CV. "
                 "Contagem pelo centro do retângulo de cada objeto, antes da remoção dos limites administrativos.",
                 fontsize=7.5, color=TINTA_2, ha="left", va="top", wrap=True)
    return fig


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--histograma", type=Path, default=RAIZ / "resultados/lab/regioes/histograma.csv")
    p.add_argument("--regioes", type=Path, default=RAIZ / "experimentos/regioes/criar_regioes.sql")
    p.add_argument("--saida", type=Path, default=RAIZ / "resultados/lab/final/resumo")
    p.add_argument("--artigo", type=Path, help="Também grava o PDF sem título nem nota nesta pasta.")
    args = p.parse_args()
    plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans"})
    regioes, celulas = janelas(args.regioes), contagens(args.histograma)
    args.saida.mkdir(parents=True, exist_ok=True)
    fig = desenhar(celulas, regioes, args.saida, com_titulo=True)
    for formato in ("png", "pdf"):
        fig.savefig(args.saida / f"mapas_calor_regioes.{formato}", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    if args.artigo:
        args.artigo.mkdir(parents=True, exist_ok=True)
        fig = desenhar(celulas, regioes, args.artigo, com_titulo=False)
        fig.savefig(args.artigo / "mapas_calor_regioes.pdf", bbox_inches="tight", facecolor="white")
        plt.close(fig)
    for nome in regioes:
        _, total, cv, lado = grade(celulas, regioes[nome])
        print(f"{nome}: {total} objetos, lado {lado:.0f} km, CV {cv:.3f}")


if __name__ == "__main__":
    main()
