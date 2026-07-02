# Creates TCP/UDP sockets and logs received data

import socket
import threading

UDP_PORT_START = 40000
TCP_PORT_START = 41000
UDP_BIND_ADDRESS = "127.0.0.1"
TCP_BIND_ADDRESS = "127.0.0.1"
NUM_PORTS = 20


def udp_sink(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((UDP_BIND_ADDRESS, port))

    while True:
        data, (src_ip, src_port) = sock.recvfrom(65535)
        message = data.decode("utf-8", errors="replace")
        print(
            f"[UDP {port}] {src_ip}:{src_port} -> {message!r}",
            flush=True,
        )


def tcp_sink(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((TCP_BIND_ADDRESS, port))
    sock.listen()

    while True:
        conn, (src_ip, src_port) = sock.accept()
        with conn:
            while True:
                data = conn.recv(65535)
                if not data:
                    break

                message = data.decode("utf-8", errors="replace")
                print(
                    f"[TCP {port}] {src_ip}:{src_port} -> {message!r}",
                    flush=True,
                )


def main():
    for i in range(NUM_PORTS):
        threading.Thread(
            target=udp_sink,
            args=(UDP_PORT_START + i,),
            daemon=True,
        ).start()

        threading.Thread(
            target=tcp_sink,
            args=(TCP_PORT_START + i,),
            daemon=True,
        ).start()

    # UDP output
    print(f"Bind address '{UDP_BIND_ADDRESS}' - UDP Ports: {UDP_PORT_START}-{UDP_PORT_START + NUM_PORTS - 1}")
    
    # TCP output
    print(f"Bind address '{TCP_BIND_ADDRESS}' - TCP Ports: {TCP_PORT_START}-{TCP_PORT_START + NUM_PORTS - 1}")

    threading.Event().wait()


if __name__ == "__main__":
    main()