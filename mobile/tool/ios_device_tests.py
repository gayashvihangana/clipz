"""Run the device tests on an iPhone simulator, one file at a time (CI, macOS).

    python tool/ios_device_tests.py <simulator udid> [test files] [-- flutter args]

Now and then `flutter test` on the iOS simulator builds and installs the app,
prints "Xcode build done" and then waits forever for the app's Dart VM
Service (flutter/flutter#181771): no test starts, nothing more is printed.
A test normally starts well under a minute after the build, so when nothing
is printed for STALL_SECONDS after "Xcode build done", the run is stopped,
the simulator is restarted and the file is tried again (3 tries). A file whose
tests fail is not retried: only this hang is.
"""

import os
import signal
import subprocess
import sys
import threading
import time

MOBILE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE_ID = "io.github.gayashvihangana.videoDownloader"

STALL_SECONDS = 4 * 60  # quiet this long after "Xcode build done" = the hang
FILE_SECONDS = 20 * 60  # one try of one file never takes longer than this
TRIES = 3


def simctl(*args, timeout=120):
    """Run `xcrun simctl ...`; simctl itself can hang, so never wait forever."""
    try:
        result = subprocess.run(
            ["xcrun", "simctl", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return f"(simctl {args[0]} did not answer in {timeout} s)\n"


def grant_photos(udid):
    # Each test file reinstalls the app, which forgets the Photos permission
    simctl("privacy", udid, "grant", "photos-add", BUNDLE_ID)


def run_once(command):
    """Run one `flutter test`, echoing its output. Returns its exit code,
    or None when it hung (and was stopped)."""
    process = subprocess.Popen(
        command,
        cwd=MOBILE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,  # its own group: stopping it stops simctl too
    )
    state = {"last": time.monotonic(), "built": False}

    def echo():
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            state["last"] = time.monotonic()
            if "Xcode build done" in line:
                state["built"] = True

    reader = threading.Thread(target=echo, daemon=True)
    reader.start()
    started = time.monotonic()
    while process.poll() is None:
        time.sleep(5)
        now = time.monotonic()
        stalled = state["built"] and now - state["last"] > STALL_SECONDS
        if stalled or now - started > FILE_SECONDS:
            reason = (
                f"nothing for {STALL_SECONDS // 60} min after the Xcode build"
                if stalled
                else f"still running after {FILE_SECONDS // 60} min"
            )
            print(f"\n::warning::flutter test hung ({reason}); stopping it")
            stop(process)
            reader.join(timeout=10)
            return None
    reader.join(timeout=10)
    return process.returncode


def stop(process):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=15)
            return
        except subprocess.TimeoutExpired:
            pass


def report_hang(udid):
    """What the simulator was doing: did the app start, and did its Dart VM
    say where it listens? (If it did, flutter missed it.)"""
    print("::group::Simulator state after the hang")
    running = [
        line
        for line in simctl("spawn", udid, "launchctl", "list").splitlines()
        if BUNDLE_ID in line
    ]
    print("App running:", running or "no")
    print(
        simctl(
            "spawn",
            udid,
            "log",
            "show",
            "--last",
            f"{STALL_SECONDS // 60 + 2}m",
            "--style",
            "compact",
            "--predicate",
            'process == "Runner" AND (eventMessage CONTAINS "Dart VM" '
            'OR eventMessage CONTAINS "Observatory" '
            'OR messageType == "fault" OR messageType == "error")',
        )[-6000:]
    )
    print("::endgroup::")


def restart_simulator(udid):
    print("Restarting the simulator", flush=True)
    simctl("terminate", udid, BUNDLE_ID, timeout=60)
    simctl("shutdown", udid, timeout=180)
    simctl("boot", udid, timeout=180)
    print(simctl("bootstatus", udid, "-b", timeout=600), flush=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    args = sys.argv[2:]
    extra = []
    if "--" in args:
        extra = args[args.index("--") + 1 :]
        args = args[: args.index("--")]
    udid = sys.argv[1]
    files = args or sorted(
        os.path.join("integration_test", name)
        for name in os.listdir(os.path.join(MOBILE, "integration_test"))
        if name.endswith("_test.dart")
    )

    failed = []
    for file in files:
        command = [
            sys.executable,
            os.path.join(MOBILE, "tool", "build.py"),
            "ios",
            "--skip-package",
            "test",
            file,
            "-d",
            udid,
            *extra,
        ]
        for attempt in range(1, TRIES + 1):
            print(f"::group::{file} (try {attempt} of {TRIES})", flush=True)
            grant_photos(udid)
            code = run_once(command)
            print("::endgroup::", flush=True)
            if code is not None:
                if code:
                    print(f"::error::{file}: tests failed (exit code {code})")
                    failed.append(file)
                break
            report_hang(udid)
            if attempt == TRIES:
                print(f"::error::{file}: flutter test hung {TRIES} times")
                failed.append(file)
            else:
                restart_simulator(udid)

    if failed:
        sys.exit("Failed: " + ", ".join(failed))
    print("All device test files passed")


if __name__ == "__main__":
    main()
