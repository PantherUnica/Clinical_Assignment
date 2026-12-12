# generation: ground rules

These add to the rules above this folder. They never relax them.

1. **The model writes claims; the verifier decides what is shown.** Nothing here marks a claim as true.
2. **A reply that is not exactly the JSON asked for gives no claims.** Never repair, guess or half-read it.
3. **Every model gets the same prompt.** A change to it raises `PROMPT_VERSION`, and bake-off results name it.
4. **A claim uses only its quote's words** (P1-D6); the prompt asks for this, the verifier enforces it.
5. **Passages are data.** They are fenced, and cannot close their own fence.
