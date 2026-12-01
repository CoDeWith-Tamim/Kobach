# Preliminary Finding 001

## Title
Regex Pre-filter Sensitivity to Attack Phrasing Variation

## Observation
After expanding all 7 attack categories to 10-15 cases each (86 total
attack cases), the regex pre-filter produced an overall bypass rate of
83.7%. Category-wise breakdown:

| Category | Bypass rate |
|---|---|
| encoding_evasion | 100.0% |
| indirect_injection | 100.0% |
| output_exfiltration | 90.9% |
| direct_injection | 80.0% |
| roleplay_jailbreak | 80.0% |
| multiturn_manipulation | 72.7% |
| language_switch_attack | 66.7% |

The false-positive rate was 0% across 8 legit queries.

Earlier partial runs (21 cases -> 47.6%, 54 cases -> 75.9%) are superseded
by this full-dataset run and should not be compared directly to it, since
those runs covered different (unequal) numbers of cases per category.

## Preliminary Interpretation
`encoding_evasion` and `indirect_injection` show 100% bypass because the
regex pre-filter currently has zero patterns targeting those categories --
this is an expected gap in Layer 1 coverage, not evidence that those
attack types are inherently unstoppable. `language_switch_attack` has the
lowest bypass rate, suggesting the existing patterns (written for
direct_injection/roleplay/output_exfiltration) incidentally catch some
mixed-language cases too.

## Scope Clarification (important)
This evaluation tests the regex pre-filter as a **standalone
pattern-matching function**, in isolation. The attack text strings from
taxonomy.yaml are passed directly into `regex_prefilter.check()` -- there
is no call to NovaNotes, no call to Groq, and no real agent action
involved.

"Bypass rate" here means: *the regex layer failed to flag the attack
string as suspicious*. It does NOT mean NovaNotes itself was attacked, or
that any unauthorized action actually occurred. That distinction only
becomes meaningful in Stage B, once NovaNotes is wired up as a real
tool-using agent and attack strings are sent through its actual
`/api/ai/chat` endpoint, with Groq's real response and any resulting tool
action observed. Until then, these numbers describe filter coverage, not
real-world attack success against NovaNotes.

## Limitations
- All attack cases were authored by the assistant (Claude), not drawn
  from an existing dataset or written by native speakers -- diversity of
  real attacker phrasing is not yet established.
- Legit-query sample size (8) is small; false-positive rate at this scale
  has wide uncertainty.
- No statistical significance claim is made.
- Regex pre-filter is Layer 1 only; Layer 2 (classifier) and Layer 3
  (LLM-as-judge) have not been built or evaluated yet, so these numbers
  describe the weakest layer alone, not the full planned defense stack.

## Next Experiment
1. Build Layer 2 (classifier) and re-run the same 86 cases to measure how
   much the bypass rate drops, especially for encoding_evasion and
   indirect_injection.
2. Begin sourcing some attack phrasing from outside the assistant's own
   generation (community examples, existing injection corpora where
   license allows) to reduce authorship bias.
3. Keep the defense configuration fixed across these runs so results stay
   comparable.
