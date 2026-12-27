"""Cálculo del costo de una importación marítima a Perú según el Incoterm.

Todo es Python puro (sin MCP) para poder probarlo con pytest y reutilizarlo
en otros scripts. El servidor MCP (server.py) solo envuelve estas funciones.
"""

from __future__ import annotations

from .datos import Tablas

# Parámetros del laboratorio (valores de ejemplo, ajústalos a tu caso)
TASA_SEGURO = 0.004  # prima de seguro de carga: 0.4 % del valor asegurado
COBERTURA_SEGURO = 1.10  # se asegura el 110 % del valor CFR
TASA_IGV = 0.16
TASA_IPM = 0.02

COMPONENTES = [
    "recojo",
    "despacho_exportacion",
    "thc_origen",
    "flete",
    "seguro",
    "thc_destino",
    "transporte_local",
    "agente_aduanas",
]

# Qué componentes paga el COMPRADOR (importador) con cada Incoterm 2020.
# Lo que no está en la lista ya viene incluido en el precio del proveedor.
PAGA_COMPRADOR: dict[str, list[str]] = {
    "EXW": COMPONENTES,
    "FCA": COMPONENTES[2:],  # FCA en el terminal de origen
    "FOB": COMPONENTES[3:],
    "CFR": COMPONENTES[4:],
    "CIF": COMPONENTES[5:],
    "DAP": ["agente_aduanas"],  # DAP en el almacén del comprador
}

INCOTERMS = list(PAGA_COMPRADOR)

# Componentes posteriores a la llegada al Callao: no forman parte del valor en aduana.
POSTERIORES_LLEGADA = ["thc_destino", "transporte_local", "agente_aduanas"]


def _redondear(d: dict[str, float]) -> dict[str, float]:
    return {k: round(v, 2) for k, v in d.items()}


def tabla_incoterms() -> list[dict]:
    """Quién paga cada componente con cada Incoterm."""
    filas = []
    for inc, pagos in PAGA_COMPRADOR.items():
        fila = {"incoterm": inc}
        fila.update({c: ("comprador" if c in pagos else "vendedor") for c in COMPONENTES})
        filas.append(fila)
    return filas


def cotizar_flete(tablas: Tablas, origen: str, contenedor: str, destino: str = "PECLL") -> list[dict]:
    """Tarifas de flete disponibles para una ruta, de la más barata a la más cara."""
    origen, contenedor, destino = origen.upper(), contenedor.upper(), destino.upper()
    opciones = [
        f
        for f in tablas.fletes
        if f["origen"] == origen and f["destino"] == destino and f["contenedor"] == contenedor
    ]
    if not opciones:
        raise ValueError(f"No hay tarifas de flete para {origen} -> {destino} en {contenedor}.")
    return sorted(opciones, key=lambda f: f["flete_usd"])


def calcular_costo_importacion(
    tablas: Tablas,
    precio_usd: float,
    incoterm: str,
    origen: str,
    contenedor: str,
    capitulo_hs: int,
    naviera: str | None = None,
    destino: str = "PECLL",
) -> dict:
    """Desglose del costo puesto en almacén para el comprador en Perú."""
    incoterm = incoterm.upper()
    if incoterm not in PAGA_COMPRADOR:
        raise ValueError(f"Incoterm {incoterm} no soportado. Usa uno de: {', '.join(INCOTERMS)}.")
    if precio_usd <= 0:
        raise ValueError("El precio debe ser mayor que cero.")
    origen, contenedor, destino = origen.upper(), contenedor.upper(), destino.upper()
    if capitulo_hs not in tablas.aranceles:
        raise ValueError(f"No hay tasa de ad valorem para el capítulo {capitulo_hs}.")
    try:
        g_origen = tablas.gastos_origen[(origen, contenedor)]
        g_destino = tablas.gastos_destino[(destino, contenedor)]
    except KeyError as e:
        raise ValueError(f"Faltan gastos de origen o destino para {e.args[0]}.") from None

    paga = PAGA_COMPRADOR[incoterm]

    # 1. Flete: solo importa si lo contrata el comprador.
    flete_elegido = None
    flete = 0.0
    if "flete" in paga:
        opciones = cotizar_flete(tablas, origen, contenedor, destino)
        if naviera:
            opciones = [f for f in opciones if f["naviera"].lower() == naviera.lower()]
            if not opciones:
                raise ValueError(f"La naviera {naviera} no opera {origen} -> {destino} en {contenedor}.")
        flete_elegido = opciones[0]
        flete = flete_elegido["flete_usd"]

    # 2. Gastos de origen que asume el comprador (EXW, FCA).
    gastos_origen_comprador = sum(g_origen[c] for c in ("recojo", "despacho_exportacion", "thc_origen") if c in paga)

    # 3. Seguro: el comprador asegura el 110 % del valor CFR cuando el vendedor no lo hace.
    seguro = 0.0
    if "seguro" in paga:
        valor_cfr = precio_usd + gastos_origen_comprador + flete
        seguro = TASA_SEGURO * COBERTURA_SEGURO * valor_cfr

    pagos_comprador = {
        **{c: g_origen[c] for c in ("recojo", "despacho_exportacion", "thc_origen")},
        "flete": flete,
        "seguro": seguro,
        **g_destino,
    }
    pagos_comprador = {c: (v if c in paga else 0.0) for c, v in pagos_comprador.items()}

    # 4. Valor en aduana (CIF Callao): precio + lo que el comprador paga hasta el Callao.
    #    En DAP el precio ya trae los gastos posteriores a la llegada y se descuentan.
    valor_aduana = precio_usd + sum(pagos_comprador[c] for c in COMPONENTES if c not in POSTERIORES_LLEGADA)
    if incoterm == "DAP":
        valor_aduana -= g_destino["thc_destino"] + g_destino["transporte_local"]

    # 5. Tributos de importación en Perú.
    tasa_av = tablas.aranceles[capitulo_hs]["ad_valorem"]
    ad_valorem = tasa_av * valor_aduana
    base_igv = valor_aduana + ad_valorem
    igv = TASA_IGV * base_igv
    ipm = TASA_IPM * base_igv

    logistica = sum(pagos_comprador.values())
    costo_neto = precio_usd + logistica + ad_valorem  # IGV e IPM son crédito fiscal
    desembolso = costo_neto + igv + ipm

    return {
        "incoterm": incoterm,
        "precio_usd": round(precio_usd, 2),
        "naviera": flete_elegido["naviera"] if flete_elegido else None,
        "pagos_comprador": _redondear(pagos_comprador),
        "logistica_usd": round(logistica, 2),
        "valor_aduana_usd": round(valor_aduana, 2),
        "tasa_ad_valorem": tasa_av,
        "tributos": _redondear({"ad_valorem": ad_valorem, "igv": igv, "ipm": ipm}),
        "costo_neto_usd": round(costo_neto, 2),
        "desembolso_total_usd": round(desembolso, 2),
    }


def comparar_cotizaciones(tablas: Tablas, cotizaciones: list[dict]) -> list[dict]:
    """Calcula cada cotización y las ordena por costo neto (la más barata primero)."""
    resultados = []
    for c in cotizaciones:
        r = calcular_costo_importacion(
            tablas,
            precio_usd=c["precio_usd"],
            incoterm=c["incoterm"],
            origen=c["origen"],
            contenedor=c["contenedor"],
            capitulo_hs=c["capitulo_hs"],
            naviera=c.get("naviera"),
        )
        r["proveedor"] = c.get("proveedor", f"{c['incoterm']} {c['origen']}")
        resultados.append(r)
    resultados.sort(key=lambda r: r["costo_neto_usd"])
    mejor = resultados[0]["costo_neto_usd"]
    for pos, r in enumerate(resultados, start=1):
        r["ranking"] = pos
        r["diferencia_vs_mejor_usd"] = round(r["costo_neto_usd"] - mejor, 2)
    return resultados
