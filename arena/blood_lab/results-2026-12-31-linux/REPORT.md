# Blood: what it says and what it does

Tested 2027-01-01 03:45 UTC. Blood commit `3ceccbd2d0a57d43bf6d45a197fdc90d553eddf2`.

**14** can do, **1** can't do, **21** true, **11** honest gap

## Can it do AI work?

| Verdict | Claim | What happened |
|---|---|---|
| CAN DO | Growable list of decimal numbers (the base of every model) | right answer |
| CAN DO | Matrix multiply on growable lists | right answer |
| CAN DO | Softmax turns scores into probabilities | right answer |
| CAN DO | One attention step (the core of language models) | right answer |
| CAN DO | Train a tiny model by gradient descent until it learns y = 2x + 1 | right answer |
| CAN DO | Train a small neural network to solve XOR with backpropagation | right answer |
| CAN DO | Count letter pairs, the first step of training a tokenizer | right answer |
| CAN DO | Find the closest stored memory (vector search by cosine) | right answer |
| CAN DO | 8-bit weights, used to run models on small devices | right answer |
| CAN'T DO | 32-bit decimals, the usual size for model weights | build failed |
| TRUE | Split a job across two threads and join the answers | right answer |
| CAN DO | Save a trained number to a file and load it back unchanged | right answer |
| CAN DO | An agent's tool calls go through a gate that can refuse and count them | right answer |
| TRUE | A bot cannot hide a tool call: it will not compile unless declared | rejected |
| CAN DO | The same bot code runs on a real model or a test model | right answer |
| CAN DO | Hold and update one million weights | right answer |
| CAN DO | Generate a sequence by always picking the most likely next token | right answer |

## Language claims

| Verdict | Claim | What happened |
|---|---|---|
| TRUE | Algebraic effects: side effects are declared and handled by user code | right answer |
| TRUE | A function that performs an effect it does not declare will not compile | rejected |
| TRUE | A handler can stop the work early, like an exception | right answer |
| TRUE | A must-use value that is never used is a compile error | rejected |
| TRUE | A must-use-once value cannot be used twice | rejected |
| TRUE | An at-most-once value cannot be used twice | rejected |
| TRUE | Using memory after its region is freed is caught while running | stopped safely |
| TRUE | Using text after its buffer has moved is caught while running | stopped safely |
| TRUE | Reading past the end of a list stops the program | stopped safely |
| TRUE | Returning a reference to a local value is rejected | rejected |
| TRUE | Methods can be picked by argument type at compile time | right answer |
| TRUE | dyn Trait calls are chosen while the program runs | right answer |
| TRUE | Functions can be generic over array length | right answer |
| TRUE | A match that forgets a case will not compile | rejected |
| TRUE | Mixing up types will not compile | rejected |
| TRUE | HashMap works with text keys | right answer |
| TRUE | A registered function can be swapped while the program runs | right answer |
| TRUE | A program can be split across files | right answer |
| TRUE | The same code always gets the same content hash, even with new argument names | hash stayed the same |

## Gaps Blood admits to

| Verdict | Claim | What happened |
|---|---|---|
| HONEST GAP | Printing from a function marked pure should be rejected | accepted |
| HONEST GAP | Plain functions can share a name and be picked by argument type | build failed |
| HONEST GAP | A reference to a list item sees later changes to that item | wrong output |
| HONEST GAP | print_f64 prints a decimal number without a new line | build failed |
| HONEST GAP | print_char prints one character | build failed |
| HONEST GAP | "with Loud handle" works without the empty braces, as the grammar allows | build failed |
| HONEST GAP | An effect can hand back text. An AI tool call needs this. | build failed |
| HONEST GAP | A type error inside an imported file stops the build | accepted |
| HONEST GAP | A function that calls another keeps its hash when unrelated code is added | hash changed |
| HONEST GAP | A handler can resume the same work twice to explore two choices | stopped |
| HONEST GAP | A struct can be declared inside a function | build failed |

## Speed: multiply two 160 x 160 tables

| Language | Milliseconds |
|---|---|
| Python | 418.892 |
| Blood | 39.294 |
| C | 0.774 |
