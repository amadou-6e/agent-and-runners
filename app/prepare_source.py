"""Stage the selected parts of the pinned public Laomedo source for a local build."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
from tempfile import TemporaryDirectory

REVISION = "dddca4771fc246fc4c2452a2c0f5617e3697d138"
ARCHIVE = f"https://codeload.github.com/amadou-6e/laomedo/tar.gz/{REVISION}"
ROOT = Path(__file__).resolve().parent
PYTHON_ROOT = "src/laomedo/"
PYTHON_FILES = {"__init__.py", "_paths.py", "docker.py"}
PYTHON_PACKAGES = {"agents", "container_images", "git", "github", "host", "skills"}
SOURCE_DIGEST = "f5bbcdb54137776bc77c0ac5b3e44affd611dff44ab277a613a72e0b5b0da0fb"


def collect(archive, ui_files):
    selected = {}
    size = 0
    with tarfile.open(fileobj=archive, mode="r|*") as sources:
        for item in sources:
            if not item.isfile():
                continue
            path = PurePosixPath(item.name)
            if path.parts[0] == f"laomedo-{REVISION}":
                path = PurePosixPath(*path.parts[1:])
            if path.is_absolute() or ".." in path.parts or "\\" in str(path):
                raise ValueError("Invalid upstream archive path.")
            name = path.as_posix()
            if name in ui_files or name == "docker/codex-acp/native-login.mjs":
                output = path
            elif name.startswith(PYTHON_ROOT):
                package = path.parts[2]
                if package not in PYTHON_FILES | PYTHON_PACKAGES or name.startswith(
                    PYTHON_ROOT + "agents/interface/langflow/"
                ):
                    continue
                output = PurePosixPath("_runner") / path
            elif len(path.parts) >= 2 and path.parts[0] == "docker":
                output = PurePosixPath("_runner") / path
            else:
                continue
            size += item.size
            if name in selected or size > 32_000_000:
                raise ValueError("Invalid size or duplicate path in upstream source.")
            with sources.extractfile(item) as source:
                blob = source.read()
            selected[name] = (output, blob)
    return selected


def digest(selected):
    manifest = sha256()
    for name in sorted(selected):
        blob = normalized(selected[name][1])
        manifest.update(name.encode("utf-8") + b"\0" + sha256(blob).digest())
    return manifest.hexdigest()


def normalized(blob):
    try:
        if b"\x00" not in blob:
            return blob.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    except UnicodeDecodeError:
        pass
    return blob


def native_helper(blob):
    text = blob.decode("utf-8")
    text = text.replace(
        "spawn('/usr/local/bin/codex',", "spawn(process.env.AGENT_AND_RUNNERS_CODEX,"
    )
    text = text.replace("HOME: '/home/runner'", "HOME: process.env.CODEX_HOME")
    text = text.replace(
        "CODEX_HOME: '/home/runner/.codex'", "CODEX_HOME: process.env.CODEX_HOME"
    )
    text = text.replace("['login', 'identity']", "['login', 'identity', 'models']")
    text = text.replace(
        "    await client.initialize();",
        """    await client.initialize();
    if (process.argv[2] === 'models') {
      const {data} = await client.request('model/list', {limit: 100, includeHidden: false});
      const models = (data || []).flatMap(item => {
        const efforts = (item.supportedReasoningEfforts || []).map(value => value.reasoningEffort)
          .filter(value => typeof value === 'string');
        const id = item.model || item.id;
        return typeof id === 'string' && efforts.length ? [{id, efforts}] : [];
      });
      process.stdout.write(JSON.stringify({models}) + '\\n');
      return;
    }""",
    )
    text = text.replace(
        "await access('/home/runner/.codex/auth.json')",
        "await access(process.env.CODEX_HOME + '/auth.json')",
    )
    return text.encode("utf-8")


def stage(archive, root):
    overlays = json.loads((root / "source-overlays.json").read_text(encoding="utf-8"))
    selected = collect(archive, set(overlays["files"]))
    if digest(selected) != SOURCE_DIGEST:
        raise ValueError(
            "Selected source files differ from the pinned Laomedo archive."
        )
    registry = json.loads(selected["docker/images.json"][1])
    tags = {
        recipe["image"]: "agent-and-runners-"
        + recipe["image"].removeprefix("laomedo-")
        + "-"
        + REVISION[:8]
        for recipe in registry.values()
    }
    registry_files = {"docker/images.json"} | {
        f"src/laomedo/agents/agents/{provider}/settings.py"
        for provider in ("codex", "claude", "opencode")
    }
    for name, (relative_path, blob) in selected.items():
        if name in overlays["edits"]:
            change = overlays["edits"][name]
            text = blob.decode("utf-8").replace("\r\n", "\n")
            if sha256(text.encode("utf-8")).hexdigest() != change["sha256"]:
                raise ValueError(f"Upstream content mismatch for {name}.")
            for start, end, replacement in reversed(change["changes"]):
                text = text[:start] + replacement + text[end:]
            blob = text.encode("utf-8")
        if name in registry_files:
            for original in sorted(tags, key=len, reverse=True):
                blob = blob.replace(
                    original.encode("utf-8"), tags[original].encode("utf-8")
                )
        if name == "src/laomedo/container_images/lock.py":
            blob = blob.replace(
                b'".laomedo-image-builds"', b'".agent-and-runners-image-builds"'
            )
        if name.startswith("docker/"):
            blob = normalized(blob)
        output = root / relative_path
        output.parent.mkdir(parents=True, exist_ok=True)
        if name == "docker/codex-acp/native-login.mjs":
            recipe = root / "_runner" / relative_path
            recipe.parent.mkdir(parents=True, exist_ok=True)
            recipe.write_bytes(blob)
            blob = native_helper(blob)
        output.write_bytes(blob)
    print(f"Staged {len(selected)} source files from Laomedo {REVISION[:8]}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive",
        type=Path,
        help="Use a local tar archive of the exact pinned revision.",
    )
    args = parser.parse_args()
    if args.archive:
        with args.archive.open("rb") as archive:
            stage(archive, ROOT)
        return
    with TemporaryDirectory(prefix="runners-source-") as temporary:
        path = Path(temporary) / "laomedo.tar.gz"
        subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--max-time",
                "120",
                "--output",
                str(path),
                ARCHIVE,
            ],
            check=True,
            timeout=125,
        )
        with path.open("rb") as archive:
            stage(archive, ROOT)


if __name__ == "__main__":
    main()
