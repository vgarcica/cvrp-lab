# results/desarrollo/

Pruebas de desarrollo (banco provisional fuera de R1): **no son resultados del artículo**.

| Fichero | Qué |
|---|---|
| `F0_antes/`, `F0_despues/` | campaña F0 (`configs/desarrollo/F0_*.json`): método completo antes (commit 4508b7c, ejecutado desde un `git worktree`) y después de la fase 0, 7 instancias × 3 semillas × 30 s, 1 hilo, 2 trabajos a la vez en un contenedor de 2 núcleos |
| `fase0_plazos_10s_antes.jsonl` | `experiments/diag_plazos.py 10 ...` con el código anterior (copiado de la salida de la ejecución del 16‑12) |
| `fase0_plazos_10s_despues.jsonl` | lo mismo con el código nuevo |
| `fase0_vnd_sel.jsonl` | `experiments/diag_ils_opciones.py 20 ...`: VND selectiva (vnd_sel 1 y 3) frente a la base |
| `fase0_k_rec2.jsonl` | `experiments/diag_ils_opciones.py 10 XL-n1701-k562 ...`: reinserción sin escaneo completo |
