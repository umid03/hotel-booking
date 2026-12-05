# Commit cost measurement

Three runs on PostgreSQL 18 Docker on this computer:

| Run | Ordinary median | 2PC median | Difference |
| --- | --- | --- | --- |
| 1 | 83.064 ms | 233.152 ms | 150.088 ms |
| 2 | 89.513 ms | 246.051 ms | 156.538 ms |
| 3 | 86.315 ms | 249.986 ms | 163.672 ms |

Across these runs the measured median ordinary commit was 86.315 ms and the
2PC median was 246.051 ms. 2PC was approximately 2.85 times slower and spent
159.736 ms longer on average across the three differences. It writes and
coordinates through more phases: 2 PREPARE operations, the durable decision,
and 2 COMMIT PREPARED operations instead of 2 ordinary transactions. The
measurement does not include the full cost of locks being held while prepared
transactions wait for recovery decisions.
