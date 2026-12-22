"""Run N08 and N11 on trusted Linux desktop builds in disposable loopback networks.

python3 scripts/verify_orbit_netns.py /path/to/desktop-comparison /new/evidence
Append --verify to replay existing evidence without running binaries or network commands.
Requires unprivileged user and network namespaces, iproute2 with netem, nft and strace.
"""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import time

from orbit_build_checks import digest, require, write_json
from qualify_orbit import unique

NORMAL = {
    "N08": "POST sent once, GET reconnected once, cancellation stopped retry, two-attempt cap held. "
           "UDP drop recovered and reply paced. Device offline mode and link shaping untested",
    "N11": "Loopback proxy returned 407 then 403 with synthetic credentials. "
           "System firewall and network policy changes require a separate authorized environment",
}
TRIALS = [
    ("offline", "N08", 3, "UDP send socket error 101"),
    ("offline", "N11", 3, "Connect socket error 101"),
    ("online", "N08", 3, NORMAL["N08"]),
    ("online", "N11", 3, NORMAL["N11"]),
    ("shaped", "N08", 3, NORMAL["N08"]),
    ("loss", "N08", 1, "Socket deadline expired"),
    ("reconnected", "N08", 3, NORMAL["N08"]),
    ("denied", "N11", 1, "Connect socket error 111"),
    ("restored", "N11", 3, NORMAL["N11"]),
]


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def check_trace(text, case, phase):
    # The kernel trace includes the app's two endpoints. Count requests separately from replies.
    require('inet_addr("127.0.0.1")' in text and
            set(re.findall(r'inet_addr\("([^"]+)"\)', text)) == {"127.0.0.1"}
            and "AF_INET6" not in text, "Unexpected network destination")
    require(all("socket(AF_INET," in line for line in text.splitlines() if " socket(" in line),
            "Unexpected socket family")
    requests = re.findall(r'sendto\(\d+, "((?:GET|POST) [^"]+)"', text)
    if phase in ("offline", "denied", "loss"):
        require(not requests and "synthetic" not in text, "Sent an HTTP request while unavailable")
        if phase == "offline":
            require("ENETUNREACH" in text, "No offline error")
        elif phase == "denied":
            require("ECONNREFUSED" in text, "No connection rejection")
        else:
            require('sendto(' in text and '"first", 5' in text and '"second", 6' not in text,
                    "Unexpected datagram during packet loss")
    elif case == "N08":
        paths = ["POST /counter", "GET /retry", "GET /retry", "GET /cancel", "GET /limit", "GET /limit"]
        require([r.split(" HTTP/")[0] for r in requests] == paths and text.count("connect(") == 6,
                "Incorrect retry, cancellation or POST count")
        require(all(f'"{word}",' in text for word in ("first", "second", "recovered")), "Missing UDP exchange")
    else:
        prefix = r"GET http://orbit.test/probe HTTP/1.1\r\nHost: orbit.test\r\n"
        require(requests == [prefix + r"\r\n", prefix + r"Proxy-Authorization: Bearer synthetic\r\n\r\n"]
                and text.count("connect(") == 2, "Incorrect proxy authorization sequence")


def verify(binary, folder):
    data = read(folder / "trials.json")
    require(data["application"] == digest(binary) and data["parent"] != data["private"]
            and data["interfaces"] == ["lo"], "Wrong application or isolation")
    for row, (phase, case, code, observed) in zip(data["trials"], TRIALS, strict=True):
        base = folder / f"{phase}-{case}"
        report, trace = base.with_suffix(".json"), base.with_suffix(".trace")
        require((row["phase"], row["case"], row["exit"]) == (phase, case, code)
                and row["report"] == digest(report) and row["trace"] == digest(trace)
                and 0 < row["elapsed_ns"] < 15_000_000_000, "Wrong command result or evidence digest")
        cmd = row["command"]
        require(cmd[:8] == ["strace", "-f", "-qq", "-s", "512", "-e", "trace=network", "-o"]
                and Path(cmd[8]).name == trace.name and Path(cmd[9]).name == binary.name
                and cmd[10:-1] == ["--suite", "full", "--case", case, "--seed", "42", "--report"]
                and Path(cmd[-1]).name == report.name, "Incorrect command")
        doc = read(report)
        result, = doc["cases"]
        require(doc["selection"] == result["id"] == case and doc["running"] is False
                and doc["seed"] == 42 and result["status"] == ("blocked" if code == 3 else "fail")
                and result["observed"] == observed, f"Unexpected {phase} result for {case}")
        check_trace(trace.read_text(), case, phase)
        if phase == "loss":
            require(row["elapsed_ns"] >= 2_900_000_000, "Missing three-second deadline")
        if phase in ("loss", "shaped"):
            q, = row["qdisc"]
            require(q["kind"] == "netem" and q["root"], "Missing network emulation")
            if phase == "loss":
                require(q["options"]["loss-random"]["loss"] == 1 and q["drops"] >= 1, "No loss recorded")
            else:
                require(q["options"]["rate"]["rate"] == 16000 and q["options"]["delay"]["delay"] == 0.002
                        and q["packets"] > 0 and q["drops"] == 0, "Incorrect rate or delay")
        if phase == "denied":
            rule, = [entry["rule"] for entry in row["firewall"]["nftables"] if "rule" in entry]
            counter, = [item["counter"] for item in rule["expr"] if "counter" in item]
            require(counter["packets"] > 0 and {"reject": {"type": "tcp reset"}} in rule["expr"],
                    "No firewall rejection")


def isolated(binary, folder, parent_fd):
    parent = os.fstat(parent_fd).st_ino
    private = os.stat("/proc/self/ns/net").st_ino
    interfaces = [name for _, name in socket.if_nameindex()]
    uid_map = Path("/proc/self/uid_map").read_text().split()
    require(os.readlink(f"/proc/self/fd/{parent_fd}") == f"net:[{parent}]" and parent != private
            and len(uid_map) == 3 and uid_map[0] == "0" and int(uid_map[1]) > 0 and uid_map[2] == "1"
            and interfaces == ["lo"], "Refusing to change a shared network")
    data = dict(application=digest(binary), parent=parent, private=private,
                interfaces=interfaces, trials=[], commands=[])

    def run(*cmd):
        data["commands"].append(list(cmd))
        return sp.check_output(cmd, timeout=10, text=True)

    link, = json.loads(run("ip", "-j", "link", "show"))
    require(link["ifname"] == "lo" and "UP" not in link["flags"], "Expected a new loopback device")
    for phase, case, _, _ in TRIALS:
        if phase == "online" and case == "N08":
            run("ip", "link", "set", "lo", "up")
        if phase in ("loss", "reconnected"):
            run("tc", "qdisc", "del", "dev", "lo", "root")
        if phase == "shaped":
            run("tc", "qdisc", "add", "dev", "lo", "root", "netem", "delay", "2ms", "rate", "128kbit")
        if phase == "loss":
            run("tc", "qdisc", "add", "dev", "lo", "root", "netem", "loss", "100%")
        if phase == "denied":
            run("nft", "add table inet orbit")
            run("nft", "add chain inet orbit local { type filter hook output priority 0; policy accept; }")
            run("nft", "add rule inet orbit local oifname lo ip daddr 127.0.0.1 tcp flags syn counter reject with tcp reset")
        if phase == "restored":
            run("nft", "delete table inet orbit")
        base = folder / f"{phase}-{case}"
        report, trace = base.with_suffix(".json"), base.with_suffix(".trace")
        cmd = ["strace", "-f", "-qq", "-s", "512", "-e", "trace=network", "-o", str(trace),
               str(binary), "--suite", "full", "--case", case, "--seed", "42", "--report", str(report)]
        start = time.monotonic_ns()
        with base.with_suffix(".log").open("xb") as log:
            trial = sp.run(cmd, stdout=log, stderr=sp.STDOUT, timeout=15, stdin=sp.DEVNULL)
        elapsed = time.monotonic_ns() - start
        row = dict(phase=phase, case=case, command=cmd, exit=trial.returncode, elapsed_ns=elapsed,
                   report=digest(report), trace=digest(trace))
        if phase in ("shaped", "loss"):
            row["qdisc"] = json.loads(run("tc", "-s", "-j", "qdisc", "show", "dev", "lo"))
        if phase == "denied":
            row["firewall"] = json.loads(run("nft", "-j", "list", "table", "inet", "orbit"))
        data["trials"].append(row)
        write_json(folder / "trials.json", data)
    verify(binary, folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if not args.verify:
        require(sys.platform == "linux" and os.geteuid() != 0, "Run as a regular Linux user")
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for side in ("direct", "packaged"):
        root = args.comparison.resolve() / side
        binary = root / "app/orbit"
        require(read(root / "native.json")["sha256"] == digest(binary), "Desktop binary changed")
        folder = args.output.resolve() / side
        if not args.verify:
            folder.mkdir()
            with open("/proc/self/ns/net", "rb") as parent:
                sp.run(["unshare", "--user", "--map-root-user", "--net", "--", sys.executable, "-B",
                        str(Path(__file__).resolve()), "--child", str(binary), str(folder), str(parent.fileno())],
                       pass_fds=(parent.fileno(),), check=True, timeout=120)
        verify(binary, folder)
        print(side, len(TRIALS), "network conditions verified. Device policy and offline status remain open.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        isolated(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
    else:
        main()
