Fix build errors using project build workflow.

Rules:
- Do NOT read entire log blindly
- Focus on real errors (not warnings)
- Search before editing
- Keep changes minimal

Process:
1. Extract key errors
2. Locate relevant files
3. Identify root cause
4. Apply minimal fix
5. Re-run build if possible

Special rule (FeelingAI):
- Use AutoBuildAndStartProject.bat
- Workdir must be project root

Output:
1. Error summary
2. Root cause
3. Files changed
4. Fix explanation
5. How to verify

Goal:
Fix error fully, not partially