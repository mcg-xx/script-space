# Transport security proof of concept

`stream_demo.py` continuously sends the **same sample message** over UDP, DTLS,
TCP and TLS. For every message it shows the original text, the actual transmitted
bytes, and the text delivered to the receiving application.

The message includes `code=BLUE-42`. You can read that value directly in the UDP
and TCP wire output. With DTLS and TLS, the wire output contains encrypted
records, and the receiving application recovers the original message.

Requirements: Python 3.11+ and the OpenSSL command-line executable (1.1.1 or newer,
with DTLS support) on `PATH`. No Python packages are needed. Tested with Python
3.14.4 and OpenSSL 3.5.5 on Linux.

```bash
python3 stream_demo.py
```

| Stream | Local destination | Transport |
| --- | --- | --- |
| UDP | 127.0.0.1:5514 | Plain UDP |
| DTLS | 127.0.0.1:5515 | DTLS 1.2 over UDP |
| TCP | 127.0.0.1:5516 | Plain TCP |
| TLS | 127.0.0.1:5517 | TLS 1.2 or newer over TCP |

By default each stream sends one message roughly every second. Each message
appears as a labeled block in the same terminal:

```text
[UDP  127.0.0.1:5514] message #1
  SENT: stream seq=1 message=Meet me at 10:00; code=BLUE-42
  WIRE HEX (52 bytes): 73 74 72 65 61 6d ...
  WIRE ASCII: stream seq=1 message=Meet me at 10:00; code=BLUE-42.
  RECEIVED: stream seq=1 message=Meet me at 10:00; code=BLUE-42
  CHECK: plaintext on wire=YES; received matches sent=YES

[TLS  127.0.0.1:5517] SECURITY TLSv1.3; cipher=TLS_AES_256_GCM_SHA384; server certificate verified
[TLS  127.0.0.1:5517] message #1
  SENT: stream seq=1 message=Meet me at 10:00; code=BLUE-42
  WIRE HEX (74 bytes): 17 03 03 00 45 ...
  WIRE ASCII: ... encrypted bytes rendered as printable characters and dots ...
  RECEIVED: stream seq=1 message=Meet me at 10:00; code=BLUE-42
  CHECK: plaintext on wire=NO; received matches sent=YES
```

The example abbreviates hex and ciphertext ASCII; the script prints every byte.
Actual ciphertext changes between records and runs. A dot represents a
non-printable byte, including the final newline in the plaintext message.
Negotiated ciphers and record sizes can differ with the OpenSSL version.

`SENT` and `RECEIVED` are application views. `WIRE` is the client-to-server
transport payload: plaintext for UDP/TCP, TLS/DTLS records for the secure
streams. It excludes IP/TCP/UDP headers and hides handshake traffic. TCP chunks
are combined for each message; this is not a display of individual IP packets.
The plaintext check searches for the complete sent message in the observed
bytes. Absence of that text alone is not a cryptographic security proof; the
demo also uses real, certificate-verified TLS/DTLS and reports the negotiated
protocol and cipher.

Output order can vary. For a slower walkthrough with different ports:

```bash
python3 stream_demo.py --base-port 6000 --interval 2
```

Press **Ctrl+C** to stop. SIGTERM also stops the script. Normal cancellation closes
the listeners, stops the OpenSSL children, and removes the temporary certificate
and private key. A busy port causes an error and cleanup; no existing service is
stopped. Ports are held for the lifetime of the run, not permanently reserved in
the OS. Sender sockets also use automatically allocated source ports.

This is a localhost traffic demo: the listeners bind only to `127.0.0.1` and the
data stays on the same computer. It sends sample text, not formatted syslog.
For the secure streams the path is:

```text
OpenSSL client -> byte-forwarding listener on 5515/5517 -> OpenSSL server
   encrypts          observes encrypted bytes               decrypts
```

The forwarding listener copies actual bytes received from the socket; it does
not decrypt them or create simulated ciphertext. This works without packet
capture privileges. The two OpenSSL servers bind two additional automatically
selected local ports behind these listeners. Their startup confirms that they
own those ports. The four named listeners stay bound throughout the run.

Each client checks the generated server certificate and its loopback IP address.
The certificate is private to this run and does not change the machine's trust
store. This demonstrates server authentication, not mutual client authentication.
An uncatchable kill or machine crash cannot perform the normal cleanup.

TLS/DTLS protect message content; addresses, ports, timing and traffic sizes can
still be observed. TLS also provides integrity protection, but this demo does
not inject tampered traffic to demonstrate rejection. DTLS preserves UDP's
unreliable delivery behavior; it does not make application messages reliable or
ordered. See [TLS 1.3 security properties](https://www.rfc-editor.org/rfc/rfc8446.html#section-1)
and [DTLS 1.2](https://www.rfc-editor.org/rfc/rfc6347.html#section-2).

OpenSSL behavior is described in its [server documentation](https://docs.openssl.org/3.5/man1/openssl-s_server/)
and [client documentation](https://docs.openssl.org/3.5/man1/openssl-s_client/).

Run the integration checks (they briefly bind local ports):

```bash
python3 -m unittest -v test_stream_demo.py
```

The checks reconstruct wire bytes from the output, verify plaintext visibility
for UDP/TCP and encrypted record headers for TLS/DTLS, check successful receiver
recovery, and exercise port ownership, both stop signals, restart, and invalid
arguments. Windows/macOS and prolonged-load operation have not been tested.


Can be checked from another shell with these commands:

```bash
# TCP + UDP + DTLS + TLS stream

sudo tcpdump -i lo -nn -s 0 -l -X '(udp and (dst port 5514 or dst port 5515)) or (tcp and (dst port 5516 or dst port 5517))'

# To compare individual streams, run each command in a separate terminal:

# UDP — readable plaintext
sudo tcpdump -i lo -nn -s 0 -l -A 'udp dst port 5514'
# DTLS — encrypted application data
sudo tcpdump -i lo -nn -s 0 -l -X 'udp dst port 5515'
# TCP — readable plaintext
sudo tcpdump -i lo -nn -s 0 -l -A 'tcp dst port 5516'
# TLS — encrypted application data
sudo tcpdump -i lo -nn -s 0 -l -X 'tcp dst port 5517'
```