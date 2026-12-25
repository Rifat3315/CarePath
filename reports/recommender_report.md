# Recommender evaluation

Generated: 2026-12-25 15:00  
Protocol: leave-last-order-out, 27 customers, K = 5. The safety filter is applied to every method.

| Method | Precision@5 | Recall@5 | Hit rate@5 | Users |
|---|---|---|---|---|
| Content-based only | 0.168 | 0.366 | 0.680 | 25 |
| Collaborative only | 0.104 | 0.263 | 0.440 | 25 |
| Condition-based only | 0.112 | 0.207 | 0.400 | 25 |
| Hybrid (selected weights 0.50 / 0.30 / 0.20) | 0.184 | 0.411 | 0.760 | 25 |

Note: demo order data is synthetic (generated from customer personas). Re-run after collecting real orders.