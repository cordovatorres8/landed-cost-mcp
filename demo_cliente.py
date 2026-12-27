"""Cliente MCP de ejemplo.

Lanza server.py por stdio (como lo haría cualquier cliente MCP), llama a sus
herramientas y guarda:
  - outputs/comparacion.csv
  - docs/img/comparacion_cotizaciones.png
  - docs/img/matriz_incoterms.png

Ejecuta:  python demo_cliente.py
"""

from __future__ import annotations

import asyncio
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from mcp import Client  # noqa: E402
from mcp.client.stdio import StdioServerParameters  # noqa: E402

RAIZ = Path(__file__).resolve().parent
IMG = RAIZ / "docs" / "img"
SALIDAS = RAIZ / "outputs"

AZUL, NARANJA, AQUA = "#257de0", "#f47230", "#00b894"
TEXTO, TEXTO_2, GRIS = "#191919", "#666666", "#e6e6e6"


async def consultar_servidor() -> tuple[list[dict], list[dict], list[dict]]:
    servidor = StdioServerParameters(command=sys.executable, args=[str(RAIZ / "server.py")], cwd=str(RAIZ))
    cotizaciones = json.loads((RAIZ / "data" / "cotizaciones_ejemplo.json").read_text(encoding="utf-8"))

    async with Client(servidor) as cliente:
        herramientas = await cliente.list_tools()
        print("Herramientas del servidor:", ", ".join(t.name for t in herramientas.tools))

        r = await cliente.call_tool("cotizar_flete", {"origen": "CNSHA", "contenedor": "40HC"})
        tarifas = r.structured_content["tarifas"]

        r = await cliente.call_tool("listar_incoterms", {})
        matriz = r.structured_content["incoterms"]

        r = await cliente.call_tool("comparar_cotizaciones", {"cotizaciones": cotizaciones})
        if r.is_error:
            raise RuntimeError(r.content[0].text)
        ranking = r.structured_content["ranking"]
    return tarifas, matriz, ranking


def guardar_csv(ranking: list[dict]) -> Path:
    SALIDAS.mkdir(exist_ok=True)
    ruta = SALIDAS / "comparacion.csv"
    columnas = [
        "ranking", "proveedor", "incoterm", "precio_usd", "logistica_usd", "valor_aduana_usd",
        "ad_valorem_usd", "igv_usd", "ipm_usd", "costo_neto_usd", "desembolso_total_usd",
        "diferencia_vs_mejor_usd",
    ]
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(columnas)
        for r in ranking:
            t = r["tributos"]
            w.writerow([
                r["ranking"], r["proveedor"], r["incoterm"], r["precio_usd"], r["logistica_usd"],
                r["valor_aduana_usd"], t["ad_valorem"], t["igv"], t["ipm"], r["costo_neto_usd"],
                r["desembolso_total_usd"], r["diferencia_vs_mejor_usd"],
            ])
    return ruta


def grafico_comparacion(ranking: list[dict]) -> Path:
    filas = list(reversed(ranking))  # la mejor arriba
    etiquetas = [f"{r['proveedor']}\n{r['incoterm']} · precio US\\$ {r['precio_usd']:,.0f}" for r in filas]
    precio = [r["precio_usd"] for r in filas]
    logistica = [r["logistica_usd"] for r in filas]
    av = [r["tributos"]["ad_valorem"] for r in filas]
    total = [r["costo_neto_usd"] for r in filas]

    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    y = range(len(filas))
    estilo = dict(height=0.55, edgecolor="white", linewidth=2)
    ax.barh(y, precio, color=AZUL, label="Precio del proveedor", **estilo)
    ax.barh(y, logistica, left=precio, color=NARANJA, label="Logística que paga el comprador", **estilo)
    izquierda = [p + l for p, l in zip(precio, logistica)]
    ax.barh(y, av, left=izquierda, color=AQUA, label="Ad valorem", **estilo)

    for i, (t, r) in enumerate(zip(total, filas)):
        extra = "  (mejor)" if r["ranking"] == 1 else f"  (+US\\$ {r['diferencia_vs_mejor_usd']:,.0f})"
        ax.text(t + 150, i, f"US\\$ {t:,.0f}{extra}", va="center", fontsize=9, color=TEXTO)

    ax.set_yticks(list(y), etiquetas, fontsize=9, color=TEXTO)
    ax.set_xlim(0, max(total) * 1.22)
    ax.set_xlabel("Costo neto puesto en almacén (USD, sin IGV ni IPM)", color=TEXTO_2)
    ax.set_title("El precio más bajo no siempre es la importación más barata", loc="left", color=TEXTO, fontsize=12)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(colors=TEXTO_2)
    ax.grid(axis="x", color=GRIS, linewidth=0.8)
    ax.set_axisbelow(True)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(GRIS)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=False, fontsize=9)
    fig.tight_layout()

    IMG.mkdir(parents=True, exist_ok=True)
    ruta = IMG / "comparacion_cotizaciones.png"
    fig.savefig(ruta, facecolor="white")
    plt.close(fig)
    return ruta


def grafico_matriz(matriz: list[dict]) -> Path:
    componentes = [c for c in matriz[0] if c != "incoterm"]
    nombres = {
        "recojo": "Recojo", "despacho_exportacion": "Despacho\nexportación", "thc_origen": "THC\norigen",
        "flete": "Flete", "seguro": "Seguro", "thc_destino": "THC\ndestino",
        "transporte_local": "Transporte\nlocal", "agente_aduanas": "Agente de\naduanas",
    }
    datos = [[1 if fila[c] == "comprador" else 0 for c in componentes] for fila in matriz]

    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    ax.imshow(datos, cmap=ListedColormap([GRIS, AZUL]), aspect="auto", vmin=0, vmax=1)
    for i, fila in enumerate(datos):
        for j, v in enumerate(fila):
            ax.text(j, i, "Comprador" if v else "Vendedor", ha="center", va="center",
                    fontsize=8, color="white" if v else TEXTO)
    ax.set_xticks(range(len(componentes)), [nombres[c] for c in componentes], fontsize=8, color=TEXTO)
    ax.set_yticks(range(len(matriz)), [f["incoterm"] for f in matriz], fontsize=10, color=TEXTO)
    ax.set_xticks([x - 0.5 for x in range(1, len(componentes))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(matriz))], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.set_title("¿Quién paga cada costo? (Incoterms 2020, importación marítima al Callao)",
                 loc="left", color=TEXTO, fontsize=12)
    fig.tight_layout()

    ruta = IMG / "matriz_incoterms.png"
    fig.savefig(ruta, facecolor="white")
    plt.close(fig)
    return ruta


def main() -> None:
    tarifas, matriz, ranking = asyncio.run(consultar_servidor())

    print("\nFletes CNSHA -> PECLL (40HC):")
    for t in tarifas:
        print(f"  {t['naviera']:<15} US$ {t['flete_usd']:>8,.0f}  {t['dias_transito']} días")

    print("\nRanking por costo neto puesto en almacén:")
    for r in ranking:
        print(
            f"  {r['ranking']}. {r['proveedor']:<26} {r['incoterm']}  precio US$ {r['precio_usd']:>9,.0f}"
            f"  costo neto US$ {r['costo_neto_usd']:>10,.2f}  desembolso US$ {r['desembolso_total_usd']:>10,.2f}"
        )

    print("\nArchivos generados:")
    for ruta in (guardar_csv(ranking), grafico_comparacion(ranking), grafico_matriz(matriz)):
        print("  ", ruta.relative_to(RAIZ))


if __name__ == "__main__":
    main()
