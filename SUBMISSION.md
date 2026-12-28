# Goodwork submission notes

## The entry

Goodwork was built with MiniMax Code for a charity website backlog and for RonnyHe's MiniMax Code Christmas community showcase.

The public product is a reusable nonprofit website launch board. It is not a dashboard for one school. The same code opens in two honest modes.

## The real problem

Charity website requests were spread across chat messages, spreadsheets, and memory. A project could look finished when its content was approved but its mobile layout, donation form, or client sign-off was still unchecked.

Goodwork gives every request one status, one deadline, one next step, and one launch checklist. The next-best-action callout points the team to the most urgent active project.

## What the public demo proves

The showcase opens with five invented nonprofit clients and five website projects. Their relative deadlines demonstrate overdue, due-today, upcoming, review, and completed work. The completed handbook is 4 of 4 ready. The overdue donation page is the next best action.

These are demonstration records, not a real client roster. Their dates move relative to the day the examples are loaded. They do not expose any schedule, meeting calendar, city, or real charity deadlines.

## What to try

1. Open Donation page accessibility pass from the next-best-action callout.
2. Change a launch-check box, save, and reload. The change remains.
3. Complete a project and reopen it. Reopening restores its previous active status.
4. Delete a project, wait more than four seconds, and use Undo. Dismiss also works.
5. Filter Active and Completed, then try all three sorts.
6. Add or edit a project and reload. The judge's work remains.
7. Choose Reset demo to restore the original five-project story and 20 percent completion.
8. Open blank.html in another clean browser profile. The same product starts at zero with Load example projects.

## Privacy boundary

The app contains no personal profile. It does not name any school, grade, city, sponsor, or real charity roster. The five demo organizations are fictional. The real backlog is the design evidence behind the product, not the sample dataset.

The authorship stays visible in this case study and the quote post. Goodwork was built with MiniMax Code. The demo does not pretend to be the project manager view for all five invented charities.

## Public links

- Showcase and quote-post destination: https://aariv.xyz/goodwork/
- Blank reusable workspace: https://aariv.xyz/goodwork/blank.html
- Judge-facing case study: https://aariv.xyz/goodwork/submission.html
- Source repository: https://github.com/draarivpatel-ui/goodwork

## Checks

The browser tests are in `qa/test_public.py`. The screenshots in `assets/` come from the final generated showcase.
