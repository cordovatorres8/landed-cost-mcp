# Costo de importación por Incoterm con un servidor MCP

Un **servidor MCP** (Model Context Protocol) escrito en Python que calcula cuánto te cuesta de verdad una importación marítima a Perú, puesta en tu almacén, según el **Incoterm** de cada cotización. Sirve para responder una pregunta muy común en compras y comercio exterior: *tengo cuatro proveedores, uno cotiza EXW, otro FOB, otro CIF y otro DAP, ¿cuál me sale más barato?*

El servidor expone cuatro herramientas que cualquier cliente MCP puede usar: un asistente de chat, un editor como VS Code, el MCP Inspector o tu propio script. El repositorio incluye un cliente de ejemplo que lanza el servidor, compara cuatro cotizaciones y genera un CSV y dos gráficos.

> **Aviso.** Es un proyecto educativo. Las tarifas de flete, gastos portuarios, navieras y tasas de seguro son **datos de ejemplo**, y el ad valorem está simplificado por capítulo del Sistema Armonizado. Para una importación real, usa tus propias cotizaciones y la tasa de tu subpartida nacional.

## Objetivo

1. Entender qué es un **servidor MCP** y construir uno en menos de 100 líneas con el SDK oficial de Python.
2. Separar la **lógica de negocio** (Python puro, probada con pytest) de la **capa MCP** (solo expone funciones).
3. Automatizar un cálculo que en muchas áreas de compras todavía se hace a mano en Excel: comparar cotizaciones con distintos Incoterms en la misma base.
4. Aprender qué costos paga el comprador con cada Incoterm y cómo se calculan el **valor en aduana** y los **tributos de importación** en Perú.

## Cómo funciona

```mermaid
flowchart LR
    A["data/*.csv<br/>fletes, gastos y aranceles"] --> B["src/landed_cost<br/>cálculo en Python puro"]
    B --> C["server.py<br/>servidor MCP"]
    C -- "stdio" --> D["Cliente MCP<br/>demo_cliente.py, Inspector, VS Code"]
    D --> E["comparar_cotizaciones"]
    E --> F["outputs/comparacion.csv"]
    E --> G["docs/img/*.png"]
```

El servidor ofrece estas herramientas:

| Herramienta | Qué hace |
|---|---|
| `listar_incoterms` | Devuelve la matriz de quién paga cada costo (comprador o vendedor) |
| `cotizar_flete` | Lista las tarifas de una ruta, de la más barata a la más cara |
| `calcular_costo_importacion` | Desglosa una cotización: logística, valor en aduana, tributos y costo neto |
| `comparar_cotizaciones` | Calcula varias cotizaciones y las ordena por costo neto |

Cada herramienta es una función de Python con tipos y un docstring. El SDK convierte los tipos en el esquema JSON que ve el cliente, y valida la entrada: si alguien envía `"incoterm": "XYZ"`, la llamada falla con un error claro antes de llegar al cálculo.

## Metodología

### 1. Quién paga qué

Con cada Incoterm cambia el punto en que el vendedor entrega la mercancía. Lo que pasa después de ese punto lo paga el comprador. El laboratorio usa ocho componentes de costo:

![Matriz de Incoterms](docs/img/matriz_incoterms.png)

Supuestos del laboratorio: **FCA** se entrega en el terminal del puerto de origen, **DAP** se entrega en el almacén del comprador en Lima, y con **EXW, FCA, FOB y CFR** el comprador contrata un seguro de carga aunque el Incoterm no lo obligue.

### 2. Seguro

Cuando el seguro lo paga el comprador, se asegura el 110 % del valor CFR (mercadería más flete), igual que la cobertura mínima que Incoterms 2020 pide al vendedor en CIF:

$$
\text{Seguro} = t_s \times 1.10 \times \left( P + G_{\text{origen}} + F \right)
$$

donde $P$ es el precio del proveedor, $G_{\text{origen}}$ los gastos de origen que paga el comprador (solo en EXW y FCA), $F$ el flete y $t_s$ la tasa de seguro (0.4 % en el ejemplo).

### 3. Valor en aduana

Perú calcula los tributos sobre el valor **CIF** en el puerto de llegada. Es el precio más todo lo que cuesta llevar la carga hasta el Callao:

$$
V_{\text{aduana}} = P + G_{\text{origen}} + F + S
$$

En CIF el precio ya es ese valor. En DAP el precio incluye gastos que ocurren después de la llegada (THC de destino y transporte local), y se restan porque no forman parte del valor en aduana.

### 4. Tributos de importación en Perú

$$
AV = t_{av} \times V_{\text{aduana}}
$$

$$
IGV = 0.16 \times \left( V_{\text{aduana}} + AV \right) \qquad IPM = 0.02 \times \left( V_{\text{aduana}} + AV \right)
$$

La tasa de ad valorem $t_{av}$ es 0 %, 6 % u 11 % según la mercancía. Aquí se usa una tasa de ejemplo por capítulo (`data/aranceles.csv`).

### 5. Costo neto y desembolso

Una empresa que declara IGV recupera el IGV y el IPM de la importación como **crédito fiscal**, así que no son costo. Por eso el ranking usa el costo neto:

$$
\text{Costo neto} = P + L + AV
$$

donde $L$ es la suma de los costos logísticos que paga el comprador (los de la matriz de arriba).

$$
\text{Desembolso total} = \text{Costo neto} + IGV + IPM
$$

El desembolso total sirve para planificar la caja: es lo que sale de la cuenta antes de recuperar el crédito fiscal.

## Resultados del ejemplo

Cuatro proveedores cotizan el mismo lote de muebles (capítulo 94, ad valorem 11 %) en un contenedor de 40 pies:

![Comparación de cotizaciones](docs/img/comparacion_cotizaciones.png)

| # | Proveedor | Incoterm | Precio (US$) | Logística (US$) | Ad valorem (US$) | Costo neto (US$) | Desembolso total (US$) |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | Proveedor C (Shanghai) | CIF | 22,400 | 920.00 | 2,464.00 | **25,784.00** | 30,259.52 |
| 2 | Proveedor B (Ningbo) | FOB | 19,600 | 3,838.65 | 2,477.05 | 25,915.70 | 30,414.93 |
| 3 | Proveedor A (Shanghai) | EXW | 19,300 | 4,520.32 | 2,519.04 | 26,339.36 | 30,914.84 |
| 4 | Proveedor D (Manzanillo) | DAP | 23,900 | 180.00 | 2,547.60 | 26,627.60 | 31,254.97 |

Lo que enseña el ejemplo:

- El proveedor con el **precio más bajo** (A, EXW a US$ 19,300) queda **tercero**: al sumar recojo, despacho de exportación, THC, flete y seguro, termina US$ 555 más caro que la mejor opción.
- El proveedor CIF tiene un precio US$ 3,100 más alto que el EXW y aun así gana, porque su precio ya incluye flete y seguro.
- El ad valorem se calcula sobre el valor CIF, así que los costos logísticos hasta el Callao también pagan aranceles.

El detalle completo queda en `outputs/comparacion.csv`.

## Pasos para replicar

Necesitas Python 3.11 o superior.

```bash
git clone https://github.com/cordovatorres8/landed-cost-mcp.git
cd landed-cost-mcp
python -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Corre las pruebas (el cálculo y el servidor MCP conectado en memoria):

```bash
python -m pytest -q
```

Corre el cliente de ejemplo. Lanza `server.py` como subproceso, conversa con él por stdio y genera el CSV y los dos gráficos:

```bash
python demo_cliente.py
```

Salida esperada (resumen):

```text
Herramientas del servidor: listar_incoterms, cotizar_flete, calcular_costo_importacion, comparar_cotizaciones

Ranking por costo neto puesto en almacén:
  1. Proveedor C (Shanghai)     CIF  precio US$    22,400  costo neto US$  25,784.00  desembolso US$  30,259.52
  2. Proveedor B (Ningbo)       FOB  precio US$    19,600  costo neto US$  25,915.70  desembolso US$  30,414.93
  3. Proveedor A (Shanghai)     EXW  precio US$    19,300  costo neto US$  26,339.36  desembolso US$  30,914.84
  4. Proveedor D (Manzanillo)   DAP  precio US$    23,900  costo neto US$  26,627.60  desembolso US$  31,254.97
```

## Usar el servidor desde otros clientes MCP

**MCP Inspector** (necesita Node.js; corre el comando con el entorno virtual activado). Abre una página web donde puedes ver las herramientas y llamarlas a mano:

```bash
npx @modelcontextprotocol/inspector python server.py
```

**VS Code.** Crea `.vscode/mcp.json` en la carpeta del proyecto. Usa la ruta al Python de tu entorno virtual (en Windows, `.venv\Scripts\python.exe`):

```json
{
  "servers": {
    "landed-cost": {
      "type": "stdio",
      "command": "${workspaceFolder}/.venv/bin/python",
      "args": ["${workspaceFolder}/server.py"]
    }
  }
}
```

Con el servidor conectado, puedes pedirle al asistente del editor cosas como: *"Compara un FOB de Ningbo a 19,600 dólares con un CIF de Shanghai a 22,400, contenedor 40HC, capítulo 94"*. El asistente decide qué herramienta llamar y con qué argumentos.

## Estructura

```text
landed-cost-mcp/
├── data/
│   ├── fletes.csv                 # tarifas por naviera, ruta y contenedor
│   ├── gastos_origen.csv          # recojo, despacho de exportación, THC de origen
│   ├── gastos_destino.csv         # THC de destino, transporte local, agente de aduanas
│   ├── aranceles.csv              # ad valorem de ejemplo por capítulo
│   └── cotizaciones_ejemplo.json  # las 4 cotizaciones del ejemplo
├── src/landed_cost/
│   ├── datos.py                   # lee los CSV
│   └── calculo.py                 # reglas de Incoterms, seguro, valor en aduana y tributos
├── server.py                      # servidor MCP (4 herramientas)
├── demo_cliente.py                # cliente MCP por stdio + CSV + gráficos
├── tests/                         # pruebas del cálculo y del servidor
├── outputs/comparacion.csv
└── docs/img/                      # gráficos generados por demo_cliente.py
```

## Cómo adaptarlo a tu trabajo

- Reemplaza `data/fletes.csv` con las tarifas que te pasa tu agente de carga o forwarder.
- Ajusta `data/gastos_origen.csv` y `data/gastos_destino.csv` con tus costos reales (THC, visto bueno, almacén, transporte).
- Cambia `TASA_SEGURO` en `src/landed_cost/calculo.py` por la tasa de tu póliza.
- Cambia `data/aranceles.csv` por la tasa de tu subpartida nacional.
- Agrega una herramienta nueva: escribe la función en `calculo.py` y decórala con `@mcp.tool()` en `server.py`.

## Limitaciones

- No incluye la percepción del IGV, el ISC, los derechos antidumping ni las preferencias arancelarias de los tratados de libre comercio.
- No cubre DDP, CPT, CIP ni DPU; tampoco carga consolidada (LCL) o aérea.
- Todos los montos están en dólares; no hay conversión a soles.
- Los gastos de almacenaje en el terminal dependen de los días de permanencia y aquí no se modelan.

## Licencia

MIT
