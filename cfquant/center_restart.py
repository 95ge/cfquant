"""Update handoff: wait for the old center to release ownership, then start A."""
import os
import runpy
import sys


def main():
    import psutil
    parent_pid = int(os.environ.pop('CFQUANT_RESTART_PARENT_PID'))
    try:
        parent = psutil.Process(parent_pid)
        created = float(os.environ.pop('CFQUANT_CENTER_PARENT_CREATED', '0'))
        if not created or abs(parent.create_time() - created) <= .05:
            parent.wait(timeout=45)
    except psutil.NoSuchProcess:
        pass
    # This script is copied outside the replaced source tree before handoff.
    # The selected release may predate center_runtime (a rollback).
    entry = sys.argv[1]
    sys.argv = [entry]
    runpy.run_path(entry, run_name='__main__')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
