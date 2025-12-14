# Creates TCP/UDP sockets

import socket
import threading

UDP_PORT_START = 40000
TCP_PORT_START = 41000
NUM_PORTS = 20

def udp_sink(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", port))
    while True:
        sock.recvfrom(65535)

def tcp_sink(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", port))
    sock.listen()
    while True:
        conn, _ = sock.accept()
        with conn:
            while conn.recv(65535):
                pass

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

    print("Sink running")
    threading.Event().wait()

if __name__ == "__main__":
    main()
