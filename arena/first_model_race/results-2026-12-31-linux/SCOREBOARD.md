# First-Model Race scoreboard

Same model, same data, same starting weights. 5 runs each, median time. 2027-01-01 05:08 UTC.
Machine: Linux-6.18.44-fc-v5796-x86_64-with-glibc2.39, 2 cores.

| Language | Correct | Train (ms) | vs fastest | Memory (MB) | Start-up (ms) | Build (ms) | Program (KB) | Lines | Same every run | Bad input safe |
|---|---|---|---|---|---|---|---|---|---|---|
| python | yes | 996.4 | 1.0x | 78.5 | 73.3 | - | - | 48 | yes | yes |
| c | yes | 1063.8 | 1.07x | 17.3 | 1.8 | 201 | 22 | 115 | yes | yes |
| cpp | yes | 1308.7 | 1.31x | 17.3 | 2.3 | 949 | 27 | 125 | yes | yes |
| rust | yes | 1982.5 | 1.99x | 17.4 | 2.0 | 426 | 4443 | 149 | yes | yes |
| go | yes | 4520.5 | 4.54x | 17.4 | 1.8 | 466 | 2456 | 158 | yes | yes |
| javascript | yes | 10575.0 | 10.61x | 56.8 | 23.8 | - | - | 97 | yes | yes |
| blood | yes | 276326 | 277.32x | 17.5 | 8.3 | 961 | 191 | 227 | yes | yes |
| swift | not run: toolchain missing | | | | 131 |

Every correct model reached the same test loss (1.82997914), so the math is identical and the race is only about speed, memory and code.
