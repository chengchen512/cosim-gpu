#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0

"""Install the mainline kernel matching the upstream ionic driver contract."""

import hashlib
from pathlib import Path
import re
import subprocess
import sys
import urllib.request


def main():
    contract = Path(sys.argv[1]).read_text()
    version = re.search(r'set\(IONIC_KERNEL_REF "(v[0-9.]+)"', contract)[1]
    base = f"https://kernel.ubuntu.com/mainline/{version}/amd64/"
    with urllib.request.urlopen(base + "CHECKSUMS", timeout=120) as response:
        checksums = response.read().decode()
    section = checksums.split("# Checksums-Sha256:", 1)[1].split("#", 1)[0]
    packages = re.findall(
        r"^([0-9a-f]{64})\s+(linux-[^/ ]+\.deb)$", section, re.M,
    )
    if len(packages) != 4:
        raise ValueError(f"expected four kernel packages: {base}: {packages}")
    directory = Path("/var/cache/cosim/kernel")
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for checksum, name in packages:
        path = directory / name
        subprocess.run([
            "wget", "-q", "--continue", "--tries=5", "-O", path, base + name,
        ], check=True)
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != checksum:
            raise ValueError(f"kernel checksum mismatch: {name}")
        paths.append(str(path))
    subprocess.run([
        "apt-get", "-y", "--no-install-recommends", "install", *paths,
    ], check=True)
    kernels = list(Path("/boot").glob(f"vmlinuz-{version[1:]}-*-generic"))
    if len(kernels) != 1:
        raise ValueError(f"expected one installed kernel: {kernels}")
    release = kernels[0].name.removeprefix("vmlinuz-")
    Path("/etc/default/grub.d/99-cosim-kernel.cfg").write_text(
        'GRUB_DEFAULT="Advanced options for Ubuntu>Ubuntu, with Linux '
        + release + '"\n'
    )
    subprocess.run(["update-grub"], check=True)


if __name__ == "__main__":
    main()
