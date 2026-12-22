#!/usr/bin/env python3
"""Write download links for replay beatmaps missing from your Songs folder.

Usage: python osr_hash.py SONGS_FOLDER replay.osr [more files or folders]
Set OSU_CLIENT_ID and OSU_CLIENT_SECRET first.
"""
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SITE = "https://osu.ppy.sh"
HEADERS = {"Accept": "application/json", "User-Agent": "osr-hash/1.0"}


def get_json(url, data=None, token=None):
    headers = dict(HEADERS)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, data=data, headers=headers), timeout=30) as r:
        return json.load(r)


def get_token():
    try:
        form = {
            "client_id": os.environ["OSU_CLIENT_ID"],
            "client_secret": os.environ["OSU_CLIENT_SECRET"],
            "grant_type": "client_credentials",
            "scope": "public",
        }
        return get_json(f"{SITE}/oauth/token", urlencode(form).encode())["access_token"]
    except KeyError:
        sys.exit("Set OSU_CLIENT_ID and OSU_CLIENT_SECRET first.")
    except OSError as e:
        sys.exit(f"Login failed: {e}")


def download_page(checksum, token):
    try:
        data = get_json(f"{SITE}/api/v2/beatmaps/lookup?checksum={checksum}", token=token)
    except HTTPError as e:
        if e.code == 404:
            return "not found (map updated or never uploaded)"
        raise
    return f"{SITE}/beatmapsets/{data['beatmapset_id']}"


def beatmap_hash(path):
    with open(path, "rb") as f:
        f.read(5)  # game mode (1 byte) + game version (4 bytes)
        if f.read(1) != b"\x0b":
            raise ValueError("no beatmap hash found")
        length = shift = 0
        while True:  # string length is ULEB128
            byte = f.read(1)
            if not byte:
                raise ValueError("file is truncated")
            length |= (byte[0] & 0x7F) << shift
            if byte[0] < 0x80:
                break
            shift += 7
        value = f.read(length).decode("ascii")
    if len(value) != 32:
        raise ValueError("invalid beatmap hash")
    return value


def local_hashes(songs):
    hashes = set()
    for file in songs.rglob("*"):
        if file.suffix.lower() == ".osu":
            try:
                hashes.add(hashlib.md5(file.read_bytes()).hexdigest())
            except OSError as e:
                print(f"{file}: {e}", file=sys.stderr)
    return hashes


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    owned = local_hashes(Path(sys.argv[1]))
    if not owned:
        sys.exit("No .osu files found. Check the Songs folder path.")

    missing = {}  # hash -> replay name, without duplicates
    for arg in map(Path, sys.argv[2:]):
        for file in sorted(arg.glob("*.osr")) if arg.is_dir() else [arg]:
            try:
                checksum = beatmap_hash(file)
                if checksum not in owned:
                    missing[checksum] = file.name
            except (OSError, ValueError) as e:
                print(f"{file.name}: {e}", file=sys.stderr)

    links, unresolved = set(), []
    token = get_token() if missing else None
    for checksum, name in missing.items():
        try:
            link = download_page(checksum, token)
        except OSError as e:
            link = f"lookup failed: {e}"
        if link.startswith(SITE):
            links.add(link)
        else:
            unresolved.append(f"# {name}: {link}")

    Path("missing_beatmaps.txt").write_text(
        "".join(line + "\n" for line in sorted(links) + unresolved), encoding="utf-8"
    )
    print(f"{len(links)} links, {len(unresolved)} unresolved -> missing_beatmaps.txt")


if __name__ == "__main__":
    main()
