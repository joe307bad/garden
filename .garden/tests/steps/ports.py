"""Lends ports of this computer to tests that run at the same time, so that no two have the same: eight in a row, until
the process that asked has ended. Without it each made a number from its own and hoped.
usage: ports.py PID   (prints the first of the eight)"""
import os
import socket
import sys
import tempfile

# Below what systems give out by themselves (Linux from 32768, macOS from 49152).
FIRST, LAST, EACH = 20000, 32000, 8


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def free(port):
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1', port))
        except OSError:
            return False
    return True


def lend(pid, folder=None):
    import fcntl
    folder = folder or os.path.join(tempfile.gettempdir(), 'garden-test-ports')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for port in range(FIRST, LAST, EACH):
            kept = os.path.join(folder, str(port))
            if os.path.exists(kept) and alive(int(open(kept).read() or 0) or os.getpid()):
                continue
            if all(free(p) for p in range(port, port + EACH)):
                with open(kept, 'w') as f:
                    f.write(str(pid))
                return port
    raise AssertionError('no port of this computer is free')


if __name__ == '__main__':
    print(lend(int(sys.argv[1])))
