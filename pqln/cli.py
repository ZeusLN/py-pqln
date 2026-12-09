"""Send one request to a pqln node's control port: pqln.cli --control PORT method [params...]"""
import argparse
import json
import socket
import sys


def call(port, method, *params, timeout=900):
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
        s.sendall((json.dumps({"method": method, "params": list(params)}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    res = json.loads(buf)
    if "error" in res:
        raise RuntimeError(res["error"])
    return res["result"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--control", type=int, required=True)
    p.add_argument("method")
    p.add_argument("params", nargs="*")
    a = p.parse_args()
    try:
        print(json.dumps(call(a.control, a.method, *a.params), indent=1))
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
