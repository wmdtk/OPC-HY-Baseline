# OPC-HY Baseline

[简体中文](README.zh-CN.md) · Python 3.10+ · MIT · Standard library only

Check whether selected files changed between checkouts or builds. A Windows checkout can turn LF into CRLF throughout a text file. Baseline accepts that difference while still catching a changed word, a missing final newline, or a single changed byte in a binary asset.

This standalone edition of OPC-HY's file verification workflow works outside Git. It stores relative paths, modes and SHA-256 digests in a deterministic JSON manifest.

## Try it in a fresh checkout

```sh
git clone https://github.com/wmdtk/OPC-HY-Baseline.git
cd OPC-HY-Baseline
python opc_baseline.py create baseline.json --text README.md LICENSE --binary opc_baseline.py
python opc_baseline.py verify baseline.json
```

Expect `3/3 files matched`. Change a word in the README and verify again. The tool names the changed file and exits with status 1. This example uses binary mode on the Python source to demonstrate a byte-for-byte check.

Run the script directly or install it in a virtual environment with `python -m pip install .` and use `opc-baseline` in place of `python opc_baseline.py`.

## Use in a release check

1. Start from a reviewed copy of your files. Select every file you care about. For example, use `python opc_baseline.py create release.json --root dist --text notes.md --binary app.zip`.
2. Save the printed manifest SHA-256 in a trusted location separate from the files. Preserve the exact bytes of the manifest across systems. In Git, add `release.json -text` to your attributes file.
3. Run `python opc_baseline.py verify release.json --root dist --pin EXPECTED_SHA256` with the saved lowercase digest. This detects changes to the manifest itself, including removed entries.

| Option | Behavior |
| --- | --- |
| `--text` | Decode strict UTF-8, normalize CRLF to LF, reject standalone CR, preserve all other characters including a BOM. |
| `--binary` | Hash raw bytes. Use this for archives, images, non-UTF-8 files and exact comparisons. |
| `--root` | Resolve listed files from this directory. The manifest argument stays relative to the working directory unless absolute. |

Use relative paths with forward slashes. The tool rejects traversal, links inside the root, duplicate paths and common Windows filename conflicts. Creation refuses to overwrite an existing file. To revise a baseline, create a separate manifest and review the changes.

**Scope.** Verification ignores unlisted files. Without a trusted digest, someone who changes both a file and the manifest can produce a match. Use a stable, trusted working directory and review manifests before sharing them because filenames can be sensitive.

**Exit codes.** 0 means success, 1 means one or more listed files failed verification, and 2 means a command, creation, manifest or pin error.

## Contributing

Run `python -m unittest -v`. For a bug report, include the OS, Python version, command and a small synthetic input that reproduces the issue. Please leave private files and real manifests out of reports.

[MIT license](LICENSE)
