#!/usr/bin/env python3
"""Headless Chrome checks for the Goodwork submission pages.

Run locally against the generated file:// pages:
    python3 qa/test_public.py

Or against the deployed site:
    python3 qa/test_public.py https://aariv.xyz/goodwork/
"""

import os
import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

try:
    from playwright.sync_api import sync_playwright
except ModuleNotFoundError:
    # README uses `python3 -I`; isolated mode hides the user site-packages folder.
    import site
    sys.path.append(site.getusersitepackages())
    from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

DEMO = [
    ("Spring fundraiser landing page", "Harbor & Pine Community Fridge", 11, "In progress", "2/4"),
    ("Winter concert ticket page", "Foxglove Community Choir", 0, "Planning", "0/4"),
    ("Volunteer workshop sign-up", "Hearthside Craft Collective", 4, "In progress", "3/4"),
    ("Donation page accessibility pass", "Larkspur Community Fridge", -2, "Needs review", "1/4"),
    ("Volunteer handbook microsite", "Willow & Pine Cat Rescue", -7, "Completed", "4/4"),
]
DEMO_IDS = [
    "demo-spring-fundraiser",
    "demo-winter-concert",
    "demo-workshop-signup",
    "demo-donation-pass",
    "demo-handbook",
]
DEMO_STATUS = ["in-progress", "planning", "in-progress", "review", "completed"]
DEMO_CHECKS = [
    [True, True, False, False],
    [False, False, False, False],
    [True, True, True, False],
    [True, False, False, False],
    [True, True, True, True],
]
CHECK_LABELS = [
    "Final content approved",
    "Mobile layout tested",
    "Links and forms tested",
    "Client sign-off received",
]
SHOWCASE_KEY = "goodwork.showcase.v1"
BLANK_KEY = "goodwork.blank.v1"
FORBIDDEN_UI = [
    "ClubKit",
    "Christmas",
    "garland",
    "holly",
    "berries",
]


def resolve_urls(base):
    if base and base.startswith(("http://", "https://")):
        root = base if base.endswith("/") else base + "/"
        return {
            "http": True,
            "root": root,
            "origin": "{0.scheme}://{0.netloc}".format(urlparse(root)),
            "index": root,
            "blank": root + "blank.html",
            "submission": root + "submission.html",
        }
    return {
        "http": False,
        "root": ROOT.as_uri(),
        "origin": "",
        "index": (ROOT / "index.html").as_uri(),
        "blank": (ROOT / "blank.html").as_uri(),
        "submission": (ROOT / "submission.html").as_uri(),
    }


def url_allowed(url, urls):
    if url.startswith("data:") or url.startswith("blob:"):
        return True
    if urls["http"]:
        return url.startswith(urls["origin"])
    return url.startswith("file://")


class Runner:
    def __init__(self):
        self.results = []
        self.current = None

    def begin(self, name):
        self.current = {"name": name, "passed": 0, "failed": []}
        self.results.append(self.current)

    def check(self, label, condition, detail=""):
        if condition:
            self.current["passed"] += 1
        else:
            msg = label + ((": " + str(detail)) if detail else "")
            self.current["failed"].append(msg)
            print("    FAIL: " + msg)

    def eq(self, label, actual, expected):
        self.check(label, actual == expected, "got {!r}, want {!r}".format(actual, expected))

    def summary(self):
        total_passed = sum(item["passed"] for item in self.results)
        total_failed = sum(len(item["failed"]) for item in self.results)
        print("")
        print("Test summary")
        for item in self.results:
            status = "PASS" if not item["failed"] else "FAIL"
            print("  [{status}] {name}: {passed} passed, {failed} failed".format(
                status=status, name=item["name"], passed=item["passed"], failed=len(item["failed"])
            ))
        print("")
        print("TOTAL: {p} passed, {f} failed across {n} test groups".format(
            p=total_passed, f=total_failed, n=len(self.results)
        ))
        return total_failed == 0


def open_page(context, url, track=None):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    if track is not None:
        page.on("request", lambda req: track.append(req.url))
    page.goto(url, wait_until="load")
    page.wait_for_timeout(180)
    return page, errors


def txt(page, selector):
    return page.locator(selector).first.inner_text().strip()


def texts(page, selector):
    return [t.strip() for t in page.locator(selector).all_inner_texts()]


def get_stats(page):
    return (
        txt(page, "#statTotal"),
        txt(page, "#statActive"),
        txt(page, "#statCompleted"),
        txt(page, "#meterValue"),
    )


def card_titles(page):
    return texts(page, ".project-card .card-title")


def card_ids(page):
    return page.evaluate("Array.from(document.querySelectorAll('.project-card')).map(function (c) { return c.dataset.id; })")


def readiness(page):
    return texts(page, ".project-card .readiness-count")


def callout_state(page):
    return page.evaluate(
        """() => {
          const el = document.getElementById('nextAction');
          return {
            hidden: el.hidden,
            title: document.getElementById('nextActionTitle').textContent,
            client: document.getElementById('nextActionClient').textContent,
            timing: document.getElementById('nextActionTiming').textContent,
            note: document.getElementById('nextActionNote').textContent,
            btn: document.getElementById('nextActionBtn').textContent.trim(),
            label: document.getElementById('nextActionBtn').getAttribute('aria-label')
          };
        }"""
    )


def focus_info(page):
    return page.evaluate(
        """() => {
          const a = document.activeElement;
          if (!a) return { tag: '', id: '', action: '', card: '' };
          const c = a.closest('.project-card');
          return {
            tag: a.tagName,
            id: a.id || '',
            action: a.getAttribute('data-action') || '',
            card: c ? c.dataset.id : ''
          };
        }"""
    )


def dialog_open(page):
    return page.locator("#launchDialog").evaluate("d => d.open")


def read_raw(page, key):
    return page.evaluate("k => window.localStorage.getItem(k)", key)


def read_store(page, key):
    raw = read_raw(page, key)
    if raw is None:
        return None
    import json
    return json.loads(raw)


def set_store(page, key, value):
    page.evaluate(
        "([k, v]) => { if (v === null) window.localStorage.removeItem(k); else window.localStorage.setItem(k, v); }",
        [key, value],
    )


def browser_today(page):
    return page.evaluate(
        """() => {
          const d = new Date();
          const p = n => String(n).padStart(2, '0');
          return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
        }"""
    )


def offset_date(today_iso, offset):
    return (datetime.strptime(today_iso, "%Y-%m-%d").date() + timedelta(days=offset)).isoformat()


def choose_status(page, status):
    page.evaluate(
        """(s) => {
          const el = document.querySelector('input[name="status"][value="' + s + '"]');
          el.checked = true;
          el.dispatchEvent(new Event('change', { bubbles: true }));
        }""",
        status,
    )


def fill_project(page, name="", client="", deadline="", status="planning", note=""):
    page.fill("#projectName", name)
    page.fill("#client", client)
    if deadline:
        page.fill("#deadline", deadline)
    else:
        page.evaluate("document.getElementById('deadline').value = ''")
    choose_status(page, status)
    page.fill("#note", note)


def add_project(page, name, client, deadline, status="planning", note=""):
    fill_project(page, name, client, deadline, status, note)
    page.locator("#submitBtn").click()
    page.wait_for_timeout(220)


def click_filter(page, value):
    page.locator('.filter-tab input[name="view"][value="{}"]'.format(value)).locator("xpath=..").click()
    page.wait_for_timeout(180)


def open_launch_from_card(page, project_id):
    page.locator('.project-card[data-id="{}"] [data-action="launch"]'.format(project_id)).click()
    page.wait_for_timeout(140)


def layout_issues(page):
    return page.evaluate(
        """() => {
          const vw = window.innerWidth;
          const out = [];
          const seen = new Set();
          const interactive = 'button, a[href], input, select, textarea, .filter-face, .mode-badge, .status-pill, .deadline-chip, .readiness, .next-action-timing, .btn';
          const containers = '.project-card, .next-action, .overview, .composer, .site-foot, .masthead, .launch-dialog[open], .case-intro, .case-panel, .case-wrap, .empty-board';
          const describe = el => (el.id ? '#' + el.id : '') + '.' + String(el.className || '').split(' ').slice(0, 2).join('.') + ' [' + (el.innerText || el.value || '').trim().replace(/\\s+/g, ' ').slice(0, 38) + ']';
          document.querySelectorAll(interactive + ', ' + containers).forEach(el => {
            if (seen.has(el)) return;
            seen.add(el);
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return;
            const r = el.getBoundingClientRect();
            if (r.width <= 1 || r.height <= 1) return;
            if (r.left < -0.6 || r.right > vw + 0.6) {
              out.push({ kind: 'offscreen', what: describe(el), left: Math.round(r.left), right: Math.round(r.right), vw });
            }
            const noClip = el.matches('button, a, .btn, .filter-face, .mode-badge, .status-pill, .deadline-chip, .readiness, .next-action-timing');
            if (noClip && el.scrollWidth > el.clientWidth + 1) {
              out.push({ kind: 'clipped', what: describe(el), sw: el.scrollWidth, cw: el.clientWidth });
            }
          });
          const dlg = document.querySelector('.launch-dialog[open]');
          if (dlg && dlg.scrollWidth > dlg.clientWidth + 1) {
            out.push({ kind: 'dialog-hscroll', sw: dlg.scrollWidth, cw: dlg.clientWidth });
          }
          return out;
        }"""
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_showcase_first_visit(r, browser, urls):
    r.begin("index.html first visit in a clean profile")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    reqs = []
    page, errors = open_page(ctx, urls["index"], reqs)
    page.wait_for_timeout(750)

    r.check("no JavaScript errors", not errors, errors)
    r.check("title names Goodwork", "Goodwork" in page.title(), page.title())
    r.check("only local requests", all(url_allowed(u, urls) for u in reqs), [u for u in reqs if not url_allowed(u, urls)])
    r.eq("summary totals", get_stats(page), ("5", "4", "1", "20%"))
    r.eq("summary captions", (txt(page, "#statTotalSub"), txt(page, "#statActiveSub"), txt(page, "#statCompletedSub")),
         ("On the board", "1 project overdue", "1 of 5 wrapped up"))
    r.eq("five cards", page.locator(".project-card").count(), 5)
    r.eq("card ids and order", card_ids(page), DEMO_IDS)
    r.eq("card titles", card_titles(page), [d[0] for d in DEMO])
    r.eq("card clients", texts(page, ".project-card .card-client span:last-child"), [d[1] for d in DEMO])
    r.eq("card status pills", texts(page, ".project-card .status-pill"), [d[3] for d in DEMO])
    r.eq("card readiness counts", readiness(page), [d[4] for d in DEMO])
    r.eq("every card has four segments", texts(page, ".project-card .readiness").__len__(), 5)
    seg_counts = page.evaluate("Array.from(document.querySelectorAll('.project-card')).map(c => c.querySelectorAll('.readiness-seg').length)")
    r.eq("each readiness indicator has four segments", seg_counts, [4, 4, 4, 4, 4])
    on_counts = page.evaluate("Array.from(document.querySelectorAll('.project-card')).map(c => c.querySelectorAll('.readiness-seg.is-on').length)")
    r.eq("segment fills match counts", on_counts, [2, 0, 3, 1, 4])
    r.check("completed handbook is 4/4 and marked complete",
            page.locator('.project-card[data-id="demo-handbook"] .readiness.is-complete').count() == 1
            and txt(page, '.project-card[data-id="demo-handbook"] .readiness-count') == "4/4")

    callout = callout_state(page)
    r.check("next-action callout is visible", callout["hidden"] is False)
    r.eq("next-action project", callout["title"], "Donation page accessibility pass")
    r.eq("next-action client", callout["client"], "Larkspur Community Fridge")
    r.eq("next-action timing", callout["timing"], "Overdue by 2 days")
    r.check("next-action note is present", len(callout["note"]) > 10, callout["note"])
    r.check("next-action button opens launch check", "Open launch check" in callout["btn"] and "Donation page accessibility pass" in callout["label"], callout)
    r.check("callout sits above board filters",
            page.evaluate("!!(document.getElementById('nextAction').compareDocumentPosition(document.getElementById('filterBar')) & Node.DOCUMENT_POSITION_FOLLOWING)"))

    r.eq("brand text has no tagline", txt(page, ".brand"), "Goodwork")
    r.check("composer title has no helper tagline", page.locator("#composerSub").count() == 0)
    r.check("next action uses an accessible label without a kicker", page.locator("#nextAction").get_attribute("aria-label") == "Next best action" and page.locator(".next-action-eyebrow").count() == 0)
    r.check("launch dialog has no duplicate kicker", page.locator(".launch-eyebrow").count() == 0)
    r.eq("showcase header controls", texts(page, ".header-actions .btn:visible"), ["Reset demo", "New project"])
    r.check("Open showcase is hidden in showcase mode", not page.locator("#openShowcaseLink").is_visible())
    r.eq("showcase mode badge", txt(page, ".mode-badge:visible"), "Showcase demo")
    dot = page.locator(".badge-showcase .mode-dot").evaluate(
        "el => { const cs = getComputedStyle(el); return { bg: cs.backgroundColor, anim: cs.animationName }; }"
    )
    r.eq("showcase dot is persimmon", dot["bg"], "rgb(239, 106, 76)")
    r.eq("showcase dot pulses", dot["anim"], "mode-pulse")

    r.eq("footer copy", texts(page, ".foot-copy p"), [
        "Goodwork keeps this workspace in your browser.",
        "Demo projects and clients are fictional.",
    ])
    r.eq("footer submission link", (txt(page, ".foot-link"), page.locator(".foot-link").get_attribute("href")),
         ("Submission notes", "submission.html"))

    overview = page.evaluate(
        """() => {
          const ov = document.querySelector('.overview');
          const stats = Array.from(ov.querySelectorAll(':scope > .stat'));
          const cs = getComputedStyle(stats[0]);
          return {
            display: getComputedStyle(ov).display,
            stats: stats.length,
            bg: getComputedStyle(ov).backgroundColor,
            statShadow: cs.boxShadow,
            divider: getComputedStyle(stats[1]).borderLeftWidth,
            statBg: cs.backgroundColor
          };
        }"""
    )
    r.eq("summary is one unified strip", (overview["display"], overview["stats"], overview["bg"], overview["statShadow"], overview["divider"], overview["statBg"]),
         ("grid", 3, "rgb(255, 253, 248)", "none", "1px", "rgba(0, 0, 0, 0)"))

    motion = page.evaluate(
        """() => Array.from(document.querySelectorAll('.project-card')).slice(0, 3).map(c => {
          const cs = getComputedStyle(c);
          return { name: cs.animationName, delay: cs.animationDelay };
        })"""
    )
    r.eq("card entrance animation", [m["name"] for m in motion], ["card-in", "card-in", "card-in"])
    delays = [float(m["delay"].replace("s", "")) for m in motion]
    r.check("card entrance delays stagger", delays[0] < delays[1] < delays[2], delays)

    body_text = page.locator("body").inner_text()
    bad = [word for word in FORBIDDEN_UI if word.lower() in body_text.lower()]
    r.check("no club/personal/holiday wording in the UI", not bad, bad)
    private_timeline = [w.strip() for w in os.environ.get("GOODWORK_PRIVATE_WORDS", "").split(",") if w.strip()]
    leaked = [word for word in private_timeline if word.lower() in body_text.lower()]
    r.check("no school/grade/city/meeting timeline leaks into the public app", not leaked, leaked)
    r.check("no em or en dashes in visible showcase copy", not any(dash in body_text for dash in ("—", "–")))

    store = read_store(page, SHOWCASE_KEY)
    r.check("showcase store seeded", isinstance(store, list) and len(store) == 5, store if not isinstance(store, list) else len(store))
    r.check("blank store untouched", read_raw(page, BLANK_KEY) is None)
    today = browser_today(page)
    if isinstance(store, list) and len(store) == 5:
        r.eq("stored demo ids", [p["id"] for p in store], DEMO_IDS)
        r.eq("stored demo names", [p["name"] for p in store], [d[0] for d in DEMO])
        r.eq("stored demo clients", [p["client"] for p in store], [d[1] for d in DEMO])
        r.eq("stored demo statuses", [p["status"] for p in store], DEMO_STATUS)
        r.eq("stored demo deadlines are relative to today", [p["deadline"] for p in store], [offset_date(today, d[2]) for d in DEMO])
        r.eq("stored demo checks", [p["checks"] for p in store], DEMO_CHECKS)
        r.check("stored demo notes are short and present", all(10 < len(p["note"]) <= 240 for p in store))
    r.check("no JS errors after render", not errors, errors)
    ctx.close()


def test_edits_persist_and_reset(r, browser, urls):
    r.begin("index.html edits persist after reload; Reset demo restores originals")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(250)
    today = browser_today(page)

    add_project(page, "Newsletter launch page", "Cedar House", offset_date(today, 20), "in-progress", "Draft the intro and check the sign-up form.")
    r.eq("add creates a sixth card", page.locator(".project-card").count(), 6)
    r.eq("add updates summary", get_stats(page), ("6", "5", "1", "17%"))
    r.eq("add toast", txt(page, "#toastText"), "Project added.")
    r.eq("new card sorts newest first", card_titles(page)[0], "Newsletter launch page")
    r.eq("new card starts at 0/4", readiness(page)[0], "0/4")
    r.eq("focus returns to the name field", focus_info(page)["id"], "projectName")
    added_id = card_ids(page)[0]
    r.eq("new card note", txt(page, '.project-card[data-id="{}"] .card-note'.format(added_id)), "Draft the intro and check the sign-up form.")

    page.locator('.project-card[data-id="{}"] [data-action="edit"]'.format(added_id)).click()
    page.wait_for_timeout(180)
    r.eq("edit mode heading", txt(page, "#composerTitle"), "Edit project")
    r.check("edit chip visible", page.locator("#editChip").is_visible())
    r.check("cancel edit visible", page.locator("#cancelEditBtn").is_visible())
    r.eq("edit prefills name", page.input_value("#projectName"), "Newsletter launch page")
    r.eq("edit submit label", txt(page, "#submitLabel"), "Save changes")
    page.fill("#projectName", "Newsletter launch page v2")
    choose_status(page, "review")
    page.fill("#note", "Ready for a final content check.")
    page.locator("#submitBtn").click()
    page.wait_for_timeout(220)
    r.eq("edit updates title", txt(page, '.project-card[data-id="{}"] .card-title'.format(added_id)), "Newsletter launch page v2")
    r.eq("edit updates status", txt(page, '.project-card[data-id="{}"] .status-pill'.format(added_id)), "Needs review")
    r.eq("edit keeps summary", get_stats(page), ("6", "5", "1", "17%"))
    r.eq("edit toast", txt(page, "#toastText"), "Changes saved.")
    r.eq("edit focus returns to card toggle", (focus_info(page)["action"], focus_info(page)["card"]), ("toggle", added_id))

    page.locator('.project-card[data-id="demo-spring-fundraiser"] [data-action="edit"]').click()
    page.wait_for_timeout(150)
    page.fill("#projectName", "Should not be saved")
    page.locator("#cancelEditBtn").click()
    page.wait_for_timeout(180)
    r.eq("cancel edit leaves card unchanged", txt(page, '.project-card[data-id="demo-spring-fundraiser"] .card-title'), "Spring fundraiser landing page")
    r.eq("cancel edit restores form heading", txt(page, "#composerTitle"), "Add a project")
    r.check("cancel edit hides chip", not page.locator("#editChip").is_visible())

    open_launch_from_card(page, added_id)
    checks = page.locator('input[name="launchCheck"]')
    checks.nth(0).check()
    checks.nth(2).check()
    r.eq("dialog progress tracks boxes", txt(page, "#launchProgress"), "2 of 4 checked")
    page.locator("#launchSaveBtn").click()
    page.wait_for_timeout(220)
    r.eq("launch save updates card", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(added_id)), "2/4")
    r.eq("launch save toast", txt(page, "#toastText"), "Launch check saved: 2/4 for Newsletter launch page v2.")
    r.eq("launch save returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", added_id))
    store = read_store(page, SHOWCASE_KEY)
    saved = [p for p in store if p["id"] == added_id][0]
    r.eq("launch save persists checks", saved["checks"], [True, False, True, False])

    page.reload(wait_until="load")
    page.wait_for_timeout(260)
    r.eq("reload keeps six cards", page.locator(".project-card").count(), 6)
    r.eq("reload keeps edited title", txt(page, '.project-card[data-id="{}"] .card-title'.format(added_id)), "Newsletter launch page v2")
    r.eq("reload keeps edited status", txt(page, '.project-card[data-id="{}"] .status-pill'.format(added_id)), "Needs review")
    r.eq("reload keeps saved checks", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(added_id)), "2/4")
    r.eq("reload keeps summary", get_stats(page), ("6", "5", "1", "17%"))

    click_filter(page, "active")
    page.select_option("#sortSelect", "name")
    page.wait_for_timeout(150)
    page.locator("#resetDemoBtn").click()
    page.wait_for_timeout(260)
    r.eq("reset restores five cards", page.locator(".project-card").count(), 5)
    r.eq("reset restores summary", get_stats(page), ("5", "4", "1", "20%"))
    r.eq("reset restores original order", card_ids(page), DEMO_IDS)
    r.eq("reset restores readiness", readiness(page), [d[4] for d in DEMO])
    r.eq("reset returns to All", page.locator('input[name="view"][value="all"]').is_checked(), True)
    r.eq("reset returns to Newest", page.input_value("#sortSelect"), "newest")
    r.eq("reset toast", txt(page, "#toastText"), "Demo reset to five fresh projects.")
    r.eq("reset focuses reset button", focus_info(page)["id"], "resetDemoBtn")
    store = read_store(page, SHOWCASE_KEY)
    r.eq("reset replaces showcase store", [p["id"] for p in store], DEMO_IDS)
    r.check("added project removed from store", all(p["id"] != added_id for p in store))

    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("reset persists after reload", (page.locator(".project-card").count(), get_stats(page)), (5, ("5", "4", "1", "20%")))

    set_store(page, SHOWCASE_KEY, "[]")
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("a saved empty showcase stays empty after reload", (page.locator(".project-card").count(), get_stats(page)), (0, ("0", "0", "0", "0%")))
    r.eq("an empty showcase does not silently reseed", read_store(page, SHOWCASE_KEY), [])
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("a second reload still respects the empty workspace", page.locator(".project-card").count(), 0)
    page.locator("#resetDemoBtn").click()
    page.wait_for_timeout(220)
    r.eq("Reset demo explicitly restores the populated showcase", (page.locator(".project-card").count(), get_stats(page)), (5, ("5", "4", "1", "20%")))
    r.check("no JS errors during edits/reset", not errors, errors)
    ctx.close()


def test_complete_reopen(r, browser, urls):
    r.begin("complete and reopen restores the previous active status")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(250)

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="toggle"]').click()
    page.wait_for_timeout(220)
    r.eq("completing overdue project updates summary", get_stats(page), ("5", "3", "2", "40%"))
    r.eq("completed project status", txt(page, '.project-card[data-id="demo-donation-pass"] .status-pill'), "Completed")
    callout = callout_state(page)
    r.eq("next action moves to due-today project", (callout["title"], callout["client"], callout["timing"]),
         ("Winter concert ticket page", "Foxglove Community Choir", "Due today"))
    r.eq("complete toast", txt(page, "#toastText"), "Marked complete.")
    r.eq("focus stays on card toggle", (focus_info(page)["action"], focus_info(page)["card"]), ("toggle", "demo-donation-pass"))

    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("completion persists after reload", (get_stats(page), txt(page, '.project-card[data-id="demo-donation-pass"] .status-pill')),
         (("5", "3", "2", "40%"), "Completed"))

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="toggle"]').click()
    page.wait_for_timeout(220)
    r.eq("reopening restores summary", get_stats(page), ("5", "4", "1", "20%"))
    r.eq("reopening restores Needs review", txt(page, '.project-card[data-id="demo-donation-pass"] .status-pill'), "Needs review")
    callout = callout_state(page)
    r.eq("reopening restores overdue next action", (callout["title"], callout["timing"]),
         ("Donation page accessibility pass", "Overdue by 2 days"))
    r.eq("reopen toast", txt(page, "#toastText"), "Project reopened.")
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("reopen persists after reload", (get_stats(page), txt(page, '.project-card[data-id="demo-donation-pass"] .status-pill')),
         (("5", "4", "1", "20%"), "Needs review"))

    click_filter(page, "completed")
    r.eq("completed filter shows one card", card_titles(page), ["Volunteer handbook microsite"])
    page.locator('.project-card[data-id="demo-handbook"] [data-action="toggle"]').click()
    page.wait_for_timeout(220)
    r.eq("reopening in Completed moves it out", (page.locator(".project-card").count(), page.locator("#emptyBoard").is_visible()), (0, True))
    r.eq("filtered empty heading", txt(page, "#emptyBoard h3"), "Nothing in this view")
    r.check("filtered empty message names Completed", "Nothing completed yet" in txt(page, "#emptyBoard p"))
    r.eq("reopen from completed toast", txt(page, "#toastText"), "Reopened. Moved to Active.")
    r.eq("all five projects active now", get_stats(page), ("5", "5", "0", "0%"))
    page.locator('#emptyBoard [data-empty="all"]').click()
    page.wait_for_timeout(180)
    r.eq("Show all projects returns to full board", (page.locator(".project-card").count(), page.locator('input[name="view"][value="all"]').is_checked()), (5, True))
    r.check("no JS errors during complete/reopen", not errors, errors)
    ctx.close()


def test_next_best_action(r, browser, urls):
    r.begin("next best action ranks overdue, today, then nearest deadline")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(250)

    page.locator("#nextActionBtn").click()
    page.wait_for_timeout(160)
    r.check("callout button opens the launch dialog", dialog_open(page))
    r.eq("callout opens the correct project", txt(page, "#launchProjectName"), "Donation page accessibility pass")
    page.locator("#launchCancelBtn").click()
    page.wait_for_timeout(160)
    r.eq("callout focus returns after cancel", focus_info(page)["id"], "nextActionBtn")

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="toggle"]').click()
    page.wait_for_timeout(200)
    c = callout_state(page)
    r.eq("after overdue completes: due today", (c["title"], c["client"], c["timing"]),
         ("Winter concert ticket page", "Foxglove Community Choir", "Due today"))

    page.locator('.project-card[data-id="demo-winter-concert"] [data-action="toggle"]').click()
    page.wait_for_timeout(200)
    c = callout_state(page)
    r.eq("after today completes: nearest upcoming", (c["title"], c["client"], c["timing"]),
         ("Volunteer workshop sign-up", "Hearthside Craft Collective", "Due in 4 days"))

    page.locator('.project-card[data-id="demo-workshop-signup"] [data-action="toggle"]').click()
    page.wait_for_timeout(200)
    c = callout_state(page)
    r.eq("after nearest completes: next upcoming", (c["title"], c["client"], c["timing"]),
         ("Spring fundraiser landing page", "Harbor & Pine Community Fridge", "Due in 11 days"))

    page.locator('.project-card[data-id="demo-spring-fundraiser"] [data-action="toggle"]').click()
    page.wait_for_timeout(200)
    c = callout_state(page)
    r.check("callout hides when no active projects remain", c["hidden"] is True)

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="toggle"]').click()
    page.wait_for_timeout(200)
    c = callout_state(page)
    r.check("callout returns when a project is reopened", c["hidden"] is False)
    r.eq("reopened overdue project is next", (c["title"], c["timing"]), ("Donation page accessibility pass", "Overdue by 2 days"))

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="ask-delete"]').click()
    page.wait_for_timeout(120)
    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="confirm-delete"]').click()
    page.wait_for_timeout(220)
    c = callout_state(page)
    r.check("deleting the last active project hides the callout", c["hidden"] is True)
    page.locator("#undoBtn").click()
    page.wait_for_timeout(220)
    c = callout_state(page)
    r.eq("undo restores the callout", (c["title"], c["timing"]), ("Donation page accessibility pass", "Overdue by 2 days"))

    page.locator("#resetDemoBtn").click()
    page.wait_for_timeout(220)
    c = callout_state(page)
    r.eq("reset restores initial callout", (c["title"], c["client"], c["timing"]),
         ("Donation page accessibility pass", "Larkspur Community Fridge", "Overdue by 2 days"))

    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="ask-delete"]').click()
    page.wait_for_timeout(120)
    page.locator('.project-card[data-id="demo-donation-pass"] [data-action="confirm-delete"]').click()
    page.wait_for_timeout(220)
    c = callout_state(page)
    r.eq("deleting the urgent project advances the callout", (c["title"], c["timing"]), ("Winter concert ticket page", "Due today"))
    page.locator("#undoBtn").click()
    page.wait_for_timeout(220)
    c = callout_state(page)
    r.eq("undo restores the urgent callout", (c["title"], c["timing"]), ("Donation page accessibility pass", "Overdue by 2 days"))
    r.check("no JS errors during next-action checks", not errors, errors)
    ctx.close()


def test_delete_escape_keep_undo(r, browser, urls):
    r.begin("delete confirmation, Escape/Keep it, undo after 4.5 seconds, dismiss")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(250)
    spring = '.project-card[data-id="demo-spring-fundraiser"]'

    page.locator(spring + ' [data-action="ask-delete"]').click()
    page.wait_for_timeout(140)
    r.check("delete asks for confirmation", page.locator(spring + " .is-confirming").count() == 1)
    r.eq("confirm prompt", txt(page, spring + " .confirm-copy"), "Delete this project?")
    r.eq("confirm buttons", texts(page, spring + " .card-actions button"), ["Delete project", "Keep it"])
    r.eq("focus starts on Keep it", (focus_info(page)["action"], focus_info(page)["card"]), ("cancel-delete", "demo-spring-fundraiser"))

    page.keyboard.press("Escape")
    page.wait_for_timeout(160)
    r.eq("Escape cancels delete", (page.locator(".project-card").count(), page.locator(spring + " .is-confirming").count()), (5, 0))
    r.eq("Escape returns focus to Delete", (focus_info(page)["action"], focus_info(page)["card"]), ("ask-delete", "demo-spring-fundraiser"))
    r.check("Escape leaves undo hidden", not page.locator("#undoBar").is_visible())

    page.locator(spring + ' [data-action="ask-delete"]').click()
    page.wait_for_timeout(100)
    page.locator(spring + ' [data-action="cancel-delete"]').click()
    page.wait_for_timeout(140)
    r.eq("Keep it keeps the project", (page.locator(".project-card").count(), page.locator(spring).count()), (5, 1))
    r.eq("Keep it returns focus to Delete", (focus_info(page)["action"], focus_info(page)["card"]), ("ask-delete", "demo-spring-fundraiser"))
    r.check("Keep it leaves undo hidden", not page.locator("#undoBar").is_visible())

    page.locator(spring + ' [data-action="ask-delete"]').click()
    page.wait_for_timeout(100)
    page.locator(spring + ' [data-action="confirm-delete"]').click()
    page.wait_for_timeout(200)
    r.eq("confirm delete removes the card", (page.locator(".project-card").count(), page.locator(spring).count()), (4, 0))
    r.eq("delete updates summary", get_stats(page), ("4", "3", "1", "25%"))
    r.check("undo bar appears", page.locator("#undoBar").is_visible())
    r.eq("undo copy", txt(page, "#undoCopy"), 'Deleted "Spring fundraiser landing page".')
    r.eq("focus moves to Undo", focus_info(page)["id"], "undoBtn")

    page.wait_for_timeout(4600)
    r.eq("undo is still available after 4.5 seconds", (page.locator(".project-card").count(), page.locator("#undoBar").is_visible()), (4, True))
    page.locator("#undoBtn").click()
    page.wait_for_timeout(220)
    r.eq("undo restores the card and order", card_ids(page), DEMO_IDS)
    r.eq("undo restores summary", get_stats(page), ("5", "4", "1", "20%"))
    r.check("undo bar hides after undo", not page.locator("#undoBar").is_visible())
    r.eq("undo toast", txt(page, "#toastText"), "Project restored.")
    r.eq("undo returns focus to restored card", (focus_info(page)["action"], focus_info(page)["card"]), ("toggle", "demo-spring-fundraiser"))

    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("undo persists after reload", (page.locator(".project-card").count(), get_stats(page)), (5, ("5", "4", "1", "20%")))

    donation = '.project-card[data-id="demo-donation-pass"]'
    page.locator(donation + ' [data-action="ask-delete"]').click()
    page.wait_for_timeout(100)
    page.locator(donation + ' [data-action="confirm-delete"]').click()
    page.wait_for_timeout(200)
    r.eq("deleting overdue project updates next action", callout_state(page)["title"], "Winter concert ticket page")
    page.locator("#dismissUndoBtn").click()
    page.wait_for_timeout(160)
    r.check("dismiss hides undo bar", not page.locator("#undoBar").is_visible())
    r.eq("dismiss focuses board title", focus_info(page)["id"], "boardTitle")
    r.eq("dismiss keeps deletion", page.locator(".project-card").count(), 4)
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("dismissed deletion persists", (page.locator(".project-card").count(), page.locator(donation).count()), (4, 0))
    r.check("no JS errors during delete/undo", not errors, errors)
    ctx.close()


def test_filters_and_sorts(r, browser, urls):
    r.begin("filters and all three sorts")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(300)

    r.eq("default order is newest first", card_ids(page), DEMO_IDS)
    r.eq("filter counts", (txt(page, "#countAll"), txt(page, "#countActive"), txt(page, "#countCompleted")), ("5", "4", "1"))

    click_filter(page, "active")
    r.eq("Active filter shows four cards", card_ids(page), DEMO_IDS[:4])
    r.eq("Active board count", txt(page, "#boardCount"), "4 of 5 projects shown")
    r.check("filter change marks list entering", page.locator("#projectList").evaluate("el => el.classList.contains('is-entering')"))

    click_filter(page, "completed")
    r.eq("Completed filter shows one card", card_ids(page), ["demo-handbook"])
    r.eq("Completed board count", txt(page, "#boardCount"), "1 of 5 projects shown")

    click_filter(page, "all")
    r.eq("All filter shows five cards", card_ids(page), DEMO_IDS)
    r.eq("All board count", txt(page, "#boardCount"), "5 projects")

    page.select_option("#sortSelect", "deadline")
    page.wait_for_timeout(180)
    r.eq("Deadline sort puts overdue first and completed last",
         card_ids(page), ["demo-donation-pass", "demo-winter-concert", "demo-workshop-signup", "demo-spring-fundraiser", "demo-handbook"])
    r.check("sort change marks list entering", page.locator("#projectList").evaluate("el => el.classList.contains('is-entering')"))

    page.select_option("#sortSelect", "name")
    page.wait_for_timeout(180)
    r.eq("Name sort is A to Z", card_titles(page), [
        "Donation page accessibility pass",
        "Spring fundraiser landing page",
        "Volunteer handbook microsite",
        "Volunteer workshop sign-up",
        "Winter concert ticket page",
    ])

    page.select_option("#sortSelect", "newest")
    page.wait_for_timeout(180)
    r.eq("Newest sort restores demo order", card_ids(page), DEMO_IDS)

    click_filter(page, "active")
    page.select_option("#sortSelect", "deadline")
    page.wait_for_timeout(180)
    r.eq("Active + Deadline sort", card_ids(page), ["demo-donation-pass", "demo-winter-concert", "demo-workshop-signup", "demo-spring-fundraiser"])

    click_filter(page, "completed")
    page.select_option("#sortSelect", "name")
    page.wait_for_timeout(180)
    r.eq("Completed + Name sort", card_ids(page), ["demo-handbook"])
    r.check("no JS errors during filters/sorts", not errors, errors)
    ctx.close()


def test_validation_and_escaping(r, browser, urls):
    r.begin("form validation and HTML escaping")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(220)
    today = browser_today(page)

    page.evaluate("document.getElementById('deadline').value = ''")
    page.locator("#submitBtn").click()
    page.wait_for_timeout(160)
    r.check("empty submit adds no card", page.locator(".project-card").count() == 5)
    r.eq("empty name error", txt(page, "#projectNameError"), "Add a project name.")
    r.eq("empty client error", txt(page, "#clientError"), "Add the nonprofit or client.")
    r.eq("empty deadline error", txt(page, "#deadlineError"), "Choose a deadline.")
    r.eq("invalid fields marked", page.locator("#projectName").get_attribute("aria-invalid"), "true")
    r.eq("focus lands on first invalid field", focus_info(page)["id"], "projectName")
    r.eq("validation toast", txt(page, "#toastText"), "Check the highlighted fields.")

    page.fill("#projectName", "Valid name")
    page.locator("#submitBtn").click()
    page.wait_for_timeout(160)
    r.check("name error clears after input", not page.locator("#projectNameError").is_visible())
    r.eq("client error remains", txt(page, "#clientError"), "Add the nonprofit or client.")
    r.eq("focus moves to client", focus_info(page)["id"], "client")
    r.eq("deadline error remains", txt(page, "#deadlineError"), "Choose a deadline.")

    page.fill("#client", "Valid client")
    page.fill("#deadline", offset_date(today, 3))
    page.evaluate(
        """() => {
          const n = document.getElementById('note');
          n.value = 'x'.repeat(241);
          n.dispatchEvent(new Event('input', { bubbles: true }));
        }"""
    )
    page.wait_for_timeout(80)
    r.eq("note counter reflects over-limit input", txt(page, "#noteCount"), "241/240")
    r.check("note counter flags near limit", page.locator("#noteCount").evaluate("el => el.classList.contains('is-near')"))
    page.locator("#submitBtn").click()
    page.wait_for_timeout(160)
    r.eq("over-limit note error", txt(page, "#noteError"), "Keep the note to 240 characters or fewer.")
    r.eq("focus moves to over-limit note", focus_info(page)["id"], "note")
    r.check("over-limit note does not add a card", page.locator(".project-card").count() == 5)

    page.evaluate("document.getElementById('note').value = ''")
    page.locator("#submitBtn").click()
    page.wait_for_timeout(180)
    r.eq("valid submit after errors adds one card", page.locator(".project-card").count(), 6)

    evil_name = '<img src=x onerror="window.__xss=1"> & <b>bold</b>'
    evil_client = 'Fox & <script>window.__xss=2</script>'
    evil_note = '<svg onload="window.__xss=3">'
    add_project(page, evil_name, evil_client, offset_date(today, -10), "in-progress", evil_note)
    r.eq("escaped title renders literal text", txt(page, ".project-card:first-child .card-title"), evil_name)
    r.eq("escaped client renders literal text", txt(page, ".project-card:first-child .card-client span:last-child"), evil_client)
    r.eq("escaped note renders literal text", txt(page, ".project-card:first-child .card-note"), evil_note)
    r.check("no injected elements in cards", page.locator("#projectList img, #projectList b, #projectList script, #projectList svg:not(.icon)").count() == 0)
    r.check("no injected elements in callout", page.locator("#nextAction img, #nextAction b, #nextAction script, #nextAction svg:not(.icon)").count() == 0)
    r.eq("callout shows escaped project as text", callout_state(page)["title"], evil_name)
    r.eq("callout shows escaped client as text", callout_state(page)["client"], evil_client)
    r.eq("no script executed", page.evaluate("typeof window.__xss"), "undefined")
    open_launch_from_card(page, card_ids(page)[0])
    r.eq("dialog shows escaped project as text", txt(page, "#launchProjectName"), evil_name)
    r.eq("dialog shows escaped client as text", txt(page, "#launchClientName"), evil_client)
    r.check("no injected elements in dialog", page.locator("#launchDialog img, #launchDialog script, #launchDialog svg:not(.icon)").count() == 0)
    page.locator("#launchCancelBtn").click()
    page.wait_for_timeout(140)

    page.locator("#resetDemoBtn").click()
    page.wait_for_timeout(220)
    r.eq("reset clears escaped test data", (page.locator(".project-card").count(), callout_state(page)["title"]),
         (5, "Donation page accessibility pass"))
    r.check("no JS errors during validation/escaping", not errors, errors)
    ctx.close()


def test_launch_check(r, browser, urls):
    r.begin("launch check dialog, persistence, cancel/Escape, focus return")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(250)

    winter = "demo-winter-concert"
    donation = "demo-donation-pass"
    open_launch_from_card(page, winter)
    r.check("dialog opens as a native modal", dialog_open(page) and page.locator("#launchDialog").evaluate("d => d.matches(':modal')"))
    r.eq("dialog role is exposed", page.get_by_role("dialog").count(), 1)
    r.check("dialog is labelled by title and project",
            page.locator("#launchDialog").get_attribute("aria-labelledby") == "launchDialogTitle launchProjectName")
    r.check("dialog is described by disclaimer", page.locator("#launchDialog").get_attribute("aria-describedby") == "launchDialogDesc")
    r.eq("dialog title", txt(page, "#launchDialogTitle"), "Launch check")
    r.eq("dialog names correct project", txt(page, "#launchProjectName"), "Winter concert ticket page")
    r.eq("dialog names correct client", txt(page, "#launchClientName"), "Foxglove Community Choir")
    desc = txt(page, "#launchDialogDesc")
    r.check("dialog calls it a checklist, not a guarantee", "checklist" in desc.lower() and "not a guarantee" in desc.lower(), desc)
    r.eq("four checklist labels", texts(page, "#launchChecks .check-row > span"), CHECK_LABELS)
    checks = page.locator('input[name="launchCheck"]')
    r.eq("four checkboxes", checks.count(), 4)
    r.eq("winter starts with all boxes unchecked", [checks.nth(i).is_checked() for i in range(4)], [False, False, False, False])
    r.eq("dialog progress starts at zero", txt(page, "#launchProgress"), "0 of 4 checked")
    r.check("focus starts on first checkbox", page.evaluate("document.activeElement === document.querySelector('input[name=\"launchCheck\"]')"))
    r.check("dialog has Save checks and Cancel", page.get_by_role("button", name="Save checks").count() == 1 and page.get_by_role("button", name="Cancel").count() == 1)

    for i in range(4):
        checks.nth(i).check()
    r.eq("dialog progress reaches four", txt(page, "#launchProgress"), "4 of 4 checked")
    page.locator("#launchSaveBtn").click()
    page.wait_for_timeout(240)
    r.check("save closes dialog", not dialog_open(page))
    r.eq("save toast names project and count", txt(page, "#toastText"), "Launch check saved: 4/4 for Winter concert ticket page.")
    r.eq("saved card shows 4/4", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(winter)), "4/4")
    r.eq("saved card fills four segments", page.locator('.project-card[data-id="{}"] .readiness-seg.is-on'.format(winter)).count(), 4)
    r.check("saved card gets complete styling", page.locator('.project-card[data-id="{}"] .readiness.is-complete'.format(winter)).count() == 1)
    store = read_store(page, SHOWCASE_KEY)
    r.eq("checks persist to store", [p for p in store if p["id"] == winter][0]["checks"], [True, True, True, True])
    r.eq("save returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", winter))

    page.reload(wait_until="load")
    page.wait_for_timeout(240)
    r.eq("launch checks survive reload", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(winter)), "4/4")
    open_launch_from_card(page, winter)
    r.eq("reopened dialog restores checked boxes", [checks.nth(i).is_checked() for i in range(4)], [True, True, True, True])
    page.locator("#launchCancelBtn").click()
    page.wait_for_timeout(180)
    r.eq("cancel returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", winter))

    before = read_raw(page, SHOWCASE_KEY)
    open_launch_from_card(page, donation)
    r.eq("donation starts at 1/4", txt(page, "#launchProgress"), "1 of 4 checked")
    r.eq("donation stored checks reflected", [checks.nth(i).is_checked() for i in range(4)], [True, False, False, False])
    checks.nth(0).uncheck()
    page.locator("#launchCancelBtn").click()
    page.wait_for_timeout(180)
    r.check("Cancel closes dialog", not dialog_open(page))
    r.eq("Cancel saves nothing to the card", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(donation)), "1/4")
    r.eq("Cancel saves nothing to storage", read_raw(page, SHOWCASE_KEY), before)
    r.eq("Cancel returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", donation))

    open_launch_from_card(page, donation)
    checks.nth(1).check()
    checks.nth(2).check()
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    r.check("Escape closes dialog", not dialog_open(page))
    r.eq("Escape saves nothing to the card", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(donation)), "1/4")
    r.eq("Escape saves nothing to storage", read_raw(page, SHOWCASE_KEY), before)
    r.eq("Escape returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", donation))

    open_launch_from_card(page, "demo-handbook")
    r.eq("completed handbook dialog is 4/4", txt(page, "#launchProgress"), "4 of 4 checked")
    r.eq("completed handbook boxes all checked", [checks.nth(i).is_checked() for i in range(4)], [True, True, True, True])
    page.locator("#launchCloseBtn").click()
    page.wait_for_timeout(180)
    r.eq("close X returns focus to card launch button", (focus_info(page)["action"], focus_info(page)["card"]), ("launch", "demo-handbook"))

    page.locator("#nextActionBtn").click()
    page.wait_for_timeout(160)
    r.eq("callout opens donation launch check", txt(page, "#launchProjectName"), "Donation page accessibility pass")
    checks.nth(3).check()
    page.locator("#launchSaveBtn").click()
    page.wait_for_timeout(220)
    r.eq("callout save updates donation to 2/4", txt(page, '.project-card[data-id="{}"] .readiness-count'.format(donation)), "2/4")
    r.eq("callout save returns focus to callout button", focus_info(page)["id"], "nextActionBtn")
    r.eq("callout save persists 2/4", [p for p in read_store(page, SHOWCASE_KEY) if p["id"] == donation][0]["checks"], [True, False, False, True])
    r.check("no JS errors during launch checks", not errors, errors)
    ctx.close()


def test_blank_workspace(r, browser, urls):
    r.begin("blank.html starts empty, loads examples, and keeps stores separate")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    reqs = []
    page, errors = open_page(ctx, urls["blank"], reqs)
    page.wait_for_timeout(500)

    r.check("only local requests", all(url_allowed(u, urls) for u in reqs), [u for u in reqs if not url_allowed(u, urls)])
    r.eq("blank summary is zeroed", get_stats(page), ("0", "0", "0", "0%"))
    r.eq("blank has no cards", page.locator(".project-card").count(), 0)
    r.check("blank shows empty board", page.locator("#emptyBoard").is_visible())
    r.eq("blank empty heading", txt(page, "#emptyBoard h3"), "A blank workspace")
    r.eq("blank empty actions", texts(page, "#emptyBoard button"), ["Add a project", "Load example projects"])
    r.check("blank callout is hidden", callout_state(page)["hidden"] is True)
    r.check("blank has no showcase project text", "Donation page accessibility pass" not in page.locator("body").inner_text())
    r.eq("blank header controls", texts(page, ".header-actions .btn:visible"), ["Open showcase", "New project"])
    r.check("Reset demo is hidden in blank mode", not page.locator("#resetDemoBtn").is_visible())
    r.eq("Open showcase points at index.html", page.locator("#openShowcaseLink").get_attribute("href"), "index.html")
    r.eq("blank mode badge", txt(page, ".mode-badge:visible"), "Blank workspace")
    dot = page.locator(".badge-blank .mode-dot").evaluate(
        "el => { const cs = getComputedStyle(el); return { bg: cs.backgroundColor, anim: cs.animationName }; }"
    )
    r.eq("blank dot is neutral and still", (dot["bg"], dot["anim"]), ("rgb(139, 153, 143)", "none"))
    r.eq("blank footer copy", texts(page, ".foot-copy p"), [
        "Goodwork keeps this workspace in your browser.",
        "Demo projects and clients are fictional.",
    ])
    r.check("fresh blank writes neither store", read_raw(page, BLANK_KEY) is None and read_raw(page, SHOWCASE_KEY) is None,
            (read_raw(page, BLANK_KEY), read_raw(page, SHOWCASE_KEY)))

    page.get_by_role("button", name="Load example projects").click()
    page.wait_for_timeout(260)
    r.eq("Load example projects fills the board", page.locator(".project-card").count(), 5)
    r.eq("loaded examples summary", get_stats(page), ("5", "4", "1", "20%"))
    r.eq("loaded examples order", card_ids(page), DEMO_IDS)
    r.eq("loaded examples readiness", readiness(page), [d[4] for d in DEMO])
    c = callout_state(page)
    r.eq("loaded examples callout", (c["title"], c["client"], c["timing"]),
         ("Donation page accessibility pass", "Larkspur Community Fridge", "Overdue by 2 days"))
    r.eq("load examples toast", txt(page, "#toastText"), "Five fictional example projects loaded.")
    r.eq("focus lands on first card toggle", (focus_info(page)["action"], focus_info(page)["card"]), ("toggle", "demo-spring-fundraiser"))
    blank_store = read_store(page, BLANK_KEY)
    r.check("blank store now has the five examples", isinstance(blank_store, list) and len(blank_store) == 5)
    if isinstance(blank_store, list) and len(blank_store) == 5:
        r.eq("blank store has same names as showcase", [p["name"] for p in blank_store], [d[0] for d in DEMO])
        r.eq("blank store has same checks as showcase", [p["checks"] for p in blank_store], DEMO_CHECKS)
        today = browser_today(page)
        r.eq("blank store deadlines are relative to today", [p["deadline"] for p in blank_store], [offset_date(today, d[2]) for d in DEMO])
    r.check("loading examples never writes the showcase store", read_raw(page, SHOWCASE_KEY) is None)

    page.reload(wait_until="load")
    page.wait_for_timeout(240)
    r.eq("blank examples persist after reload", (page.locator(".project-card").count(), get_stats(page)), (5, ("5", "4", "1", "20%")))

    today = browser_today(page)
    add_project(page, "Blank-only project", "Blank Workspace Org", offset_date(today, 5), "planning", "Lives only in the blank store.")
    r.eq("blank accepts a sixth project", page.locator(".project-card").count(), 6)
    r.eq("blank store has six", len(read_store(page, BLANK_KEY)), 6)
    r.check("blank edits still leave showcase store empty", read_raw(page, SHOWCASE_KEY) is None)

    page.locator("#openShowcaseLink").click()
    page.wait_for_load_state("load")
    page.wait_for_timeout(260)
    r.check("Open showcase navigates to index.html", page.url.endswith("index.html") or page.url.rstrip("/") == urls["root"].rstrip("/"), page.url)
    r.eq("showcase seeds its own five projects", (page.locator(".project-card").count(), get_stats(page)), (5, ("5", "4", "1", "20%")))
    r.check("showcase does not see the blank-only project", page.locator(".card-title", has_text="Blank-only project").count() == 0)
    showcase_store = read_store(page, SHOWCASE_KEY)
    r.check("showcase store seeded five", isinstance(showcase_store, list) and len(showcase_store) == 5)
    r.eq("blank store unchanged by showcase", len(read_store(page, BLANK_KEY)), 6)
    r.check("no JS errors during blank checks", not errors, errors)
    ctx.close()


def test_storage_edge_cases(r, browser, urls):
    r.begin("corrupt storage, legacy normalization, blocked storage, cross-tab sync")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(200)

    set_store(page, SHOWCASE_KEY, "{not valid json")
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.check("corrupt showcase storage does not crash", not errors, errors)
    r.eq("corrupt showcase starts empty", (page.locator(".project-card").count(), txt(page, "#emptyBoard h3")), (0, "A blank workspace"))
    r.check("corrupt showcase hides callout", callout_state(page)["hidden"] is True)
    today = browser_today(page)
    add_project(page, "After corrupt", "Recovered Org", offset_date(today, 2), "planning", "")
    r.eq("app remains usable after corrupt storage", (page.locator(".project-card").count(), len(read_store(page, SHOWCASE_KEY))), (1, 1))

    set_store(page, SHOWCASE_KEY, '{"not":"an array"}')
    page.reload(wait_until="load")
    page.wait_for_timeout(200)
    r.eq("non-array storage is ignored safely", page.locator(".project-card").count(), 0)

    legacy = [{
        "id": "legacy-1",
        "name": "Legacy project",
        "client": "Old Client",
        "deadline": offset_date(today, 3),
        "status": "in-progress",
        "note": "Stored before launch checks existed.",
        "createdAt": 1700000000000,
        "updatedAt": 1700000000000,
    }]
    set_store(page, SHOWCASE_KEY, __import__("json").dumps(legacy))
    page.reload(wait_until="load")
    page.wait_for_timeout(220)
    r.eq("legacy project loads", txt(page, ".project-card .card-title"), "Legacy project")
    r.eq("legacy project normalizes checks to 0/4", txt(page, ".project-card .readiness-count"), "0/4")
    r.eq("legacy project has four empty segments", page.locator(".project-card .readiness-seg.is-on").count(), 0)
    open_launch_from_card(page, "legacy-1")
    checks = page.locator('input[name="launchCheck"]')
    r.eq("legacy dialog shows all boxes unchecked", [checks.nth(i).is_checked() for i in range(4)], [False, False, False, False])
    checks.nth(1).check()
    page.locator("#launchSaveBtn").click()
    page.wait_for_timeout(200)
    r.eq("saving legacy project persists normalized checks", read_store(page, SHOWCASE_KEY)[0]["checks"], [False, True, False, False])
    page.reload(wait_until="load")
    page.wait_for_timeout(200)
    r.eq("normalized checks survive reload", txt(page, ".project-card .readiness-count"), "1/4")

    ctx.close()

    # Corrupt blank storage
    ctx_blank = browser.new_context(viewport={"width": 1280, "height": 900})
    bp, berrors = open_page(ctx_blank, urls["blank"])
    bp.wait_for_timeout(150)
    set_store(bp, BLANK_KEY, "broken")
    bp.reload(wait_until="load")
    bp.wait_for_timeout(200)
    r.check("corrupt blank storage does not crash", not berrors, berrors)
    r.eq("corrupt blank starts empty", (bp.locator(".project-card").count(), bp.locator("#emptyBoard").is_visible()), (0, True))
    bp.get_by_role("button", name="Load example projects").click()
    bp.wait_for_timeout(220)
    r.eq("corrupt blank recovers via Load example projects", (bp.locator(".project-card").count(), len(read_store(bp, BLANK_KEY))), (5, 5))
    ctx_blank.close()

    # Blocked localStorage
    blocked_ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    blocked_ctx.add_init_script(
        """(() => {
          const fail = function () { throw new DOMException('Storage blocked for test', 'SecurityError'); };
          Storage.prototype.setItem = fail;
          Storage.prototype.getItem = fail;
          Storage.prototype.removeItem = fail;
        })();"""
    )
    bp, blocked_errors = open_page(blocked_ctx, urls["index"])
    bp.wait_for_timeout(300)
    r.check("blocked storage shows visible warning", bp.locator("#storageNotice").is_visible())
    r.check("warning explains in-memory fallback", "Local saving is unavailable" in txt(bp, "#storageNotice"))
    r.eq("blocked showcase still seeds five in memory", (bp.locator(".project-card").count(), get_stats(bp)), (5, ("5", "4", "1", "20%")))
    today = browser_today(bp)
    add_project(bp, "Memory only", "No Storage Org", offset_date(today, 6), "planning", "In-memory check.")
    r.eq("blocked app remains usable in memory", (bp.locator(".project-card").count(), get_stats(bp)[0]), (6, "6"))
    open_launch_from_card(bp, "demo-winter-concert")
    for i in range(4):
        bp.locator('input[name="launchCheck"]').nth(i).check()
    bp.locator("#launchSaveBtn").click()
    bp.wait_for_timeout(220)
    r.eq("launch checks still save in memory", txt(bp, '.project-card[data-id="demo-winter-concert"] .readiness-count'), "4/4")
    bp.reload(wait_until="load")
    bp.wait_for_timeout(250)
    r.check("blocked warning persists after reload", bp.locator("#storageNotice").is_visible())
    r.eq("blocked reload falls back to seeded showcase", bp.locator(".project-card").count(), 5)
    r.check("no JS errors with blocked storage", not blocked_errors, blocked_errors)

    bp2, blocked_blank_errors = open_page(blocked_ctx, urls["blank"])
    bp2.wait_for_timeout(250)
    r.check("blocked blank shows warning", bp2.locator("#storageNotice").is_visible())
    r.eq("blocked blank starts at zero", bp2.locator(".project-card").count(), 0)
    bp2.get_by_role("button", name="Load example projects").click()
    bp2.wait_for_timeout(220)
    r.eq("blocked blank loads examples in memory", bp2.locator(".project-card").count(), 5)
    r.check("no JS errors in blocked blank", not blocked_blank_errors, blocked_blank_errors)
    blocked_ctx.close()

    # Cross-tab sync
    sync_ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page_a, errors_a = open_page(sync_ctx, urls["index"])
    page_b, errors_b = open_page(sync_ctx, urls["index"])
    page_a.wait_for_timeout(220)
    page_b.wait_for_timeout(220)
    r.eq("two tabs start with the same five", (page_a.locator(".project-card").count(), page_b.locator(".project-card").count()), (5, 5))
    today = browser_today(page_a)
    add_project(page_a, "Cross-tab project", "Sync Org", offset_date(today, 8), "planning", "Appears in the other tab.")
    page_b.wait_for_function("document.querySelectorAll('.project-card').length === 6", timeout=2500)
    r.eq("other tab receives added project", (page_b.locator(".project-card").count(), txt(page_b, ".project-card:first-child .card-title")), (6, "Cross-tab project"))
    open_launch_from_card(page_a, "demo-donation-pass")
    checks_a = page_a.locator('input[name="launchCheck"]')
    checks_a.nth(1).check()
    page_a.locator("#launchSaveBtn").click()
    page_a.wait_for_timeout(260)
    page_b.wait_for_function("document.querySelector('.project-card[data-id=\"demo-donation-pass\"] .readiness-count').textContent.trim() === '2/4'", timeout=2500)
    r.eq("other tab receives launch-check change", txt(page_b, '.project-card[data-id="demo-donation-pass"] .readiness-count'), "2/4")
    open_launch_from_card(page_a, "demo-donation-pass")
    page_b.locator('.project-card[data-id="demo-donation-pass"] [data-action="ask-delete"]').click()
    page_b.wait_for_timeout(100)
    page_b.locator('.project-card[data-id="demo-donation-pass"] [data-action="confirm-delete"]').click()
    page_a.wait_for_function("document.querySelectorAll('.project-card').length === 5", timeout=2500)
    page_a.wait_for_timeout(180)
    r.check("other tab closes a dialog for a removed project", not dialog_open(page_a))
    r.eq("other tab callout advances after removal", callout_state(page_a)["title"], "Winter concert ticket page")
    page_a.locator("#resetDemoBtn").click()
    page_a.wait_for_timeout(260)
    page_b.wait_for_function("document.querySelectorAll('.project-card').length === 5 && !!document.querySelector('.project-card[data-id=\"demo-donation-pass\"]')", timeout=2500)
    r.eq("reset propagates to the other tab", (page_b.locator(".project-card").count(), readiness(page_b)), (5, [d[4] for d in DEMO]))
    r.check("no JS errors in cross-tab pages", not errors_a and not errors_b, errors_a + errors_b)
    sync_ctx.close()


def test_responsive_layout(r, browser, urls):
    r.begin("no horizontal overflow or clipped controls at 1280, 390, and 320")
    widths = [(1280, 900), (390, 844), (320, 720)]

    for width, height in widths:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page, errors = open_page(ctx, urls["index"])
        page.wait_for_timeout(750)
        r.check("index {}: document does not scroll horizontally".format(width),
                page.evaluate("document.documentElement.scrollWidth <= window.innerWidth && document.body.scrollWidth <= window.innerWidth"),
                page.evaluate("({sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth, iw: window.innerWidth})"))
        issues = layout_issues(page)
        r.check("index {}: controls and containers fit without clipping".format(width), not issues, issues[:5])
        r.check("index {}: both header controls visible".format(width),
                page.locator("#resetDemoBtn").is_visible() and page.locator("#newProjectBtn").is_visible())
        cols = page.evaluate("getComputedStyle(document.querySelector('.workspace')).gridTemplateColumns.split(' ').length")
        r.eq("index {}: workspace columns".format(width), cols, 2 if width == 1280 else 1)
        card_cols = page.evaluate("getComputedStyle(document.querySelector('.project-grid')).gridTemplateColumns.split(' ').length")
        r.eq("index {}: project grid columns".format(width), card_cols, 2 if width == 1280 else 1)

        page.locator("#nextActionBtn").click()
        page.wait_for_timeout(240)
        r.check("index {}: launch dialog opens".format(width), dialog_open(page))
        r.check("index {}: launch dialog fits and controls are not clipped".format(width), not layout_issues(page), layout_issues(page)[:5])
        r.check("index {}: launch dialog has no horizontal scroll".format(width),
                page.locator("#launchDialog").evaluate("d => d.scrollWidth <= d.clientWidth + 1"))
        r.check("index {}: dialog actions visible".format(width),
                page.locator("#launchCancelBtn").is_visible() and page.locator("#launchSaveBtn").is_visible() and page.locator("#launchCloseBtn").is_visible())
        page.locator("#launchCancelBtn").click()
        page.wait_for_timeout(140)
        r.check("index {}: no JS errors".format(width), not errors, errors)
        ctx.close()

        ctx = browser.new_context(viewport={"width": width, "height": height})
        page, errors = open_page(ctx, urls["blank"])
        page.wait_for_timeout(500)
        r.check("blank {}: empty workspace does not scroll horizontally".format(width),
                page.evaluate("document.documentElement.scrollWidth <= window.innerWidth && document.body.scrollWidth <= window.innerWidth"))
        issues = layout_issues(page)
        r.check("blank {}: empty workspace controls fit".format(width), not issues, issues[:5])
        r.check("blank {}: Load example projects visible".format(width), page.get_by_role("button", name="Load example projects").is_visible())
        page.get_by_role("button", name="Load example projects").click()
        page.wait_for_timeout(700)
        r.check("blank {}: populated workspace does not scroll horizontally".format(width),
                page.evaluate("document.documentElement.scrollWidth <= window.innerWidth && document.body.scrollWidth <= window.innerWidth"))
        issues = layout_issues(page)
        r.check("blank {}: populated controls and containers fit".format(width), not issues, issues[:5])
        page.locator("#nextActionBtn").click()
        page.wait_for_timeout(220)
        issues = layout_issues(page)
        r.check("blank {}: launch dialog fits".format(width), dialog_open(page) and not issues, issues[:5])
        page.keyboard.press("Escape")
        page.wait_for_timeout(140)
        r.check("blank {}: no JS errors".format(width), not errors, errors)
        ctx.close()

        ctx = browser.new_context(viewport={"width": width, "height": height})
        page, errors = open_page(ctx, urls["submission"])
        page.wait_for_timeout(500)
        r.check("submission {}: no horizontal overflow".format(width),
                page.evaluate("document.documentElement.scrollWidth <= window.innerWidth && document.body.scrollWidth <= window.innerWidth"),
                page.evaluate("({sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth, iw: window.innerWidth})"))
        issues = layout_issues(page)
        r.check("submission {}: controls and cards fit".format(width), not issues, issues[:5])
        r.check("submission {}: header and link buttons visible".format(width),
                page.locator(".masthead .btn").is_visible() and page.locator('.case-actions a[href="https://aariv.xyz/goodwork/"]').is_visible()
                and page.locator('.case-actions a[href="https://github.com/draarivpatel-ui/goodwork"]').is_visible())
        r.check("submission {}: no JS errors".format(width), not errors, errors)
        ctx.close()


def test_submission_page(r, browser, urls):
    r.begin("submission.html case study content and links")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    reqs = []
    page, errors = open_page(ctx, urls["submission"], reqs)
    page.wait_for_timeout(350)

    r.check("no JS errors", not errors, errors)
    r.check("only local requests", all(url_allowed(u, urls) for u in reqs), [u for u in reqs if not url_allowed(u, urls)])
    r.check("title names Goodwork and submission notes", "Goodwork" in page.title() and "Submission notes" in page.title(), page.title())
    r.eq("byline is exact", txt(page, ".lede"),
         "Built with MiniMax Code for RonnyHe's MiniMax Code Christmas community showcase.")
    r.check("case study has one h1", page.locator("h1").count() == 1)
    r.check("case study has no small kicker above its titles", page.locator(".eyebrow, .section-kicker").count() == 0)
    submission_text = page.locator("body").inner_text()
    r.check("no em or en dashes in visible case-study copy", not any(dash in submission_text for dash in ("—", "–")))

    live = 'https://aariv.xyz/goodwork/'
    source = 'https://github.com/draarivpatel-ui/goodwork'
    r.check("live link present in actions", page.locator('.case-actions a[href="{}"]'.format(live)).count() == 1)
    r.check("source link present in actions", page.locator('.case-actions a[href="{}"]'.format(source)).count() == 1)
    r.eq("visible live URL", page.locator('.case-url-row a[href="{}"]'.format(live)).inner_text().strip(), live)
    r.eq("visible source URL", page.locator('.case-url-row a[href="{}"]'.format(source)).inner_text().strip(), source)
    r.check("external links open safely",
            page.locator('.case-actions a[target="_blank"]').count() == 2
            and all("noopener" in (page.locator('.case-actions a[target="_blank"]').nth(i).get_attribute("rel") or "") for i in range(2)))
    r.check("blank workspace link present", page.locator('.case-url-row a[href="blank.html"]').count() == 1)

    problem = txt(page, 'section[aria-labelledby="problemTitle"]')
    for needle in ["scattered across chat, spreadsheets, and memory", "status, deadline, next step, and launch checklist"]:
        r.check("problem section mentions {!r}".format(needle), needle.lower() in problem.lower(), problem)
    demo = txt(page, 'section[aria-labelledby="demoTitle"]')
    for needle in ["five fictional nonprofits", "planning", "in-progress", "review", "overdue", "due-today", "completed", "already populated", "no setup step"]:
        r.check("demo section mentions {!r}".format(needle), needle.lower() in demo.lower(), demo)
    tries = texts(page, ".try-list li")
    r.eq("try list has five steps", len(tries), 5)
    try_text = " ".join(tries).lower()
    for needle in ["launch check", "reload", "complete a project and reopen it", "undo", "filter", "sort", "reset demo"]:
        r.check("try list mentions {!r}".format(needle), needle in try_text, try_text)
    privacy = txt(page, 'section[aria-labelledby="privacyTitle"]')
    for needle in ["no personal profile", "no real charity records", "x post", "not claimed as real clients", "fictional", "localstorage"]:
        r.check("privacy section mentions {!r}".format(needle), needle in privacy.lower(), privacy)

    style = page.evaluate(
        """() => {
          const root = getComputedStyle(document.documentElement);
          const cs = el => getComputedStyle(document.querySelector(el));
          return {
            bg: cs('body').backgroundColor,
            card: cs('.case-intro').backgroundColor,
            primary: cs('.btn-primary').backgroundColor,
            work: cs('.brand-work').color,
            ribbon: !!document.querySelector('.ribbon'),
            mark: document.querySelectorAll('.brand-mark rect').length,
            headingFont: cs('.case-intro h1').fontFamily,
            vars: ['--bg','--card','--evergreen','--persimmon','--chartreuse'].map(v => root.getPropertyValue(v).trim())
          };
        }"""
    )
    r.eq("same Goodwork palette", (style["bg"], style["card"], style["primary"], style["work"]),
         ("rgb(243, 240, 232)", "rgb(255, 253, 248)", "rgb(23, 76, 58)", "rgb(239, 106, 76)"))
    r.check("same ribbon and overlapping-pages mark", style["ribbon"] and style["mark"] == 3, style)
    r.check("same serif heading stack", "Iowan Old Style" in style["headingFont"] and "Palatino" in style["headingFont"], style["headingFont"])
    r.check("submission header link returns to app", page.locator('.masthead a[href="index.html"]').count() >= 1)
    r.check("submission footer links back to board", page.locator('.site-foot a[href="index.html"]').count() == 1)
    ctx.close()


def test_accessibility_motion_tokens(r, browser, urls):
    r.begin("accessibility, reduced motion, and visual tokens")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page, errors = open_page(ctx, urls["index"])
    page.wait_for_timeout(700)

    page.keyboard.press("Tab")
    r.check("first Tab reaches skip link", page.evaluate("document.activeElement && document.activeElement.classList.contains('skip-link')"))
    page.keyboard.press("Enter")
    page.wait_for_timeout(160)
    r.eq("skip link moves focus to main", focus_info(page)["id"], "main")
    r.eq("skip link target hash", page.evaluate("location.hash"), "#main")

    unnamed = page.evaluate(
        """() => {
          const out = [];
          const visible = el => {
            const cs = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 1 && r.height > 1;
          };
          document.querySelectorAll('button, a[href]').forEach(el => {
            if (!visible(el)) return;
            const name = (el.getAttribute('aria-label') || el.innerText || '').trim();
            if (!name) out.push('unnamed ' + el.outerHTML.slice(0, 80));
          });
          document.querySelectorAll('input:not([type="hidden"]), select, textarea').forEach(el => {
            if (!visible(el) || parseFloat(getComputedStyle(el).opacity) === 0) return;
            const labelled = (el.labels && el.labels.length) || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
            if (!labelled) out.push('unlabelled ' + el.id + ':' + el.name);
          });
          return out;
        }"""
    )
    r.check("visible controls have accessible names and labels", not unnamed, unnamed)

    page.locator("#nextActionBtn").click()
    page.wait_for_timeout(180)
    dialog_inputs = page.evaluate(
        """() => Array.from(document.querySelectorAll('#launchDialog input, #launchDialog button')).filter(el => {
          const r = el.getBoundingClientRect();
          return r.width > 1 && r.height > 1;
        }).map(el => ({
          tag: el.tagName,
          name: (el.getAttribute('aria-label') || (el.labels && el.labels[0] ? el.labels[0].innerText.trim() : '') || el.innerText || '').trim()
        }))"""
    )
    r.check("dialog controls have accessible names", all(item["name"] for item in dialog_inputs), dialog_inputs)
    r.check("dialog has four labelled checkboxes and three buttons",
            len([i for i in dialog_inputs if i["tag"] == "INPUT"]) == 4 and len([i for i in dialog_inputs if i["tag"] == "BUTTON"]) == 3, dialog_inputs)
    page.keyboard.press("Escape")
    page.wait_for_timeout(160)

    tokens = page.evaluate(
        """() => {
          const root = getComputedStyle(document.documentElement);
          const cs = el => getComputedStyle(document.querySelector(el));
          return {
            vars: ['--bg','--card','--evergreen','--persimmon','--chartreuse','--line'].map(v => root.getPropertyValue(v).trim()),
            bodyBg: cs('body').backgroundColor,
            cardBg: cs('.project-card').backgroundColor,
            primaryBg: cs('#newProjectBtn').backgroundColor,
            workColor: cs('.brand-work').color,
            headingFont: cs('.brand-title').fontFamily,
            bodyFont: cs('body').fontFamily,
            favicon: document.querySelector('link[rel="icon"]').getAttribute('href'),
            markRects: document.querySelectorAll('.brand-mark rect').length,
            garland: document.querySelectorAll('.garland, .sprite symbol[id="i-sparkle"]').length
          };
        }"""
    )
    r.eq("palette variables", tokens["vars"], ["#f3f0e8", "#fffdf8", "#174c3a", "#ef6a4c", "#dcef9a", "#d9ded2"])
    r.eq("background, card, and button colors", (tokens["bodyBg"], tokens["cardBg"], tokens["primaryBg"], tokens["workColor"]),
         ("rgb(243, 240, 232)", "rgb(255, 253, 248)", "rgb(23, 76, 58)", "rgb(239, 106, 76)"))
    r.check("heading font stack", "Iowan Old Style" in tokens["headingFont"] and "Palatino" in tokens["headingFont"] and "Georgia" in tokens["headingFont"], tokens["headingFont"])
    r.check("UI font stack", "Avenir Next" in tokens["bodyFont"] and "Segoe UI" in tokens["bodyFont"], tokens["bodyFont"])
    r.eq("favicon link", tokens["favicon"], "favicon.svg")
    r.check("original overlapping-pages logo mark", tokens["markRects"] == 3)
    r.eq("no garland or star confetti", tokens["garland"], 0)
    r.check("no JS errors in accessibility checks", not errors, errors)
    ctx.close()

    rm_ctx = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    page, errors = open_page(rm_ctx, urls["index"])
    page.wait_for_timeout(250)
    motion = page.evaluate(
        """() => {
          const card = document.querySelector('.project-card');
          const dot = document.querySelector('.badge-showcase .mode-dot');
          return { card: getComputedStyle(card).animationName, dot: getComputedStyle(dot).animationName, opacity: getComputedStyle(card).opacity };
        }"""
    )
    r.eq("reduced motion disables card entrance and dot pulse", (motion["card"], motion["dot"], motion["opacity"]), ("none", "none", "1"))
    r.check("reduced motion page still shows five cards", page.locator(".project-card").count() == 5)
    r.check("no JS errors in reduced-motion mode", not errors, errors)
    rm_ctx.close()


TESTS = [
    test_showcase_first_visit,
    test_edits_persist_and_reset,
    test_complete_reopen,
    test_next_best_action,
    test_delete_escape_keep_undo,
    test_filters_and_sorts,
    test_validation_and_escaping,
    test_launch_check,
    test_blank_workspace,
    test_storage_edge_cases,
    test_responsive_layout,
    test_submission_page,
    test_accessibility_motion_tokens,
]


def launch_browser(pw):
    import os
    candidates = [
        os.environ.get("GOODWORK_CHROME"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return pw.chromium.launch(headless=True, executable_path=candidate, args=["--disable-gpu"])
    return pw.chromium.launch(headless=True)


def main():
    parser = argparse.ArgumentParser(description="Goodwork headless browser checks")
    parser.add_argument("base", nargs="?", default="", help="Optional deployed base URL; omit to test local file:// pages")
    args = parser.parse_args()
    urls = resolve_urls(args.base)
    print("Testing:", urls["index"])
    last_error = None
    for attempt in range(2):
        r = Runner()
        try:
            with sync_playwright() as pw:
                browser = launch_browser(pw)
                for test in TESTS:
                    test(r, browser, urls)
                browser.close()
        except Exception as exc:  # a busy machine can close a headless browser mid-run
            last_error = exc
            if attempt == 0:
                print("  browser interrupted ({}); retrying the suite with a fresh browser...".format(type(exc).__name__))
                continue
            raise
        ok = r.summary()
        sys.exit(0 if ok else 1)
    if last_error:
        raise last_error


if __name__ == "__main__":
    main()
