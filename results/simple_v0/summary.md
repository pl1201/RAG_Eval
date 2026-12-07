Model: `Qwen/Qwen2.5-1.5B-Instruct` | N=50 | corpus=pool | top_k=4 | max_hops=3

| Method | EM | F1 | SP-F1 | TitleRec | AnsInCtx | AUROC(conf) | AUROC(tok) | AURC(conf)↓ | AURC(tok)↓ | Calls | Sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| no_retrieval | 0.160 | 0.183 | - | - | 0.000 | 0.845 | 0.845 | 0.645 | 0.645 | 1.00 | 0.25 |
| single_rag | 0.320 | 0.408 | - | 0.740 | 0.820 | 0.748 | 0.748 | 0.388 | 0.388 | 1.00 | 0.41 |
| iter_rag | 0.300 | 0.409 | 0.466 | 0.720 | 0.700 | 0.649 | 0.649 | 0.477 | 0.477 | 4.96 | 3.24 |
| evi_rag | 0.340 | 0.436 | 0.408 | 0.780 | 0.780 | 0.518 | 0.699 | 0.588 | 0.417 | 7.48 | 3.81 |

Theo loại câu hỏi (F1):

| Method | bridge | comparison |
|---|---|---|
| no_retrieval | 0.102 (n=41) | 0.556 (n=9) |
| single_rag | 0.384 (n=41) | 0.519 (n=9) |
| iter_rag | 0.373 (n=41) | 0.574 (n=9) |
| evi_rag | 0.430 (n=41) | 0.463 (n=9) |
