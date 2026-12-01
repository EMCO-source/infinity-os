"""Package launcher for the stream gateway. Pure logic, no network, no restart needed to test.

launch(run, pkg) -> {"status": ..., "component": ...}
  run: callable(str shell_command) -> str output (wraps `adb -s <target> shell <cmd>`).
Statuses: invalid_package, not_installed, no_launcher, started, failed.
Only validated package ids reach the shell. Never raises on device output."""
import re

PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
COMP_RE = re.compile(r"^[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+$")

def installed(run, pkg):
    return any(l.strip().startswith("package:") for l in run("pm path " + pkg).splitlines())

def resolve(run, pkg):
    out = run("cmd package resolve-activity --brief -c android.intent.category.LAUNCHER " + pkg)
    for line in reversed([l.strip() for l in out.splitlines() if l.strip()]):
        if COMP_RE.match(line):
            return line
    return None

def launch(run, pkg):
    if not isinstance(pkg, str) or len(pkg) > 200 or not PKG_RE.match(pkg):
        return {"status": "invalid_package"}
    if not installed(run, pkg):
        return {"status": "not_installed"}
    comp = resolve(run, pkg)
    if not comp:
        return {"status": "no_launcher"}
    out = run("am start -n " + comp)
    low = out.lower()
    if "error" in low or "does not exist" in low or "exception" in low:
        return {"status": "failed", "component": comp}
    return {"status": "started", "component": comp}

def adb_runner(adb_bin, endpoint, runner):
    """runner(argv_list) -> str. Builds `adb -s endpoint shell <cmd>`; cmd is passed as one argv item."""
    def run(cmd):
        return runner([adb_bin, "-s", endpoint, "shell", cmd])
    return run
