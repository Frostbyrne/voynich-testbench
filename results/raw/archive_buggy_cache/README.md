These P1/P2 results (Actions run 47757673525) are **invalid** and kept only for transparency.

**Bug:** the worker cached each planted-ciphertext stream per process under a key that left out the train/test length. The plaintext window grows with the length, so a stream built for a shorter run was reused for longer ones. Test blocks came out truncated or empty, which inflated the deltas at 8,000 units (P1) and 20,000 units (P2).

**Fix:** commit after this file (the cache key now includes the lengths, and any job with a short train or test block fails with an error). P1/P2 were rerun from scratch.
