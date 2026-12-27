#!/usr/bin/env python3
"""Write quadlet/seccomp.json: Podman's default profile with fewer kernel entry points.

Run it again after an update of containers-common, look at the diff, then test.
Usage: python3 scripts/make-seccomp.py [--check]
"""
import json
import pathlib
import sys

SOURCE = pathlib.Path("/usr/share/containers/seccomp.json")
TARGET = pathlib.Path(__file__).resolve().parent.parent / "quadlet" / "seccomp.json"

# Not needed by a Node.js server; each one has been a way into the kernel or into other processes.
REMOVED = {
    "socketcall", "ptrace", "process_vm_readv", "process_vm_writev",
    "keyctl",
    "mount", "umount", "umount2", "pivot_root", "mount_setattr", "move_mount",
    "open_tree", "fsopen", "fsconfig", "fsmount", "fspick",
    "unshare", "setns",
}
# CLONE_NEWNS, NEWCGROUP, NEWUTS, NEWIPC, NEWUSER, NEWPID and NEWNET: no namespaces inside the container.
NAMESPACE_FLAGS = 2114060288
# Socket families as a list of what is allowed, the way Docker's profile does it. "Deny 38 and 40, allow
# the rest" cannot be written: libseccomp refuses the third rule (the container then does not start), or,
# in another order, takes all rules and leaves family 38 (AF_ALG, CVE-2026-31431) open without a message.
AF_UNIX, AF_INET, AF_INET6, AF_NETLINK = 1, 2, 10, 16
NETLINK_ROUTE = 0


def build():
    profile = json.loads(SOURCE.read_text())
    rules = profile["syscalls"]
    main = max(rules, key=lambda r: len(r["names"]))
    missing = (REMOVED | {"clone", "clone3"}) - set(main["names"])
    if main["action"] != "SCMP_ACT_ALLOW" or main["args"] or missing:
        sys.exit(f"the default profile has changed, check this script first (missing: {sorted(missing)})")
    main["names"] = [n for n in main["names"] if n not in REMOVED | {"clone", "clone3"}]

    empty = {"comment": "", "includes": {}, "excludes": {}}

    def equal(index, value):
        return {"index": index, "value": value, "valueTwo": 0, "op": "SCMP_CMP_EQ"}

    if not any(r["names"] == ["socket"] for r in rules) or "socket" in main["names"]:
        sys.exit("the socket rules have changed, check this script first")
    rules[:] = [r for r in rules if r["names"] != ["socket"]]
    for family in (AF_UNIX, AF_INET, AF_INET6):
        rules.append({"names": ["socket"], "action": "SCMP_ACT_ALLOW", "args": [equal(0, family)], **empty})
    rules.append({"names": ["socket"], "action": "SCMP_ACT_ALLOW",
                  "args": [equal(0, AF_NETLINK), equal(2, NETLINK_ROUTE)], **empty})

    rules.append({"names": sorted(REMOVED), "action": "SCMP_ACT_ERRNO", "args": [], **empty,
                  "errnoRet": 1, "errno": "EPERM"})
    rules.append({"names": ["clone"], "action": "SCMP_ACT_ALLOW",
                  "args": [{"index": 0, "value": NAMESPACE_FLAGS, "valueTwo": 0, "op": "SCMP_CMP_MASKED_EQ"}],
                  **empty})
    # "Not implemented" makes the C library fall back to clone, whose flags can be checked.
    rules.append({"names": ["clone3"], "action": "SCMP_ACT_ERRNO", "args": [], **empty,
                  "errnoRet": 38, "errno": "ENOSYS"})
    return json.dumps(profile, indent="\t") + "\n"


text = build()
if "--check" in sys.argv[1:]:
    same = TARGET.exists() and TARGET.read_text() == text
    print("up to date" if same else "differs from the current default profile")
    sys.exit(0 if same else 1)
TARGET.write_text(text)
print(f"written {TARGET}")
