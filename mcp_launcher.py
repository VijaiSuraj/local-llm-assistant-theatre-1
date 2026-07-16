"""
Week 6: minimal MCP server process manager.
Spawns each server in config["mcp"]["servers"], tracks PIDs in a registry file,
so the orchestration layer's MCP client (built separately) has stable processes
to connect to over stdio. This does not implement the MCP protocol itself -
it only manages the server lifecycle; use an MCP client library in main.py's
tool-calling hook to actually talk to these servers.
"""
import argparse
import json
import subprocess
from pathlib import Path

import psutil


def load_config(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def load_registry(path: str) -> dict:
    if Path(path).exists():
        with open(path) as f:
            return json.load(f)
    return {}


def save_registry(path: str, registry: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(registry, f, indent=2)


def action_up(config: dict, registry_path: str) -> None:
    registry = load_registry(registry_path)
    for server in config["mcp"]["servers"]:
        name = server["name"]
        if name in registry and is_alive(registry[name]["pid"]):
            print(f"{name}: already running (pid {registry[name]['pid']})")
            continue
        try:
            proc = subprocess.Popen(
                [server["command"], *server.get("args", [])],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.PIPE,
            )
        except FileNotFoundError:
            print(f"{name}: command not found ({server['command']}) - install the MCP server binary first")
            continue
        registry[name] = {"pid": proc.pid, "command": server["command"]}
        print(f"{name}: started (pid {proc.pid})")
    save_registry(registry_path, registry)


def action_down(config: dict, registry_path: str) -> None:
    registry = load_registry(registry_path)
    for name, info in list(registry.items()):
        if is_alive(info["pid"]):
            psutil.Process(info["pid"]).terminate()
            print(f"{name}: stopped (pid {info['pid']})")
        del registry[name]
    save_registry(registry_path, registry)


def action_status(config: dict, registry_path: str) -> None:
    registry = load_registry(registry_path)
    if not registry:
        print("no MCP servers tracked - run 'make mcp-up' first")
        return
    for name, info in registry.items():
        state = "running" if is_alive(info["pid"]) else "stopped"
        print(f"{name}: {state} (pid {info['pid']})")


def is_alive(pid: int) -> bool:
    return psutil.pid_exists(pid)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--action", choices=["up", "down", "status"], required=True)
    args = parser.parse_args()

    config = load_config(args.config)
    registry_path = config["mcp"]["registry_path"]

    if args.action == "up":
        action_up(config, registry_path)
    elif args.action == "down":
        action_down(config, registry_path)
    else:
        action_status(config, registry_path)


if __name__ == "__main__":
    main()
