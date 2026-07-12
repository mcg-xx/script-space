#!/usr/bin/env python3

import argparse
import socket
import threading
import sys

shutdown_event = threading.Event()

#############
def parse_args():
    parser = argparse.ArgumentParser(
        description="Reserve a range of TCP and UDP ports."
    )

    parser.add_argument(
        "--udp-start",
        type=int,
        default=40000,
        help="First UDP port (default: 40000)",
    )

    parser.add_argument(
        "--tcp-start",
        type=int,
        default=41000,
        help="First TCP port (default: 41000)",
    )

    parser.add_argument(
        "--count",
        type=int,
        default=20,
        help="Number of ports to reserve (default: 20)",
    )

    parser.add_argument(
        "--udp-bind",
        default="127.0.0.1",
        help="UDP bind address (default: 127.0.0.1)",
    )

    parser.add_argument(
        "--tcp-bind",
        default="127.0.0.1",
        help="TCP bind address (default: 127.0.0.1)",
    )

    return parser.parse_args()
#############

#############
def udp_sink(bind_address: str, port: int):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((bind_address, port))

            print(f"[UDP {port}] Listening on {bind_address}:{port}")

            while not shutdown_event.is_set():
                try:
                    data, (src_ip, src_port) = sock.recvfrom(65535)

                    print(
                        f"[UDP {port}] "
                        f"{src_ip}:{src_port} -> {format_payload(data)}",
                        flush=True,
                    )

                except OSError:
                    break

    except OSError as e:
        print(f"[UDP {port}] Failed to bind: {e}", file=sys.stderr)
#############

#############
def tcp_client(conn: socket.socket, addr, port: int):
    src_ip, src_port = addr

    with conn:
        while True:
            try:
                data = conn.recv(65535)

                if not data:
                    break

                print(
                    f"[TCP {port}] "
                    f"{src_ip}:{src_port} -> {format_payload(data)}",
                    flush=True,
                )

            except (ConnectionResetError, OSError):
                break
#############

#############
def tcp_sink(bind_address: str, port: int):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((bind_address, port))
            sock.listen()

            print(f"[TCP {port}] Listening on {bind_address}:{port}")

            while not shutdown_event.is_set():
                try:
                    conn, addr = sock.accept()

                    threading.Thread(
                        target=tcp_client,
                        args=(conn, addr, port),
                        daemon=True,
                    ).start()

                except OSError:
                    break

    except OSError as e:
        print(f"[TCP {port}] Failed to bind: {e}", file=sys.stderr)
#############

#############
def format_payload(data: bytes) -> str:
    return repr(data.decode("utf-8", errors="replace"))
#############

#############
def main():
    args = parse_args()

    for i in range(args.count):
        threading.Thread(
            target=udp_sink,
            args=(args.udp_bind, args.udp_start + i),
            daemon=True,
        ).start()

        threading.Thread(
            target=tcp_sink,
            args=(args.tcp_bind, args.tcp_start + i),
            daemon=True,
        ).start()

    print()
    print("Port reservation active")
    print("-----------------------")
    print(
        f"UDP : {args.udp_bind}:{args.udp_start}"
        f"-{args.udp_start + args.count - 1}"
    )
    print(
        f"TCP : {args.tcp_bind}:{args.tcp_start}"
        f"-{args.tcp_start + args.count - 1}"
    )
    print()
    print("Press Ctrl+C to terminate.")
    print()

    try:
        shutdown_event.wait()

    except KeyboardInterrupt:
        print("\nStopping...")
        shutdown_event.set()
#############

if __name__ == "__main__":
    main()