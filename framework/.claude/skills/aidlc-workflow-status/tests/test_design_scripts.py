#!/usr/bin/env python3
"""Tests for the product design checkers: direction_check.py, critique_check.py, ui_check.py. Run: python3 test_design_scripts.py

Reuses the demo feature of test_aidlc_scripts.py. Each test runs the real script, the way a person would.
"""
import json, os, subprocess, sys, textwrap, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_aidlc_scripts import Fixture  # noqa: E402

F = "aidlc/specs/001-demo/"


def color(v):
    return {"$value": v, "$type": "color"}


def tokens(font="Literata, serif", action="#1b4a9c", muted="#4a5a64", dark=None):
    pairs = [["color.text.default", "color.surface.default", "text"], ["color.text.muted", "color.surface.default", "text"],
             ["color.text.on-action", "color.action.primary", "text"], ["color.status.error", "color.surface.default", "text"],
             ["color.border.control", "color.surface.default", "ui"], ["color.focus", "color.surface.default", "ui"]]
    out = {"color": {"surface": {"default": color("#ffffff")},
                     "text": {"default": color("#17252d"), "muted": color(muted), "on-action": color("#fff")},
                     "action": {"primary": color(action)}, "border": {"control": color("#74848d")},
                     "focus": color("{color.action.primary}"), "status": {"error": color("#a3241c")}},
           "font": {"family": {"ui": {"$value": font, "$type": "fontFamily"}}, "size": {"body": {"$value": "17px", "$type": "dimension"}}},
           "$pairs": pairs}
    if dark:
        out["$themes"] = {"dark": dark}
    return out


DIRECTION = """\
# Visual direction: demo
Status: Draft

**Subject:** orders on a warehouse floor
**Audience and setting:** pickers, on a phone, all day
**Job of the main screen:** find the next order

## VD-A: Label
**Comes from:** the printed shipping label
**Memorable:** the order number, set like a label
**Given up:** warmth

## VD-B: Shelf
**Comes from:** the shelf signs
**Memorable:** the aisle colour
**Given up:** density

## Choice
Recommended: VD-A, because it reads at arm's length.
"""

CRITIQUE = """\
# Design critique: 001-demo
Status: Draft

## Seen
| Screen | State | Width | Seen as |
|---|---|---|---|
| SCR-001 | default | 390 | design/critique/SCR-001-default-390.png |

## Findings
| ID | Screens | Principle | What the person meets | Evidence | Basis | Severity | Fix | Decision |
|---|---|---|---|---|---|---|---|---|
| DC-1 | SCR-001 | C6 | A wrong cancel cannot be undone | SCR-001 has no undo state | measured | blocker | undo | fixed |
| DC-2 | SCR-001 | C2 | The number is louder than the status | SCR-001-default-390.png | seen | major | status first | accepted: read aloud on calls (Minh) |

## Keep
- One action per row
"""


class Design(Fixture):
    def write(self, rel, body):
        super().write(rel, textwrap.dedent(body))

    # ---- visual direction
    def direction(self, text=DIRECTION, a=None, b=None):
        self.write(F + "design/visual-direction.md", text)
        for letter, t in (("a", a or tokens()), ("b", b or tokens("Archivo, sans-serif", "#8a3b12"))):
            self.write(F + f"design/directions/{letter}.tokens.json", json.dumps(t))
            self.write(F + f"design/directions/{letter}.html", "<html lang='en'></html>")
        return self.run_script("aidlc-visual-direction", "direction_check.py", "--root", "001")

    def test_two_directions_with_reasons_and_contrast_pass_and_wait_for_a_choice(self):
        code, out = self.direction()
        self.assertEqual(code, 0, out)
        self.assertIn("no direction chosen yet", out)
        code, out = self.direction(DIRECTION.replace("Draft", "Decided on 2026-01-03") + "\nChosen by: Minh on 2026-01-03. VD-A. Reason: legible\n")
        self.assertEqual(code, 0, out)
        self.assertIn("design-hub/tokens.json does not exist yet", out)

    def test_low_contrast_fails_in_the_theme_where_it_happens(self):
        code, out = self.direction(a=tokens(muted="#9aa5ab", dark={"color.surface.default": "#101820", "color.text.default": "#ffffff"}))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL: a\.tokens\.json: color\.text\.muted on color\.surface\.default is 2\.\d\d:1 in theme default, needs 4\.5:1")
        self.assertRegex(out, r"color\.status\.error on color\.surface\.default is \d\.\d\d:1 in theme dark")

    def test_what_cannot_be_judged_fails_instead_of_passing(self):
        t = tokens(action="oklch(50% 0.2 250)", muted="{color.gone}")
        del t["color"]["border"]
        code, out = self.direction(a=t)
        self.assertEqual(code, 1, out)
        for msg in ("is not a solid #hex or rgb() colour", "an alias to no token", "no color.border.control", "$pairs names color.border.control"):
            self.assertIn(msg, out)

    def test_a_lone_direction_a_missing_cost_and_a_choice_nobody_made_fail(self):
        lone = DIRECTION.split("## VD-B")[0].replace("**Given up:** warmth", "").replace("Draft", "Decided on 2026-01-03")
        code, out = self.direction(lone)
        self.assertEqual(code, 1, out)
        for msg in ("1 direction(s)", "VD-A has no **Given up** line", "a person chooses the direction (R4)"):
            self.assertIn(msg, out)

    def test_common_defaults_and_twin_directions_warn(self):
        code, out = self.direction(a=tokens("Inter, sans-serif"), b=tokens("Inter, sans-serif", "#1d4f9f"))
        self.assertEqual(code, 0, out)
        self.assertIn("inter is a common default", out)
        self.assertIn("are they two directions?", out)

    def test_an_existing_token_file_with_its_own_names_only_warns(self):
        self.write("design-hub/tokens.json", json.dumps({"brand": {"ink": color("#111111")}}))
        code, out = self.run_script("aidlc-visual-direction", "direction_check.py", "--tokens", "design-hub/tokens.json")
        self.assertEqual(code, 0, out)
        self.assertIn("no $pairs, so no contrast was checked", out)

    # ---- critique
    def critique(self, text=CRITIQUE):
        self.write(F + "design/html/SCR-001-orders.html", "<html lang='en'></html>")
        self.write(F + "design/critique/SCR-001-default-390.png", "png")
        self.write(F + "design/critique.md", text)
        return self.run_script("aidlc-design-critique", "critique_check.py", "--root", "001")

    def test_a_settled_critique_passes_and_none_is_a_valid_result(self):
        code, out = self.critique()
        self.assertEqual(code, 0, out)
        self.assertNotIn("WARN", out)
        none = "\n".join(x for x in CRITIQUE.splitlines() if not x.startswith("| DC-")).replace("\n## Keep", "None.\n\n## Keep")
        self.assertEqual(self.critique(none)[0], 0)

    def test_unsettled_unevidenced_and_unnamed_findings_fail(self):
        bad = CRITIQUE.replace("| fixed |", "| open |").replace("SCR-001 has no undo state | measured", " | opinion") \
            .replace("accepted: read aloud on calls (Minh)", "accepted: fine").replace("| C2 |", "| C11 |")
        code, out = self.critique(bad)
        self.assertEqual(code, 1, out)
        for msg in ("DC-1: a blocker is still `open`", "DC-1: no evidence", "DC-1: an opinion is never a blocker",
                    "DC-2: `accepted` needs a reason and the name", "DC-2: principle `C11`"):
            self.assertIn(msg, out)

    def test_a_screen_nobody_looked_at_fails_and_html_only_is_said(self):
        self.write(F + "design/html/SCR-002-order.html", "<html lang='en'></html>")
        code, out = self.critique(CRITIQUE.replace("| design/critique/SCR-001-default-390.png |", "| design/critique/gone.png |"))
        self.assertEqual(code, 1, out)
        self.assertIn("SCR-002 is designed but not in `## Seen`", out)
        self.assertIn("design/critique/gone.png does not exist", out)
        os.remove(os.path.join(self.tmp, F + "design/html/SCR-002-order.html"))
        code, out = self.critique(CRITIQUE.replace("| design/critique/SCR-001-default-390.png |", "| html only |"))
        self.assertEqual(code, 0, out)
        self.assertIn("judged from HTML only", out)

    # ---- UI code
    def ui(self, *args):
        return self.run_script("aidlc-ui-quality", "ui_check.py", *args)

    def test_sound_components_have_no_findings(self):
        self.write("src/web/Good.tsx", """\
            // <img src="commented.png">
            export function Good({ id, rows, onClose, ...rest }: Props) {
              const [v, setV] = useState<string>('');
              const ok = rows.length < 5 && rows.length > 2;
              return <>
                <label htmlFor={id}>Name</label><input id={id} value={v} onChange={(e) => setV(e.target.value > 'a' ? 'b' : 'c')} />
                <label>Agree <input type="checkbox" /></label>
                <input {...rest} /><input type="file" hidden />
                <button aria-label="Close" onClick={onClose}><XIcon /></button>
                <button onClick={() => go(1 > 0)}>{t('save')}</button>
                <button><Trans id="x" /></button>
                <a href="/x"><img src="a.png" alt="Home" /></a>
                <a href="https://example.test/a//b">Don't stop</a>
                <div onClick={(e) => e.stopPropagation()}>x</div>
                <button className="outline-none focus-visible:ring-2">Go on</button>
                {/* ui-check: ignore click-div: repeats the Close button */}
                <div onClick={onClose} />
              </>;
            }
            """)
        self.write("src/web/good.css", """\
            .z { outline: 0 } .z:focus-visible { box-shadow: 0 0 0 2px var(--focus) }
            :focus:not(:focus-visible) { outline: none }
            .spin { animation: spin 1s } @media (prefers-reduced-motion: reduce) { .spin { animation: none } }
            """)
        code, out = self.ui()
        self.assertEqual(code, 0, out)
        self.assertNotIn("WARN", out)
        self.assertIn("1 finding(s) ignored with a reason", out)

    def test_defects_are_found_by_file_and_line(self):
        self.write("src/web/Bad.tsx", """\
            export const Bad = () => <div>
              <img src="a.png" />
              <input placeholder="Email" type="email" />
              <button><TrashIcon /></button>
              <button className="outline-none transition-all">Submit</button>
              <div onClick={go}>Open</div>
              <input aria-label="Code" onPaste={(e) => e.preventDefault()} tabIndex={3} />
              {/* ui-check: ignore img-alt: */}
              <img src="b.png" />
            </div>;
            """)
        self.write("src/web/Bad.vue", """\
            <template><img :src="x" :alt="y"><span @click="go">x</span></template>
            <style>
            .y:focus { outline: none }
            .x { transition: all .2s; animation: spin 1s; }
            </style>
            """)
        self.write("index.html", '<HTML><meta name="viewport" content="maximum-scale=1.0"><h1>It\'s</h1></HTML>\n')
        code, out = self.ui()
        self.assertEqual(code, 1, out)
        for msg in ("Bad.tsx:2 img-alt", "Bad.tsx:3 field-label", "Bad.tsx:3 autocomplete", "Bad.tsx:4 control-name", "Bad.tsx:5 focus-gone",
                    "Bad.tsx:5 transition-all", "Bad.tsx:5 vague-label", "Bad.tsx:6 click-div", "Bad.tsx:7 paste-blocked", "Bad.tsx:7 tab-order",
                    "Bad.tsx:9 img-alt", "Bad.vue:1 click-div", "Bad.vue:3 focus-gone", "Bad.vue:4 transition-all", "no-reduced-motion",
                    "index.html:1 page-lang", "index.html:1 zoom-blocked"):
            self.assertIn(msg, out)
        self.assertNotIn("Bad.vue:1 img-alt", out)

    def test_with_a_base_only_the_lines_the_change_added_count(self):
        git = lambda *a: subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.test", *a], cwd=self.tmp, check=True, capture_output=True)
        if not os.path.isdir(os.path.join(self.tmp, ".git")):
            git("init", "-q")
        self.write("src/web/Old.tsx", "export const Old = () => <p>\n  <img src='old.png' />\n</p>;\n")
        git("add", "-A")
        git("commit", "-qm", "base")
        git("branch", "-f", "base")
        code, out = self.ui("--base", "base")
        self.assertEqual((code, "SKIPPED" in out), (0, True), out)
        self.write("src/web/Old.tsx", "export const Old = () => <p>\n  <img src='old.png' />\n  <b>new</b>\n</p>;\n")
        self.assertEqual(self.ui("--base", "base")[0], 0)
        self.write("src/web/Old.tsx", "export const Old = () => <p>\n  <img src='old.png' />\n  <img src='new.png' />\n</p>;\n")
        code, out = self.ui("--base", "base")
        self.assertEqual(code, 1, out)
        self.assertIn("Old.tsx:3 img-alt", out)
        self.assertNotIn("Old.tsx:2", out)
        code, out = self.ui("--base", "no-such-branch")
        self.assertNotEqual(code, 0, "an unknown base must not read as a clean change")

    # ---- the gates
    def test_g2_reads_the_direction_and_the_critique(self):
        self.write(F + "design/traceability.md", "Result: PASS\n")
        self.assertIn("| Design critique: nothing serious left undecided | WARN |", self.ws("aidlc_gate.py", "G2", "--root", "001")[1])
        self.direction()
        self.critique(CRITIQUE.replace("| fixed |", "| open |"))
        out = self.ws("aidlc_gate.py", "G2", "--root", "001")[1]
        self.assertIn("| Visual direction chosen by a person, contrast checked | PASS |", out)
        self.assertIn("| Design critique: nothing serious left undecided | FAIL |", out)


if __name__ == "__main__":
    unittest.main()
