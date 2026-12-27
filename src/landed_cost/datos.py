"""Carga de las tablas de ejemplo (CSV) que usa el servidor."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parents[2] / "data"


def _leer_csv(nombre: str, carpeta: Path) -> list[dict[str, str]]:
    with open(carpeta / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@dataclass(frozen=True)
class Tablas:
    """Tablas de tarifas en memoria, indexadas para búsquedas rápidas."""

    fletes: list[dict]
    gastos_origen: dict[tuple[str, str], dict[str, float]]
    gastos_destino: dict[tuple[str, str], dict[str, float]]
    aranceles: dict[int, dict]


def cargar_tablas(carpeta: Path = CARPETA_DATOS) -> Tablas:
    fletes = [
        {
            "naviera": f["naviera"],
            "origen": f["origen"],
            "destino": f["destino"],
            "contenedor": f["contenedor"],
            "flete_usd": float(f["flete_usd"]),
            "dias_transito": int(f["dias_transito"]),
        }
        for f in _leer_csv("fletes.csv", carpeta)
    ]
    gastos_origen = {
        (f["origen"], f["contenedor"]): {
            "recojo": float(f["recojo_usd"]),
            "despacho_exportacion": float(f["despacho_exportacion_usd"]),
            "thc_origen": float(f["thc_origen_usd"]),
        }
        for f in _leer_csv("gastos_origen.csv", carpeta)
    }
    gastos_destino = {
        (f["destino"], f["contenedor"]): {
            "thc_destino": float(f["thc_destino_usd"]),
            "transporte_local": float(f["transporte_local_usd"]),
            "agente_aduanas": float(f["agente_aduanas_usd"]),
        }
        for f in _leer_csv("gastos_destino.csv", carpeta)
    }
    aranceles = {
        int(f["capitulo_hs"]): {
            "descripcion": f["descripcion"],
            "ad_valorem": float(f["ad_valorem"]),
        }
        for f in _leer_csv("aranceles.csv", carpeta)
    }
    return Tablas(fletes, gastos_origen, gastos_destino, aranceles)
