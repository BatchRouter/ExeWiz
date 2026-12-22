"""Drive the installed debug APK's native TLS client on a disposable emulator."""
import base64
from hashlib import sha256
import re
import subprocess as sp
from zipfile import ZipFile

from orbit_build_checks import digest, require, write_json
from orbit_transport import tls_controls

APP = "org.orbitlab.android"
COMPONENT = APP + ".test/" + APP + ".OrbitInteraction"


def identify(folder, abi):
    require(abi in ("x86_64", "arm64-v8a"), "Unexpected Android ABI")
    name = f"lib/{abi}/liborbit.so"
    with ZipFile(folder / "OrbitLab-debug.apk") as apk:
        require(apk.namelist().count(name) == 1, "Missing Android client library")
        image = apk.read(name)
    require(b"Java_org_orbitlab_android_HttpsProbe_exchange\0" in image, "Missing debug TLS binding")
    return dict(name=name, abi=abi, sha256=sha256(image).hexdigest(),
                instrumentation_sha256=digest(folder / "OrbitLab-controls.apk"))


def observation(log):
    def one(pattern):
        matches = re.findall(pattern, log, re.M)
        require(len(matches) == 1, "Missing or ambiguous HTTPS instrumentation output")
        return matches[0]
    require("INSTRUMENTATION_FAILED" not in log and "INSTRUMENTATION_RESULT: failure=" not in log
            and one(r"^INSTRUMENTATION_CODE: (-?\d+)\s*$") == "-1", "HTTPS instrumentation failed")
    abi, verdict = one(r"^INSTRUMENTATION_RESULT: https=(x86_64|arm64-v8a)/(verified|expired|untrusted|mismatch)\s*$")
    pid = int(one(r"^INSTRUMENTATION_RESULT: pid=([1-9]\d*)\s*$"))
    port = int(one(r"^INSTRUMENTATION_RESULT: port=([1-9]\d*)\s*$"))
    identity = one(r"^INSTRUMENTATION_RESULT: identity=([a-z0-9.]+)\s*$")
    require(port <= 65535, "Invalid reverse port")
    return dict(pid=pid, port=port, abi=abi, identity=identity, verdict=verdict)


def exchange(adb, folder, index, host_port, identity, authority):
    require(identity in ("ewz.test", "wrong.test", "127.0.0.1", "127.0.0.2")
            and 0 < len(authority) <= 4096, "Invalid HTTPS fixture")
    # Port zero asks adbd for a fresh device listener. Never replace or clear
    # another session's forwarding rules.
    port = sp.check_output([*adb, "reverse", "--no-rebind", "tcp:0", f"tcp:{host_port}"],
                           text=True, timeout=10).strip()
    require(port.isdecimal() and 0 < int(port) <= 65535, "Expected an allocated device port")
    endpoint = "tcp:" + port
    try:
        encoded = base64.urlsafe_b64encode(authority).decode("ascii").rstrip("=")
        command = [*adb, "shell", "am", "instrument", "-w", "-e", "phase", "https",
                   "-e", "port", port, "-e", "identity", identity, "-e", "authority", encoded, COMPONENT]
        result = sp.run(command, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=45)
        (folder / f"https-{index}.log").write_bytes(result.stdout)
        require(result.returncode == 0, "adb failed during HTTPS instrumentation")
        row = observation(result.stdout.decode("utf-8", errors="replace"))
        require(row["port"] == int(port) and row["identity"] == identity, "Wrong HTTPS invocation")
    finally:
        sp.run([*adb, "reverse", "--remove", endpoint], timeout=10, check=True)
    return row


def verify(folder, report):
    client = report["client"]
    require(client == identify(folder, client["abi"]), "Android TLS client or instrumentation changed")
    rows = report["native_checks"]
    require(len(rows) == 8, "Missing Android TLS observations")
    for index, row in enumerate(rows):
        observed = observation((folder / f"https-{index}.log").read_text(encoding="utf-8"))
        require(observed["abi"] == client["abi"] and all(type(row.get(k)) is type(v) and row[k] == v
                for k, v in observed.items()), "Android TLS log and result differ")


def run(adb, folder):
    require(len(adb) == 3 and adb[:2] == ["adb", "-s"] and re.fullmatch(r"emulator-\d+", adb[2])
            and sp.check_output([*adb, "shell", "getprop", "ro.kernel.qemu"], text=True,
                                timeout=10).strip() == "1", "Requires a disposable emulator")
    abi = sp.check_output([*adb, "shell", "getprop", "ro.product.cpu.abi"], text=True, timeout=10).strip()
    client = identify(folder, abi)
    def trial(index, port, identity, authority):
        return exchange(adb, folder, index, port, identity, authority)

    data = tls_controls(trial)
    data.update(client=client, application_sha256=digest(folder / "OrbitLab-debug.apk"))
    write_json(folder / "tls.json", data)
    require(data["status"] == "pass", "Independent Android TLS server unavailable")
    verify(folder, data)
