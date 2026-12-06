import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import sys
import tempfile
import termios
from threading import Event, Thread
import time

from summarize import summarize


def run_test(executable, module):
    data = {
        "data": [
            {"status": "queued", "id": "secret-task-fixture"},
            {"status": "succeeded", "output": "https://fixture.invalid/secret"},
            {"status": "needs_review"},
        ],
        "next_cursor": "private-cursor-fixture",
    }
    snapshot = json.dumps(summarize(data))
    assert all(value not in snapshot for value in ("secret-task-fixture", "fixture.invalid", "private-cursor-fixture"))
    assert summarize({"data": [], "next_cursor": None})["more_pages"] is False
    try:
        summarize({"data": [{"status": "unexpected"}], "next_cursor": None})
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown status was accepted")

    with tempfile.TemporaryDirectory(prefix="giky-zellij-") as directory:
        root = Path(directory)
        session = "giky-media-queue-ci"
        layout = root / "layout.kdl"
        layout.write_text(
            "layout {\n"
            "    pane {\n"
            f'        plugin location="file:{module}"\n'
            "    }\n"
            "}\n"
        )
        config = root / "config.kdl"
        config.write_text("show_startup_tips false\nshow_release_notes false\nshow_setup_screen false\n")
        env = {
            **os.environ, "TERM": "xterm-256color",
            "ZELLIJ_SOCKET_DIR": str(root / "socket"),
            "ZELLIJ_CONFIG_DIR": str(root),
        }
        (root / "socket").mkdir()
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
        command = [executable, "--config", str(config), "--session", session]
        launch = [executable, "--config", str(config), "--layout", str(layout), "attach", "--create", session]
        client = subprocess.Popen(launch, stdin=slave, stdout=slave, stderr=slave, env=env)
        os.close(slave)
        output = bytearray()
        stop = Event()

        def drain_terminal():
            while not stop.is_set():
                if not select.select([master], [], [], 0.1)[0]:
                    continue
                try:
                    chunk = os.read(master, 8192)
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
                    return
                if not chunk:
                    return
                output.extend(chunk)

        drain_thread = Thread(target=drain_terminal, daemon=True)
        drain_thread.start()
        try:
            for _ in range(80):
                if b"Awaiting an operator-provided status snapshot." in output:
                    break
                if client.poll() is not None:
                    raise AssertionError(f"Native Zellij terminated: {output[-2000:]!r}")
                time.sleep(0.2)
            else:
                raise AssertionError(f"Native Zellij did not render the loaded WASM: {output[-2000:]!r}")

            panes = subprocess.run([*command, "action", "list-panes", "--json"], env=env, capture_output=True, text=True, timeout=5, check=True)
            plugin = [
                pane for pane in json.loads(panes.stdout)
                if pane["is_plugin"] and (pane.get("plugin_url") or "").endswith(str(module))
            ]
            assert len(plugin) == 1, panes.stdout
            pane_id = f"plugin_{plugin[0]['id']}"
            pipe = [*command, "pipe", "--plugin", f"file:{module}", "--name", "giky-media-queue", "--"]
            first = subprocess.run([*pipe, snapshot], env=env, capture_output=True, timeout=20)
            assert first.returncode == 0, first
            def screen_until(marker):
                for _ in range(10):
                    screen = subprocess.run([*command, "action", "dump-screen", "--pane-id", pane_id], env=env, capture_output=True, timeout=5)
                    if screen.returncode == 0 and marker in screen.stdout:
                        return screen.stdout
                    time.sleep(0.2)
                raise AssertionError(f"Native pane did not render {marker!r}: {screen!r}")

            rendered = screen_until(b"Ready 1 | Failed 0 | Review 1")
            assert b"More pages available" in rendered and b"Invalid snapshot" not in rendered, rendered
            bad = subprocess.run([*pipe, '{"unknown":"row"}'], env=env, capture_output=True, timeout=12)
            assert bad.returncode == 0, bad
            retained = screen_until(b"Invalid snapshot. Latest valid view retained.")
            assert b"Ready 1 | Failed 0 | Review 1" in retained, retained
        finally:
            try:
                subprocess.run([executable, "kill-session", session], env=env, capture_output=True, timeout=4)
            except subprocess.TimeoutExpired:
                pass
            if client.poll() is None:
                client.terminate()
            try:
                client.wait(timeout=4)
            except subprocess.TimeoutExpired:
                client.kill()
                client.wait(timeout=4)
            stop.set()
            drain_thread.join(timeout=1)
            os.close(master)
    print("Native Zellij 0.46.1 rendered a saved Giky media queue, accepted one CLI pipe and rejected invalid input.")


if __name__ == "__main__":
    run_test(sys.argv[1], Path(sys.argv[2]).resolve())
