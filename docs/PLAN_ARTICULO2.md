# Plan del artículo 2: la metaheurística completa frente al estado del arte

Objetivo: revista **Q1**, envío en **marzo de 2027**. Borradores en `docs/envios/articulo2_metaheuristica/`
(privado).

## 1. Qué hay que demostrar (y qué no)
El artículo 1 publica el constructor (RACER). El 2 tiene que aportar algo propio del **método completo**
(RACER + EP + ILS): no se vuelve a reivindicar el constructor; se cita.

Hipótesis de trabajo (se confirman o se descartan con datos; el título y la tesis se escriben después):
- **H1 (presupuestos cortos, n ≥ 1000)**: con el mismo T y un hilo, el método es competitivo con FILO2 y AILS-II
  en XL y XXL con T ≈ 0,6·n s o menos. Base: en el artículo 1, con 16 hilos y 2 s/100 clientes, ganaba a
  PyVRP-ILS en las 22 X (0,44 frente a 1,26 %) y en XXL. Riesgo: con un hilo y frente a AILS-II/FILO2 (≤ 0,2 % en X
  con 10 min) la distancia puede ser grande.
- **H2 (rutas largas)**: la combinación RACER + EP es la que marca la diferencia cuando las rutas son largas
  (Leuven2, XL de n/k ≥ 44), donde el artículo 1 vio la mayor ventaja del constructor… pero también la mayor
  debilidad del ILS actual (XL-n1981: 4,65 % frente a 1,95 % de PyVRP-ILS). Hay que arreglar el ILS primero.
- **H3 (escala)**: sin matriz densa, el método llega a 10⁴–10⁵ clientes con memoria O(n·K).

**Punto de decisión tras R1** (piloto en 20 X, un hilo): si la distancia con AILS-II/FILO2 a igual T es grande
en X, el artículo se reorienta a lo que los datos digan que sí ganamos (presupuestos cortos, instancias grandes,
rutas largas, minimización de flota) y se dice con claridad dónde no ganamos. No se escoge el subconjunto
favorable a posteriori: la batería completa se informa igual.

## 2. Paquetes de trabajo técnicos

| # | Qué | Por qué (evidencia) | Criterio de terminado |
|---|---|---|---|
| T1 | **Plazos estrictos** en EP, VND, ILS y RCW (hecho el 16‑12, parche 02; RCW sin revisar) | Flanders2: RCW +20 % y sin ILS (art. 1, F4). Con 1 hilo, las 8 semillas de la ronda 0 de la EP van en serie: comprobar que respeta su fracción del presupuesto | exceso < max(1 s; 1 %) en todas las instancias de R1–R4 |
| T2 | **Configuración de un hilo** (semillas por ronda, fracción de EP, cadenas) | todo se ajustó con 16 hilos | R1 con la configuración nueva no peor que con la de 16 hilos |
| T3 | **Motor de búsqueda local v2**: vecindarios granulares por nodo con evaluación O(1), exploración selectiva (nodos activos), rutas con datos de segmento (sirve para CVRPTW), sin cachés O(R²); reconstrucción granular en el ILS | diagnóstico 16‑12 (`docs/ANALISIS_MEJORAS_MOTOR.md`): 4–60× menos iteraciones que AILS-II/FILO2 en rutas muy cortas o muy largas; sin la VND inter-ruta el ILS hace ×100 iteraciones y mejora | iteraciones/s ≥ las de AILS-II en todas las clases de longitud de ruta del banco de desarrollo |
| T4 | **Sin matriz densa**: kNN + distancias desde coordenadas; candidatos de RACER restringidos a rutas cercanas | D: n² (Flanders2 3,6 GB en float32); RACER ≈ n^2,5 con 1 hilo | Flanders2 con < 2 GB; escalado medido hasta ≥ 10⁵ clientes (sintéticas e I de FILO2) |
| T5 | **Aceleraciones exactas de RACER** (mejor hueco por ruta, cotas inferiores, reparto de carga) | aplazadas del art. 1 (ganancia estimada 1,5–3×) | `comprobar_regresion.py` sin diferencias de trayectoria + `verificacion_equivalencia.py` |
| T6 | **Ajuste con irace** con partición entrenamiento/prueba | evitar ajustar sobre las instancias de las tablas | partición documentada antes de ajustar |
| T7 | **Campañas R1–R4** y scripts de tablas/figuras | — | todas las cifras del borrador salen de scripts |
| T8 | **Redacción** | — | borrador completo |
| T9 | **Minimización de flota** dentro del ILS: EP sólo cuando compensa, expulsión granular, y vecindario de absorción de rutas con Δ perezoso de RACER (posible aportación metodológica) | XL-n1701: 592–605 rutas frente a 567 (BKS) y 570 (AILS-II): casi todo el gap es flota | rutas − cota ≤ las de AILS-II en las XL de rutas cortas |
| T10 | **Perturbación y aceptación adaptativas** (tamaño de ruina, variedad de ruinas, recocido o umbral) | con iteraciones parecidas, AILS-II y FILO2 siguen por delante | ablación en el banco de desarrollo |

Orden (revisado el 16‑12 tras el diagnóstico): T1 + victorias rápidas (fase 0 de `docs/ANALISIS_MEJORAS_MOTOR.md`) → R1 (línea base honesta) → **T3** → T10/T9 → T2/T6 → T4/T5 (sólo si XXL o presupuestos cortos lo piden) → R1 de nuevo → R2–R4 → T8.

## 3. Campañas (configs/)

| Config | Qué | Estado |
|---|---|---|
| R0_humo | 2 X, 7 métodos, 2 semillas, 10 s: comprueba instalación | listo |
| R1_X_piloto | 20 X (1 de cada 5 por n), 6 métodos (sin PyVRP-HGS desde 18‑12‑2026), 5 semillas, 0,6·n s | listo; ~39,4 h CPU |
| R2_X_completo | 100 X, métodos que sobrevivan a R1, 5 semillas, 0,6·n s | borrador |
| R3_XL | 13 XL del art. 1 (o muestra estratificada de las 100), 5 semillas | borrador |
| R4_XXL | 10 XXL, 3 semillas, presupuesto por fijar; `paralelo` limitado por memoria | borrador |

Ablaciones (dentro de las mismas campañas, como métodos adicionales): sin EP, CW en vez de RACER, granular K,
operadores de rutas largas on/off. La ablación del constructor con el mismo motor ya está en el artículo 1:
se cita, no se repite como contribución.

## 4. Revista (decidir tras R1)
| Revista | Comentario |
|---|---|
| European Journal of Operational Research | Q1; publica metaheurísticas de rutas con comparación amplia |
| Transportation Science | Q1; FILO se publicó aquí; exige contribución metodológica clara |
| INFORMS Journal on Computing | Q1; AILS-II y PyVRP se publicaron aquí; exige código y datos en su repositorio (encaja con lo que ya hacemos) |

C&OR (artículo 1) está en Q2 según el JCR que miró Víctor. Comprobar cuartiles de 2025 antes de decidir.

## 5. Calendario orientativo
| Cuándo | Qué |
|---|---|
| Semana 16–22 dic | Clonar, instalar, compilar rivales en WSL2; R0; T1 |
| Noche tras T1 | R1 (línea base) |
| Enero | T2, T3; R1 otra vez; leer AILS-II/FILO2 a fondo; decisión de tesis y revista |
| Febrero | T4, T5, T6; R2–R4 (noches y fines de semana) |
| Marzo | Redacción y envío |
| Mientras tanto | Respuesta a los revisores del artículo 1 (prioridad sobre todo lo demás cuando llegue) |
