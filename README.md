# -Network-Troubleshooting-Toolkit

A Python toolkit for diagnosing network connectivity issues. It includes a desktop UI and a command-line interface for DNS, TCP port, and route-table checks.

## Desktop UI

Run from the repository directory:

```sh
python netdiag_gui.py
```

The window provides DNS lookup, TCP port testing, combined diagnosis, and route-table actions. It uses Python's built-in Tkinter library and runs checks without blocking the interface.

## Command-line usage

```sh
python netdiag.py diagnose example.com
python netdiag.py dns example.com
python netdiag.py port example.com 443 --timeout 5
python netdiag.py route
```

The `diagnose` command checks DNS and, when resolution succeeds, tests TCP port 443 by default. Use `--port` to select another port. The route-table command uses the operating system's available route utility.
