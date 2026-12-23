#!/usr/bin/env python3
"""Tkinter desktop interface for the network diagnostics toolkit."""

import math
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText


class NetworkDiagnosticsApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Network Diagnostics Toolkit")
        self.root.geometry("760x540")
        self.root.minsize(620, 440)

        self.host = tk.StringVar()
        self.port = tk.StringVar(value="443")
        self.timeout = tk.StringVar(value="3")
        self.status = tk.StringVar(value="Ready")
        self.results: queue.Queue[tuple[str, int]] = queue.Queue()
        self.action_buttons: list[ttk.Button] = []

        self._build_widgets()
        self.root.after(100, self._poll_results)

    def _build_widgets(self) -> None:
        container = ttk.Frame(self.root, padding=20)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            container,
            text="Network Diagnostics",
            font=("TkDefaultFont", 20, "bold"),
        ).pack(anchor=tk.W)
        ttk.Label(
            container,
            text="Check DNS resolution, TCP connectivity, and your local routes.",
        ).pack(anchor=tk.W, pady=(4, 16))

        fields = ttk.Frame(container)
        fields.pack(fill=tk.X)
        fields.columnconfigure(0, weight=1)
        fields.columnconfigure(1, weight=1)
        fields.columnconfigure(2, weight=1)

        ttk.Label(fields, text="Hostname or IP address").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 12)
        )
        ttk.Label(fields, text="TCP port").grid(
            row=0, column=1, sticky=tk.W, padx=(0, 12)
        )
        ttk.Label(fields, text="Timeout (seconds)").grid(
            row=0, column=2, sticky=tk.W
        )

        ttk.Entry(fields, textvariable=self.host).grid(
            row=1, column=0, sticky=tk.EW, padx=(0, 12), pady=(5, 14)
        )
        ttk.Entry(fields, textvariable=self.port, width=10).grid(
            row=1, column=1, sticky=tk.EW, padx=(0, 12), pady=(5, 14)
        )
        ttk.Entry(fields, textvariable=self.timeout, width=10).grid(
            row=1, column=2, sticky=tk.EW, pady=(5, 14)
        )

        actions = ttk.Frame(container)
        actions.pack(fill=tk.X, pady=(0, 14))
        for label, action in (
            ("Check DNS", "dns"),
            ("Test TCP Port", "port"),
            ("Diagnose", "diagnose"),
            ("Show Routes", "route"),
        ):
            button = ttk.Button(
                actions,
                text=label,
                command=lambda selected=action: self._start_action(selected),
            )
            button.pack(side=tk.LEFT, padx=(0, 8))
            self.action_buttons.append(button)

        ttk.Label(container, text="Results").pack(anchor=tk.W, pady=(0, 5))
        self.output = ScrolledText(container, height=14, wrap=tk.WORD, state=tk.DISABLED)
        self.output.pack(fill=tk.BOTH, expand=True)
        self.output.tag_configure("success", foreground="#16733b")
        self.output.tag_configure("error", foreground="#b42318")

        footer = ttk.Frame(container)
        footer.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(footer, textvariable=self.status).pack(side=tk.LEFT)
        ttk.Button(footer, text="Clear results", command=self._clear_results).pack(
            side=tk.RIGHT
        )

    def _start_action(self, action: str) -> None:
        arguments = self._arguments_for(action)
        if arguments is None:
            return

        for button in self.action_buttons:
            button.configure(state=tk.DISABLED)
        self.status.set("Running check...")
        threading.Thread(
            target=self._run_check,
            args=(arguments,),
            daemon=True,
        ).start()

    def _arguments_for(self, action: str) -> list[str] | None:
        arguments = [sys.executable, str(Path(__file__).with_name("netdiag.py"))]
        if action == "route":
            return [*arguments, "route"]

        host = self.host.get().strip()
        if not host:
            messagebox.showerror("Hostname required", "Enter a hostname or IP address.")
            return None

        if action == "dns":
            return [*arguments, "dns", host]

        try:
            port = int(self.port.get())
        except ValueError:
            messagebox.showerror("Invalid port", "Enter a port from 1 to 65535.")
            return None
        if not 1 <= port <= 65535:
            messagebox.showerror("Invalid port", "Enter a port from 1 to 65535.")
            return None

        try:
            timeout = float(self.timeout.get())
        except ValueError:
            messagebox.showerror("Invalid timeout", "Enter a positive timeout in seconds.")
            return None
        if not math.isfinite(timeout) or timeout <= 0:
            messagebox.showerror("Invalid timeout", "Enter a positive timeout in seconds.")
            return None

        if action == "port":
            return [
                *arguments,
                "port",
                host,
                str(port),
                "--timeout",
                str(timeout),
            ]
        return [
            *arguments,
            "diagnose",
            host,
            "--port",
            str(port),
            "--timeout",
            str(timeout),
        ]

    def _run_check(self, arguments: list[str]) -> None:
        timeout = 15.0
        if "--timeout" in arguments:
            timeout = float(arguments[arguments.index("--timeout") + 1]) + 5.0
        try:
            result = subprocess.run(
                arguments,
                cwd=Path(__file__).resolve().parent,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self.results.put((f"Check timed out after {timeout:g} seconds.", 2))
        except OSError as exc:
            self.results.put((f"Could not start the diagnostics command: {exc}", 2))
        else:
            output = result.stdout
            if result.stderr:
                output += ("\n" if output and not output.endswith("\n") else "")
                output += result.stderr
            self.results.put((output or "Check completed with no output.", result.returncode))

    def _poll_results(self) -> None:
        try:
            while True:
                output, return_code = self.results.get_nowait()
                self._append_result(output, return_code)
                self.status.set("Check complete" if return_code == 0 else "Check failed")
                for button in self.action_buttons:
                    button.configure(state=tk.NORMAL)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_results)

    def _append_result(self, output: str, return_code: int) -> None:
        self.output.configure(state=tk.NORMAL)
        self.output.insert(
            tk.END,
            output + ("" if output.endswith("\n") else "\n"),
            "success" if return_code == 0 else "error",
        )
        self.output.see(tk.END)
        self.output.configure(state=tk.DISABLED)

    def _clear_results(self) -> None:
        self.output.configure(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.configure(state=tk.DISABLED)
        self.status.set("Ready")


def main() -> None:
    root = tk.Tk()
    NetworkDiagnosticsApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
