# Análisis de mejoras del motor: RACER + EP + ILS

16‑12‑2026. Motivo: R0 (2 X de 100 clientes, 10 s) dejó al método propio en la mitad baja de la tabla. Antes de
tocar nada se midió dónde se va el tiempo y en qué se pierde calidad. Las cifras de las secciones 1 y 2 salen de
`results/diagnostico_2026-12-16/` (scripts `experiments/diag_*.py`) y de los CSV del artículo 1 (F1, F3–F5, D2).
**Diagnóstico, no resultado**: una semilla, contenedor de 2 núcleos, 1 hilo. Sirven los órdenes de magnitud;
las décimas de gap son ruido (repetir la misma ejecución mueve el gap de X-n1001 entre 1,46 y 1,90 %).

## 0. Resumen

1. **R0 no dice nada por sí solo**: con 100 clientes y 10 s todos quedan por debajo del 0,4 %.
2. **El constructor no es el cuello de botella** con el presupuesto del protocolo (0,6·n s): RACERg50 con 1 hilo
   consume ≤ 1 % de T hasta n = 8000. Acelerarlo importa con presupuestos cortos (2 s/100 clientes: hasta un 30 %),
   en XXL (Flanders2: 265 s de 600 *con 16 hilos*) o si RACER se usa dentro de la búsqueda.
3. **El cuello de botella es la búsqueda local**. En los extremos de longitud de ruta hacemos muy pocas
   iteraciones: 24 it/s con rutas de 3 clientes (XL-n1701) y 3,6 it/s con rutas de 152 (XL-n1981), frente a
   120–500 it/s de AILS-II y 900–1 400 de FILO2. En XL-n1981 la VND inicial tras RACER tarda 19 s de 30.
4. **Quitando la VND inter-ruta del ILS se hacen ×100 iteraciones y el resultado no empeora**: mejora claramente
   con rutas extremas (XL-n1701: 3,37 → 2,17–2,48 %; XL-n1981: 6,10 → 5,03–5,09 %) y empata en X-n1001. Hoy la VND
   por pares de rutas cuesta más de lo que aporta.
5. **En rutas cortas el gap es sobre todo flota**: XL-n1701 acaba con 594 rutas; la BKS tiene 567, AILS-II 569 y
   FILO2 587. La minimización de rutas (EP, absorción de rutas) es la palanca allí, y es terreno de RACER.
6. **La ventaja de arranque de RACER no basta**: en XL-n1981, AILS-II está al 7,8 % a los 2 s y al 2,3 % a los 10 s;
   RACERg50 solo da 15,7 % (y 7,3 % tras 19 s de VND). Contra AILS-II el arranque se pierde en segundos;
   contra FILO2, que tarda 5–8 s en preparar, vale durante esos segundos.
7. **En rutas medias (X-n502, L ≈ 13) estamos en la misma liga** (0,10 % frente a 0,06–0,07 %). El problema está
   concentrado en los extremos de L y en n ≥ 1000.
8. **Propuesta**: (i) fase 0 de victorias rápidas (días); (ii) **motor de búsqueda local v2** granular por nodo como
   prioridad absoluta (semanas); (iii) después, perturbación/aceptación adaptativas y minimización de flota
   con la maquinaria de RACER dentro del ILS, que es donde puede estar la aportación propia del artículo 2.

## 1. Lo medido

### 1.1 Frente a los rivales (30 s, 1 hilo, semilla 1; `rivales_30.jsonl`)

| Instancia | L = n/k | Propio: gap · rutas · iteraciones (it/s) | AILS-II | FILO2 | HGS-CVRP |
|---|---|---|---|---|---|
| X-n502-k39 | 12,8 | 0,10 % · 39 · 17 392 (585) | 0,07 % · 13 708 | 0,06 % · 28 194 | 0,31 % |
| X-n1001-k43 | 23 | 1,62 % · 43 · 2 760 (96) | 0,68 % · 14 089 | 0,72 % · 40 668 | 3,49 % |
| XL-n1094-k157 | 7 | 0,41 % · 157 · 4 144 (142) | 0,20 % · 13 388 | 0,19 % · 25 823 | 1,04 % |
| XL-n1701-k562 | 3 | 4,11 % · 594 · 488 en 20 s de ILS (24) + 7 s de EP | 0,47 % · 569 rutas · 16 112 | 2,66 % · 587 rutas · 37 655 | 2,18 % · 580 rutas |
| XL-n1981-k13 | 152 | 7,39 % · 14 · 32 en 9 s de ILS (3,6) | 1,19 % · 13 rutas · 3 809 | 2,91 % · 14 rutas · 29 932 | 8,27 % |

Iteraciones por segundo de AILS-II frente a las nuestras: 0,8× (X-n502), 5×, 3×, 21× y 33× (XL-n1981). De FILO2:
de 1,6× a 280×. Una iteración no cuesta lo mismo en cada método; la comparación útil es la nuestra consigo misma (1.2).
HGS-CVRP con 30 s apenas pasa de la población inicial en n ≥ 1000 (es esperable: su ventaja es a presupuestos largos).

### 1.2 El mismo ILS con tres VND internas (30 s, 1 cadena; `ils_variantes_30.jsonl`)

Arranque común: RACER (n ≤ 1000) o RACERg50 + VND `best_of_two`. «Intra» y «ninguna» llevan una VND final.

| Instancia | Arranque (tiempo) | VND completa (12 op.) | Sólo intra-ruta | Ninguna (SISR puro) |
|---|---|---|---|---|
| X-n1001-k43 | 4,04 % (0,7 + 0,3 s) | 1,46 % · 96 it/s | 2,26 % · 10 223 it/s | 1,60 % · 15 695 it/s |
| XL-n1701-k562 | 5,42 %, 603 rutas (0,8 + 1,3 s) | 3,37 % · 590 rutas · 27 it/s | 2,17 % · 581 rutas · 2 528 it/s | 2,48 % · 581 rutas · 2 512 it/s |
| XL-n1981-k13 | 7,27 % (2,5 + **19,4 s**) | 6,10 % · 5,2 it/s | 5,09 % · 288 it/s | 5,03 % · 2 053 it/s |

Una primera ejecución idéntica dio X-n1001 1,90 / 2,02 / 1,84; XL-n1701 3,54 / 2,45 / 2,47; XL-n1981 6,03 / 5,05 /
4,87. En X-n1001 el orden cambia de una ejecución a otra; en las dos XL de rutas extremas se repite.

Lecturas:
- La VND por pares de rutas se lleva más del 99 % del tiempo de cada iteración (×100 iteraciones al quitarla).
- Sin VND, XL-n1701 se queda en ~2 500 it/s frente a ~15 700 en X-n1001: con 600 rutas pesan los costes O(R) y
  O(n) fijos de cada iteración (copia del estado, deshacer, coste total, reservas de memoria de la VNDi).
- Ninguna variante se acerca a AILS-II (0,47 % y 1,19 %): no basta con quitar; hay que poner una búsqueda local
  buena **y barata**.

### 1.3 El constructor con 1 hilo (artículo 1, F1, sintéticas; y `racer_fases.txt`)

| n | RACER L=20 | RACER L=100 | RACERg50 L=20 | RACERg50 L=100 | T = 0,6·n s | % de T (g50, L=100) | % con 2 s/100 |
|---|---|---|---|---|---|---|---|
| 1 000 | 0,44 s | 0,79 s | 0,24 s | 0,49 s | 600 s | 0,1 % | 2,5 % |
| 2 000 | 2,13 | 6,71 | 0,97 | 3,23 | 1 200 | 0,3 % | 8 % |
| 4 000 | 11,2 | 27,4 | 4,49 | 11,1 | 2 400 | 0,5 % | 14 % |
| 8 000 | 79,1 | 153 | 22,7 | 47,2 | 4 800 | 1,0 % | 30 % |

XXL con 16 hilos (F3/F4, 2 s/100): Brussels2 70 s de 320; Flanders2 265 s de 600. Con 1 hilo, varias veces más.
Dónde se va el tiempo de RACER (XL-n1981, exhaustivo, 6,7 s): un 35 % en pasar de 1 980 rutas unitarias a 990, otro
33 % hasta 495 y sólo un 9 % en el tramo final (198 → 13). Con pocas evaluaciones por iteración (11–40), lo más
probable es que domine la **comprobación de invalidación** (2.5 y E1); falta confirmarlo con un perfil.

### 1.4 Arranque frente a la curva de los rivales (`anytime_10.jsonl`)

| Instancia | RACER solo | RACER + VND | AILS-II a 2 / 5 / 10 s | FILO2 a 2 / 5 / 10 s |
|---|---|---|---|---|
| X-n1001-k43 | 5,64 % (0,7 s) | 4,04 % (1,0 s) | 3,24 / 1,67 / 1,00 % | 5,99 / 1,67 / 1,22 % |
| XL-n1981-k13 | 15,72 % (2,5 s) | 7,27 % (22 s) | 7,84 / 4,88 / 2,31 % | 18,55 / 18,55 / 3,65 % |

### 1.5 Lo que ya decía el artículo 1 (16 hilos, 2 s/100)
- F5 (XL): iteraciones de ILS por segundo con forma de U según L: 74–84 it/s con L ≈ 3, 1 000–1 400 con L = 7–21,
  29–100 con L ≥ 100.
- D2 (22 X): la EP ayuda con rutas cortas (L < 8: 0,42 frente a 0,51 %) y empeora un poco con rutas largas
  (L > 20: 0,86 frente a 0,80 %). RACER frente a CW como arranque: con rutas largas 0,86 frente a 1,20 %. Con un
  mejorador débil la ventaja del arranque persiste; con uno fuerte se reducirá.

## 2. Por qué pasa (lectura del código)

**2.1 VND por pares de rutas (`vnd.py`, `vndi.py`).** El filtro granular es por **par de rutas**
(`_pair_close`); dentro de un par se exploran todas las combinaciones de nodos:

| Operador | Coste por par / ruta |
|---|---|
| relocate, swap, 2-opt*, SWAP*, relocate-2, swap-2 | O(L₁·L₂) |
| cross-exchange (`crossover`, segmentos ≤ 3) | O(L₁·L₂·9) |
| intra-ruta (relocate, swap, 2-opt, variantes de 2) | O(L²) |

Tras cada movimiento aplicado, las dos rutas quedan «sucias» para los 12 operadores y se reevalúan contra **todas**
las rutas: O(R·L²) = O(n·L) por movimiento. Elegir el movimiento recorre `st_pr` entero: O(R²) por movimiento. La
caché ocupa 7·R² enteros (`st_pr`, `k_i`) y R² reales (`k_v`). Resultado: lenta con rutas largas (L²) y con rutas
cortas (R²); bien sólo en medio, que es justo la forma de U de F5.

**2.2 Bucle del ILS (`ils.py`).** Por iteración: copia completa del estado (R×W), bucle de deshacer sobre todas las
rutas, coste total O(n), recuentos O(R), y `_vi_core` reserva cada vez vectores de 2·R·64 elementos. La
reconstrucción (`_mejor_hueco`) recorre todos los huecos de cada ruta candidata (O(L)) y, con n < 1000, de **todas**
las rutas (O(n) por cliente).

**2.3 VND inicial.** Tras RACER se aplica `vnd_fast` completa (`best_of_two`) a la solución: 19 s en XL-n1981.

**2.4 EP (`ep.py`).** `_ep_expulsion` enumera hasta 3 clientes por ruta (O(R·L³)) y para cada combinación busca el
mejor hueco (O(L)). Bien con rutas cortas; inviable con largas (en estas pruebas, con rutas largas no llegó a ejecutarse). Se lleva hasta el 30 % de T sin mirar si compensa.

**2.5 RACER (`lazy.py`).** En cada iteración, la comprobación exacta (regla I1) recorre **todos** los clientes de las
rutas no tocadas contra **todos** los arcos nuevos (O(n·na) accesos aleatorios a D): limitado por memoria, domina
cuando hay muchas rutas. En modo granular sigue recorriendo todos los arcos aunque sólo importen los adyacentes a
los vecinos del cliente.

## 3. Catálogo de opciones

Cada opción: qué, por qué, ganancia esperada, coste (días de trabajo con Claude Code), riesgo, cómo se mide.

### A. Motor de búsqueda local (la palanca principal)

**A1. Vecindarios granulares por nodo** (Toth y Vigo 2003; HGS; FILO). Para cada cliente u y cada v entre sus Γ
vecinos (Γ ≈ 20–40): relocate de u (antes/después de v), de (u, suc(u)) y de 3 seguidos (directo e invertido),
swap 1-1, 2-1, 2-2, 2-opt* (las dos variantes), 2-opt intra si u y v comparten ruta. Cada movimiento en **O(1)**.
Una pasada completa: O(n·Γ), independiente de L y de R. *Ganancia*: ×10–×100 iteraciones en los extremos (cota
superior medida: ×100 al quitar la VND). *Coste*: 10–15 días. *Riesgo*: medio (reescritura); se mitiga con
pruebas de fuzzing (Δ evaluado = cambio real de coste) y comparando óptimos locales con la VND actual en
instancias pequeñas.

**A2. Exploración selectiva** (*don't look bits*, Bentley 1992; *selective vertex caching* de FILO). Cola de nodos
activos: tras un movimiento o una ruina, sólo se activan los nodos tocados y sus vecinos. El coste de la búsqueda
local por iteración pasa a ser proporcional al tamaño de la ruina, no a n. *Coste*: incluido en A1.

**A3. Rutas con datos de segmento** (concatenación: Kindervater y Savelsbergh 1997; Vidal et al. 2013): posición,
carga acumulada y distancia acumulada por ruta, rehechas sólo en las rutas modificadas. Comprobar capacidad y
coste de cualquier movimiento en O(1). **Con ventanas temporales es la misma maquinaria** (datos hacia delante y
hacia atrás de tiempo y espera): diseñarlo así ahora ahorra el núcleo del artículo 3.

**A4. Fuera las cachés O(R²)** (`st_pr`, `k_i`, `k_v`) y la selección O(R²). Memoria O(n·Γ).

**A5. SWAP\*** (Vidal 2022) sólo entre rutas cuyos sectores polares se solapan, con los 3 mejores huecos por
(cliente, ruta) precalculados. Ya existe en O(L₁·L₂); en v2, restringido y precalculado. *Coste*: 3 días.

**A6. Capacidad penalizada** (oscilación estratégica: Gendreau, Hertz y Laporte 1994; HGS; PyVRP): admitir
sobrecarga con penalización adaptativa y reparar. Conecta mejor el espacio de búsqueda; ayuda con capacidad
ajustada (rutas cortas) y a eliminar rutas. *Coste*: 4–6 días sobre A3. *Riesgo*: ajustar la penalización.

**A7. Orden aleatorio de nodos y vecinos, primera mejora** (HGS). Barato una vez hecho A1.

**A8. Descriptores estáticos de movimientos** (Zachariadis y Kiranoudis 2010; FILO): guardar movimientos evaluados
en montículos y actualizar sólo los afectados. Sólo si A2 no basta en instancias enormes.

### B. ILS: perturbación, reconstrucción y aceptación

**B1. Reconstrucción granular**: insertar cada cliente quitado sólo en huecos junto a sus Γ vecinos (+ arcos del
depósito), con parpadeos; escaneo completo sólo como respaldo (la idea de la regla I3 de RACER). O(Γ) por cliente
en lugar de O(L·rutas) u O(n). *Coste*: 1–2 días.

**B2. Coste fijo por iteración proporcional a la ruina**: registro de deshacer sólo de las rutas tocadas (no copia
completa), coste incremental (suma de Δ), sin bucles O(R)/O(n), vectores reservados una vez. *Ganancia medida*:
el suelo actual es ~2 500 it/s con 600 rutas frente a ~15 700 con 43. *Coste*: 1–2 días. **Victoria rápida.**

**B3. Tamaño de ruina adaptativo**: AILS-II ajusta el grado de perturbación para mantener una distancia objetivo
entre la solución de referencia y la perturbada; FILO adapta ω por cliente semilla. Hoy `cbar = 10` fijo.

**B4. Variedad de ruinas**: cuerdas SISR (actual), radial/concéntrica (AILS-II), eliminación de ruta completa,
*split-string* de SISR. Elegirlas al azar o con pesos adaptativos.

**B5. Aceptación**: recocido ligado al tiempo (actual) frente al umbral de AILS-II (cuantil de calidad de las
soluciones recientes). Con ×100 iteraciones hay que reajustar T₀/T_f (irace por clase de L).

**B6. «SISR + búsqueda local ligera»** como motor provisional mientras se hace A1: SISR puro a ~15 000 it/s, VND
sólo cada k iteraciones o sobre la mejor. Ya se puede probar (`ils_kw={"orden_vnd": [-1]*12}`, añadido en este
parche). *Coste*: 1 día de pruebas. Si gana en R1, es la línea base honesta del piloto.

**B7. Reinicios / diversificación** para presupuestos largos (estancamiento de una sola cadena): reinicio con ruina
grande o pequeño conjunto élite con *path relinking*. Más adelante.

**B8. Sin VND inicial completa**: arrancar el ILS directamente desde RACER (la búsqueda local del ILS ya mejora lo
tocado) o limitarla en tiempo. Ahorra hasta 19 s en XL-n1981. **Victoria rápida.**

### C. Minimización de flota (EP)

**C1. EP sólo cuando compensa**: según rutas − cota y longitud de ruta (D2: ayuda con L < 8, resta con L > 20) o
según lo que la propia EP vaya consiguiendo. Hoy se lleva hasta el 30 % de T a ciegas. **Victoria rápida.**

**C2. Expulsión granular** para todo n (hoy sólo n ≥ 2000) y con `kmax` según L: O(Γ·L²) en lugar de O(R·L³).

**C3. Minimización de rutas dentro del ILS**, no sólo antes: intentos periódicos desde la mejor (FILO empieza por
un procedimiento de minimización de rutas; AILS-II cuida la factibilidad durante la búsqueda).

**C4. Meta medible**: en XL-n1701, de 594 rutas a ≤ 572 en 30 s (AILS-II: 569; BKS: 567).

### D. Aprovechar RACER (lo que más interesa, y dónde puede aportar de verdad)

**D1. Vecindario de absorción de rutas dentro del ILS.** Mantener Δ(disolver la ruta r) para todas las rutas con la
invalidación perezosa de RACER (I0–I3), tratando cada movimiento de la búsqueda local como «rutas cambiadas»
(conjunto S). Da acceso inmediato a la ruta más barata de absorber; se usa como perturbación dirigida (cuando Δ es
pequeño) y como motor de C3. Es **la aportación metodológica más natural del artículo 2**: mantenimiento exacto y
perezoso de un vecindario de eliminación de rutas bajo búsqueda local. Valor alto con rutas cortas (flota), bajo con
rutas largas. *Coste*: 8–12 días (requiere A3 compatible). *Riesgo*: que el beneficio sea sólo en flota.

**D2. RACER aleatorizado como generador de arranques diversos** (barajado, regret-k, Rregret: ya existen): arranques
múltiples con presupuestos cortos o población inicial si se llega a H1. Coste casi nulo.

**D3. RACER por regiones (LNS por descomposición)**: disolver un grupo de rutas vecinas y reconstruirlas con RACER
restringido a esa región, luego búsqueda local. Para instancias enormes. *Valor incierto*: como reconstrucción,
RACER (4–16 % de la BKS) es peor que SISR + búsqueda local; sólo como diversificación. Prioridad baja.

**D4. Presupuestos muy cortos**: el arranque de RACER gana durante los primeros segundos a FILO2 (que prepara 5–8 s),
no a AILS-II. Cualquier afirmación «anytime» se mide con curvas, no se supone.

**D5. Instancias enormes (10⁴–10⁵)**: tiempo de construcción y memoria pesan; si AILS-II/FILO2 tardan en arrancar a
esa escala, hay un nicho plausible. Comprobarlo con XXL e instancias de FILO2 antes de apostar.

**D6. Objetivo «rutas» (vehículos y luego distancia)**: RACER y la EP están hechos para esto; los rivales optimizan
distancia. Tabla secundaria posible, con cuidado: X/XL se evalúan por distancia.

### E. Velocidad de RACER (exacta: misma trayectoria, pasa `comprobar_regresion.py`)

**E1. Invalidación por búsqueda espacial inversa.** Hoy: todos los clientes × todos los arcos nuevos. Exacto y
mucho más barato: un arco nuevo (p, q) sólo puede bajar el plan de x si D[p,x] ≤ D[p,q] + coste_plan(x) (elipse de
focos p, q); se recorren los vecinos de p ordenados por distancia hasta superar D[p,q] + máx(coste_plan). En modo
granular, todavía mejor: (p, q) sólo es hueco granular de x si p o q está entre los K vecinos de x → listas inversas
de vecinos: O(na·K) por iteración. *Ganancia*: probablemente la mayor (es el término dominante); medir. *Coste*: 3–4 días.

**E2. Caché del mejor hueco por (cliente, ruta)** con los 3 mejores huecos (como SWAP\*): evaluar un candidato en
O(m·R) u O(m·K) en lugar de O(m·n). Sobre todo para el modo exhaustivo. *Coste*: 4–5 días.

**E3. Localidad de memoria**: renumerar los nodos según una curva de Hilbert para que D[p,x] sea contiguo. Cambia
los desempates (la regresión lo detectaría); hay que conservar el orden original en las claves de desempate.

**E4. Sin matriz densa** (ver F1): también acelera a partir de unos miles de clientes (menos fallos de caché).

**E5. Variantes aproximadas** (sin exactitud): RACER «tocadas», CW hasta ~2× la cota y RACER el resto. Sólo si
E1–E2 no bastan para XXL; mantener RACER exacto deja limpia la relación con el artículo 1.

**E6. Paralelismo**: no cuenta en la comparación principal (1 hilo); sí en la secundaria de 16 hilos.

### F. Escala y memoria
**F1. Distancias desde coordenadas** (EUC_2D redondeado) en lugar de la matriz densa; kNN con KD-tree. Quita el
muro n² (Flanders2 ocupa 3,6 GB por proceso y limita el paralelismo de las campañas).
**F2. Una sola tabla de vecinos** compartida por RACERg, ILS, EP y búsqueda local (hoy se calculan con K = 20, 30,
50 y 60 por separado). **F3.** `int32` donde baste.

### G. Control del tiempo y ajuste
**G1.** T1 (plazos estrictos). **G2.** Reparto del presupuesto adaptativo (C1). **G3.** irace con banco de
desarrollo por clases de L (parámetros distintos por clase si hace falta). **G4.** Valores por defecto de un hilo
(hoy 8 semillas por ronda de EP en serie).

### H. Cambios de arquitectura (más ambiciosos)
**H1. Población + cruce** (HGS: OX + Split, gestión de diversidad). Potente a presupuestos largos, pero acerca el
método a HGS y diluye la identidad. No como primer paso.
**H2. Componente exacto** (*matheurística*): guardar las rutas de los óptimos locales visitados y resolver
periódicamente un problema de partición de conjuntos con un MIP (HiGHS), como ILS-SP (Subramanian, Uchoa y Ochi
2013). Encaja con un «laboratorio de optimización» y podría diferenciar el método. Coste medio-alto.

## 4. Priorización

| Fase | Qué | Impacto | Coste | Cuándo |
|---|---|---|---|---|
| 0 | T1 plazos · B2 coste fijo por iteración · B8 sin VND inicial completa · C1 EP sólo si compensa · B6 probar SISR + VND ligera | medio-alto (en extremos de L) | 3–5 días | esta semana y la siguiente |
| 0 | **R1** con lo que salga de la fase 0 (línea base honesta) | — | 1 noche | tras la fase 0 |
| 1 | **Motor de búsqueda local v2**: A1 + A2 + A3 + A4 + B1 | **muy alto** | 2–3 semanas | enero |
| 2 | B3–B5 (perturbación y aceptación) · A5 SWAP\* · A6 capacidad penalizada · C2–C3 · irace (G3) | alto | 2 semanas | enero–febrero |
| 3 | **D1 vecindario de absorción de rutas** (aportación) · E1/E2 y F1 si XXL o presupuestos cortos lo piden | medio-alto (rutas cortas, XXL) | 2–3 semanas | febrero |
| — | H1/H2 | por ver | alto | sólo si tras la fase 2 sigue habiendo distancia |

**Puerta tras la fase 1**: si a 0,6·n s seguimos a más de ~0,3 puntos de AILS-II de media en el banco de desarrollo,
la tesis se reorienta a donde los datos digan que ganamos (flota/rutas cortas, presupuestos muy cortos, instancias
enormes) y se dice con claridad dónde no.

## 5. Cómo se mide cada cambio
- **Banco de desarrollo** (no sale en las tablas del artículo): 12 instancias = 4 clases de L (≤ 5, 7–20, 20–60,
  ≥ 100) × 3 tamaños, tomadas de X/XL **fuera** de R1–R3 y de sintéticas con L fijado. Fijarlo antes de la fase 1.
- Métricas: iteraciones/s, gap a 30 s y 120 s (1 hilo, 3 semillas), rutas − cota, tiempo hasta la calidad de
  RACER + VND. Mismos scripts que este diagnóstico (`experiments/diag_*.py`), parametrizados con el banco.
- Comprobaciones: `comprobar_regresion.py` (constructores), tests; para el motor v2, fuzzing de Δ y comparación de
  óptimos locales con fuerza bruta en instancias pequeñas.

## 6. Qué implica para el artículo 2
El arranque de RACER es bueno, pero con un mejorador fuerte su ventaja en la solución final se reduce: AILS-II
alcanza la calidad de RACER en 1–2 s. Si el artículo 2 se apoya sólo en «mejor arranque», un revisor lo verá en
cuanto mire las curvas. Lo defendible es: (1) un mejorador al nivel de los buenos (fases 1–2), (2) una aportación
propia donde la absorción de rutas es la operación natural (D1: flota y rutas cortas, donde FILO2 y nosotros
sufrimos y AILS-II no), y (3) la escala (XXL) si E/F lo permiten. El diseño A3 sirve además de base para el CVRPTW.

## 7. Referencias (título y enlace; DOI de memoria salvo los ya verificados en ESTADO_DEL_ARTE: comprobar antes de citar)
- Toth, P., Vigo, D. (2003). *The granular tabu search and its application to the vehicle-routing problem.* INFORMS
  Journal on Computing 15(4), 333–346. https://doi.org/10.1287/ijoc.15.4.333.24890
- Bentley, J. J. (1992). *Fast algorithms for geometric traveling salesman problems.* ORSA Journal on Computing 4(4),
  387–411. https://doi.org/10.1287/ijoc.4.4.387
- Vidal, T., Crainic, T. G., Gendreau, M., Prins, C. (2013). *A hybrid genetic algorithm with adaptive diversity
  management for a large class of vehicle routing problems with time-windows.* C&OR 40(1), 475–489.
  https://doi.org/10.1016/j.cor.2012.07.018
- Vidal, T. (2022). *Hybrid genetic search for the CVRP: Open-source implementation and SWAP\* neighborhood.* C&OR 140,
  105643. https://doi.org/10.1016/j.cor.2021.105643
- Gendreau, M., Hertz, A., Laporte, G. (1994). *A tabu search heuristic for the vehicle routing problem.* Management
  Science 40(10), 1276–1290. https://doi.org/10.1287/mnsc.40.10.1276
- Zachariadis, E. E., Kiranoudis, C. T. (2010). *A strategy for reducing the computational complexity of local
  search-based methods for the vehicle routing problem.* C&OR 37(12), 2089–2105.
  https://doi.org/10.1016/j.cor.2010.02.009
- Christiaens, J., Vanden Berghe, G. (2020). *Slack induction by string removals for vehicle routing problems.*
  Transportation Science 54(2), 417–433. https://doi.org/10.1287/trsc.2019.0914
- Accorsi, L., Vigo, D. (2021). FILO, Transportation Science 55(4), 832–856. https://doi.org/10.1287/trsc.2021.1059
- Máximo, V. R., Cordeau, J.-F., Nascimento, M. C. V. (2024). AILS-II, INFORMS JoC 36(4), 974–986.
  https://doi.org/10.1287/ijoc.2023.0106
- Arnold, F., Sörensen, K. (2019). *Knowledge-guided local search for the vehicle routing problem.* C&OR 105, 32–46.
  https://doi.org/10.1016/j.cor.2019.01.002
- Nagata, Y., Bräysy, O. (2009). *A powerful route minimization heuristic for the vehicle routing problem with time
  windows.* Operations Research Letters 37(5), 333–338. https://doi.org/10.1016/j.orl.2009.04.006
- Subramanian, A., Uchoa, E., Ochi, L. S. (2013). *A hybrid algorithm for a class of vehicle routing problems.* C&OR
  40(10), 2519–2531. https://doi.org/10.1016/j.cor.2013.01.013
- López-Ibáñez, M. et al. (2016). *The irace package: Iterated racing for automatic algorithm configuration.*
  Operations Research Perspectives 3, 43–58. https://doi.org/10.1016/j.orp.2016.09.002
- Kindervater, G. A. P., Savelsbergh, M. W. P. (1997). *Vehicle routing: handling edge exchanges.* En Aarts y Lenstra
  (eds.), Local Search in Combinatorial Optimization, Wiley, 337–360.

## 8. Fase 0: resultado (16‑12‑2026, noche)

Banco provisional F0 (`configs/desarrollo/F0_*.json`): 7 instancias fuera de R1, con rutas de 3 a 152 clientes,
3 semillas, 30 s, 1 hilo. El mismo método antes (commit 4508b7c) y después. Datos en `results/desarrollo/`.

| Instancia | L | Gap antes | Gap después | Tiempo máx. antes → después | Iteraciones ILS antes → después |
|---|---|---|---|---|---|
| X-n502-k39 | 13 | 0,092 % | 0,094 % | 30,0 → 30,0 s | 17 469 → 15 908 |
| X-n513-k21 | 24 | 0,910 % | 0,738 % | 30,0 → 30,0 s | 10 272 → 10 013 |
| X-n1001-k43 | 23 | 1,890 % | 1,876 % | 30,1 → 30,2 s | 2 933 → 2 645 |
| XL-n1094-k157 | 7 | 0,339 % | 0,315 % | 30,1 → 30,0 s | 4 211 → 3 943 |
| XL-n1701-k562 | 3 | 3,802 % | 4,037 % | 30,2 → 30,0 s | 541 → 547 |
| XL-n1981-k13 | 152 | 7,173 % | 6,976 % | 31,1 → 30,0 s | 53 → 126 |
| Leuven1 | 15 | 1,405 % | 1,521 % | 30,1 → 30,0 s | 2 261 → 1 908 |
| **Media** | | **2,230 %** | **2,223 %** | | |

Wilcoxon por instancia: p = 0,81. Por ejecución: 8 mejores y 13 peores. **Sin cambio de calidad.** Las diferencias
de iteraciones fuera de XL-n1981 son ruido de correr 2 trabajos a la vez en 2 núcleos. En una prueba A/B en serie,
el ILS nuevo itera igual o algo más rápido: X-n502, 591 y 562 it/s frente a 556 y 563; Leuven1, 85 y 79 frente a
77 y 78.

| Cambio | Resultado |
|---|---|
| **T1 plazos**: VND completa, VNDi, inicio de cadena del ILS y reloj del ILS adaptativo (cada iteración si tardan > 1 ms) | ✔ XL-n1981 con 10 s: de 15,6 a 10,0 s. En F0 ninguna ejecución pasa de 30,2 s |
| **VND completas con cross-exchange y SWAP\* al final** del orden aleatorio (`rvnd_fijos=2`, nuevo valor por defecto) | ✔ VND inicial de XL-n1981 de 9,2 a ~1,5 s; iteraciones de ILS ×2,4; calidad media igual |
| **B2** vectores de la VNDi reservados una vez | Neutro. La hipótesis (reservas de memoria) era falsa. El suelo de ~2 500 it/s con rutas cortas lo marca la reinserción: si ninguna ruta vecina admite al cliente, se recorren todas (×8,4 iteraciones sin ese recorrido) |
| **Reinserción sin escaneo completo** (`k_rec2`) | ✘ ×8,4 iteraciones, pero abre rutas (606 frente a 587) y empeora. Queda desactivado |
| **B6 VND selectiva** (`vnd_sel`): no pulir lo que ya está muy por encima del umbral de aceptación | ✘ ×2–9 iteraciones pero peor en las 4 instancias probadas (p. ej. X-n1001: 2,9–3,1 % frente a 2,0–2,3 %). Queda desactivado |
| **C1 EP sólo con rutas cortas** (`ep_max_L`) | Implementado, sin evaluar: en el banco la EP sólo actúa en XL-n1701 |
| SISR puro en el método completo | Pendiente: necesita reservar tiempo para la VND final |

**Conclusión.** La fase 0 arregla los plazos y el arranque con rutas largas, pero **no mueve la calidad**: no había
victorias rápidas. El ×100 de iteraciones sólo aparece quitando la VND por pares, y sin una búsqueda local que la
sustituya se pierde lo que la VND aportaba. Siguiente paso: fase 1 (motor de búsqueda local v2). En su diseño entra
también la reinserción con rutas llenas (índice de rutas con holgura o capacidad penalizada, A6), que es lo que
frena las instancias de rutas cortas.
