# First-Model Race scoreboard

Same model, same data, same starting weights. 5 runs each, median time. 2027-01-01 06:16 UTC.
Machine: Linux-6.18.44-fc-v5796-x86_64-with-glibc2.39, 2 cores.

| Language | Correct | Train (ms) | vs fastest | Memory (MB) | Start-up (ms) | Build (ms) | Program (KB) | Lines | Same every run | Bad input safe |
|---|---|---|---|---|---|---|---|---|---|---|
| python | yes | 989.1 | 1.0x | 78.6 | 79.8 | - | - | 61 | yes | yes |
| c | yes | 1066.9 | 1.08x | 3.0 | 8.1 | 157 | 22 | 115 | yes | yes |
| cpp | yes | 1300.6 | 1.31x | 4.9 | 4.2 | 1124 | 27 | 125 | yes | yes |
| rust | yes | 2111.0 | 2.13x | 3.0 | 6.6 | 421 | 4443 | 149 | yes | yes |
| go | yes | 4567.5 | 4.62x | 2.7 | 4.3 | 199 | 2456 | 158 | yes | yes |
| javascript | yes | 10721.3 | 10.84x | 56.9 | 31.4 | - | - | 97 | yes | yes |
| blood | yes | 293373 | 296.61x | 3.9 | 10.5 | 928 | 191 | 227 | not measured (1 run) | yes |
| swift | not run: toolchain missing | | | | 131 |

Every correct model reached the same test loss (1.82997914), so the math is identical and the race is only about speed, memory and code.
