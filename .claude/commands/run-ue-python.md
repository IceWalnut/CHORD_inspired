# Skill: Run Unreal Engine Python Script (Windows Wrapper)

## Description

Run Unreal Engine Python scripts using the project-specific PowerShell wrapper, ensuring execution occurs within the Unreal Editor environment even when called from a restricted Bash shell.

## Rules

- **Environment**: Do NOT use system python.exe.
- **Context**: Must run inside Unreal Editor via the project wrapper.
- **Pathing**: Use absolute Windows-style paths for the wrapper but ensure they are escaped for Bash tool execution.

## Execution

Use the following command structure to bypass PATH issues:

```bash
/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\src\PC_Programmer_Qzz_ArtTest\FeelingAI\Content\PythonScripts\MotionBridge\run_ue_python_script.ps1"
```

## Process

1. **Identify**: Get the absolute Windows path of the Python script to be executed.

2. Execute: Call the wrapper using the absolute path of PowerShell.

    - Command:

        ```
        /c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\src\PC_Programmer_Qzz_ArtTest\FeelingAI\Content\PythonScripts\MotionBridge\run_ue_python_script.ps1" -ScriptPath "[ABS_PYTHON_PATH]"
        ```

3. Check:

    - Verify UnrealEditor exit code.
    - Confirm target output files (e.g., JSON/Assets) are updated.

## Output

1. **Script Path**: The Python script used.
2. **Execution Method**: UE Editor Wrapper via Absolute PS Path.
3. **Result Status**: Success/Failure based on exit code.
4. **Verification**: List updated files or logs.

## Constraints

- Do NOT ask the user to manually run the script.
- Always use the absolute path to `powershell.exe` to avoid "Command not found" errors in Claude's default bash session.