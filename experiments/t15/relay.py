"""Forward the real HARNS stdio server and discard one successful write acknowledgement."""

import json
import os
import subprocess
import sys
from pathlib import Path
from threading import Thread


def main() -> int:
    directory = Path(sys.argv[1])
    child = subprocess.Popen(sys.argv[2:], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert child.stdin is not None and child.stdout is not None
    upstream = child.stdin
    requests = {}

    def receive() -> None:
        try:
            for line in os.fdopen(os.dup(0), "rb"):
                message = json.loads(line)
                if "id" in message:
                    requests[message["id"]] = message
                upstream.write(line)
                upstream.flush()
        except (BrokenPipeError, OSError):
            pass
        finally:
            upstream.close()

    Thread(target=receive, daemon=True).start()
    try:
        for line in child.stdout:
            response = json.loads(line)
            request = requests.pop(response.get("id"), {})
            method = request.get("method")
            result = response.get("result", {})
            record = {"method": method, "pid": os.getpid()}
            if method == "tools/list":
                record["tools"] = [tool["name"] for tool in result.get("tools", [])]
            if method == "tools/call":
                params = request["params"]
                envelope = result.get("structuredContent") or {}
                data = envelope.get("data") or {}
                record.update(
                    name=params["name"],
                    arguments=params.get("arguments", {}),
                    ok=envelope.get("ok"),
                    error=(envelope.get("error") or {}).get("code"),
                    run_id=(data.get("view", {}).get("run", {})).get("run_id"),
                )
                if params["name"] == "get_workspace":
                    record["snapshot_ids"] = [
                        row["snapshot_id"] for row in data.get("snapshots", [])
                    ]
                if params["name"] == "start_weekday" and record["ok"] is True:
                    try:
                        (directory / "ack-discarded").touch(exist_ok=False)
                        record["discarded"] = True
                    except FileExistsError:
                        pass
            with (directory / "wire.jsonl").open("a") as stream:
                stream.write(json.dumps(record) + "\n")
            if record.get("discarded"):
                return 0
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
    finally:
        if child.poll() is None:
            child.terminate()
        child.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
