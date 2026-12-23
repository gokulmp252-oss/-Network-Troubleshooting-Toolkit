#!/usr/bin/env python3
"""Small, dependency-free network diagnostics CLI."""

import argparse
import platform
import shutil
import socket
import subprocess
import sys
from typing import Sequence


def positive_timeout(value: str) -> float:
    try:
        timeout = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a positive number") from exc
    if timeout <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive number")
    return timeout


def valid_port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("port must be an integer from 1 to 65535") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be an integer from 1 to 65535")
    return port


def resolve_host(host: str) -> list[str]:
    results = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return sorted({result[4][0] for result in results})


def check_dns(host: str) -> bool:
    print(f"DNS lookup: {host}")
    try:
        addresses = resolve_host(host)
    except socket.gaierror as exc:
        print(f"  FAIL: {exc}")
        return False
    if not addresses:
        print("  FAIL: no addresses returned")
        return False
    for address in addresses:
        print(f"  OK: {address}")
    return True


def check_port(host: str, port: int, timeout: float) -> bool:
    print(f"TCP connection: {host}:{port} (timeout {timeout:g}s)")
    try:
        with socket.create_connection((host, port), timeout=timeout):
            print("  OK: connection established")
            return True
    except (OSError, TimeoutError) as exc:
        print(f"  FAIL: {exc}")
        return False


def route_command() -> Sequence[str]:
    if sys.platform == "win32":
        return ("route", "print")
    if platform.system() == "Darwin":
        return ("netstat", "-rn")
    return ("ip", "route")


def show_routes() -> int:
    command = route_command()
    executable = shutil.which(command[0])
    if executable is None:
        print(f"Route-table command not found: {command[0]}", file=sys.stderr)
        return 2
    try:
        result = subprocess.run(
            (executable, *command[1:]),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"Could not read the route table: {exc}", file=sys.stderr)
        return 2
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode != 0:
        detail = result.stderr.strip() or f"command exited with status {result.returncode}"
        print(f"Could not read the route table: {detail}", file=sys.stderr)
        return result.returncode or 2
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check DNS, TCP connectivity, and the local route table."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    dns_parser = commands.add_parser("dns", help="resolve a hostname")
    dns_parser.add_argument("host")

    port_parser = commands.add_parser("port", help="test a TCP port")
    port_parser.add_argument("host")
    port_parser.add_argument("port", type=valid_port)
    port_parser.add_argument("--timeout", type=positive_timeout, default=3.0)

    diagnose_parser = commands.add_parser(
        "diagnose", help="run DNS and TCP checks for a host"
    )
    diagnose_parser.add_argument("host")
    diagnose_parser.add_argument("--port", type=valid_port, default=443)
    diagnose_parser.add_argument("--timeout", type=positive_timeout, default=3.0)

    commands.add_parser("route", help="show the local route table")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "dns":
        return 0 if check_dns(args.host) else 1
    if args.command == "port":
        return 0 if check_port(args.host, args.port, args.timeout) else 1
    if args.command == "diagnose":
        dns_ok = check_dns(args.host)
        tcp_ok = check_port(args.host, args.port, args.timeout) if dns_ok else False
        if not dns_ok:
            print("TCP connection: skipped because DNS resolution failed")
        return 0 if dns_ok and tcp_ok else 1
    return show_routes()


if __name__ == "__main__":
    raise SystemExit(main())
