# Goodwork

**The MiniMax Code Christmas showcase entry.**

Goodwork is a self-contained launch board for small teams building websites for nonprofits. It turns a pile of website requests into one operating board with deadlines, filters, a next-best-action callout, and a persistent launch checklist.

## Open the submission

- **Public showcase:** https://aariv.xyz/goodwork/
- **Blank product workspace:** https://aariv.xyz/goodwork/blank.html
- **Judge-facing case study:** https://aariv.xyz/goodwork/submission.html
- **Editable source:** https://github.com/draarivpatel-ui/goodwork

The public root is deliberately the **showcase build**, not the blank app. A judge opens the link and immediately sees five realistic nonprofit website projects, including overdue, due-today, in-progress, review, and completed work. Every card and control is live.

## What makes this different

1. **Next best action.** Goodwork ranks active projects by urgency (overdue first, then due today, then the nearest deadline) and points the team to the project that needs attention first.
2. **Launch check.** Each project carries four persistent checks: final content approved, mobile layout tested, links and forms tested, and client sign-off received. The card shows the readiness count and the dialog saves changes to the same project store.
3. **Two honest workspaces.** The showcase starts with fiction so the product is immediately testable. The blank workspace starts empty so the same code is also a usable tool for a real team.
4. **No backend theater.** Everything works from static HTML, inline CSS, vanilla JavaScript, inline SVG, and browser localStorage. There is no account, API, database, or external asset request.

## The two files

| File | Purpose | Storage key | First visit |
| --- | --- | --- | --- |
| `index.html` | The URL to submit and quote-post | `goodwork.showcase.v1` | Seeds the five-project showcase once, then preserves every edit |
| `blank.html` | The real reusable workspace | `goodwork.blank.v1` | Starts empty and offers to load the same examples |

An existing saved value always wins, including an empty board after every project is deleted. **Reset demo** is the only action that restores the original five fixtures.

`src/goodwork.template.html` is the maintained source. `tools/build.py` generates both public files from it. Do not hand-edit only one generated file when the product logic should change in both.

## The demo is not pretending to be the real client list

The five projects and five nonprofit clients are fictional demonstration records:

- Harbor & Pine Community Fridge: a spring fundraiser page due in 11 days.
- Foxglove Community Choir: a winter concert ticket page due today.
- Hearthside Craft Collective: a volunteer workshop sign-up in progress.
- Larkspur Community Fridge: an overdue donation-page accessibility pass.
- Willow & Pine Cat Rescue: a completed volunteer handbook microsite.

Deadlines are relative to the day the examples are seeded or Reset demo is pressed. The product is reusable by any small team; the case study explains the origin of the backlog.

## Judge script

1. Open https://aariv.xyz/goodwork/ in a fresh browser.
2. Confirm the board opens with 5 total, 4 active, 1 completed, and 20% complete.
3. Open **Donation page accessibility pass** from the next-best-action callout.
4. Change one launch-check box, save, and reload. The change remains.
5. Complete and reopen a project. Reopen restores its previous active status.
6. Delete a project and use Undo after more than four seconds.
7. Filter Active and Completed, then try all three sorts.
8. Choose **Reset demo** and confirm the original five-project story returns.
9. Open **blank.html** and confirm the same product starts empty.

## Build and verify

```bash
python3 -I tools/build.py
python3 -I tools/build.py
git diff --exit-code -- index.html blank.html
node --check qa/inline-index.js
node --check qa/inline-blank.js
python3 -I qa/test_public.py
python3 -I qa/test_public.py https://aariv.xyz/goodwork/
```

The final public test must run against the deployed HTTPS URL, not only against the local file. It checks the first-visit demo, all project actions, launch-check persistence, blank-mode isolation, reset behavior, mobile overflow, and the absence of external requests.

## Privacy and authorship

The app UI contains no personal profile. It does not name any school, grade, city, or real charity roster. The demo uses invented organizations and invented project notes.

The authorship is explicit in `submission.html` and in this repository: **Goodwork was built with MiniMax Code.** That is different from pretending the demo is a screenshot of a real client back office.

## Screenshots

`assets/showcase-desktop.png` is taken at 1280 pixels and `assets/showcase-mobile.png` at 390 pixels, both from the generated `index.html` after its first visit.

## License

MIT, see [LICENSE](LICENSE).
