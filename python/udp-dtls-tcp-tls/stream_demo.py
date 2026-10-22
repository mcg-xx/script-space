#!/usr/bin/env python3
"""Compare plaintext and encrypted UDP/DTLS/TCP/TLS traffic on localhost."""

import argparse
import asyncio
from contextlib import ExitStack
import math
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile


HOST = "127.0.0.1"
PROTOCOLS = ("UDP", "DTLS", "TCP", "TLS")
PREFIX = b"stream "
TIMEOUT = 10


def payload(sequence):
    return f"stream seq={sequence} message=Meet me at 10:00; code=BLUE-42\n".encode()


def display(protocol, port, sequence, sent, wire, received):
    if received != sent:
        raise RuntimeError(f"{protocol} received data does not match the sent message")
    if not wire:
        raise RuntimeError(f"{protocol} did not observe any transmitted bytes")
    readable = "".join(chr(byte) if 32 <= byte <= 126 else "." for byte in wire)
    visible = "YES" if sent in wire else "NO"
    print(
        f"[{protocol:4} {HOST}:{port}] message #{sequence}\n"
        f"  SENT: {sent.decode().rstrip()}\n"
        f"  WIRE HEX ({len(wire)} bytes): {wire.hex(' ')}\n"
        f"  WIRE ASCII: {readable}\n"
        f"  RECEIVED: {received.decode().rstrip()}\n"
        f"  CHECK: plaintext on wire={visible}; received matches sent=YES",
        flush=True,
    )


async def plain_stream(protocol, listener, interval):
    loop = asyncio.get_running_loop()
    address = listener.getsockname()
    with ExitStack() as resources:
        sender = resources.enter_context(socket.socket(socket.AF_INET, listener.type))
        sender.setblocking(False)
        if protocol == "TCP":
            await asyncio.wait_for(loop.sock_connect(sender, address), TIMEOUT)
            receiver, _ = await asyncio.wait_for(loop.sock_accept(listener), TIMEOUT)
            resources.enter_context(receiver)
            receiver.setblocking(False)
        else:
            receiver = listener

        sequence = 0
        while True:
            sequence += 1
            data = payload(sequence)
            if protocol == "UDP":
                await loop.sock_sendto(sender, data, address)
                received, _ = await asyncio.wait_for(loop.sock_recvfrom(receiver, 4096), TIMEOUT)
            else:
                await asyncio.wait_for(loop.sock_sendall(sender, data), TIMEOUT)
                received = b""
                # TCP may split one line across multiple reads.
                while not received.endswith(b"\n"):
                    chunk = await asyncio.wait_for(loop.sock_recv(receiver, 4096), TIMEOUT)
                    if not chunk:
                        raise RuntimeError("TCP connection closed")
                    received += chunk
                    if len(received) > 4096:
                        raise RuntimeError("TCP message exceeds 4096 bytes")
            display(protocol, address[1], sequence, data, received, received)
            await asyncio.sleep(interval)


async def relay_stream(listener, backend, captured):
    """Forward raw bytes without having any TLS/DTLS keys or decrypting traffic."""
    loop = asyncio.get_running_loop()
    if listener.type == socket.SOCK_DGRAM:
        client_address = None
        while True:
            data, peer = await loop.sock_recvfrom(listener, 65535)
            if peer == backend:
                if client_address is not None:
                    await loop.sock_sendto(listener, data, client_address)
            else:
                if client_address is None:
                    client_address = peer
                if peer == client_address:
                    captured.extend(data)
                    await loop.sock_sendto(listener, data, backend)
    else:
        client, _ = await loop.sock_accept(listener)
        with client, socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            client.setblocking(False)
            server.setblocking(False)
            await loop.sock_connect(server, backend)

            async def forward(source, destination, record):
                while True:
                    data = await loop.sock_recv(source, 65536)
                    if not data:
                        return
                    if record:
                        captured.extend(data)
                    await loop.sock_sendall(destination, data)

            tasks = [asyncio.create_task(forward(client, server, True)),
                     asyncio.create_task(forward(server, client, False))]
            try:
                await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    if not task.cancelling():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)


def display_security(protocol, port, diagnostics):
    diagnostics.seek(0)
    lines = diagnostics.read().decode(errors="replace").splitlines()
    # shortcut: OpenSSL's brief text labels; revisit if its output format changes.
    details = dict(line.split(": ", 1) for line in lines if ": " in line)
    if details.get("Verification") != "OK":
        raise RuntimeError("OpenSSL did not report successful certificate verification")
    version, cipher = details.get("Protocol version"), details.get("Ciphersuite")
    if not version or not cipher:
        raise RuntimeError("OpenSSL did not report its negotiated protocol and cipher")
    print(f"[{protocol:4} {HOST}:{port}] SECURITY {version}; cipher={cipher}; "
          "server certificate verified", flush=True)


async def read_server_line(server, prefix):
    while True:
        line = await server.stdout.readline()
        if not line:
            raise RuntimeError("OpenSSL server closed its output")
        if line.startswith(prefix):
            return line


async def secure_stream(protocol, reservation, interval, openssl, cert, key):
    port = reservation.getsockname()[1]
    address = f"{HOST}:{port}"
    version = ["-dtls1_2"] if protocol == "DTLS" else ["-min_protocol", "TLSv1.2"]
    processes = []
    relay = None
    captured = bytearray()
    with tempfile.TemporaryFile() as diagnostics:
        async def start(*arguments):
            process = await asyncio.create_subprocess_exec(
                openssl, *arguments,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=diagnostics,
                start_new_session=(os.name == "posix"),
            )
            processes.append(process)
            return process

        try:
            # Keep the public port bound; OpenSSL owns a separate, private destination.
            with socket.socket(socket.AF_INET, reservation.type) as backend_reservation:
                backend_reservation.bind((HOST, 0))
                backend = backend_reservation.getsockname()
            server = await start(
                "s_server", *version, "-accept", f"{HOST}:{backend[1]}",
                "-cert", str(cert), "-key", str(key),
            )
            await asyncio.wait_for(read_server_line(server, b"ACCEPT"), TIMEOUT)
            relay = asyncio.create_task(relay_stream(reservation, backend, captured))
            client = await start(
                "s_client", *version, "-quiet", "-brief", "-verify_quiet", "-connect", address,
                "-servername", "localhost", "-CAfile", str(cert),
                "-verify_return_error", "-verify_ip", HOST,
            )
            sequence = 0
            while True:
                for process in processes:
                    if process.returncode is not None:
                        raise RuntimeError(f"OpenSSL exited with status {process.returncode}")
                if relay.done():
                    await relay
                    raise RuntimeError("The traffic relay closed")
                captured.clear()
                data = payload(sequence)
                client.stdin.write(data)
                await asyncio.wait_for(client.stdin.drain(), TIMEOUT)
                # s_server also prints handshake diagnostics; show only received demo data.
                received = await asyncio.wait_for(read_server_line(server, PREFIX), TIMEOUT)
                if sequence == 0:
                    # Warmup finishes the handshake before capturing application records.
                    if received != data:
                        raise RuntimeError("Encrypted connection warmup failed")
                    display_security(protocol, port, diagnostics)
                else:
                    display(protocol, port, sequence, data, bytes(captured), received)
                    await asyncio.sleep(interval)
                sequence += 1
        except (OSError, RuntimeError, asyncio.TimeoutError) as exc:
            diagnostics.seek(0)
            detail = diagnostics.read().decode(errors="replace").strip()
            reason = str(exc) or "timed out waiting for received data or server readiness"
            raise RuntimeError(f"{protocol} port {port}: {reason}\n{detail}") from exc
        finally:
            if relay is not None:
                if not relay.cancelling():
                    relay.cancel()
                await asyncio.gather(relay, return_exceptions=True)
            for process in reversed(processes):
                if process.returncode is None:
                    try:
                        process.terminate()
                    except ProcessLookupError:
                        pass
                try:
                    await asyncio.wait_for(process.wait(), 3)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                process.stdin.close()
                try:
                    await process.stdin.wait_closed()
                except (BrokenPipeError, ConnectionResetError):
                    pass


def create_certificate(openssl, directory):
    cert = Path(directory) / "cert.pem"
    key = Path(directory) / "key.pem"
    result = subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
         "-days", "1", "-subj", "/CN=localhost",
         "-addext", f"subjectAltName=DNS:localhost,IP:{HOST}",
         "-keyout", str(key), "-out", str(cert)],
        capture_output=True, text=True, timeout=TIMEOUT,
    )
    if result.returncode:
        raise RuntimeError(f"Could not create the temporary certificate: {result.stderr.strip()}")
    return cert, key


async def run(args, openssl):
    loop = asyncio.get_running_loop()
    main_task = asyncio.current_task()

    def interrupt(_signum, _frame):
        if not main_task.cancelling():
            main_task.cancel()
            loop.call_soon_threadsafe(lambda: None)  # Wake even during a long send interval.

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    with ExitStack() as resources:
        listeners = {}
        for offset, protocol in enumerate(PROTOCOLS):
            kind = socket.SOCK_DGRAM if protocol in ("UDP", "DTLS") else socket.SOCK_STREAM
            listener = resources.enter_context(socket.socket(socket.AF_INET, kind))
            if os.name == "nt":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            elif kind == socket.SOCK_STREAM:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            port = args.base_port + offset
            try:
                listener.bind((HOST, port))
                if kind == socket.SOCK_STREAM:
                    listener.listen(1)
            except OSError as exc:
                raise RuntimeError(f"Cannot reserve {protocol} port {port}: {exc}") from exc
            listener.setblocking(False)
            listeners[protocol] = listener

        directory = resources.enter_context(tempfile.TemporaryDirectory(prefix="stream-demo-"))
        cert, key = create_certificate(openssl, directory)
        print("Starting the transport security demo. Press Ctrl+C to stop.\n"
              "All four streams send the same sample message.\n"
              "WIRE = actual client-to-server transport payload, excluding IP/TCP/UDP headers.\n"
              "UDP/TCP: readable plaintext. TLS/DTLS: encrypted application records.\n"
              "RECEIVED = application data, after decryption for TLS/DTLS.\n"
              "Non-printable wire bytes appear as dots in ASCII; HEX shows every byte.", flush=True)
        for protocol, listener in listeners.items():
            transport = "UDP" if protocol in ("UDP", "DTLS") else "TCP"
            print(f"  {protocol:4} {HOST}:{listener.getsockname()[1]} ({transport})", flush=True)

        tasks = [asyncio.create_task(
            secure_stream(protocol, listener, args.interval, openssl, cert, key)
            if protocol in ("DTLS", "TLS") else plain_stream(protocol, listener, args.interval)
        ) for protocol, listener in listeners.items()]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                # A second cancellation would interrupt an OpenSSL child's cleanup.
                if not task.cancelling():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-port", type=int, default=5514,
                        help="first of four consecutive destination ports (default: 5514)")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="seconds between messages per stream (default: 1)")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11 or newer is required")
    if not 1024 <= args.base_port <= 65532:
        parser.error("--base-port must be between 1024 and 65532")
    if not math.isfinite(args.interval) or args.interval <= 0:
        parser.error("--interval must be a finite number greater than zero")
    openssl = shutil.which("openssl")
    if not openssl:
        parser.error("OpenSSL is required. Install its command-line tools and put openssl on PATH.")

    try:
        asyncio.run(run(args, openssl))
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("\nStopped; listeners and OpenSSL processes closed.")
    except (OSError, RuntimeError, asyncio.TimeoutError, subprocess.SubprocessError) as exc:
        print(f"Error: {str(exc) or 'stream timed out'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
