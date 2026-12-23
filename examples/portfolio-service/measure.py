"""Run from the source folder with Python 3.10+ after mvn clean verify."""
import http.client
import json
import math
import os
import pathlib
import platform
import re
import subprocess
import time
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

TARGET = pathlib.Path("target")
WARMUP, COUNT = 20, 100
INPUTS = {"rank": {"k": 60}, "stock": {"order": "BA"}, "device": {"order": "321"}, "stream": None}


def tests():
    passed, runtime = [], set()
    for report in sorted((TARGET / "surefire-reports").glob("TEST-io.github.onebyte.portfolio.*.xml")):
        suite = ET.parse(report).getroot()
        runtime.add(suite.find("./properties/property[@name='java.version']").get("value"))
        for case in suite.findall("testcase"):
            if any(case.find(tag) is not None for tag in ("skipped", "error", "failure")):
                raise ValueError("Requires a clean successful test run")
            passed.append(case.get("classname").split(".")[-1] + "." + case.get("name"))
    if not passed or len(runtime) != 1:
        raise ValueError("Run mvn clean verify first")
    return sorted(passed), runtime.pop()


def connect(port):
    return http.client.HTTPConnection("127.0.0.1", port, timeout=5)


def post(client, path, body):
    client.request("POST", "/api/" + path, body, {"Content-Type": "application/json"})
    response = client.getresponse()
    value = json.loads(response.read())
    if response.status != 200:
        raise ValueError(response.status)
    return value


def subscribe(client, task):
    client.request("GET", "/api/stream/" + task)
    response = client.getresponse()
    if response.status != 200 or response.readline().strip() != b"event:ready":
        raise ValueError("Missing ready event")
    if response.readline().strip().decode() != "data:" + task or response.readline().strip():
        raise ValueError("Wrong task")
    return response


def reconnect(port, control):
    task = str(uuid.uuid4())
    old, new = connect(port), connect(port)
    try:
        previous = subscribe(old, task)
        current = subscribe(new, task)
        if previous.read() != b"":
            return False
        receipt = post(control, "notify/" + task, b"")
        return (current.readline().strip() == b"event:progress"
                and json.loads(current.readline().removeprefix(b"data:")) == receipt
                and receipt == {"task": task, "stage": "outline"})
    finally:
        old.close()
        new.close()


def check(name, value):
    if name == "rank":
        return value["first"] == "B" and value["b"] > value["a"]
    if name == "stock":
        return value == {"remaining": 9, "steps": ["B:2", "A:1"]}
    return (value["lastBatch"]["value"] == 71 and value["latest"]["battery"]["value"] == 70
            and value["latest"]["signal"]["value"] == 9)


def summary(samples):
    valid = sorted(v for v in samples if v is not None)
    if not valid:
        raise ValueError("No valid samples")
    return {"errors": len(samples) - len(valid),
            **{f"p{p}": valid[math.ceil(len(valid) * p / 100) - 1] for p in (50, 95)}}


def measure(port, name, payload):
    client = connect(port)
    body = json.dumps(payload).encode()
    samples = []
    try:
        for index in range(-WARMUP, COUNT):
            start = time.perf_counter_ns()
            try:
                ok = reconnect(port, client) if name == "stream" else check(name, post(client, name, body))
            except (OSError, ValueError, KeyError, http.client.HTTPException):
                client.close()
                ok = False
            elapsed = (time.perf_counter_ns() - start) / 1e6
            if index >= 0:
                samples.append(round(elapsed, 4) if ok else None)
            elif not ok:
                raise ValueError("Warmup failed for " + name)
    finally:
        client.close()
    stats = summary(samples)
    print(name, stats)
    return dict(input=payload, samples_ms=samples, **stats)


def main():
    passed, runtime = tests()
    report = dict(utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), java=runtime,
                  os=platform.system() + " " + platform.release(), python=platform.python_version(),
                  tests=passed, warmup=WARMUP, count=COUNT, concurrency=1)
    log = TARGET / "measure.log"
    with log.open("wb") as out:
        home = os.getenv("JAVA_HOME")
        java = str(pathlib.Path(home, "bin", "java")) if home else "java"
        server = subprocess.Popen([java, "-jar", "target/portfolio-service-2.1.jar", "--server.port=0"],
                                  stdout=out, stderr=subprocess.STDOUT)
        try:
            for _ in range(300):
                match = re.search(rb"Tomcat started on port (\d+)", log.read_bytes())
                if match:
                    break
                if server.poll() is not None:
                    raise RuntimeError("See target/measure.log")
                time.sleep(.1)
            else:
                raise TimeoutError("Startup timed out")
            report["runs"] = {name: measure(int(match[1]), name, body) for name, body in INPUTS.items()}
        finally:
            if server.poll() is None:
                server.terminate()
                server.wait(timeout=20)
    (TARGET / "evidence.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if any(row["errors"] for row in report["runs"].values()):
        raise SystemExit("Some responses failed validation")


if __name__ == "__main__":
    main()
