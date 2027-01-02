"""Where a fighter runs: a Linux container in CI, or a plain folder on a contributor's own machine.

Both give the same five things: a clean copy, a file to edit, a command to run, the clock and
the disk. A container starts from the same empty Linux image for everybody, so only containers
can say how much disk a language needs. A folder says None.
"""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid

ENGINE = Path(__file__).parent
BASE = "debian:trixie-slim"
# A programmer has git, whatever the language. So it is there before the disk is measured, with the certificates it needs for HTTPS.
DESK = f"FROM {BASE}\nRUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git && rm -rf /var/lib/apt/lists/*\n"


def run(argv, **more):
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, errors="replace", **more)


def must(argv, **more):
    done = run(argv, **more)
    if done.returncode:
        raise ValueError(f"{' '.join(map(str, argv))[:200]} failed: {(done.stderr or done.stdout).strip()[-1500:]}")
    return done.stdout


# Nobody edits twice in one second. Python and the make on macOS would miss the second edit. Never on the clock.
PAUSE = 1.1


class Here:
    """A folder with its own empty home. Tools come from this machine."""

    def __init__(self, root, source, tools, clock):
        self.root, self.clock_at, self.kept, self.mail = root, clock, root / "kept", root / "mail"
        self.mail.mkdir(parents=True)
        (root / "bin").mkdir()
        folders = [root / "bin"]
        for name, path in tools.items():
            if Path(path).name == name:  # some tools look for their library next to themselves, so no link
                folders.append(Path(path).parent)
            else:
                (root / "bin" / name).symlink_to(path)
        self.path = ":".join(dict.fromkeys(map(str, [*folders, "/usr/bin", "/bin", "/usr/sbin", "/sbin"])))
        shutil.copytree(source, self.kept / "app", symlinks=True)
        (self.kept / "home/tmp").mkdir(parents=True)
        self.live = self.kept

    def around(self):
        home = self.live / "home"
        return {"PATH": self.path, "HOME": str(home), "XDG_CACHE_HOME": str(home / "cache"),
                "TMPDIR": str(home / "tmp"), "LC_ALL": "C.UTF-8", "TZ": "UTC",
                **{key: os.environ[key] for key in ("HOMEBREW_PREFIX",) if key in os.environ}}  # where a Mac keeps its C libraries

    def keep(self):
        """What is here now is what every clean copy starts from."""

    def fresh(self):
        live = self.root / "live"
        if live.exists():
            must(["chmod", "-R", "u+w", live])  # Go writes its cache read-only
            for left in range(20, -1, -1):  # some builds tidy their cache in the background after they are done
                try:
                    shutil.rmtree(live)
                    break
                except OSError:
                    if not left:
                        raise
                    time.sleep(.5)
        must(["cp", "-R", self.kept, live])
        self.live = live

    def write(self, files):
        time.sleep(PAUSE)
        for name, text in files.items():
            (self.live / "app" / name).write_text(text)

    def shell(self, command):
        return must(["sh", "-c", command], cwd=self.live / "app", env=self.around())

    def clock(self, argv, *flags):
        return must([self.clock_at, *flags, "--", *argv], cwd=self.live / "app", env=self.around())

    def disk(self):
        return None

    def close(self):
        must(["chmod", "-R", "u+w", self.root])


class Box:
    """A container. Every clean copy is a new one, without a network."""

    def __init__(self, root, source, image, share):
        self.root, self.image, self.name, self.mail = root, image, None, root / "mail"
        self.share, self.images = share, []
        self.mail.mkdir(parents=True)
        self.start("bridge")
        must(["docker", "cp", f"{source}/.", f"{self.name}:/app"])

    def start(self, network):
        self.close(images=False)
        self.name = f"arena-{uuid.uuid4().hex[:12]}"
        must(["docker", "run", "-d", "--init", "--name", self.name, "--network", network, "-v", f"{self.share}:/arena:ro", "-v", f"{self.mail}:/mail",
              "-w", "/app", self.image, "sleep", "infinity"])

    def keep(self):
        self.image = f"arena/{self.name}"
        must(["docker", "commit", self.name, self.image])
        self.images.append(self.image)

    def fresh(self):
        self.start("none")

    def write(self, files):
        time.sleep(PAUSE)
        for name, text in files.items():
            must(["docker", "exec", "-i", self.name, "sh", "-c", 'cat > "$0"', name], input=text)

    def shell(self, command):
        return must(["docker", "exec", self.name, "sh", "-c", command])

    def clock(self, argv, *flags):
        return must(["docker", "exec", self.name, "/arena/clock", *flags, "--", *argv])

    def disk(self):
        """{path: bytes} of every file on this file system. Mounts are left out, and two names of one file count once."""
        return listing(self.shell(LIST))

    def close(self, images=True):
        if self.name:
            run(["docker", "rm", "-f", self.name])
            self.name = None
        if images and self.images:
            run(["docker", "rmi", "-f", *self.images])
            self.images = []


def build_image(folder, stage):
    tag = f"arena/{Path(folder).name}-{stage}"
    try:
        must(["docker", "build", "--pull", "--target", stage, "-t", tag, folder], timeout=1200)
    except subprocess.TimeoutExpired:
        raise ValueError(f"the image {stage} wasn't built after 20 minutes. Is a download stuck?") from None
    return tag


LIST = r"find / -xdev \( -type f -o -type l \) -printf '%i %s %p\0'"


def listing(text):
    files, seen = {}, set()
    for line in text.split("\0")[:-1]:
        inode, size, path = line.split(" ", 2)
        if inode not in seen:
            seen.add(inode)
            files[path] = int(size)
    return files


def extra(files, empty):
    """What was added to the empty image. Installing a package can also tidy up, and that earns nobody anything."""
    return {path: size - empty.get(path, 0) for path, size in files.items() if size > empty.get(path, 0)}


def empty_disk(image=BASE):
    return listing(must(["docker", "run", "--rm", image, "sh", "-c", LIST]))


def desk_disk():
    """The empty image with git. Nobody pays for these files when they work on a program."""
    must(["docker", "build", "--pull", "-t", "arena/desk", "-"], input=DESK)
    return empty_disk("arena/desk")


def compile_clock(share, container):
    """Static in a container, so it runs in every image."""
    if not container:
        must(["cc", "-O2", ENGINE / "clock.c", "-o", share / "clock"])
        return share / "clock"
    must(["docker", "build", "--pull", "-t", "arena/clock", ENGINE])
    must(["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{share}:/out", "arena/clock", "cp", "/clock", "/out/clock"])
    return share / "clock"
