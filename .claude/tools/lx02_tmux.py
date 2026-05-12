#!/usr/bin/env python3
"""lx02_tmux.py - SSH into a host and send commands via tmux.

Usage:
  python lx02_tmux.py tmux "<cmd>"         # send command to tmux target
  python lx02_tmux.py upload               # upload PPP + reduce scripts
  python lx02_tmux.py capture [lines]      # capture tmux pane output
  python lx02_tmux.py wait [timeout_sec]   # wait until innovus prompt returns
  python lx02_tmux.py upload-file <local_path> [<remote_filename>]

Environment variables:
  TMUX_HOST, TMUX_USER, TMUX_PASSWORD, TMUX_TARGET, TMUX_WORK
  TMUX_LOCAL_PPP, TMUX_REMOTE_PPP, TMUX_LOCAL_REDUCE, TMUX_REMOTE_REDUCE
"""

import os
import sys
import time

import paramiko

DEFAULT_HOST = "lx02"
DEFAULT_USER = "keviny"
DEFAULT_PASSWORD = "kevin11"
DEFAULT_TMUX_TARGET = "layout:0"
DEFAULT_WORK = "/NOBACKUP/keviny/VA8802AA/np_subsys_top/np_subsys_top_TDI_be20260211_133946.1p6m.mixplacer/pr/work"
DEFAULT_LOCAL_PPP = "D:/ssh_claude_code/invsPPP.txt"
DEFAULT_LOCAL_REDUCE = "D:/ssh_claude_code/99.reduceViasInMemory.tcl"

HOST = os.environ.get("TMUX_HOST", DEFAULT_HOST)
USER = os.environ.get("TMUX_USER", DEFAULT_USER)
PWD = os.environ.get("TMUX_PASSWORD", DEFAULT_PASSWORD)
TMUX_TARGET = os.environ.get("TMUX_TARGET", DEFAULT_TMUX_TARGET)
WORK = os.environ.get("TMUX_WORK", DEFAULT_WORK)

LOCAL_PPP = os.environ.get("TMUX_LOCAL_PPP", DEFAULT_LOCAL_PPP)
REMOTE_PPP = os.environ.get("TMUX_REMOTE_PPP", f"{WORK}/invsPPP.claude.tcl")
LOCAL_REDUCE = os.environ.get("TMUX_LOCAL_REDUCE", DEFAULT_LOCAL_REDUCE)
REMOTE_REDUCE = os.environ.get("TMUX_REMOTE_REDUCE", f"{WORK}/99.reduceViasInMemory.tcl")


def connect():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    password = PWD if PWD else None
    client.connect(HOST, username=USER, password=password)
    return client


def exec_cmd(client, cmd, wait=1):
    transport = client.get_transport()
    chan = transport.open_session()
    chan.exec_command(cmd)
    time.sleep(wait)
    out = b""
    while chan.recv_ready():
        out += chan.recv(8192)
    chan.close()
    return out.decode()


def tmux_send(client, keys):
    """Send keys to the tmux target window."""
    safe = keys.replace("'", "'\\''")
    return exec_cmd(client, f"bash -c \"tmux send-keys -t '{TMUX_TARGET}' '{safe}' Enter 2>&1\"")


def tmux_capture(client, lines=30):
    """Capture current content of the tmux window."""
    return exec_cmd(client, f"bash -c \"tmux capture-pane -t '{TMUX_TARGET}' -p 2>&1 | tail -{lines}\"", wait=1)


def upload_file(client, local_path, remote_path):
    """Upload a single file via SSH."""
    with open(local_path, "rb") as f:
        data = f.read()
    transport = client.get_transport()
    chan = transport.open_session()
    chan.exec_command(f"cat > '{remote_path}'")
    chan.sendall(data)
    chan.shutdown_write()
    chan.recv_exit_status()
    chan.close()
    size = exec_cmd(client, f"bash -c \"wc -c '{remote_path}'\"").strip()
    return len(data), size


def upload(client):
    """Upload PPP and reduce scripts to remote work directory."""
    n1, s1 = upload_file(client, LOCAL_PPP, REMOTE_PPP)
    n2, s2 = upload_file(client, LOCAL_REDUCE, REMOTE_REDUCE)
    return (f"Uploaded {n1:,} bytes -> remote: {s1}\n"
            f"Uploaded {n2:,} bytes -> remote: {s2}")


def wait_for_prompt(client, timeout=300, poll=5):
    """Poll until 'innovus N>' prompt appears."""
    elapsed = 0
    while elapsed < timeout:
        time.sleep(poll)
        elapsed += poll
        txt = tmux_capture(client, 10)
        print(f"[{elapsed}s] ...", flush=True)
        print(txt[-200:], flush=True)
        lines = txt.strip().splitlines()
        for line in reversed(lines):
            if line.strip().startswith("innovus") and ">" in line:
                return txt
    return None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    action = sys.argv[1]
    client = connect()
    print(f"Connected to {HOST} as {USER} (target {TMUX_TARGET})")

    try:
        if action == "upload":
            result = upload(client)
            print(result)

        elif action == "tmux":
            if len(sys.argv) < 3:
                print("Usage: lx02_tmux.py tmux <command>")
                sys.exit(1)
            cmd = sys.argv[2]
            tmux_send(client, cmd)
            time.sleep(2)
            print(tmux_capture(client, 20))

        elif action == "capture":
            lines = int(sys.argv[2]) if len(sys.argv) > 2 else 30
            print(tmux_capture(client, lines))

        elif action == "wait":
            timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 300
            result = wait_for_prompt(client, timeout=timeout)
            if result:
                print("\n=== DONE ===")
                print(result[-500:])
            else:
                print("\n=== TIMEOUT ===")

        elif action == "upload-file":
            if len(sys.argv) < 3:
                print("Usage: lx02_tmux.py upload-file <local_path> [<remote_filename>]")
                sys.exit(1)
            local = sys.argv[2]
            remote_name = sys.argv[3] if len(sys.argv) > 3 else os.path.basename(local)
            remote = f"{WORK}/{remote_name}"
            n, s = upload_file(client, local, remote)
            print(f"Uploaded {n:,} bytes -> remote: {s}")

        else:
            print(f"Unknown action: {action}")
            sys.exit(1)

    finally:
        client.close()


if __name__ == "__main__":
    main()
