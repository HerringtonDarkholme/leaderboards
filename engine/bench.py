"""Clocks every skin of every fighter on the same jobs, in the same session, one after another.

Twenty jobs are timed and four chores only have to be right. A program reads one question per
line and answers it before it gets the next one, so the clock stands outside and nobody can
work ahead. Every round does this for every skin, in a new order:
  cold     a clean copy, one edited number, build, and all 20 jobs right on tiny questions
  warm     another edited number, the same command, with whatever the first run left behind
  still    the same command again with nothing changed
  test     cold and warm once more, but the fighter's own 20 unit tests have to pass instead
  startup  five fresh programs, each answering one tiny question
  jobs     one fresh program per job, asked for at least a second
The arena supplies the questions and checks every answer. A fighter supplies only code.
"""
from __future__ import annotations
import datetime as dt
import hashlib
import json
from multiprocessing import Pool
import os
from pathlib import Path
import platform
import random
import re
import shlex
import shutil
import statistics
import tempfile
import time

from engine import code, oracle, place

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "fighters"
SEASON = ROOT / "docs/data/season.json"
RULES = ("engine/bench.py", "engine/place.py", "engine/clock.c", "engine/oracle.py", "engine/code.py")
GROUPS = {
    "Numbers": ("mix", "nbody", "matrix", "sieve"),
    "Data": ("sort", "words", "route", "life"),
    "Objects": ("trees", "shapes", "lru", "snapshots"),
    "Text and tools": ("parse", "vm", "markdown", "squeeze"),
    "Library": ("regex", "bigint", "json", "digest"),
}
JOBS = [job for group in GROUPS.values() for job in group]
CHORES = ("csv", "base64", "dates", "files")
SIZES = {"mix": "1000000", "nbody": "20000", "matrix": "120", "sieve": "1000000", "sort": "100000", "words": "50000", "route": "20000",
         "life": "128 20", "trees": "14 4", "shapes": "500000", "lru": "1000 100000", "snapshots": "10000", "parse": "4000 40", "vm": "50000",
         "markdown": "3000", "squeeze": "100000", "regex": "20000", "bigint": "200 40", "json": "5000", "digest": "400000 2000",
         "csv": "2000", "base64": "5000", "dates": "500", "files": "500"}
TINY = {"mix": "50", "nbody": "10", "matrix": "8", "sieve": "1000", "sort": "100", "words": "100", "route": "50", "life": "16 4", "trees": "4 2",
        "shapes": "2000", "lru": "10 200", "snapshots": "50", "parse": "50 2", "vm": "50", "markdown": "40", "squeeze": "200", "regex": "50",
        "bigint": "5 2", "json": "20", "digest": "100 3", "csv": "20", "base64": "100", "dates": "20", "files": "20"}
SEEDS = [(2774813107 + n * 7919) % 2**32 for n in range(24)]
ASK_S, LEAST, LIMIT_S, STARTS, EXTRAS = 1, 5, 300, 5, 3
LOOPS = 1 + 10  # the dev loop from a clean copy, then with everything warm. Their sum is the reading
FIELDS = {"safety", "name", "url", "skins"}
SKIN = {"name", "how", "tools", "version", "says", "fetch", "packages", "dev", "release", "ships"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- cards

def check(lang, card, folder):
    """One folder is one language. Each way to run it is a skin, and every skin is clocked on its own."""
    need(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", lang), f"{lang}: use lower case letters, digits and dashes")
    need(set(card) == FIELDS, f"{lang}: fighter.json needs exactly {', '.join(sorted(FIELDS))}")
    for key in ("name", "url"):
        need(isinstance(card[key], str) and 0 < len(card[key]) <= 90, f"{lang}: {key} must be a short text")
    need(card["url"].startswith("https://"), f"{lang}: url must start with https://")
    need(isinstance(card["skins"], dict) and card["skins"], f"{lang}: skins needs at least one way to run")
    files = code.sources(folder)
    need(sum(f.stat().st_size for f in files) <= 1 << 20, f"{lang}: keep the source under 1 MiB")
    hits = sum(f.read_text(errors="replace").count(str(oracle.SALT)) for f in files)
    need(hits == 1, f"{lang}: the source must contain {oracle.SALT} exactly once, it has {hits}. The dev loop changes it")
    wanted = sorted(oracle.CHANGES)
    need(sorted(p.stem.lower() for p in code.changes(folder)) == wanted, f"{lang}: changes/ needs one file each for {', '.join(wanted)}")
    check_tests(lang, folder)
    need(isinstance(card["safety"], dict) and set(card["safety"]) == {"types", "memory"} and all(isinstance(v, str) and 0 < len(v) <= 90 for v in card["safety"].values()),
         f"{lang}: safety must say, in a few words each, what checks types and what guards memory")
    for kind, what in (("types", "a type mistake"), ("memory", "a read past the end of an array")):
        need(code.broken(folder, kind), f"{lang}: broken/{kind}/ needs a copy of one source file with {what} in it")
        for path in code.broken(folder, kind):
            code.original(folder, path)
    dockerfile = Path(folder) / "Dockerfile"
    stages = re.findall(r"(?mi)^FROM .+ AS (\S+)$", dockerfile.read_text()) if dockerfile.is_file() else []
    for name, skin in card["skins"].items():
        check_skin(f"{lang}-{name}", skin)
        for stage in (f"{name}-dev", f"{name}-app"):
            need(stage in stages, f"{lang}: the Dockerfile needs a stage called {stage}")
    return {f"{lang}-{name}": {**skin, "lang": lang, "kit": name, "skin": skin["name"], "name": card["name"], "url": card["url"]}
            for name, skin in card["skins"].items()}


def check_tests(lang, folder):
    """One file per job, and in it the right answers to that job's three cases. Returns {job: (file, answers)}."""
    texts, found = {p.relative_to(folder).as_posix(): p.read_text(errors="replace") for p in code.tests(folder)}, {}
    for job in (*JOBS, *CHORES):
        wants = [f"0x{oracle.answer(question)}" for question in cases(job)]
        homes = {next((name for name, text in texts.items() if want in text), None) for want in wants}
        need(None not in homes and len(homes) == 1 and all(sum(text.count(want) for text in texts.values()) == 1 for want in wants),
             f"{lang}: the unit test of {job} must expect each of these once, in one file: " + ", ".join(f"{q} is {w}" for q, w in zip(cases(job), wants)))
        found[job] = (homes.pop(), wants)
    need(len({name for name, _ in found.values()}) == len(found), f"{lang}: every job needs a test file of its own")
    return found


def check_skin(ident, card):
    need(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", ident), f"{ident}: use lower case letters, digits and dashes")
    need(isinstance(card, dict) and set(card) == SKIN, f"{ident}: a skin needs exactly {', '.join(sorted(SKIN))}")
    short = lambda text: isinstance(text, str) and 0 < len(text) <= 300
    for key in ("name", "how", "says", "version"):
        need(short(card[key]), f"{ident}: {key} must be a short text")
    for key in ("fetch", "packages"):
        need(card[key] is None or short(card[key]), f"{ident}: {key} must be a command or null")
    need(card["tools"] and all(re.fullmatch(r"[A-Za-z0-9._+-]+", t) for t in card["tools"]), f"{ident}: tools are bare command names")
    for key in ("dev", "release"):
        steps = {"check", "build", "run", "test"} if key == "dev" else {"build", "run"}
        need(isinstance(card[key], dict) and set(card[key]) == steps, f"{ident}: {key} needs exactly {', '.join(sorted(steps))}")
        for step in steps & {"check", "build"}:
            need(card[key][step] is None or short(card[key][step]), f"{ident}: {key} {step} must be a command or null")
        need(all(short(card[key][step]) for step in steps - {"check", "build"}), f"{ident}: {key} run and test must be commands")
    need(card["dev"]["check"] or card["dev"]["build"], f"{ident}: types have to be checked before anything runs, by the build or by a check command. That is the bar to get in")
    need(card["ships"] and all(short(p) and not p.startswith("/") and ".." not in p for p in card["ships"]), f"{ident}: ships must stay inside the folder")


def pins(card):
    """What the numbers depend on. A fighter can change its name or slogan without a new season."""
    said = json.dumps({key: card[key] for key in ("tools", "fetch", "dev", "release", "ships")}, sort_keys=True)
    home = HOME / card["lang"]
    return {"commands": hashlib.sha256(said.encode()).hexdigest(),
            **{p.relative_to(home).as_posix(): digest(p) for p in [*code.files(home), *code.changes(home), *code.broken(home, "types"), *code.broken(home, "memory"), home / "Dockerfile"]}}


def load():
    """Every skin of every language, by id: c-gcc, c-clang, go-gc."""
    found = {}
    for path in sorted(HOME.glob("*/fighter.json")):
        skins = check(path.parent.name, json.loads(path.read_text()), path.parent)
        need(not found.keys() & skins, f"{path.parent.name}: a skin has the id of another one")
        found |= skins
    return found


def pick(roster, wanted):
    """"c" means every skin of C. "c-gcc" means that one."""
    ids = [k for k, card in roster.items() if not wanted or k in wanted or card["lang"] in wanted]
    known = set(roster) | {card["lang"] for card in roster.values()}
    need(set(wanted or ()) <= known, f"unknown fighters: {sorted(set(wanted or ()) - known)}")
    return sorted(ids)


def find(tool, override=None):
    path = shutil.which(override or tool)
    if not path:
        return None
    path = str(Path(path).absolute())
    if tool in ("rustc", "cargo") and (Path(path).parent / "rustup").is_file():  # the shim needs the real home folder, and fighters don't get one
        path = place.must([Path(path).parent / "rustup", "which", tool]).strip()
    return path


# ---- questions

def salt(rnd, step):
    """A number nobody has seen, for the edit."""
    return oracle.SALT + 8 * (LOOPS * rnd + step + 1)


def tiny(jobs=(*JOBS, *CHORES)):
    return [f"{job} {SEEDS[0]} {TINY[job]}" for job in jobs]


def cases(job):
    """What every language's unit test of this job asks."""
    return [f"{job} {seed} {TINY[job]}" for seed in (1, 9, 2026)]


def full(job):
    return [f"{job} {seed} {SIZES[job]}" for seed in SEEDS]


def answers():
    """Slow, so it happens before any clock runs. The dev loop asks only small questions."""
    asked = [question for job in JOBS for question in full(job)]
    with Pool() as pool:
        return dict(zip(asked, pool.map(oracle.answer, asked, chunksize=4)))


# ---- one skin

class Fighter:
    """Two places: `dev` starts over every round, `ring` holds the release build."""

    def __init__(self, root, ident, card, tools, share, container, known, log=lambda *a, **k: None):
        self.log, self.since = log, time.monotonic()
        self.ident, self.card, self.known, self.container = ident, card, known, container
        source = root / "source"
        home = HOME / card["lang"]
        if container:  # nothing left over from this machine goes in
            for path in code.files(home):
                (source / path.relative_to(home)).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, source / path.relative_to(home))
            image = place.build_image(home, f"{card['kit']}-dev")
            self.make = lambda name, image=image: place.Box(root / name, source, image, share)
        else:
            shutil.copytree(home, source, ignore=shutil.ignore_patterns("fighter.json", "Dockerfile", "changes", *code.OUTPUTS - {"lib", "testlib", "node_modules"}))
            self.make = lambda name: place.Here(root / name, source, tools, share / "clock")
        self.root = root
        self.salted = next((p.relative_to(source).as_posix(), p.read_text()) for p in source.rglob("*")
                           if p.is_file() and str(oracle.SALT) in p.read_text(errors="replace"))
        self.tests = {job: (name, (source / name).read_text(), wants) for job, (name, wants) in check_tests(card["lang"], home).items()}
        self.dev, self.ring = self.make("dev"), self.make("ring")
        for spot in (self.dev, self.ring):
            if card["fetch"]:
                spot.shell(card["fetch"])
            spot.keep()
        self.done("unpacked")

    def done(self, step):
        """Says how long a step took, so that a slow one is not taken for a stuck one."""
        now = time.monotonic()
        self.log(f"{self.ident}: {step} in {now - self.since:.0f} s", flush=True)
        self.since = now

    def ask(self, spot, argv, questions, seconds=0, tree=False, answer=oracle.right, limit=LIMIT_S):
        """Runs one command on these questions. Raises when an answer is wrong or late."""
        mail = spot.mail
        (mail / "questions").write_text("".join(q + "\n" for q in questions))
        seen = "/mail" if self.container else mail
        said = spot.clock(argv, *(["-t"] if tree else []), f"{seen}/questions", str(seconds), str(LEAST), str(limit), f"{seen}/errors")
        *lines, end = said.splitlines()
        wall, cpu, peak, family, status, signal = map(int, end.split()[1:])
        since, took, words = [], [], []
        for line in lines:
            a, b, *word = line.split(" ", 2)
            since.append(int(a))
            took.append(int(b))
            words.append(word[0] if word else "")
        for n, word in enumerate(words):
            question = questions[n % len(questions)]
            need(answer(question, word), f"{question}: wrong answer {word[:40]!r}")
        if status or signal or len(words) < len(questions) and not seconds or seconds and len(words) < LEAST:
            errors = (mail / "errors").read_text(errors="replace").strip()[-4000:]
            raise ValueError(f"exit {status}, signal {signal} after {len(words)} answers: {errors}")
        return {"since": since, "took": took, "wall": wall, "cpu": cpu, "peak": peak, "family": family}

    def loop(self, number, tree=False):
        """One edit, then all a developer waits for: checks, build, 24 unit tests, and 24 right answers.

        Returns the time of the last answer, or the memory of everything together."""
        if number:
            self.edit(number)
            self.number = number
        command = f"{{ {self.steps('check', 'build', 'test')}; }} </dev/null >&2 && exec {self.card['dev']['run']}"
        done = self.ask(self.dev, ["sh", "-c", command], tiny(), tree=tree, answer=lambda q, said: oracle.right(q, said, self.number))
        return done["family"] if tree else done["since"][-1]

    def edit(self, number, broken=None):
        """Changes one number in the code, and what the unit test that goes with it expects."""
        name, text = self.salted
        files = {name: text.replace(str(oracle.SALT), str(number))}
        for job in {"mix", broken or "mix"}:
            at, words, wants = self.tests[job]
            for question, want in zip(cases(job), wants):
                words = words.replace(want, f"0x{oracle.answer(question, number)}")
            files[at] = words
        if broken:  # one digit off, in one of the three
            at, words, wants = self.tests[broken]
            wrong = wants[len(broken) % 3]
            files[at] = words.replace(wrong, wrong[:2] + format(int(wrong[2], 16) ^ 4, "x") + wrong[3:])
        self.dev.write(files)

    def steps(self, *names):
        """These commands of the manifest in a row, stopping at the first that fails."""
        return " && ".join(f"{{ {self.card['dev'][name]}; }}" for name in names if self.card["dev"][name])

    def passes(self, *names):
        """Whether these steps are happy with the code as it is now."""
        try:
            self.ask(self.dev, ["sh", "-c", f"{{ {self.steps(*names)}; }} </dev/null >&2"], [])
        except ValueError as problem:
            self.said = problem
            return False
        return True

    def try_tests(self):
        """A test that can't fail is no test. Each one gets a wrong answer to expect, once, and has to notice."""
        self.dev.fresh()
        if not self.passes("check", "build", "test"):
            raise ValueError(f"the checks or the unit tests fail: {self.said}")
        for job in (*JOBS, *CHORES):
            self.edit(oracle.SALT, broken=job)
            need(not self.passes("test"), f"the unit test of {job} passes with a wrong answer in it")
            self.dev.write({self.tests[job][0]: self.tests[job][1]})

    def try_checks(self):
        """The bar to get in: a type mistake is caught before anything runs, and a read past the end never goes unnoticed."""
        home = HOME / self.card["lang"]
        gate = "check" if self.card["dev"]["check"] else "build"
        for kind, names in (("types", (gate,)), ("memory", ("check", "build", "test"))):
            for path in code.broken(home, kind):
                self.dev.fresh()
                twin = code.original(home, path)
                self.dev.write({twin.relative_to(home).as_posix(): path.read_text()})
                need(not self.passes(*names), f"nothing noticed the mistake in broken/{kind}/{path.name}")

    def prepare(self):
        """The things measured once: the release build, the disk and the memory of a cold loop."""
        release, out = self.card["release"], {}
        builds = []
        if release["build"]:
            for _ in range(EXTRAS):
                self.ring.fresh()
                (self.ring.mail / "questions").write_text("")
                done = self.ask(self.ring, ["sh", "-c", f"{release['build']} >&2"], [], tree=True, limit=2 * LIMIT_S)
                builds.append([done["wall"], done["family"]])
        else:
            self.ring.fresh()
        self.argv = shlex.split(release["run"])
        self.ask(self.ring, self.argv, tiny(), answer=oracle.right)  # chores too
        self.done("release builds and right answers")
        self.try_changes()
        self.done("change requests")
        self.try_tests()
        self.done("unit tests, each with a wrong answer once")
        self.try_checks()
        self.done("a type mistake and a read past the end")
        cold = []
        for n in range(EXTRAS):
            self.dev.fresh()
            cold.append(self.loop(salt(n, 0), tree=True))
        self.done("cold loops")
        out = {"release": builds, "cold_memory": cold, "disk": self.disk()}
        self.done("disk")
        return out

    def try_changes(self):
        """Every change request has to work before its size counts."""
        home, dev = HOME / self.card["lang"], self.card["dev"]
        self.dev.fresh()
        self.dev.write({code.original(home, change).relative_to(home).as_posix(): change.read_text() for change in code.changes(home)})
        command = f"{dev['build']} </dev/null >&2 && exec {dev['run']}" if dev["build"] else f"exec {dev['run']}"
        self.ask(self.dev, ["sh", "-c", command], oracle.CHANGE_QUESTIONS, answer=lambda q, said: said == oracle.changed(q))

    def disk(self):
        """[the app itself, what it needs to run, the whole workshop]. The first two beyond the empty image, the workshop beyond that image with git."""
        if not self.container:
            return None
        empty = place.empty_disk()
        workshop = sum(place.extra(self.dev.disk(), place.desk_disk()).values())
        parcel = self.root / "parcel"
        parcel.mkdir()
        for path in self.card["ships"]:
            (parcel / path).parent.mkdir(parents=True, exist_ok=True)
            place.must(["docker", "cp", f"{self.ring.name}:/app/{path}", parcel / path])
        app = place.Box(self.root / "app", parcel, place.build_image(HOME / self.card["lang"], f"{self.card['kit']}-app"), self.ring.share)
        try:
            app.keep()
            app.fresh()
            added = place.extra(app.disk(), empty)
            own = sum(size for path, size in added.items() if path.startswith("/app/"))
            self.ask(app, self.argv, tiny())  # proof that nothing is missing
        finally:
            app.close()
        return [own, sum(added.values()) - own, workshop]

    def fight(self, rnd):
        self.dev.fresh()
        out = {"loop": [self.loop(salt(rnd, step)) for step in range(LOOPS)], "still": self.loop(None)}
        starts = [self.ask(self.ring, self.argv, tiny(["mix"])) for _ in range(STARTS)]
        out["startup"] = [[s["since"][0], s["peak"]] for s in starts]
        out["jobs"] = {}
        for job in JOBS:
            done = self.ask(self.ring, self.argv, full(job), ASK_S, answer=lambda q, said: self.right(q, said))
            took = done["took"]
            curve = [took[2**n - 1] for n in range(20) if 2**n <= len(took)]
            out["jobs"][job] = [round(statistics.median(took[len(took) // 2:])), done["peak"], done["cpu"], done["wall"], len(took), curve]
        return out

    def right(self, question, said):
        want = self.known[question]
        return said == want or question.startswith("nbody ") and oracle.right(question, said)

    def close(self):
        for spot in (self.dev, self.ring):
            spot.close()


# ---- a season

def order(ids, rounds):
    """A shuffled card, then the same card backwards, so nobody always goes first."""
    rng, out = random.Random(20261230), []
    while len(out) < rounds:
        card = sorted(ids)
        rng.shuffle(card)
        out += [card, card[::-1]]
    return out[:rounds]


def machine(container):
    if platform.system() == "Darwin":
        cpu = place.must(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"]).strip()
        name = "macOS " + platform.mac_ver()[0]
    else:
        # ARM processors only have a name in lscpu.
        found = re.search(r"(?m)^\s*model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text() + place.run(["lscpu"]).stdout, re.I)
        cpu, name = found[1].strip() if found else "unknown CPU", platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
    env = os.environ
    run = f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}" if env.get("GITHUB_ACTIONS") else None
    return {"system": name, "arch": platform.machine(), "cpu": cpu, "cpus": os.cpu_count(), "ci_run": run,
            "image": place.BASE if container else None}


def season(ids=None, rounds=15, overrides=None, container=False, log=print):
    roster, overrides = load(), overrides or {}
    ids = pick(roster, ids)
    known = answers()
    data = {"schema": 2, "machine": machine(container), "rules": {name: digest(ROOT / name) for name in RULES}, "rounds": rounds,
            "answers": {job: [known[q] for q in full(job)] for job in JOBS}, "yardstick": [], "absent": {}, "order": [], "code": {}, "fighters": {}, "runs": []}
    with tempfile.TemporaryDirectory(prefix="arena-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp).resolve()
        share = tmp / "share"
        share.mkdir()
        place.compile_clock(share, container)
        fighters = {}
        try:
            for ident in ids:
                card, tools = roster[ident], {}
                hide = lambda text: scrub(str(text), tmp / ident, tools)
                try:
                    if not container:
                        tools = {t: find(t, overrides.get(f"{ident}:{t}")) for t in card["tools"]}
                        missing = [t for t, path in tools.items() if not path]
                        need(not missing, f"not installed: {', '.join(missing)}")
                    fighter = Fighter(tmp / ident, ident, card, tools, share, container, known, log)
                    fighters[ident] = fighter
                    version = fighter.dev.shell(f"{card['version']} 2>&1").strip().splitlines()[0][:120]
                    need(card["says"] in version, f"its version line says {version!r}, not {card['says']!r}")
                    once = fighter.prepare()
                    data["fighters"][ident] = {"version": version, "packages": packages(fighter), "pins": pins(card), **once}
                    log(f"{ident}: ready", flush=True)
                except (ValueError, OSError) as problem:
                    data["absent"][ident] = hide(problem)[:600]
                    if ident in fighters:
                        fighters.pop(ident).close()
                    log(f"{ident}: {data['absent'][ident]}", flush=True)
            need(fighters, "nobody could fight:\n" + "\n".join(f"{k}: {v}" for k, v in data["absent"].items()))
            for lang in sorted({roster[k]["lang"] for k in fighters}):
                data["code"][lang] = code.measure(HOME / lang)
            data["order"] = order(fighters, rounds)
            data["started"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            for rnd, card in enumerate(data["order"]):
                data["yardstick"].append([int(n) for n in fighters[card[0]].ring.clock([], "-y").split()])
                for ident in card:
                    row = {"round": rnd, "fighter": ident}
                    try:
                        row |= fighters[ident].fight(rnd)
                    except ValueError as problem:
                        row["error"] = scrub(str(problem), tmp / ident, {})[:600]
                    data["runs"].append(row)
                log(f"round {rnd + 1} of {rounds}", flush=True)
            data["finished"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        finally:
            for fighter in fighters.values():
                fighter.close()
    return data


def packages(fighter):
    """The exact versions that took part. The files only name ranges, and CI resolves them."""
    if not fighter.card["packages"]:
        return []
    try:
        return sorted({line.strip()[:120] for line in fighter.dev.shell(fighter.card["packages"]).splitlines() if line.strip()})[:40]
    except ValueError:
        return []


def scrub(text, root, tools):
    """Error text can hold local paths. Those stay home."""
    for old, new in [(str(root), "<box>"), *((path, f"<{t}>") for t, path in tools.items() if path), (str(ROOT), "<repo>"), (str(Path.home()), "<home>")]:
        text = text.replace(old, new)
    return text
