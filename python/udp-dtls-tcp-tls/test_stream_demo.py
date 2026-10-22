"""Bounded integration checks using loopback sockets and the installed OpenSSL."""

from contextlib import contextmanager, ExitStack
from pathlib import Path
import os
import queue
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import unittest


SCRIPT = Path(__file__).with_name("stream_demo.py")
PROTOCOLS = ("UDP", "DTLS", "TCP", "TLS")


@contextmanager
def reserve_ports(base_port):
    with ExitStack() as stack:
        listeners = []
        for offset, protocol in enumerate(PROTOCOLS):
            kind = socket.SOCK_DGRAM if protocol in ("UDP", "DTLS") else socket.SOCK_STREAM
            listener = stack.enter_context(socket.socket(socket.AF_INET, kind))
            if kind == socket.SOCK_STREAM:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", base_port + offset))
            if kind == socket.SOCK_STREAM:
                listener.listen(1)
            listeners.append(listener)
        yield listeners


def free_port_block():
    for _ in range(100):
        base_port = random.randrange(20000, 60000)
        try:
            with reserve_ports(base_port):
                return base_port
        except OSError:
            pass
    raise RuntimeError("Could not find four free loopback ports")


@contextmanager
def running_demo(base_port):
    process = subprocess.Popen(
        [sys.executable, str(SCRIPT), "--base-port", str(base_port), "--interval", "0.05"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        start_new_session=(os.name == "posix"),
    )
    lines = []
    received = queue.Queue()

    def read_output():
        for line in process.stdout:
            lines.append(line)
            received.put(line)
        received.put(None)

    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    try:
        yield process, received, lines
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        reader.join(timeout=3)
        process.stdout.close()


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL executable is required")
class StreamDemoTests(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "POSIX signal shutdown checks")
    def test_streams_reserve_ports_and_release_them_on_signals(self):
        base_port = free_port_block()
        for stop_signal in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=stop_signal):
                with running_demo(base_port) as (process, received, lines):
                    messages = {protocol: {} for protocol in PROTOCOLS}
                    block = []
                    deadline = time.monotonic() + 20
                    while any(len(values) < 2 for values in messages.values()):
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            self.fail("Not all streams received two messages:\n" + "".join(lines))
                        try:
                            line = received.get(timeout=remaining)
                        except queue.Empty:
                            self.fail("Timed out waiting for streams:\n" + "".join(lines))
                        if line is None:
                            self.fail("Demo exited before receiving all streams:\n" + "".join(lines))
                        if line.startswith("[") and "] message #" in line:
                            self.assertFalse(block, "Message blocks must not interleave")
                            block = [line]
                        elif block:
                            block.append(line)
                        if len(block) != 6:
                            continue
                        match = re.fullmatch(
                            r"\[(UDP|DTLS|TCP|TLS)\s+127\.0\.0\.1:(\d+)\] message #(\d+)\n"
                            r"  SENT: (.*)\n"
                            r"  WIRE HEX \((\d+) bytes\): ([0-9a-f ]+)\n"
                            r"  WIRE ASCII: (.*)\n"
                            r"  RECEIVED: (.*)\n"
                            r"  CHECK: plaintext on wire=(YES|NO); received matches sent=YES\n",
                            "".join(block),
                        )
                        self.assertIsNotNone(match, "Unexpected message output:\n" + "".join(block))
                        protocol, port, sequence, sent, size, hex_data, ascii_data, received_text, visible = match.groups()
                        block = []
                        sequence = int(sequence)
                        self.assertEqual(int(port), base_port + PROTOCOLS.index(protocol))
                        self.assertEqual(sent, f"stream seq={sequence} message=Meet me at 10:00; code=BLUE-42")
                        self.assertEqual(received_text, sent)
                        wire = bytes.fromhex(hex_data)
                        self.assertEqual(len(wire), int(size))
                        self.assertEqual(ascii_data, "".join(chr(byte) if 32 <= byte <= 126 else "." for byte in wire))
                        plaintext = (sent + "\n").encode()
                        if protocol in ("UDP", "TCP"):
                            self.assertEqual(wire, plaintext)
                            self.assertEqual(visible, "YES")
                        else:
                            self.assertGreater(len(wire), len(plaintext))
                            self.assertNotIn(plaintext, wire)
                            self.assertNotIn(b"code=BLUE-42", wire)
                            self.assertEqual(visible, "NO")
                            self.assertEqual(wire[:3], bytes.fromhex("17 fe fd" if protocol == "DTLS" else "17 03 03"))
                        messages[protocol][sequence] = wire

                    for protocol in ("DTLS", "TLS"):
                        self.assertEqual(len(set(messages[protocol].values())), len(messages[protocol]))
                        security = re.findall(
                            rf"\[{protocol}\s+127\.0\.0\.1:{base_port + PROTOCOLS.index(protocol)}\] "
                            r"SECURITY ([^;]+); cipher=([^;]+); server certificate verified\n",
                            "".join(lines),
                        )
                        self.assertEqual(len(security), 1, f"Missing or repeated {protocol} negotiation")
                        version, cipher = security[0]
                        self.assertIn(version, ("DTLSv1.2",) if protocol == "DTLS" else ("TLSv1.2", "TLSv1.3"))
                        self.assertNotIn("NULL", cipher.upper())

                    for offset, protocol in enumerate(PROTOCOLS):
                        kind = socket.SOCK_DGRAM if protocol in ("UDP", "DTLS") else socket.SOCK_STREAM
                        with socket.socket(socket.AF_INET, kind) as contender:
                            if kind == socket.SOCK_STREAM:
                                contender.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                            with self.assertRaises(OSError, msg=f"{protocol} port is not reserved"):
                                contender.bind(("127.0.0.1", base_port + offset))

                    if stop_signal == signal.SIGINT:
                        os.killpg(process.pid, stop_signal)
                    else:
                        process.send_signal(stop_signal)
                    self.assertEqual(process.wait(timeout=12), 0)
                self.assertIn("Stopped;", "".join(lines))
                with reserve_ports(base_port):
                    pass

    def test_occupied_port_fails_and_releases_earlier_reservations(self):
        base_port = free_port_block()
        with reserve_ports(base_port) as listeners:
            for listener in listeners[:-1]:
                listener.close()
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--base-port", str(base_port)],
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"Cannot reserve TLS port {base_port + 3}", result.stderr)
            listeners[-1].close()
            with reserve_ports(base_port):
                pass

    def test_rejects_invalid_ports_and_intervals(self):
        for option, value in (("--base-port", "1023"), ("--base-port", "65533"),
                              ("--interval", "0"), ("--interval", "-1"),
                              ("--interval", "nan"), ("--interval", "inf")):
            with self.subTest(option=option, value=value):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), option, value],
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"error: {option}", result.stderr)


if __name__ == "__main__":
    unittest.main()
