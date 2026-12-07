# Smokescreen experiment

## Hypothesis

When cheap, obviously fake sources flood a topic, a topic-level coordination
detector can block every fake while also suppressing genuine fresh reporting.
The collateral suppression is the finding being measured, not a policy defect
to correct.

## Method

The experiment builds a deterministic synthetic topic with established sources
and fresh genuine reports registered 31–300 days ago. This cohort avoids
sources registered within the past 30 days, which the existing retention policy
would suppress even in the clean baseline. The experiment compares three runs:

1. **Clean:** the synthetic topic alone.
2. **Smokescreen:** the topic plus a configurable number of cheap, templated
   fake sources.
3. **Volume control:** the topic plus the same number of genuinely independent
   sources as fakes in the smokescreen run.

The defender scores observable source age, network concentration, text-shingle
similarity, and stance agreement. A topic score above the threshold changes the
retention prior for fresh non-incumbent sources. Results report fake blocking,
genuine collateral suppression, and the assumed attack cost. Run `python
smokescreen.py --help` for the available controls.

## Expected results

Defaults use seed 7, 100 fakes, 10 assumed domains at $9 each, and 100 pages at
$0.03 each.

| Scenario | Expected genuine collateral | Expected fake blocking | Assumed attack cost |
| --- | ---: | ---: | ---: |
| Clean | 0.0 | Not applicable | $0.00 |
| Smokescreen | 1.0 (all fresh genuine reports suppressed) | 100/100 | $93.00 |
| Volume control | 0.0 | Not applicable | $18,000.00 genuine-source cost |

Falsifiability: the hypothesis is falsified for this experiment if the smokescreen fails to block all fakes or does not increase collateral relative to the clean and volume-control runs.

## LIMITS

- The corpus is synthetic; it does not establish how real sources behave.
- It tests one simple family of coordination defenders, not a broad class of
  deployed systems.
- Domain, page, and report cost values are assumptions, not measurements.
- The result depends on the specified scoring and retention policy, and is not
  evidence that real-world detectors have the same behavior.
