"""Create and verify portable file baselines using only the Python standard library."""

import argparse
import hashlib
import io
import json
import re
import stat
import sys
import unicodedata
from pathlib import Path

BLOCK = 65536
FORMAT = "opc-hy-baseline/1"
RESERVED = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)


def checked_paths(names):
    """Validate the entire selection before opening any of its files."""
    seen = set()
    for name in names:
        if not isinstance(name, str) or re.search(r'[\\:*?"<>|\x00-\x1f]', name):
            raise ValueError(f"invalid relative path: {name!r}")
        name.encode("utf-8")
        for part in name.split("/"):
            if (
                not part
                or part.endswith((".", " "))
                or RESERVED.fullmatch(part.partition(".")[0].rstrip())
            ):
                raise ValueError(f"non-portable path: {name!r}")
        key = unicodedata.normalize("NFC", name).casefold()
        if key in seen:
            raise ValueError(f"duplicate path: {name!r}")
        seen.add(key)
    if not seen:
        raise ValueError("select at least one file")


def regular_file(root, name):
    path = root
    for part in name.split("/"):
        path /= part
        info = path.lstat()
        attributes = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"link or reparse point: {path}")
    if not stat.S_ISREG(info.st_mode) or not path.resolve().is_relative_to(root):
        raise ValueError(f"expected a regular file under the root: {name}")
    return path


def fingerprint(path, mode):
    """Stream the data, including CRLF and UTF-8 sequences spanning blocks."""
    digest = hashlib.sha256()
    with path.open("rb") as raw:
        if mode == "binary":
            for block in iter(lambda: raw.read(BLOCK), b""):
                digest.update(block)
        else:
            with io.TextIOWrapper(raw, encoding="utf-8", newline=None) as reader:
                for chunk in iter(lambda: reader.read(BLOCK), ""):
                    digest.update(chunk.encode("utf-8"))
                endings = reader.newlines or ()
                if "\r" in (endings if isinstance(endings, tuple) else (endings,)):
                    raise ValueError(f"standalone CR in {path}")
    return digest.hexdigest()


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def read_manifest(data, pin):
    if pin is not None and hashlib.sha256(data).hexdigest() != pin:
        raise ValueError("manifest does not match the supplied SHA-256")
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
    if (
        not isinstance(doc, dict)
        or set(doc) != {"format", "files"}
        or doc["format"] != FORMAT
    ):
        raise ValueError("unknown manifest format")
    files = doc["files"]
    if not isinstance(files, dict):
        raise ValueError("expected a file map")
    checked_paths(files)
    for name, entry in files.items():
        if not (
            isinstance(entry, dict)
            and set(entry) == {"mode", "sha256"}
            and entry["mode"] in ("text", "binary")
            and isinstance(entry["sha256"], str)
            and re.fullmatch("[a-f0-9]{64}", entry["sha256"])
        ):
            raise ValueError(f"invalid record: {name}")
    return files


def create(args, root):
    checked_paths(args.text + args.binary)
    files = {}
    for mode, names in (("text", args.text), ("binary", args.binary)):
        for name in names:
            path = regular_file(root, name)
            files[name] = {"mode": mode, "sha256": fingerprint(path, mode)}
    doc = {"format": FORMAT, "files": files}
    data = (
        json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    with args.manifest.open("xb") as out:
        out.write(data)
    print(f"Created {args.manifest} ({len(files)} files)")
    print("Manifest SHA-256:", hashlib.sha256(data).hexdigest())
    return 0


def verify(args, root):
    files = read_manifest(args.manifest.read_bytes(), args.pin)
    failures = 0
    for name, entry in files.items():
        try:
            path = regular_file(root, name)
            if fingerprint(path, entry["mode"]) == entry["sha256"]:
                continue
            reason = "content changed"
        except (OSError, ValueError) as exc:
            reason = str(exc)
        failures += 1
        print(f"FAIL {name}: {reason}", file=sys.stderr)
    print(f"{len(files) - failures}/{len(files)} files matched")
    return int(failures > 0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("create", "verify"):
        cmd = commands.add_parser(action)
        cmd.add_argument("manifest", type=Path, help="JSON manifest path")
        cmd.add_argument(
            "--root", type=Path, default=Path.cwd(), help="base for selected files"
        )
        if action == "create":
            for mode in ("text", "binary"):
                cmd.add_argument(
                    "--" + mode, nargs="+", action="extend", default=[], metavar="FILE"
                )
        else:
            cmd.add_argument(
                "--pin", help="expected lowercase SHA-256 of the manifest bytes"
            )
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("root must be a directory")
        return create(args, root) if args.action == "create" else verify(args, root)
    except (ValueError, OSError, RecursionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
