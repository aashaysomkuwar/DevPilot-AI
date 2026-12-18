"""Publish the reviewed checkout to its designated GitHub portfolio repository."""

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "aashaysomkuwar/DevPilot-AI"
URL = f"https://github.com/{REPOSITORY}.git"


def run(*args):
    return subprocess.run(args, cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--push", action="store_true", help="Push local main after the preflight")
    options = parser.parse_args()
    remote = json.loads(run("gh", "api", f"repos/{REPOSITORY}"))
    if remote["full_name"].casefold() != REPOSITORY.casefold() or remote["private"]:
        raise SystemExit("Expected the public DevPilot-AI portfolio repository.")
    if run("gh", "api", "user", "--jq", ".login").casefold() != remote["owner"]["login"].casefold():
        raise SystemExit("Sign in as the repository owner.")
    if run("git", "branch", "--show-current") != "main" or run("git", "status", "--porcelain"):
        raise SystemExit("Commit the reviewed files on main first.")
    head = run("git", "rev-parse", "HEAD")
    if not options.push:
        print(f"Verified target {REPOSITORY}. Local commit {head}.")
        return
    git = ("git", "-c", "credential.https://github.com.helper=!gh auth git-credential")
    run(*git, "push", URL, "HEAD:refs/heads/main")
    if run("gh", "api", f"repos/{REPOSITORY}/commits/main", "--jq", ".sha") != head:
        raise SystemExit("The remote main branch did not resolve to the pushed commit.")
    print(f"Verified https://github.com/{REPOSITORY}/commit/{head}")


if __name__ == "__main__":
    main()
