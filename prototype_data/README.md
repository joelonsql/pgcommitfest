# Bugfix triage prototype data

`bugfix_triage_ratings.json` contains preliminary assessments of every
Bugfix-tagged entry displayed in [PG20-4 (CF 63)](https://commitfest.postgresql.org/63/)
and [PG20-Drafts (CF 60)](https://commitfest.postgresql.org/60/) on
2026-12-08.  At that time, the site's Current CF link pointed to PG20-4.
The two lists have one entry in common.

Codex generated these assessments by reading the linked mailing-list
threads and available patches.  Separate Codex passes checked the draft
ratings against the sources and corrected discrepancies.  They remain
triage estimates, not findings verified by a human reviewer, patch author,
or PostgreSQL committer.  The `source_urls` for each entry are retained so
readers can check the reasoning.
For pending entries, ratings describe the problem targeted by the current
patch set.  For committed entries, they describe the historical bug fixed
by that entry.  Earlier fixes discussed in a long thread are not
automatically treated as evidence about a later follow-up patch.
The ratings do not certify that a proposed patch is correct.

## Snapshot summary

PG20-4 has 382 Bugfix entries and PG20-Drafts has five.  One entry is in
both lists, so the file has 386 unique assessments.  Sixteen discussions
identify an affected production deployment.  Sixty assessments have a
specific human-review caveat.

Two entries, [#7657](https://commitfest.postgresql.org/patch/7657/) and
[#7674](https://commitfest.postgresql.org/patch/7674/), lack a verifiable
patch diff in the linked sources.  Their assessments explain the limits
of the available evidence.

| Rating | High | Medium | Low | Unknown |
| --- | ---: | ---: | ---: | ---: |
| Likelihood | 7 | 141 | 222 | 16 |
| Severity | 157 | 143 | 70 | 16 |

- `has_production_report` is true only when the discussion describes an
  affected deployed system.  False means no such report was identified in
  the reviewed sources; it does not mean the bug has never occurred.
- `likelihood` estimates how easily the stated trigger can occur in real
  use: high for ordinary operations, medium for plausible feature-specific
  conditions, and low for rare combinations.
- `severity` estimates the consequence if triggered: high for materially
  wrong data or results, data loss, unusable backup or upgrade, or major outage;
  medium for failed operations or material performance/reliability loss;
  low for misleading status, messages, or minor effects.
- An empty level means the discussion does not establish a current bug or
  gives too little evidence to grade it.  The corresponding details explain
  the uncertainty.
- Entries with `needs_human_review` include a specific caveat in the data.
  The import command also displays that caveat with the severity details.

After loading the public Commitfest snapshot and applying migrations, import
the assessments with:

```sh
python manage.py load_bugfix_triage prototype_data/bugfix_triage_ratings.json
```

The command is idempotent and adds the first source link to the visible
production-report details so the assessment can be checked in the UI.
