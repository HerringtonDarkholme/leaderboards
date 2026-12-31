import copy
from html import escape
import importlib.util
import json
import math
import re
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from engine import bench, ci, code, look, oracle, page, place, report, review, roster, score, season as seasons

spec = importlib.util.spec_from_file_location("pretend", Path(__file__).with_name("pretend.py"))
pretend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pretend)

SEASON = roster.published() if bench.SEASON.exists() else pretend.season()
GO = bench.HOME / "go"


def card(folder=GO, skin=None, **change):
    """Go's card with something changed, checked."""
    data = json.loads((GO / "fighter.json").read_text())
    if skin:
        data["skins"]["gc"] |= skin
    return bench.check("go", {**data, **change}, folder)


class ScoreTests(unittest.TestCase):
    def test_five_times_faster_beats_a_slightly_slower_build(self):
        five, bit = math.log(5) / math.log(8), math.log(1.1) / math.log(8)
        result = score.match([bit, 0, 0, 0, 0, 0], [0, 0, 0, five, 0, 0], "b==a==")
        self.assertEqual(result["winner"], 0)
        self.assertGreater(result["score"], 55)

    def test_one_round_cannot_win_everything(self):
        full = score.match([0] * 6, [1] + [0] * 5, "a=====")
        self.assertEqual(full, score.match([0] * 6, [50] + [0] * 5, "a====="))
        self.assertIsNone(score.match([0] * 6, [.05] + [0] * 5, "a=====")["winner"])
        self.assertEqual(score.match([0] * 6, [1] * 6, "aaaaaa")["score"], 100)

    def test_only_the_same_number_is_a_dead_heat(self):
        self.assertEqual([score.verdict(.2, .2001), score.verdict(.2001, .2), score.verdict(.2, .2)], ["a", "b", "="])
        self.assertEqual([score.verdict(None, .2), score.verdict(.2, None), score.verdict(None, None)], ["="] * 3)

    def test_the_results_page_is_only_sure_of_a_clear_gap_over_enough_runs(self):
        near, far = [i % 3 / 100 for i in range(10)], [.2 + i % 3 / 100 for i in range(10)]
        self.assertTrue(score.sure(near, far))
        self.assertFalse(score.sure(far, near))
        self.assertFalse(score.sure(near, [v + .005 for v in near]))
        self.assertFalse(score.sure(near[:7], far[:7]))
        self.assertFalse(score.sure([0] * 10, [-.3, .3] * 5))

    def test_the_interval_really_is_95_percent(self):
        for n in range(8, 31):
            low, _ = score.interval(range(n))
            outside = 2 * sum(math.comb(n, k) for k in range(low + 1)) / 2**n
            self.assertLessEqual(outside, .05, n)

    def test_a_language_does_not_count_twice_because_it_has_two_skins(self):
        loads = {"c-a": [.5] * 6, "c-b": [.4] * 6, "x-x": [0] * 6, "y-y": [1] * 6}
        call = lambda a, b: "".join("a" if x < y else "b" if y < x else "=" for x, y in zip(loads[a], loads[b]))
        rows, scores = score.ladder(loads, {k: k[0] for k in loads}, call)
        self.assertEqual([(r["id"], r["skin"]) for r in rows], [("x", "x-x"), ("c", "c-b"), ("y", "y-y")])
        self.assertAlmostEqual(scores["x-x"], (72.5 + 100) / 2, places=1)


class OracleTests(unittest.TestCase):
    def test_answers_are_eight_hex_digits(self):
        self.assertRegex(oracle.answer("mix 1 50"), r"^[0-9a-f]{8}$")

    def test_every_program_has_an_answer_that_depends_on_the_seed(self):
        for job, size in bench.TINY.items():
            with self.subTest(job):
                self.assertGreater(len({oracle.answer(f"{job} {seed} {size}") for seed in (1, 200, 3000)}), 1)

    def test_the_edited_number_changes_the_answer(self):
        self.assertEqual(len({oracle.answer("mix 1 50", bench.salt(n, 0)) for n in range(20)}), 20)

    def test_every_change_request_changes_something(self):
        for question in oracle.CHANGE_QUESTIONS:
            if question.split()[0] in oracle.CHANGES:
                with self.subTest(question):
                    self.assertRegex(oracle.changed(question), r"^[0-9a-f]{8}$")
        for job in oracle.CHANGES:
            asked = [q for q in oracle.CHANGE_QUESTIONS if q.startswith(job + " ")]
            self.assertTrue(any(oracle.changed(q) != oracle.answer(q) for q in asked), job)


class CodeTests(unittest.TestCase):
    def test_tokens_match_the_published_tokenizer(self):
        for text, want in (("hello world", 2), ("", 0), ("tiktoken is great!", 6)):
            self.assertEqual(len(code.tokens(text)), want, text)

    def test_distance_counts_added_and_removed_tokens(self):
        self.assertEqual(code.distance([1, 2, 3], [1, 2, 3]), 0)
        self.assertEqual(code.distance([1, 2, 3], [1, 4, 3]), 2)
        self.assertEqual(code.distance([], [1, 2]), 2)


class CardTests(unittest.TestCase):
    def test_every_fighter_in_the_repo_is_valid(self):
        cards = bench.load()
        self.assertGreaterEqual(len({c["lang"] for c in cards.values()}), 9)
        self.assertIn("c-gcc", cards)
        self.assertEqual(bench.pick(cards, ["c"]), ["c-clang", "c-gcc"])

    def test_bad_cards_are_refused_with_a_reason(self):
        card()
        for change, words in (({"extra": 1}, "needs exactly"), ({"url": "http://x"}, "https"), ({"skins": {}}, "at least one"),
                              ({"skin": {"tools": ["/bin/sh"]}}, "bare command"), ({"skin": {"ships": ["../x"]}}, "inside"),
                              ({"skin": {"release": {"run": "x"}}}, "needs exactly build, run"), ({"skin": {"says": ""}}, "short text")):
            with self.subTest(change), self.assertRaisesRegex(ValueError, words):
                card(**change)

    def test_the_salt_must_be_there_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "main.go").write_text("package main")
            with self.assertRaisesRegex(ValueError, "exactly once"):
                card(tmp)

    def test_every_job_has_its_own_unit_test(self):
        for card in sorted(bench.HOME.glob("*/fighter.json")):
            homes = bench.check_tests(card.parent.name, card.parent)
            self.assertEqual(len({home for home, _ in homes.values()}), 24, card.parent.name)
        with tempfile.TemporaryDirectory() as tmp:
            for test in code.tests(GO):
                into = Path(tmp) / test.relative_to(GO)
                into.parent.mkdir(parents=True, exist_ok=True)
                text = test.read_text()
                into.write_text(text.replace("0x", "0y", 1) if test.name.startswith("vm") else text)
            with self.assertRaisesRegex(ValueError, "unit test of vm must expect"):
                bench.check_tests("go", Path(tmp))

    def test_unit_tests_are_not_counted_as_source(self):
        self.assertTrue(code.tests(GO))
        self.assertFalse(set(code.tests(GO)) & set(code.sources(GO)))

    def test_disk_counts_what_was_added_and_nothing_twice(self):
        empty = place.listing("1 10 /etc/a\0002 50 /var/log\000")
        self.assertEqual(empty, {"/etc/a": 10, "/var/log": 50})
        full = place.listing("1 12 /etc/a\0002 5 /var/log\0003 100 /app/x\0003 100 /app/same file\000")
        self.assertEqual(place.extra(full, empty), {"/etc/a": 2, "/app/x": 100})

    def test_nobody_always_goes_first(self):
        cards = bench.order(list("abcdef"), 10)
        self.assertEqual(cards[0], cards[1][::-1])
        self.assertGreater(len({c[0] for c in cards}), 3)


class ClockTests(unittest.TestCase):
    """The clock against programs that behave, stall and crash."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        place.compile_clock(cls.root, False)
        (cls.root / "questions").write_text("one\ntwo\n")

    def ask(self, script, seconds=0, limit=5):
        said = place.must([self.root / "clock", self.root / "questions", seconds, 5, limit, self.root / "errors", "--", "sh", "-c", script])
        *lines, end = said.splitlines()
        return [line.split(" ", 2) for line in lines], end.split()

    def test_every_answer_is_timed(self):
        lines, end = self.ask("while read x; do sleep .02; echo $x; done")
        self.assertEqual([line[2] for line in lines], ["one", "two"])
        self.assertTrue(all(int(line[1]) >= 20_000_000 for line in lines))
        self.assertEqual(end[0], "end")
        self.assertGreater(int(end[3]), 0)
        self.assertEqual(end[5:], ["0", "0"])

    def test_it_asks_again_until_there_are_enough_answers(self):
        lines, _ = self.ask("while read x; do echo $x; done", seconds=.05)
        self.assertGreaterEqual(len(lines), 5)
        self.assertEqual([line[2] for line in lines[:4]], ["one", "two", "one", "two"])

    def test_a_crash_and_a_stall_are_both_noticed(self):
        lines, end = self.ask("read x; echo $x; exit 3")
        self.assertEqual((len(lines), end[5]), (1, "3"))
        lines, end = self.ask("sleep 30", limit=1)
        self.assertEqual(lines, [])
        self.assertNotEqual(end[5:], ["0", "0"])
        self.assertLess(int(end[1]), 10_000_000_000)


@unittest.skipUnless(bench.SEASON.exists(), "no season yet")
class SeasonTests(unittest.TestCase):
    def test_the_published_season_checks_out(self):
        self.assertEqual(seasons.verify(SEASON), len(bench.JOBS) * len(bench.SEEDS))

    def test_a_touched_season_is_refused(self):
        def wrong(d): d["answers"]["mix"][0] = "00000000"
        def short(d): d["runs"].pop()
        def swap(d): d["order"][0].reverse()
        def rules(d): d["rules"]["engine/bench.py"] = "0" * 64
        def source(d): next(iter(d["fighters"].values()))["pins"]["commands"] = "0" * 64
        def empty(d): next(r for r in d["runs"] if "jobs" in r)["loop"][3] = 0
        def size(d): next(iter(d["code"].values()))["tokens"] -= 1
        def slow(d): next(iter(d["parts"].values()))["yardstick"] = [[2 * n for n in row] for row in next(iter(d["parts"].values()))["yardstick"]]
        for act, words in ((wrong, "answers are wrong"), (short, "missing"), (swap, "order"), (rules, "other rules"), (source, "changed since"), (empty, "empty reading"), (size, "counted differently"), (slow, "yardstick")):
            data = copy.deepcopy(SEASON)
            act(data)
            with self.subTest(act.__name__), self.assertRaisesRegex(ValueError, words):
                seasons.verify(data)

    def test_no_local_paths_or_names_are_published(self):
        self.assertNotIn(str(Path.home()), bench.SEASON.read_text())

    def test_one_failure_means_no_numbers_at_all(self):
        data = copy.deepcopy(SEASON)
        run = next(r for r in data["runs"] if "jobs" in r)
        run["error"] = "wrong answer"
        self.assertNotIn(run["fighter"], roster.results(data)["parts"])


class MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.whole = pretend.season()

    def alone(self, *langs, day=1):
        """The pretend season as CI makes it: every language by itself."""
        whole, cards, out = self.whole, bench.load(), []
        for lang in langs:
            mine = {k: v for k, v in whole["fighters"].items() if cards[k]["lang"] == lang}
            order = bench.order(mine, whole["rounds"])
            runs = {(r["round"], r["fighter"]): r for r in whole["runs"]}
            when = f"2000-01-0{day}T00:00:00+00:00"
            out.append(copy.deepcopy({**whole, "schema": 2, "rules": seasons.rules(), "answers": {}, "fighters": mine, "order": order, "started": when, "finished": when,
                                      "machine": {**whole["machine"], "ci_run": f"run/{lang}/{day}"},
                                      "code": {lang: whole["code"][lang]}, "runs": [runs[n, i] for n, card in enumerate(order) for i in card]}))
        return out

    def merge(self, *args):
        self.said = []
        return seasons.merge(*args, log=self.said.append)

    def test_languages_measured_apart_make_one_season(self):
        season = self.merge(self.alone("go", "c", "python"))
        self.assertEqual(list(season["parts"]), ["c", "go", "python"])
        self.assertEqual([(r["round"], r["fighter"]) for r in season["runs"]], [(n, i) for n, card in enumerate(season["order"]) for i in card])
        self.assertIn("machines of the same kind", report.build(season))
        roster.table(season)
        with mock.patch.object(bench, "answers", dict), mock.patch.object(bench, "JOBS", []):
            season["runs"] = [{"round": r["round"], "fighter": r["fighter"], "error": "not looked at here"} for r in season["runs"]]
            self.assertEqual(seasons.verify(season), 0)

    def test_a_new_language_joins_without_touching_the_others(self):
        old = self.merge(self.alone("go", "c", "python"))
        self.assertNotIn("go", seasons.due([old], self.said.append))
        self.assertIn("zig", seasons.due([old], self.said.append))
        both = self.merge(self.alone("zig", day=2), [old])
        self.assertEqual(list(both["parts"]), ["c", "go", "python", "zig"])
        self.assertEqual(both["parts"]["go"], old["parts"]["go"])
        self.assertEqual([r for r in both["runs"] if r["fighter"] != "zig-zig"], old["runs"])
        self.assertEqual((both["finished"][:10], both["parts"]["zig"]["ci_run"]), ("2000-01-02", "run/zig/2"))
        self.assertEqual(self.merge(self.alone("go", "c", "python") + self.alone("zig", day=2)), both, "all at once or one by one, it's the same season")
        self.assertEqual(self.merge([], [both]), both)

    def test_the_newest_numbers_of_a_language_count(self):
        old, newer = self.merge(self.alone("go", "c")), self.merge(self.alone("go", day=3), [self.merge(self.alone("c", "zig", day=2))])
        for given in ([old, newer], [newer, old]):
            parts = self.merge([], given)["parts"]
            self.assertEqual({lang: part["finished"][9] for lang, part in parts.items()}, {"c": "2", "go": "3", "zig": "2"})

    def test_a_changed_language_leaves_alone(self):
        def source(d): d["fighters"]["go-gc"]["pins"]["commands"] = "0" * 64
        def size(d): d["code"]["go"]["tokens"] += 1
        def skin(d): d["fighters"]["go-other"] = d["fighters"].pop("go-gc"); d["parts"]["go"]["fighters"] = ["go-other"]
        for act, words in ((source, "source or commands changed"), (size, "counted differently"), (skin, "skins changed")):
            old = self.merge(self.alone("go", "c"))
            act(old)
            with self.subTest(act.__name__):
                self.assertEqual(list(self.merge([], [old])["parts"]), ["c"])
                self.assertRegex(self.said[0], f"old numbers of go: .*{words}")
                self.assertIn("go", seasons.due([old], self.said.append))
                self.assertEqual(self.merge(self.alone("go", day=2), [old])["parts"]["go"]["ci_run"], "run/go/2")

    def test_other_rules_mean_everybody_again(self):
        old = self.merge(self.alone("go", "c"))
        old["rules"]["engine/clock.c"] = "0" * 64
        self.assertEqual(seasons.due([old], lambda line: None), sorted({card["lang"] for card in bench.load().values()}))
        self.assertEqual(list(self.merge(self.alone("zig"), [old])["parts"]), ["zig"])

    def test_gzip_versions_differ_and_nobody_is_measured_again_for_that(self):
        old = self.merge(self.alone("go", "c"))
        old["code"]["go"]["gzip"] += 3
        self.assertNotIn("go", seasons.due([old]))

    def test_machines_must_be_alike_and_nobody_comes_twice(self):
        one, two = self.alone("go", "c")
        two["machine"]["cpu"] = "something else"
        with self.assertRaisesRegex(ValueError, "c ran on another machine.*: cpu is something else"):
            self.merge([one, two])
        with self.assertRaisesRegex(ValueError, "c ran on another machine.*: cpu is something else"):
            self.merge([two], [one])
        self.assertEqual(list(self.merge([], [self.merge(self.alone("go", "zig")), two])["parts"]), ["go", "zig"], "one odd machine doesn't push the others out")
        with self.assertRaisesRegex(ValueError, "go is in there twice"):
            self.merge([one, one])
        one["machine"]["system"], three = "Ubuntu 24.04.5 LTS", self.alone("zig")[0]
        three["machine"]["system"] = "Ubuntu 24.04.6 LTS"
        self.assertEqual(len(self.merge([one, three])["parts"]), 2)

    def test_a_slow_machine_is_noticed(self):
        files = self.alone("go", "c", "python", "zig")
        files[3]["yardstick"] = [[2 * a, b] for a, b in files[3]["yardstick"]]
        with self.assertRaisesRegex(ValueError, "zig: its machine did the yardstick 100% slower"):
            self.merge(files[3:], [self.merge(files[:3])])
        with self.assertRaisesRegex(ValueError, "zig: .*slower"):
            self.merge(files)

        files = self.alone("go", "c", "python", "zig")
        files[3]["yardstick"] = [[a, b // 2] for a, b in files[3]["yardstick"]]
        self.assertEqual(len(self.merge(files)["parts"]), 4, "memory goes up and down by itself")

    def test_a_language_that_lost_a_round_is_measured_again(self):
        go, c = self.alone("go", "c")
        self.assertNotIn("go", seasons.due([go, c], lambda line: None))
        go["runs"][0] = {"round": 0, "fighter": "go-gc", "error": "wrong answer"}
        self.assertEqual(list(self.merge([], [go, c])["parts"]), ["c"])

    def test_the_page_keeps_its_season_until_the_next_one_has_everybody(self):
        page = self.merge(self.alone("go", "c"))
        page["rules"]["engine/clock.c"] = "0" * 64
        for part in page["parts"].values():
            del part["yardstick"]  # a season from before the yardstick
        said = []
        with mock.patch.object(seasons, "verify"):
            self.assertIs(seasons.show([page], page, said.append), page)
            self.assertIn("Waiting for c, go", said[-1])
            self.assertIs(seasons.show([page, *self.alone("go", "zig", day=2)], page, said.append), page)
            self.assertIn("Waiting for c.", said[-1])
            self.assertEqual(list(seasons.show([page, *self.alone("go", "c", "zig", day=2)], page, said.append)["parts"]), ["c", "go", "zig"])
            self.assertEqual(list(seasons.show(self.alone("go"), None, said.append)["parts"]), ["go"])
        self.assertIn("machines of the same kind", report.build(page))
        with self.assertRaisesRegex(ValueError, "nothing to show"):
            seasons.show([], None, said.append)

    def test_every_language_has_its_workflow(self):
        self.assertFalse(ci.write(check=True))
        # Everything a fight loads starts the checks of every language, and nothing else does.
        loads = {"bench.py"}
        while more := {f"{n}.py" for f in loads for line in re.findall(r"^from engine import (.+)$|^from engine\.(\w+) import", (bench.ROOT / "engine" / f).read_text(), re.M) for part in line for n in re.findall(r"\w+", part)} - loads:
            loads |= more
        self.assertEqual({f for f in ci.FIGHT if f.endswith(".py")}, loads)


class PageTests(unittest.TestCase):
    def test_every_measured_stat_has_all_its_parts(self):
        for ident, six in roster.results(SEASON)["parts"].items():
            for row, (axis, parts) in zip(six, roster.AXES.items(), strict=True):
                if row is None:  # only a container can tell how much disk a language needs
                    self.assertEqual((axis, SEASON["machine"]["image"]), ("disk", None))
                    continue
                self.assertEqual(len(row), len(parts), (ident, axis))
                self.assertTrue(all(v > 0 for v in row), (ident, axis))

    def test_a_belt_holder_beats_every_other_language(self):
        found, cards = roster.results(SEASON), bench.load()
        for i, holder in enumerate(found["holders"]):
            for rival in found["parts"] if holder else ():
                if cards[rival]["lang"] != cards[holder]["lang"]:
                    self.assertEqual(found["call"](holder, rival)[i], "a")

    def test_only_measured_skins_have_numbers(self):
        data = roster.data(SEASON)
        for fighter in data["fighters"]:
            for skin in fighter["skins"]:
                self.assertEqual("loads" in skin, skin["id"] in data["real"])

    def test_without_a_season_everybody_is_listed_without_numbers(self):
        empty = {**SEASON, "rounds": 0, "fighters": {}, "runs": [], "order": [], "absent": {}}
        data = roster.data(empty)
        self.assertEqual((data["ladder"], data["real"], set(data["holders"])), ([], [], {None}))
        self.assertEqual(sum(len(f["skins"]) for f in data["fighters"]), len(bench.load()))
        self.assertIn("arena-data", page.build(empty))

    def test_a_third_of_the_fights_are_big_wins(self):
        gaps = [n / 100 for n in range(1, 91)]
        cut = score.cutoff(gaps, 90)
        self.assertEqual(sum(g >= cut for g in gaps), 30)
        self.assertEqual(sum(g >= score.cutoff(gaps[:20], 90) for g in gaps[:20]), 10)  # mostly draws: half of the wins at most
        self.assertIsNone(score.cutoff([], 90))

    def test_a_preview_leaves_the_published_pages_alone(self):
        before = (page.DOCS / "index.html").read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            mine = Path(folder) / "mine.json"
            mine.write_text(json.dumps(pretend.season()))
            page.preview(mine, Path(folder) / "site")
            self.assertIn("INVENTED TEST DATA", (Path(folder) / "site/index.html").read_text())
            self.assertTrue((Path(folder) / "site/assets/app.js").exists())
        self.assertEqual(before, (page.DOCS / "index.html").read_bytes())

    def test_the_page_asks_no_other_host_for_anything(self):
        html = page.build(SEASON)
        shell = html.replace(html.split('id="arena-data">')[1].split("</script>")[0], "")
        self.assertNotIn("http", shell)
        self.assertEqual(html.count("</script>"), 3)  # the app, what runs before it, and the numbers

    def test_the_page_names_every_built_file_by_its_hash(self):
        html = page.build(SEASON)
        for name in ("app.css", "app.js", "ring.js", "sound.js", "words/*.js"):
            self.assertIn(f'"{page.stamp(name)}"', html)
        self.assertIn((page.DOCS / "assets/early.js").read_text().strip(), html)
        built = {f.stem for f in (page.DOCS / "assets/words").glob("*.js")}
        self.assertEqual(built | {"english"}, {f.stem for f in (bench.ROOT / "web/src/words").glob("*.json")})
        with self.assertRaisesRegex(FileNotFoundError, "pnpm build"):
            page.stamp("gone.js")

    def test_the_top_bar_is_there_before_the_script(self):
        shell = page.build(SEASON).split('<div id="app">')[1].split("<script")[0]
        self.assertIn("Compiler<b>Bench</b>", shell)
        self.assertIn("<noscript><h1>", shell)
        self.assertLess(len(page.BAR), 1024)
        self.assertEqual(re.findall(r"url\((.*?)\)", page.BAR), [f"assets/{page.FONTS[1]}.woff2"])
        # It wears the first stage, so the real bar takes over without a flash.
        stage = (bench.ROOT / "web/src/styles/arena.css").read_text().split(':root[data-stage="0"] {')[1].split("}")[0]
        for color in ("bg", "card", "ink", "border", "teal", "glow"):
            self.assertIn(re.search(rf"--{color}: (#\w+);", stage)[1], page.BAR)


class ReportTests(unittest.TestCase):
    def test_everybody_measured_is_in_every_table(self):
        html, facts = report.build(SEASON), report.Facts(SEASON)
        self.assertEqual(html.count('<table class="heat '), 3)
        for ident in facts.ids:
            self.assertGreaterEqual(html.count(f'<th scope="row">{escape(facts.name[ident])}</th>'), 7, ident)

    def test_scores_lie_inside_their_intervals(self):
        facts = report.Facts(SEASON)
        for ident, (low, high) in facts.range.items():
            self.assertLessEqual(low, facts.score[ident])
            self.assertLessEqual(facts.score[ident], high)

    def test_links_to_other_sites_open_in_a_new_tab(self):
        links = re.findall(r'<a [^>]*href="http[^>]*>', report.build(SEASON))
        self.assertTrue(links)
        for link in links:
            self.assertIn('target="_blank" rel="noopener"', link)

    def test_the_same_season_gives_the_same_page(self):
        self.assertEqual(report.build(SEASON), report.build(SEASON))

    def test_without_a_season_it_says_so_and_shows_no_numbers(self):
        html = report.build({**SEASON, "rounds": 0, "fighters": {}, "runs": [], "order": [], "absent": {}})
        self.assertIn("No results yet", html)
        self.assertNotIn("<svg", html)

    def test_a_failure_is_named_and_has_no_numbers(self):
        broken = json.loads(json.dumps(SEASON))
        ident = broken["runs"][0]["fighter"]
        broken["runs"][0] = {"round": 0, "fighter": ident, "error": "wrong <answer>"}
        html = report.build(broken)
        self.assertNotIn(ident, report.Facts(broken).ids)
        self.assertIn("round 1: wrong &lt;answer&gt;", html)

    def test_the_page_loads_nothing(self):
        html = report.build(SEASON)
        self.assertNotRegex(html, r'<(?:script|img|iframe|link)[^>]*(?:src|href)=|@import|url\(')

    def test_axes_have_a_few_round_ticks(self):
        for low, high in ((1, 1.5), (1, 3), (1, 60), (2, 170), (300, 90000), (5000, 13000)):
            self.assertTrue(2 <= len(report.ticks(low, high)) <= 9, (low, high, report.ticks(low, high)))


class LookTests(unittest.TestCase):
    """Two files of data, written by strangers. Every mistake gets a sentence of its own."""
    SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><title>A dot</title><path fill="#ff0000" d="M0 0h1z"/></svg>'
    MOVE = {"name": "Jab", "feature": "Fists", "icon": "bolt", "script": "jab", "fx": ["blast"]}

    def read(self, given=None, svg=SVG, **files):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home) / "x"
            folder.mkdir()
            (folder / "fighter.json").write_text('{"skins": {"one": {}}}')
            (folder / "look.json").write_text(given if isinstance(given, str) else json.dumps({"color": "#123456", "tile": "#000000", **(given or {})}))
            for name, text in {"logo.svg": svg, **{k.replace("_", "-") + ".svg": v for k, v in files.items()}}.items():
                if text:
                    (folder / name).write_text(text)
            return look.read(folder, ["x", "go"])

    def refuse(self, words, *args, **more):
        with self.subTest(words), self.assertRaisesRegex(ValueError, words):
            self.read(*args, **more)

    def test_everybody_in_the_repo_looks_fine(self):
        looks = look.load()
        for lang, its in looks.items():
            self.assertTrue(its["logo"] and its["color"] and its["moves"]["moves"] and its["show"], lang)

    def test_both_files_are_optional(self):
        its = self.read("{}", svg=None)
        self.assertEqual((its["color"], its["logo"], its["moves"], its["show"]), (None, None, {"moves": {}}, {}))

    def test_logos_are_checked(self):
        self.assertEqual(self.read()["logo"], {"tile": "#000000", "ink": "#ff0000", "path": "M0 0h1z", "paint": "tile"})
        two = self.read(svg=self.SVG.replace("<path", '<path fill="#00ff00" d="m1 1h1z"/><path', 1))["logo"]
        self.assertEqual((two["path"], len(two["parts"])), ("M0 0m1 1h1zM0 0h1z", 2))
        for words, old, new in (("viewBox", "0 0 24 24", "0 0 9 9"), ("colour", "#ff0000", "url(#a)"), ("whose mark", "A dot", ""), ("not a drawing", "M0 0h1z", "M0 0 javascript:"),
                                ("only <title>", "<path", "<script/><path"), ("only <title>", "<path", '<path onload="x"'), ("no comments", "<title>", "<!-- hi --><title>"),
                                ("nothing more", "viewBox", 'onload="x" viewBox'), ("not valid", "</svg>", ""), ("no path", '<path fill="#ff0000" d="M0 0h1z"/>', "")):
            self.refuse(words, svg=self.SVG.replace(old, new, 1))
        self.refuse("tile is missing", '{"color": "#123456"}')
        self.refuse("nobody uses logo-two.svg", logo_two=self.SVG)

    def test_skins_and_gear_are_checked(self):
        part = {"part": "ball", "at": [100, 8], "wide": 40, "tall": 30}
        def dressed(**skin):
            return {"skins": {"one": {"color": "#ffffff", **skin}}}
        self.assertEqual(self.read(dressed(gear=[part]))["skins"]["one"]["wears"], [part])
        self.assertEqual(self.read(dressed(tile="#ffffff"), logo_one=self.SVG)["skins"]["one"]["badge"]["ink"], "#ff0000")
        self.refuse("no skin called two", {"skins": {"two": {"color": "#ffffff"}}})
        for gear, words in (("cap", "not in engine/assets/gear.json"), ([{"part": "laser"}], "unknown part"), ([{"part": "cone", "at": [1, 2]}], "needs tall, wide"),
                            ([{**part, "sparkle": 1}], "has no sparkle"), ([{**part, "move": "dance"}], "move must be one of")):
            self.refuse(words, dressed(gear=gear))

    def test_moves_are_checked(self):
        self.assertEqual(self.read({"moves": {"jab": self.MOVE}})["moves"]["moves"]["jab"]["icon"], look.EFFECTS["icons"]["bolt"])
        for moves, words in (({f"m{n}": self.MOVE for n in range(7)}, "the most anybody gets"), ({"jab": {"name": "Jab"}}, "needs exactly"), ({"jab": {**self.MOVE, "damage": 9}}, "needs exactly"),
                             ({"jab": {**self.MOVE, "name": "Ten 10"}}, "digit"), ({"jab": {**self.MOVE, "icon": "duck"}}, "uses the icon"), ({"jab": {**self.MOVE, "fx": []}}, "at least one line")):
            self.refuse(words, {"moves": moves})

    def test_lines_are_checked(self):
        for lines, words in (({"win": ["Ten times 10"]}, "digit"), ({"win": ["{you}"]}, "may only use"), ({"dance": ["x"]}, "unknown mood"), ({"win": ["x" * 65]}, "1 to 64")):
            self.refuse(words, {"lines": lines})
        self.refuse("unknown victory", {"victory": "nope"})
        self.refuse("has no slogan", {"slogan": "x"})

    def test_rivals_are_checked(self):
        its = self.read({"rivals": {"go": {"meet": ["Hi.", "No."], "them": {"win": ["Ha."]}}}})
        self.assertEqual(its["rivals"], {"go+x": {"x": {"meet": ["Hi."]}, "go": {"meet": ["No."], "win": ["Ha."]}}})
        self.read({"rivals": {look.SHOWTIME["soon"][0]: {"meet": ["Hi.", "No."]}}})
        for rivals, words in (({"gone": {}}, "not a fighter"), ({"x": {}}, "not a fighter"), ({"go": {"meet": ["Hi."]}}, "needs an answer"), ({"go": {"me": {"win": ["You are 9."]}}}, "digit")):
            self.refuse(words, {"rivals": rivals})

    def test_a_new_look_needs_no_new_season(self):
        names = {p.name for lang in look.everybody() for p in code.sources(bench.HOME / lang)}
        self.assertFalse(names & {"look.json", "logo.svg"})


class ReviewTests(unittest.TestCase):
    def test_the_sheet_shows_what_matters(self):
        page = review.sheet("java")
        for words in ("mvn -q -B", "FROM maven", "HotSpot", "Three billion devices", "lines of source"):
            self.assertIn(words, page)
        with self.assertRaisesRegex(ValueError, "there is no fighters/nobody"):
            review.sheet("nobody")
        bare = {"java": {**look.load()["java"], "logo": None, "color": None}}
        with mock.patch.object(look, "load", return_value={**look.load(), **bare}):
            self.assertIn("Still missing: a logo, a colour. ", review.sheet("java"))
        self.assertNotIn("Still missing", page)

    def test_odd_lines_are_pointed_out(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "main.py"
            for line, kind in (("import socket", "a network connection"), ("subprocess.run(['ls'])", "starting another program"), ("x = '\u202e'", "characters you can't see"),
                               ("t = time.time()", "the clock"), ("T = [" + "123, " * 20 + "1]", "a pile of numbers"), ("get('https://example.com')", "a web address"), ("K = '" + "Qk" * 80 + "'", "packed data")):
                path.write_text(line + "\n")
                with self.subTest(kind):
                    self.assertIn(kind, review.odd(Path(home), [path]))
            path.write_text("words = text.split()\nprint(len(words) * 31)\n")
            self.assertEqual(review.odd(Path(home), [path]), {})


if __name__ == "__main__":
    unittest.main()
