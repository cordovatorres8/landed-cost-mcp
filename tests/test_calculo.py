import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import landed_cost as lc  # noqa: E402
from landed_cost.calculo import TASA_IGV, TASA_IPM  # noqa: E402

TABLAS = lc.cargar_tablas()


def test_exw_desglose_a_mano():
    r = lc.calcular_costo_importacion(TABLAS, 19300, "EXW", "CNSHA", "40HC", 94)
    # gastos de origen 450 + 90 + 210, flete más barato 2,750 (Pacific Line)
    valor_cfr = 19300 + 750 + 2750
    seguro = 0.004 * 1.10 * valor_cfr
    assert r["naviera"] == "Pacific Line"
    assert r["pagos_comprador"]["seguro"] == pytest.approx(seguro, abs=0.01)
    assert r["valor_aduana_usd"] == pytest.approx(valor_cfr + seguro, abs=0.01)
    av = 0.11 * (valor_cfr + seguro)
    assert r["tributos"]["ad_valorem"] == pytest.approx(av, abs=0.01)
    assert r["tributos"]["igv"] == pytest.approx(TASA_IGV * (valor_cfr + seguro + av), abs=0.01)


def test_cif_el_comprador_no_paga_flete_ni_seguro():
    r = lc.calcular_costo_importacion(TABLAS, 22400, "CIF", "CNSHA", "40HC", 94)
    assert r["pagos_comprador"]["flete"] == 0
    assert r["pagos_comprador"]["seguro"] == 0
    assert r["valor_aduana_usd"] == 22400
    assert r["naviera"] is None


def test_dap_descuenta_gastos_posteriores_del_valor_en_aduana():
    r = lc.calcular_costo_importacion(TABLAS, 23900, "DAP", "MXZLO", "40HC", 94)
    assert r["valor_aduana_usd"] == 23900 - 360 - 380
    assert r["logistica_usd"] == 180  # solo el agente de aduanas


def test_igv_e_ipm_no_entran_al_costo_neto():
    r = lc.calcular_costo_importacion(TABLAS, 10000, "FOB", "CNNGB", "20GP", 84)
    t = r["tributos"]
    assert t["ad_valorem"] == 0  # capítulo 84 con 0 %
    assert r["desembolso_total_usd"] == pytest.approx(r["costo_neto_usd"] + t["igv"] + t["ipm"], abs=0.02)
    assert t["ipm"] == pytest.approx(t["igv"] * TASA_IPM / TASA_IGV, abs=0.01)


def test_naviera_elegida():
    r = lc.calcular_costo_importacion(TABLAS, 10000, "FOB", "CNSHA", "20GP", 39, naviera="Oceano Azul")
    assert r["pagos_comprador"]["flete"] == 1980


def test_errores_claros():
    with pytest.raises(ValueError, match="Incoterm"):
        lc.calcular_costo_importacion(TABLAS, 1000, "DDP", "CNSHA", "20GP", 94)
    with pytest.raises(ValueError, match="capítulo"):
        lc.calcular_costo_importacion(TABLAS, 1000, "FOB", "CNSHA", "20GP", 1)
    with pytest.raises(ValueError, match="flete"):
        lc.cotizar_flete(TABLAS, "XXAAA", "20GP")


def test_comparar_ordena_por_costo_neto():
    cot = [
        {"proveedor": "A", "incoterm": "EXW", "precio_usd": 19300, "origen": "CNSHA", "contenedor": "40HC", "capitulo_hs": 94},
        {"proveedor": "C", "incoterm": "CIF", "precio_usd": 22400, "origen": "CNSHA", "contenedor": "40HC", "capitulo_hs": 94},
    ]
    r = lc.comparar_cotizaciones(TABLAS, cot)
    assert [x["proveedor"] for x in r] == ["C", "A"]
    assert r[0]["diferencia_vs_mejor_usd"] == 0
