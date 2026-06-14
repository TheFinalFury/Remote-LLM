#!/usr/bin/env python3
import argparse
import sys

import httpx


def send_message(server_url: str, message: str) -> str:
    url = server_url.rstrip("/") + "/chat"
    with httpx.Client(timeout=120.0) as client:
        response = client.post(url, json={"message": message})
        response.raise_for_status()
        return response.json()["response"]


def interactive_mode(server_url: str) -> None:
    print(f"Connected to {server_url}. Type 'exit' or 'quit' to stop.\n")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not message:
            continue
        if message.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break

        try:
            reply = send_message(server_url, message)
        except httpx.HTTPError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            continue

        print(f"LLM: {reply}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Remote LLM client")
    parser.add_argument(
        "-s",
        "--server",
        default="http://localhost:8000",
        help="Server URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "-m",
        "--message",
        help="Single message to send (omit for interactive mode)",
    )
    args = parser.parse_args()

    if args.message:
        try:
            reply = send_message(args.server, args.message)
        except httpx.HTTPError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        print(reply)
    else:
        interactive_mode(args.server)


if __name__ == "__main__":
    main()
