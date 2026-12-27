"""Servidor MCP: calculadora de costo de importación por Incoterm.

Ejecuta:  python server.py   (transporte stdio, lo lanza el cliente MCP)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from mcp.server import MCPServer  # noqa: E402

import landed_cost as lc  # noqa: E402

TABLAS = lc.cargar_tablas()

mcp = MCPServer(
    "landed-cost",
    instructions=(
        "Calcula el costo puesto en almacén de una importación marítima a Perú (Callao) "
        "según el Incoterm de cada cotización. Montos en USD."
    ),
)

Incoterm = Literal["EXW", "FCA", "FOB", "CFR", "CIF", "DAP"]


class Cotizacion(BaseModel):
    proveedor: str = Field(description="Nombre del proveedor")
    incoterm: Incoterm
    precio_usd: float = Field(gt=0, description="Precio total de la mercadería en USD")
    origen: str = Field(description="Puerto de origen (código UN/LOCODE, ej. CNSHA)")
    contenedor: Literal["20GP", "40HC"]
    capitulo_hs: int = Field(description="Capítulo del Sistema Armonizado (2 dígitos)")
    naviera: str | None = Field(default=None, description="Naviera preferida (opcional)")


@mcp.tool()
def listar_incoterms() -> dict[str, Any]:
    """Muestra qué componentes de costo paga el comprador o el vendedor con cada Incoterm."""
    return {"incoterms": lc.tabla_incoterms()}


@mcp.tool()
def cotizar_flete(origen: str, contenedor: Literal["20GP", "40HC"], destino: str = "PECLL") -> dict[str, Any]:
    """Lista las tarifas de flete marítimo de una ruta, de la más barata a la más cara."""
    return {"tarifas": lc.cotizar_flete(TABLAS, origen, contenedor, destino)}


@mcp.tool()
def calcular_costo_importacion(
    precio_usd: float,
    incoterm: Incoterm,
    origen: str,
    contenedor: Literal["20GP", "40HC"],
    capitulo_hs: int,
    naviera: str | None = None,
) -> dict[str, Any]:
    """Desglosa el costo de una cotización: logística, valor en aduana, tributos y costo neto."""
    return lc.calcular_costo_importacion(TABLAS, precio_usd, incoterm, origen, contenedor, capitulo_hs, naviera)


@mcp.tool()
def comparar_cotizaciones(cotizaciones: list[Cotizacion]) -> dict[str, Any]:
    """Compara cotizaciones con distintos Incoterms y las ordena por costo neto."""
    return {"ranking": lc.comparar_cotizaciones(TABLAS, [c.model_dump() for c in cotizaciones])}


if __name__ == "__main__":
    mcp.run()
