Trace a specific call chain in the codebase.

Rules:
- Search first
- Prefer project code over engine source
- Read .h first, then .cpp
- Read only relevant sections

Task:
Trace from an entry point to its downstream and upstream usage.

Output:
1. Entry point
2. Direct callers
3. Upstream chain
4. Downstream effects
5. Related systems

Focus on correctness, not completeness.
Do NOT scan entire project.