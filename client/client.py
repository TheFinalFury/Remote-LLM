#!/usr/bin/env python3
import argparse
import json
import sys

import httpx


class RemoteLLMClient:
    def __init__(
        self,
        server_url: str,
        *,
        timeout: float,
        api_key: str | None = None,
    ) -> None:
        self.server_url = server_url.rstrip("/")
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key
        self._client = httpx.Client(timeout=timeout, headers=headers)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "RemoteLLMClient":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    @staticmethod
    def format_error(exc: httpx.HTTPError) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            try:
                detail = exc.response.json().get("detail")
            except (json.JSONDecodeError, AttributeError):
                detail = exc.response.text.strip() or None
            if detail:
                return f"{exc.response.status_code} {detail}"
        return str(exc)

    def check_health(self) -> dict:
        response = self._client.get(f"{self.server_url}/health")
        response.raise_for_status()
        return response.json()

    def check_ready(self) -> dict:
        response = self._client.get(f"{self.server_url}/health/ready")
        response.raise_for_status()
        return response.json()

    def send_message(self, message: str) -> str:
        response = self._client.post(f"{self.server_url}/chat", json={"message": message})
        response.raise_for_status()
        return response.json()["response"]

    def stream_message(self, message: str) -> str:
        parts: list[str] = []
        with self._client.stream(
            "POST",
            f"{self.server_url}/chat/stream",
            json={"message": message},
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                payload = line.removeprefix("data: ").strip()
                if payload == "[DONE]":
                    break
                data = json.loads(payload)
                if "error" in data:
                    raise RuntimeError(data["error"])
                chunk = data.get("content")
                if chunk:
                    parts.append(chunk)
                    print(chunk, end="", flush=True)
        print()
        return "".join(parts)


def interactive_mode(client: RemoteLLMClient, *, stream: bool) -> None:
    print(f"Connected to {client.server_url}. Type 'exit' or 'quit' to stop.\n")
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
            if stream:
                print("LLM: ", end="", flush=True)
                client.stream_message(message)
            else:
                reply = client.send_message(message)
                print(f"LLM: {reply}\n")
        except (httpx.HTTPError, RuntimeError) as exc:
            message = client.format_error(exc) if isinstance(exc, httpx.HTTPError) else str(exc)
            print(f"Error: {message}", file=sys.stderr)
            continue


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
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="Request timeout in seconds (default: 120)",
    )
    parser.add_argument(
        "--api-key",
        help="API key sent as X-API-Key header (optional)",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Use streaming endpoint for responses",
    )
    parser.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip server health check on startup",
    )
    args = parser.parse_args()

    with RemoteLLMClient(args.server, timeout=args.timeout, api_key=args.api_key) as client:
        if not args.skip_health_check:
            try:
                health = client.check_health()
                ready = client.check_ready()
            except httpx.HTTPError as exc:
                print(f"Server unavailable: {client.format_error(exc)}", file=sys.stderr)
                sys.exit(1)
            print(
                f"Server OK ({health['provider']}, backend {ready['backend']})",
                file=sys.stderr,
            )

        if args.message:
            try:
                if args.stream:
                    client.stream_message(args.message)
                else:
                    print(client.send_message(args.message))
            except (httpx.HTTPError, RuntimeError) as exc:
                message = client.format_error(exc) if isinstance(exc, httpx.HTTPError) else str(exc)
                print(f"Error: {message}", file=sys.stderr)
                sys.exit(1)
        else:
            interactive_mode(client, stream=args.stream)


if __name__ == "__main__":
    main()
