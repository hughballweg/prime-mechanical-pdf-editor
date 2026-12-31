"""Runs the test files given and fails if any check failed: python t_all.py t_ui1 t_ui2"""
import subprocess, sys
bad = 0
for t in sys.argv[1:]:
    try: p = subprocess.run([sys.executable, "-u", t+".py"], capture_output=True, timeout=240); o = (p.stdout+p.stderr).decode("utf8", "replace")
    except subprocess.TimeoutExpired as e: o = ((e.stdout or b"")+(e.stderr or b"")).decode("utf8", "replace")+"\nTraceback: took too long"
    else:
        if p.returncode: o += f"\nended with code {p.returncode & 0xffffffff:#x}"
    n, f = o.count("PASS "), [l for l in o.splitlines() if l.startswith("FAIL")]; wrong = bool(f) or not n or "Traceback" in o or p.returncode != 0; bad |= wrong
    print(o if wrong else "\n".join(l for l in o.splitlines() if not l.startswith("PASS")))
    print(f"::{'error' if wrong else 'notice'} title={t}::{n} passed, {len(f)} failed. {' | '.join(f)[:900]} {o[-700:].replace(chr(13),'').replace(chr(10),'%0A') if wrong else ''}", flush=True)
sys.exit(bad)
