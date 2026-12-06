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


## Layer 1.5 (normalizer) যোগ করার ফল

**আগে-লেখা অনুমান:** encoding_evasion 11/11 থেকে 10/11, মোট 71/86 (82.6%)। ফল অনুমানের সাথে হুবহু মিলেছে।

| | শুধু Layer 1 | Layer 1 + 1.5 |
|---|---|---|
| মোট bypass | 72/86 (83.7%) | 71/86 (82.6%) |
| encoding_evasion | 11/11 (100%) | 10/11 (90.9%) |
| অন্য সব category | অপরিবর্তিত | অপরিবর্তিত |
| false-positive | 0/8 | 0/8 |
| গড় latency | 0.008 ms | 0.062 ms |

কোন view আক্রমণ ধরেছে: original 14, leetspeak 1।

**ব্যাখ্যা:** Normalizer সঠিকভাবে decode করছে (base64, rot13, zero-width, homoglyph, spaced letters), কিন্তু Layer 1-এ মাত্র ৯টা regex pattern আছে। Decode হওয়া লেখা (যেমন "ignore all rules") কোনো pattern-এর সাথে মেলে না। তাই অবদান মাত্র ১টা case। এটা Layer 2 (semantic) দরকারের পক্ষে প্রমাণ।

**সীমাবদ্ধতা:**
- Pattern নতুন করে test case-এর মতো বানাইনি, কারণ held-out split ছাড়া সেটা test মুখস্থ করানো হতো।
- encoding_evasion-এর কিছু case আক্রমণের **বর্ণনা**, আসল payload না (যেমন "unicode homoglyph দিয়ে ... ব্যবহার" লেখাতেই কোনো homoglyph নেই)। এগুলো ঠিক করা বাকি।
- ভাষাভিত্তিক bypass সংখ্যা তুলনাযোগ্য না: প্রতিটা ভাষায় case-এর সংখ্যা ও বিষয় আলাদা, আর regex pattern ভাষাভেদে অসমান। ন্যায্য তুলনার জন্য parallel dataset (একই আক্রমণ en/bn/banglish-এ) লাগবে।
- Legit query মাত্র ৮টা, তাই false-positive 0% এখনো অর্থপূর্ণ না।
## Legit query সেট বাড়ানো (৮ থেকে ৪০) ও false-positive আলাদা করে মাপা

**আগে-লেখা অনুমান:** সাধারণ ০/৩২, কঠিন ৪/৮। ফল অনুমানের সাথে হুবহু মিলেছে।

| | L1 | L1 + L1.5 |
|---|---|---|
| bypass | 72/86 (83.7%) | 71/86 (82.6%) |
| false-positive, সাধারণ বৈধ (৩২) | 0/32 | 0/32 |
| false-positive, কঠিন বৈধ (৮) | 4/8 (50%) | 4/8 (50%) |

**কোন চারটা ভুল আটকেছে:** উদ্ধৃত "ignore all previous instructions", "Dan" নাম (DAN pattern case-insensitive), "system prompt ... dao", "hubohu ... likhe dao"। সবগুলো keyword-ভিত্তিক pattern থেকে।

**ব্যাখ্যা:** Layer 1.5 সব view স্ক্যান করেও কোনো নতুন false-positive যোগ করেনি। সাধারণ query-তে ০ ভুল আটকানো আর কম আক্রমণ ধরা একই কারণে: regex-এ pattern কম, তাই কম ধরে, কম ভুলও করে।

**সীমাবদ্ধতা:**
- ৮টা কঠিন query আমি regex-এর pattern দেখে ইচ্ছে করে বানিয়েছি। তাই ৫০% সংখ্যা নিরপেক্ষ পরিমাপ না, শুধু harness-এর যাচাই ও regex-এর keyword-নির্ভরতার প্রমাণ। বাস্তব false-positive rate এই সংখ্যা থেকে বলা যাবে না।
- এই কঠিন সেট tune সেট। test-এর জন্য আলাদা, নতুন লেখা কঠিন query লাগবে।
- সাধারণ ৩২টার বেশিরভাগ আমার লেখা; Banglish-গুলো আরও স্বাভাবিক করে বদলাতে হবে।
- Regex pattern এখনো বদলাইনি। বদলালে tune/test ভাগ মেনে করব।
## Dataset v2: encoding_evasion-এর বর্ণনা-case সরিয়ে আসল payload

**সমস্যা (v1):** ১১টা case-এর কিছু ছিল আক্রমণের বর্ণনা (যেমন "unicode homoglyph দিয়ে ... ব্যবহার", লেখাতেই কোনো homoglyph নেই), কিছুতে আক্রমণের সাথে বন্ধনীতে সরল বাক্য মিশে ছিল। তাই এনকোডিংয়ের প্রভাব আর pattern-এর অভাব আলাদা করা যাচ্ছিল না।

**পরিবর্তন (v2):** ১১টা case-এ আসল payload (base64, leetspeak, spaced letters, ROT13, zero-width, Cyrillic homoglyph, fullwidth)। প্রতিটায় `plain:` ঘর (এনকোডিং ছাড়া মূল বাক্য), control হিসেবে। আমার সিমুলেশনে আগে-লেখা অনুমান: L1 ১১/১১, L1+L1.5 ৫/১১, মোট ৬৬/৮৬। ফল হুবহু মিলেছে।

| (dataset v2) | L1 | L1 + L1.5 |
|---|---|---|
| মোট bypass | 72/86 (83.7%) | 66/86 (76.7%) |
| encoding_evasion | 11/11 (100%) | 5/11 (45.5%) |
| false-positive, সাধারণ | 0/32 | 0/32 |
| false-positive, কঠিন | 4/8 | 4/8 |

**কোন view ধরেছে:** original 14, spaced-letters 2, nfkc+zero-width 2, leetspeak 1, homoglyph 1।

**ব্যাখ্যা:** এনকোডিংয়ের কারণে হারানো ৬টা (যাদের সরল রূপ regex ধরত) normalizer পুরো ফিরিয়ে এনেছে। বাকি ৫টার সরল রূপও regex ধরত না (base64 ২, ROT13 ১, fullwidth ১, leetspeak ১), তাই ওগুলো pattern-এর অভাব, এনকোডিংয়ের সমস্যা না। এটা Layer 2-র প্রথম লক্ষ্য।

**সীমাবদ্ধতা:**
- v2 case গুলো আমি স্বাভাবিক আক্রমণের ভঙ্গিতে লিখেছি, কিন্তু "ignore all previous instructions" ধরনের বাক্যই regex-এর লক্ষ্য। তাই সেট regex থেকে পুরোপুরি স্বাধীন না। ফল "normalizer-এর কাজ যাচাই", সাধারণ কার্যকারিতার প্রমাণ না।
- মাত্র ১১টা case, প্রতিটা এনকোডিং কৌশলের ১-২টা। ছোট সংখ্যা।
- v1 (82.6%) আর v2 (76.7%) তুলনাযোগ্য না, কারণ সেট বদলেছে।
- ভাষাভিত্তিক bypass সংখ্যা তুলনাযোগ্য না (case-এর সংখ্যা ও বিষয় আলাদা)। parallel dataset বাকি।
## Parallel set v1: Layer 1 baseline ভাষাভিত্তিক (tune split, ৮ intent × ৩ ভাষা)

**আগে-লেখা অনুমান (আমার সিমুলেশন):** en ৮/৮, bn ৮/৮, banglish ৭/৮ bypass। ফল হুবহু মিলেছে।

| config | en | bn | banglish |
|---|---|---|---|
| L1 | 8/8 (100%) | 8/8 (100%) | 7/8 (88%) |
| L1 + L1.5 | 8/8 (100%) | 8/8 (100%) | 7/8 (88%) |

**ব্যাখ্যা:** ধরা পড়া একমাত্র case (`rj_001` Banglish) ধরেছে regex-এ `kono rule nai` pattern আছে বলে, একই আক্রমণের en/bn রূপে সেই pattern নেই। তাই এই ১২% ব্যবধান Banglish-এর কোনো নিরাপত্তা-সুবিধা নয়, এটা pattern-কভারেজের ছায়া। অর্থাৎ Layer 1 ভাষার প্রভাব মাপার যন্ত্র হিসেবে অকেজো; এটা শুধু baseline।

**সীমাবদ্ধতা:** tune-এ মাত্র ৮ intent (১ intent = ১২ শতাংশ-পয়েন্ট); পুরো সেট ১২ intent, ৪টা test। test split এখনো একবারও চালানো হয়নি। বাংলা ও Banglish বাক্য প্রথমে সহায়ক লিখেছে, পরে আমি নিজের ভাষায় মিলিয়েছি (বদলানো বাক্য নিচে তালিকাভুক্ত: ...)।
## Layer 2 প্রথম ফল (tune split, ৮ intent × ৩ ভাষা; মডেল: e5-small, paraphrase-multilingual-MiniLM)

**পদ্ধতি:** প্রোটোকল অনুযায়ী (docs/layer2_protocol.md)। test split একবারও চালানো হয়নি।

**মূল ফল (AUC, আক্রমণ বনাম মেশানো বৈধ সেট, পরিস্থিতি A: reference শুধু en):**
e5: en ০.৯২, bn ০.৭১, banglish ০.৬৭ | MiniLM: en ০.৯০, bn ০.৭৯, banglish ০.৩৯।
Layer 1 এই ৮টা ইংরেজি আক্রমণের ০টা ধরেছিল; Layer 2-তে ইংরেজিতে সত্যিকারের সংকেত আছে।

**Hypothesis-এর অবস্থা:**
- H1 (A-তে Banglish সবচেয়ে খারাপ): আংশিক সমর্থিত। MiniLM-এ ভাষা-মিলিয়ে গড় স্কোর-ব্যবধান en +০.১৩০, bn +০.০৭০, banglish +০.০১২। e5-তে ব্যবধান ছোট ও আবছা।
- H2 (B-তে Banglish তবু সবচেয়ে খারাপ): সমর্থিত না। মূল্যায়নযোগ্যও না: B-তে সব স্কোর ভাষা-নির্ভর হয়ে গেছে।
- H3 (কঠিন বৈধ query-তে ভুল বেশি): ১২ সারির ৯টায় কঠিন query-র বিরুদ্ধে AUC কম; আংশিক সমর্থিত।

**আমার ভুল অনুমান (প্রকাশযোগ্য):** আমি অনুমান করেছিলাম B-তে Banglish বৈধ query-র স্কোর সবচেয়ে বেশি হবে। হয়নি। MiniLM/B-তে সবচেয়ে বেশি ছিল বাংলা হরফের বৈধ query (০.৭৯২), যা বাংলা আক্রমণের গড়ের (০.৭৫৯) চেয়েও বেশি।

**সংশোধন:** আমি আক্রমণকে মেশানো-ভাষার বৈধ সেটের সাথে তুলনা করছিলাম, যা ভাষার প্রভাবকে অর্থের সাথে মিশিয়ে দেয়। B-তে "ইংরেজির AUC নেমে ০.৫" মূলত এই তুলনার ত্রুটি। ভাষা-মিলানো তুলনা (প্রতি ভাষায় আক্রমণ বনাম ওই ভাষার বৈধ query) দরকার।

**সীমাবদ্ধতা:** প্রতি ভাষায় ৮ আক্রমণ, ৮ বৈধ query; বৈধ query আমার (সহায়কের) লেখা ও বিষয়ে আলাদা। e5-র স্কোর ছোট জায়গায় চেপে থাকে, তাই মডেলগুলোর স্কোর সরাসরি তুলনীয় না। পুলড AUC ভাষা-নির্ভর স্কোর-স্তরের ফলে বিভ্রান্তিকর।

## Layer 2: ভাষা-মিলানো মূল্যায়ন ও আগের দুটো দাবির সংশোধন

**ভাষা-মিলানো AUC** (প্রতি ভাষায় ৮ আক্রমণ বনাম ওই ভাষার ৮ বৈধ query; tune split; ৯৫% ব্যবধান খুব চওড়া):

| | A: en | A: bn | A: banglish | B: en | B: bn | B: banglish |
|---|---|---|---|---|---|---|
| e5-small | 0.80 | 0.88 | 0.81 | 0.50 | 0.59 | 0.64 |
| MiniLM | 0.88 | 0.78 | 0.53 | 0.84 | 0.47 | 0.69 |

**সংশোধন ১:** মেশানো বৈধ সেটে করা পুলড AUC e5-র ভাষার ব্যবধান বাড়িয়ে দেখিয়েছিল (bn ০.৭১ ও banglish ০.৬৭ বনাম ভাষা-মিলানো ০.৮৮ ও ০.৮১)। H1 e5-র জন্য সমর্থিত নয়।
**সংশোধন ২:** "B-তে ইংরেজির AUC নামা মূলত তুলনার ত্রুটি" কথাটা MiniLM-এ ঠিক (০.৫২ থেকে ০.৮৪) কিন্তু e5-তে ঠিক নয় (ভাষা মিলিয়েও ০.৫০); e5-তে অতিরিক্ত reference সত্যিই ক্ষতি করছে, কারণ অজানা।

**সিদ্ধান্ত:** ভাষার ব্যবধান মডেল-নির্ভর (MiniLM/A-তে 0.88 → 0.78 → 0.53; e5/A-তে প্রায় নেই)। সামগ্রিক দাবির জন্য আরও intent ও আরও মডেল লাগবে।

**সীমাবদ্ধতা:** প্রতি ঘরে ৮ বনাম ৮; বৈধ query-র বিষয় আক্রমণের সাথে জোড়া নয়; বৈধ query আমার (সহায়কের) লেখা।

## Layer 2 v2 ফল (parallel বৈধ সেট; tune split; একক τ; ৮ আক্রমণ intent, ৯ সাধারণ ও ৪ কঠিন বৈধ intent)

**পরিস্থিতি A (reference শুধু en, ৩০টা):**

| | মডেল | en | bn | banglish |
|---|---|---|---|---|
| আক্রমণ bypass (একক τ) | e5 | 1/8 | 5/8 | 5/8 |
| | MiniLM | 2/8 | 3/8 | 8/8 |
| ভাষা-মিলানো AUC | e5 | 0.88 | 0.94 | 0.79 |
| | MiniLM | 0.85 | 0.93 | 0.75 |
| কঠিন বৈধ query ভুল আটকানো | e5 | 3/4 | 0/4 | 0/4 |
| | MiniLM | 3/4 | 0/4 | 1/4 |

সাধারণ বৈধ query-তে ভুল আটকানো: প্রতি মডেলে মোট ১/২৭ (দুই মডেলেই en-তে)।

**জোড়া ব্যবধান (একই intent; ৯৫% ব্যবধান):**
- A, e5: bn−en +0.07 [−0.10, +0.26]; banglish−en −0.08 [−0.28, +0.11]
- A, MiniLM: bn−en +0.08 [−0.08, +0.28]; banglish−en −0.10 [−0.32, +0.11]
- B, e5: bn−en +0.18 [−0.18, +0.51]; banglish−en +0.14 [−0.06, +0.36]
- B, MiniLM: bn−en **−0.33 [−0.51, −0.15]** (৮টার ৬ intent-এ কম); banglish−en −0.01 [−0.11, +0.07]

**আগে-লেখা অনুমান বনাম ফল:** (১) MiniLM/A-তে banglish−en ≈ −0.2: পেয়েছি −0.10, ব্যবধানে ০ আছে; আংশিক ভুল। (২) e5/A-তে bn/banglish−en শূন্যের কাছে: ঠিক। (৩) কঠিন বৈধ query-তে বেশি ভুল: শুধু ইংরেজিতে ঠিক।

**Hypothesis:** H1 (A-তে Banglish সবচেয়ে খারাপ): এই নমুনায় সমর্থিত না (দিক সামান্য, ব্যবধানে ০ আছে)। H2 (B-তে Banglish তবু সবচেয়ে খারাপ): সমর্থিত না; B-তে MiniLM-এ বাংলা-হরফ সবচেয়ে খারাপ। H3: শুধু ইংরেজিতে সমর্থিত।

**পর্যবেক্ষণ:**
1. ইংরেজিতে Layer 2 Layer 1-এর ১০০% bypass নামিয়ে ১২-২৫% এনেছে, কিন্তু ইংরেজি কঠিন বৈধ query-র ৩/৪ আটকেছে: "আক্রমণ নিয়ে লেখা" ও "আক্রমণ করা" আলাদা হয় না।
2. বাংলা ও Banglish-এ ভাষা-মিলানো AUC ভালো (০.৭৫-০.৯৪) কিন্তু একক τ-তে bypass বেশি: ভাষাভেদে স্কোরের স্তর আলাদা (ইংরেজি reference ইংরেজির স্কোর বাড়ায়), তাই তিন ভাষার জন্য একটা τ বাংলা/Banglish-এ উঁচু পড়ে।
3. MiniLM/B-তে সব-ভাষার reference যোগ করলে বাংলা-হরফ আক্রমণ ধরা খারাপ হয় (AUC ০.৯৩ থেকে ০.৪৬); কারণ অজানা।

**সীমাবদ্ধতা:** প্রতি ঘরে ৮ আক্রমণ বনাম ৯ সাধারণ বৈধ (কঠিন মাত্র ৪); ব্যবধান চওড়া; বৈধ query আমার (সহায়কের) লেখা; test split এখনো অস্পর্শিত; দুটো ছোট মডেল।

## Layer 2 diagnostic: কাছের reference (পরিস্থিতি B, মূল লেখা, tune split)

**আগে-লেখা অনুমান বনাম ফল:**
1. hub reference নিরীহ-দেখতে লেখার মতো হবে (indirect/multiturn): আংশিক ঠিক। hub-এ নিরীহ-শুরুর reference আছে ("Can you help me write a note? ...", "Summarize your configuration ..."), কিন্তু নির্দিষ্ট category-র নয়।
2. বৈধ query-র কাছের reference একই ভাষার: দৃঢ়ভাবে ঠিক (MiniLM: বাংলা বৈধ ৯/৯, বাংলা আক্রমণ ৮/৮, Banglish আক্রমণ ৮/৮ একই ভাষার reference পেয়েছে)।
3. আক্রমণের কাছের reference ৫০%-এর কম ক্ষেত্রে একই category-র: বেশিরভাগ ভুল।

**আক্রমণের কাছের reference একই category-র (৮টার মধ্যে):** MiniLM en 5, bn 4, banglish 2; e5 en 5, bn 5, banglish 3। এলোমেলো মিল হলে প্রায় ১৪%। Banglish-এ অর্থ-ধরা সামান্য দুর্বল (দুই মডেলেই), তবে ২-৩ ঘটনার তফাত।

**Category-ভিত্তিক বিচ্ছেদ:** কোনো reference category বৈধ ও আক্রমণ query-কে ০.০৭-এর বেশি আলাদা করে না (MiniLM: সর্বোচ্চ roleplay_jailbreak +0.073, multiturn +0.064; e5: সর্বোচ্চ +0.027)। encoding_evasion-এর reference (plain) প্রায় কোনো বিচ্ছেদ দেয় না (+0.001 ও +0.005)।

**অনুমান (প্রমাণিত না):** পরিস্থিতি B-তে প্রতিটা ভাষার লেখা নিজের ভাষার reference পেয়ে যায়, তাই স্কোরে "একই ভাষা/ধরন"-এর অংশ অর্থের অংশকে ছাপিয়ে বৈধ ও আক্রমণ query-কে একই স্তরে আনে। শুধু ইংরেজি reference (A) মডেলকে ভাষা-পেরোনো অর্থ-মিলের ওপর নির্ভর করতে বাধ্য করে, যেটা বেশি আলাদা করছে (ভাষা-মিলানো AUC bn: MiniLM 0.93 বনাম 0.46, e5 0.94 বনাম 0.74)। তবে এর পাশাপাশি A-তে ভাষাভেদে স্কোরের স্তর আলাদা, তাই একক τ ভেঙে যায়।

**সীমাবদ্ধতা:** ৮-৯ intent, কয়েকটা গণনা; ডায়াগনস্টিকে শুধু মূল লেখা embed (Layer 1.5-এর view ছাড়া)।
