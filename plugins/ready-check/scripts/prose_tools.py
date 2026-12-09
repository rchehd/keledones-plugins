import hashlib
import io
import json
import platform
import shutil
import tarfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from dependency_support import PLUGIN, asset_files, bundle_path, data_root, installed, outside_repositories, release_lock, take_lock, write_marker
from managed_storage import prepare_storage
from process_support import execute

SOURCE = PLUGIN / "dependencies" / "vale"
SPELLING_STYLES = {"uk": ("Ukrainian", "uk_UA"), "ru": ("Russian", "ru_RU")}


def platform_key():
    machine = platform.machine().lower()
    architecture = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine, machine)
    return f"{platform.system()}/{architecture}"


def paths(root):
    key = platform_key()
    destination = bundle_path(SOURCE, root, "vale") / key.replace("/", "-")
    executable = destination / ("vale.exe" if key.startswith("Windows/") else "vale")
    return destination, executable


def managed(root=None):
    destination, executable = paths(root or data_root())
    if installed(SOURCE, destination) and executable.is_file():
        return destination, executable
    return destination, None


def download(asset, timeout):
    with urlopen(asset["url"], timeout=min(timeout, 60)) as response:
        payload = response.read(64 * 1024 * 1024 + 1)
    if len(payload) > 64 * 1024 * 1024 or hashlib.sha256(payload).hexdigest() != asset["sha256"]:
        raise ValueError(f"Vale asset failed checksum validation: {asset['url']}")
    return payload


def install_executable(asset, executable, timeout):
    payload = io.BytesIO(download(asset, timeout))
    if asset["url"].endswith(".zip"):
        with ZipFile(payload) as package:
            binaries = [member for member in package.namelist() if PurePosixPath(member).name == executable.name]
            binary, = binaries
            executable.write_bytes(package.read(binary))
    else:
        with tarfile.open(fileobj=payload, mode="r:gz") as package:
            binary, = [member for member in package.getmembers()
                       if member.isfile() and PurePosixPath(member.name).name == executable.name]
            with package.extractfile(binary) as stream:
                executable.write_bytes(stream.read())
    executable.chmod(0o755)


def install_style(asset, styles, timeout):
    with ZipFile(io.BytesIO(download(asset, timeout))) as package:
        for member in package.infolist():
            path = PurePosixPath(member.filename)
            if path.is_absolute() or ".." in path.parts or ":" in member.filename or "\\" in member.filename:
                raise ValueError(f"Unsafe path in Vale style: {member.filename}")
            if not member.is_dir():
                target = styles.joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(member))


def setup(project, root, dry_run, timeout):
    manifest = json.loads((SOURCE / "assets.json").read_text(encoding="utf-8"))
    platform_asset = manifest["binaries"].get(platform_key())
    if not platform_asset:
        raise ValueError(f"Vale has no managed build for {platform_key()}")
    destination, executable = paths(root)
    destination = outside_repositories(destination, project)
    details = dict(component="vale", directory=str(destination), version=manifest["version"])
    prepare_storage(root, destination, SOURCE, "vale", dry_run=dry_run)
    if dry_run:
        return dict(status="PLANNED", **details)

    lock = str(destination / ".setup-lock")
    take_lock(lock, timeout)
    try:
        if not managed(root)[1]:
            styles = destination / "styles"
            install_executable(platform_asset, executable, timeout)
            for asset in manifest["styles"].values():
                install_style(asset, styles, timeout)
            for locale, (style, dictionary) in SPELLING_STYLES.items():
                directory = destination / f"styles-{locale}"
                dictionaries = directory / "config" / "dictionaries"
                dictionaries.mkdir(parents=True, exist_ok=True)
                for suffix in ("aff", "dic"):
                    name = f"{dictionary}.{suffix}"
                    (dictionaries / name).write_bytes(download(manifest["dictionaries"][name], timeout))
                target = directory / style
                target.mkdir(exist_ok=True)
                shutil.copyfile(SOURCE / f"{style}.yml", target / "Spelling.yml")
            for path in asset_files(SOURCE):
                shutil.copyfile(path, destination / path.name)
            code, output, error = execute([executable, "--version"], project, timeout=30)
            reported = output.decode(errors="replace").strip().removeprefix("vale version ").removeprefix("v")
            if code or reported != manifest["version"]:
                failure = error.decode(errors="replace").strip() or reported
                raise ValueError(f"Could not verify managed Vale: {failure}")
            write_marker(SOURCE, destination, details)
    except (BadZipFile, tarfile.TarError) as error:
        raise ValueError(f"Could not read Vale package: {error}") from error
    finally:
        release_lock(lock)
    return dict(status="PASS", **details)
