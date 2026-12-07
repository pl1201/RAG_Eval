Model: `Qwen/Qwen2.5-1.5B-Instruct` | N=10 | corpus=pool | top_k=4 | max_hops=3

| Method | EM | F1 | SP-F1 | TitleRec | AnsInCtx | AUROC(conf) | AUROC(tok) | AURC(conf)↓ | AURC(tok)↓ | Calls | Sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| no_retrieval | 0.100 | 0.100 | - | - | 0.000 | 0.889 | 0.889 | 0.807 | 0.807 | 1.00 | 0.40 |
| single_rag | 0.500 | 0.500 | - | 0.850 | 0.700 | 0.920 | 0.920 | 0.222 | 0.222 | 1.00 | 0.46 |
| iter_rag | 0.400 | 0.490 | 0.526 | 0.850 | 0.600 | 0.760 | 0.760 | 0.306 | 0.306 | 5.10 | 3.67 |
| evi_rag | 0.300 | 0.367 | 0.369 | 0.850 | 0.600 | 0.500 | 0.875 | 0.686 | 0.362 | 7.20 | 3.69 |

Theo loại câu hỏi (F1):

| Method | bridge | comparison |
|---|---|---|
| no_retrieval | 0.000 (n=8) | 0.500 (n=2) |
| single_rag | 0.500 (n=8) | 0.500 (n=2) |
| iter_rag | 0.487 (n=8) | 0.500 (n=2) |
| evi_rag | 0.333 (n=8) | 0.500 (n=2) |
