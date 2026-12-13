# make_alert_key.py
# Save to: C:\MarvelApps\jobhub\tools\make_alert_key.py
#
# Makes the morning alert's key pair ONCE and puts both halves straight into the jobhub repo's GitHub secrets with the gh program.
# The private half is never shown, never written to a file. Run it once, after Scott says go (docs/hub_improvement/jobmatch/
# MORNING_ALERT.md). Running it again makes a NEW pair: every phone then signs up again by itself the next time Job Hub is opened.
# Run:  python tools/make_alert_key.py        (add --again to replace a pair that is already there)
import subprocess
import sys

from send_alert import b64, public_b64

REPO = "smarvel1963-ops/jobhub"


def main():
    from cryptography.hazmat.primitives.asymmetric import ec
    have = subprocess.run(["gh", "secret", "list", "--repo", REPO], capture_output=True, text=True)
    if have.returncode:
        print("The gh program couldn't read the repo's secrets. Is it signed in?  gh auth status")
        return 1
    if "ALERT_KEY_PRIVATE" in have.stdout and "--again" not in sys.argv:
        print("There is a key already - nothing changed. (--again replaces it.)")
        return 0
    key = ec.generate_private_key(ec.SECP256R1())
    for name, value in (("ALERT_KEY_PRIVATE", b64(key.private_numbers().private_value.to_bytes(32, "big"))), ("ALERT_KEY_PUBLIC", public_b64(key))):
        r = subprocess.run(["gh", "secret", "set", name, "--repo", REPO], input=value, text=True, capture_output=True)
        if r.returncode:
            print(f"GitHub didn't take {name}. Nothing else was changed.")
            return 1
    print("Done: the morning alert's key pair is in the jobhub repo's secrets.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
