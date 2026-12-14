# SPDX-License-Identifier: Apache-2.0
"""Build the upstream Wormhole model and its vfio-user device process."""

import shutil
import subprocess
import tempfile
from pathlib import Path

from resources.simulators.recipe import output_shared_libraries


def build(recipe, output, jobs, arguments, targets):
    if arguments or targets != ["qemu-system-x86_64"]:
        raise ValueError("expected the x86_64 TTSim device target")
    qemu, = recipe.extra_sources
    # Upstream make.py always writes src/_out relative to its working tree.
    with tempfile.TemporaryDirectory(dir=output, prefix="ttsim-") as work:
        source = shutil.copytree(
            recipe.source, Path(work) / "source", symlinks=True,
            ignore=shutil.ignore_patterns(".git", "_out", "__pycache__"),
        )
        library = "src/_out/release_wh/libttsim.so"
        subprocess.run(
            ["python3", "make.py", "-j", str(jobs), library],
            cwd=source, check=True,
        )
        shutil.copy2(source / library, output / "libttsim.so")
    qemu_build = output / "qemu-build"
    qemu_build.mkdir(exist_ok=True)
    if not (qemu_build / "build.ninja").exists():
        subprocess.run([
            str(qemu / "configure"), "--target-list=x86_64-softmmu",
            "--enable-vfio-user-server", "--enable-tcg", "--enable-kvm",
            "--disable-docs", "--disable-werror", "--disable-gtk",
            "--disable-sdl", "--disable-capstone", "-Dlibvfio-user:debug=false",
        ], cwd=qemu_build, check=True)
    subprocess.run(["make", f"-j{jobs}", recipe.binary],
                   cwd=qemu_build, check=True)
    binary = qemu_build / recipe.binary
    shutil.copy2(binary, output / recipe.binary)
    for name, library in output_shared_libraries(qemu_build, [binary]).items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(library, target)
    devices = subprocess.check_output(
        [str(output / recipe.binary), "-device", "help"], text=True
    )
    if "ttsim" not in devices:
        raise ValueError("built QEMU does not contain the TTSim device")
