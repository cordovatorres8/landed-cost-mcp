"""Prueba el servidor MCP conectándose en memoria (sin subprocesos)."""

import json
import sys
from pathlib import Path

import anyio

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import server  # noqa: E402
from mcp import Client  # noqa: E402


def test_herramientas_y_ranking():
    async def flujo():
        async with Client(server.mcp, raise_exceptions=True) as cliente:
            nombres = {t.name for t in (await cliente.list_tools()).tools}
            assert nombres == {"listar_incoterms", "cotizar_flete", "calcular_costo_importacion", "comparar_cotizaciones"}

            cot = json.loads((RAIZ / "data" / "cotizaciones_ejemplo.json").read_text(encoding="utf-8"))
            r = await cliente.call_tool("comparar_cotizaciones", {"cotizaciones": cot})
            assert not r.is_error
            ranking = r.structured_content["ranking"]
            assert ranking[0]["incoterm"] == "CIF"
            assert [x["ranking"] for x in ranking] == [1, 2, 3, 4]

    anyio.run(flujo)


def test_incoterm_invalido_devuelve_error():
    async def flujo():
        async with Client(server.mcp) as cliente:
            r = await cliente.call_tool(
                "calcular_costo_importacion",
                {"precio_usd": 1000, "incoterm": "DDP", "origen": "CNSHA", "contenedor": "20GP", "capitulo_hs": 94},
            )
            assert r.is_error

    anyio.run(flujo)
