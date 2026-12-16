"""Entry point for Windows Task Scheduler (pythonw.exe, user session)."""
from datetime import datetime
import sys
import traceback
from radar import ROOT, CST, main


def run():
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    start = datetime.now(CST)
    with (logs / f"{start.date()}.log").open("a", encoding="utf-8") as f:
        sys.stdout = sys.stderr = f
        try:
            print("START",start.isoformat(timespec="seconds"),flush=True)
            code = main()
        except Exception:
            traceback.print_exc()
            code = 2
        finally:
            print("END",datetime.now(CST).isoformat(timespec="seconds"),code)
            sys.stdout = sys.__stdout__
            sys.stderr = sys.__stderr__
    return code


if __name__ == "__main__":
    sys.exit(run())
