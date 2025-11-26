# cspell:disable
#!/usr/bin/env python3
"""
socfaker-streamer: threaded streamer for socfaker-generated logs.

Features:
- one thread per category
- supports UDP and TCP
- CLI + config file (YAML)
- batch mode or continuous streaming
"""

import argparse
import json
import logging
import socket
import threading
import time
import signal
from typing import Any, Dict, List

try:
    import yaml
except ImportError:
    yaml = None

try:
    from socfaker import SocFaker
except ImportError as imp_error:
    print(f"ERROR: {imp_error}\n")
    exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("socfaker-streamer")

SHUTDOWN = threading.Event()


def send_udp_messages(messages: List[str], host: str, port: int):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for m in messages:
            sock.sendto(m.encode() if isinstance(m, str) else m, (host, port))
    finally:
        sock.close()


def send_tcp_messages(messages: List[str], host: str, port: int, delim="\n"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.settimeout(5)
        sock.connect((host, port))
        for m in messages:
            data = m if isinstance(m, str) else str(m)
            sock.sendall((data + delim).encode())
    finally:
        try:
            sock.shutdown(socket.SHUT_WR)
        except Exception:
            pass
        sock.close()


class StreamerThread(threading.Thread):
    def __init__(self, name: str, generator_func, host: str, port: int, protocol: str = "udp", rate: float = 1.0, batch: int = 0, json_output: bool = False):
        super().__init__(daemon=False)
        self.name = name
        self.generator_func = generator_func
        self.host = host
        self.port = port
        self.protocol = protocol.lower()
        self.rate = rate
        self.batch = batch
        self.json_output = json_output

    def run(self):
        logger.info("thread %s starting -> %s://%s:%s (rate=%s batch=%s)", self.name, self.protocol, self.host, self.port, self.rate, self.batch)
        sc = SocFaker()
        sent = 0
        try:
            while not SHUTDOWN.is_set():
                # If batch is set and we've already sent batch messages, break
                if self.batch > 0 and sent >= self.batch:
                    break

                # generate one or more entries per loop; use generator_func to create a list
                try:
                    entries = self.generator_func(sc, count=1)
                except TypeError:
                    # fallback if function wants count differently
                    entries = self.generator_func(sc)

                # entries may be list-like; normalize
                if not isinstance(entries, (list, tuple)):
                    entries = [entries]

                # format messages
                messages = []
                for e in entries:
                    if self.json_output and isinstance(e, dict):
                        messages.append(json.dumps(e))
                    else:
                        messages.append(str(e))

                # send
                try:
                    if self.protocol == "udp":
                        send_udp_messages(messages, self.host, self.port)
                    elif self.protocol == "tcp":
                        send_tcp_messages(messages, self.host, self.port)
                    else:
                        logger.error("unknown protocol %s for thread %s", self.protocol, self.name)
                except Exception as exc:
                    logger.exception("error sending messages for %s: %s", self.name, exc)

                sent += len(messages)

                # sleep according to rate (messages per second)
                if self.rate > 0:
                    time.sleep(1.0 / self.rate)
                else:
                    # when rate==0, yield briefly
                    time.sleep(0.01)

        except Exception:
            logger.exception("unhandled error in thread %s", self.name)
        finally:
            logger.info("thread %s exiting (sent=%d)", self.name, sent)


def generate_syslog(sc: SocFaker, count=1, log_type="clean"):
    return sc.logs.syslog(count=count, type=log_type)


def generate_windows_eventlog(sc: SocFaker, count=1):
    return sc.logs.windows.eventlog(count=count)


def generate_sysmon(sc: SocFaker, count=1):
    return sc.logs.windows.sysmon(count=count)


DEFAULT_CONFIG = {
    "host": "127.0.0.1",
    "categories": {
        "syslog_clean": {"protocol": "udp", "port": 5140, "rate": 10, "batch": 0, "json": False},
        "syslog_ransom": {"protocol": "udp", "port": 5141, "rate": 2, "batch": 0, "json": False},
        "win_eventlog": {"protocol": "tcp", "port": 5150, "rate": 5, "batch": 0, "json": True},
        "sysmon": {"protocol": "tcp", "port": 5151, "rate": 5, "batch": 0, "json": True},
    }
}

GENERATOR_MAP = {
    "syslog_clean": lambda sc, count=1: generate_syslog(sc, count=count, log_type="clean"),
    "syslog_ransom": lambda sc, count=1: generate_syslog(sc, count=count, log_type="ransomware"),
    "win_eventlog": generate_windows_eventlog,
    "sysmon": generate_sysmon,
}

def load_config(path: str) -> Dict[str, Any]:
    if not yaml:
        raise RuntimeError("PyYAML is required to load config files. Install with `pip install pyyaml`.")

    with open(path, "r") as f:
        data = yaml.safe_load(f)

    import copy
    cfg = copy.deepcopy(DEFAULT_CONFIG)

    # merge top-level (except categories)
    for k, v in data.items():
        if k != "categories":
            cfg[k] = v

    if "categories" in data:
        cfg["categories"] = copy.deepcopy(data["categories"])

    return cfg



def build_threads_from_config(cfg: Dict[str, Any]):
    host = cfg.get("host", "127.0.0.1")
    threads = []
    for name, cat in cfg.get("categories", {}).items():
        if name not in GENERATOR_MAP:
            logger.warning("Unknown category %s in config; skipping", name)
            continue
        proto = cat.get("protocol", "udp")
        port = int(cat.get("port"))
        rate = float(cat.get("rate", 1))
        batch = int(cat.get("batch", 0))
        json_output = bool(cat.get("json", False))

        t = StreamerThread(
            name=name,
            generator_func=GENERATOR_MAP[name],
            host=host,
            port=port,
            protocol=proto,
            rate=rate,
            batch=batch,
            json_output=json_output,
        )
        threads.append(t)
    return threads


def signal_handler(signum, frame):
    logger.info("received signal %s, shutting down...", signum)
    SHUTDOWN.set()


def main(argv=None):
    parser = argparse.ArgumentParser(description="socfaker threaded streamer")
    parser.add_argument("--config", "-c", help="YAML config file (overrides defaults)")
    parser.add_argument("--host", help="override host to send to (default from config)")
    parser.add_argument("--one-shot", action="store_true", help="generate one batch and exit")
    parser.add_argument("--batch-size", type=int, default=0, help="if >0, override category batch size")
    parser.add_argument("--no-daemon", action="store_true", help="run in foreground (useful for docker) -- default is foreground")

    args = parser.parse_args(argv)

    cfg = DEFAULT_CONFIG.copy()
    if args.config:
        cfg = load_config(args.config)
    if args.host:
        cfg["host"] = args.host
    # override batch size for all categories if provided
    if args.batch_size > 0:
        for k in cfg["categories"]:
            cfg["categories"][k]["batch"] = args.batch_size

    threads = build_threads_from_config(cfg)

    # register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # start all threads
    for t in threads:
        t.start()

    # if one-shot, wait for all threads to finish (they will exit when batch is sent)
    try:
        if args.one_shot or any(t.batch > 0 for t in threads):
            for t in threads:
                t.join()
        else:
            # run until shutdown
            while not SHUTDOWN.is_set():
                time.sleep(0.5)

    except KeyboardInterrupt:
        SHUTDOWN.set()
    finally:
        logger.info("waiting for threads to finish")
        for t in threads:
            t.join(timeout=2)
        logger.info("exiting")


if __name__ == "__main__":
    main()