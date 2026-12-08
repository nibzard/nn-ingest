# Learnings

Notes for `nn-ingest`. Add one dated section for each work session. Put the newest section first.

## 2026-12-08: Conclusions of the session

- Question: does it make sense to formalize the law texts of the corpus in Lean 4 or in Catala? Can each statement of a law become code?
- Method: read the project. Measure the corpus. Write one act of Narodne novine (NN) in Catala and in Lean 4. Write a typed record for each statement of the same act. Let two independent readers classify the statements again.
- The other sections of this date hold the evidence. The table "Where the evidence is" is at the end of this section.

### Conclusions

1. Catala fits the computable part of a law. Lean 4 fits a proof of one property of a model. Neither tool is the first step for `nn-ingest`. "All law texts" is not a useful target.
2. A check proves that the formal model agrees with itself. It does not prove that the model agrees with the Croatian text. A person or a large language model (LLM) must read each provision.
3. The benefit for `nn-ingest` today is better links and versions, not proofs. The consolidated text of the test act has wrong amounts, and the graph does not link the corrigendum that corrects them.
4. Each statement of the test act takes the form of a typed record, with numbers or without. This holds for one act of 50 statements. Nobody has measured the corpus.
5. A record is not code that runs. Only 13 of the 50 records give a value that a program can compute from this Act and its corrigendum alone.
6. The number of statements that need an interpretive choice depends on the reader: 3 to 10 of 50. The readers agree on the readings. They differ on the counting rule.
7. Formalization is a good way to read a few acts with care. It is not a pipeline for the whole corpus. About 630 acts with a law title contain a schedule of amounts. These are 331 laws, 28 consolidated texts, and 268 amendment laws. With the regulations, rulebooks, and orders, the count is 952. Both counts are rough lower bounds.

### Three levels of code

| Level | What the code holds | It works for | In the test act |
| --- | --- | --- | --- |
| Structure | Each article, paragraph, and item is an object. Each amendment is an operation on another object. | Every act | Not built. The text of each amendment names the target and the provision. |
| Meaning | Each statement is a typed rule: who must or may do what, when, under which conditions, and with which exceptions. | Most statements. One act tested. | 50 of 50 |
| Execution | A rule is a function that returns an answer. | Only where each input has a defined value. | 13 of 50 |

### Four limits of the third level

- A rule needs facts that only a person can determine. "Is the declared value realistic?" and "does reciprocity exist?" were inputs in the Catala model.
- An open term forces a choice. Art. 6 (2) has three readings. The code shows which cases depend on the choice. It cannot select one.
- A power stays a structure. "The tax office sets the base by estimate" is a statement that code can hold, but cannot perform.
- The law in force is not one immutable text. It is the sum of many texts at one date. The consolidated text of the test act is wrong, and the earlier texts show it.

Code makes interpretation explicit and testable. It does not make interpretation automatic. A government programme in New Zealand used this idea under the name "Rules as Code", and Catala comes from the same idea. I stated this from memory and did not check it in the session. The main tradeoff is cost against coverage. The first two levels can cover the whole corpus. The third level covers a small part, and each choice in it needs a review.

### Catala 1.3.2 against Lean 4.36.0

| | Catala 1.3.2 | Lean 4.36.0 |
| --- | --- | --- |
| Check without test input | The optional `proof` plugin finds gaps in simple scopes | Proofs cover all inputs |
| Assertions | Checked only when the program runs | A theorem replaces an assertion |
| Types for law | Money, percent, date, duration | None in core. The model uses integers with units |
| Time | 0.1 s for 9 test scopes | 15 s to 24 s for a full build |
| Setup | About 60 minutes without administrator access, plus 27 minutes for `proof` | Already installed on this machine. Not measured |
| Weakest point | `typecheck` reports no gap. `proof` skips called scopes, assertions, and durations in months | Each claim needs a statement that a person writes by hand |

- Both models give the same values on 36 shared cases.
- Both models make interpretive choices, and the files mark each one. For example, "preko" means "strictly over". The section "Interpretive choices in the models" lists them.
- An LLM can draft the Catala. The compiler then reports gaps and overlaps. This fits the extract-then-judge pipeline in `docs/network-science-product-strategy.md`.

### Errors in the models

- The first Lean model had the vessel amounts 10 times too large. All proofs passed, because the theorems used the same wrong constants. A run of the program found the error.
- The Lean kernel rejected one false theorem. So the kernel stops a false claim about a model. It does not stop a wrong constant that the model and the theorem share.
- `catala proof` printed "No errors found" for a scope where an assertion fails at run time.

### Recommended order

1. Link each corrigendum and amendment to the articles that it changes. The text names the target in a fixed pattern.
2. Show the history of a value: how a tax or a fee changed with each amendment. The graph already holds the documents for this.
3. Build a calculator only for an act with many users. Catala selects the version by date, and it can generate Python.
4. Use Lean 4 only for a universal property of an important table, for example "the tax has no jump at a bound".

- One product sits behind steps 1 to 3. For each computable provision, it shows the current values, their history, and the source acts. A calculator is the last layer.
- Step 1 gives no visible feature. Steps 2 and 3 give wrong answers where the links are missing. The test act shows the risk, because the dataset copy has the wrong tables.
- Before a model of a new act, do three things in this order. Strip the site navigation from the dataset text and parse the articles. Classify the acts as computable or not. Consolidate the amendments of a few heavily amended acts.
- The next test of the second level is one act of another type, for example a decision with reasons or an amendment law.

### Side findings that help step 1

- The yearly index of NN has a column that gives the legal function of an act: complete act, amendment, supplement, correction, or repeal. The crawler skips this column. I checked the meaning of "repeal" on one act only. See the corpus section.
- Each amending act names its target and the changed provision in a fixed pattern. See the prototype section.
- 426 of the 1,630 corrigenda have a Markdown link to the page of the corrected act. The other corrigenda need a text pattern.

### Where the evidence is

| Topic | Path |
| --- | --- |
| Typed records of the 50 statements | `prototypes/special-tax-nn-136-2002/statements/` |
| Catala model and the scopes that show defects | `prototypes/special-tax-nn-136-2002/catala/` |
| Small scopes that show the limits of the proof plugin | `prototypes/special-tax-nn-136-2002/proof-limits/` |
| Lean model | `prototypes/special-tax-nn-136-2002/lean/` |
| Outputs of the models, and the installation logs | `prototypes/special-tax-nn-136-2002/logs/` |
| Scripts that back the counts | `prototypes/scripts/` |

## 2026-12-08: Level-2 test: every statement of one act as a typed record

- Purpose: test the claim "each statement of a law can become code". Count the statements that need no interpretive choice, the statements that need one, and the statements that are not rules.
- Method: split one act into sentences. Write one typed record for each sentence. Two independent readers (fresh agents) then classified the same sentences from the written criteria only. They did not see the records of the first reader.
- Result for NN 136/2002, act 2196: 50 statements. All 50 take the form of a typed record. The number of statements that need an interpretive choice depends on the reader: 3 to 10 of 50. All three readers agree on 38 statements that need no choice and on 3 statements that need one.

### Sources

- Act: NN 136/2002, act 2196, https://narodne-novine.nn.hr/eli/sluzbeni/2002/136/2196 (page read 2026-12-08)
- Corrigendum: NN 44/2003, act 573, https://narodne-novine.nn.hr/eli/sluzbeni/2003/44/573
- Amendment that set the corrected tables: NN 105/1999, act 1745, https://narodne-novine.nn.hr/eli/sluzbeni/1999/105/1745
- Files in `prototypes/special-tax-nn-136-2002/statements/`: `segment.py`, `tables.py`, `annotations.py`, `build.py`, `compare.py`, `ranges.nn-136-2002.json`, `nn-136-2002.units.json`, `nn-136-2002.statements.json`, `ratings/`, and `source/`.
- `source/` holds the dataset Markdown of the act and of the corrigendum (`*.raw.md`). It also holds the table cells of their NN pages (`*.tables.json`). A tables file records the URL, the fetch date, the size, and the SHA-256 hash of the page.
- Scripts in `prototypes/scripts/`: `check_schedules.py`, `compare_flags.py`, and `rater_input.py`.

### Criteria

The criteria were fixed before the annotation. `ratings/nn-136-2002.rater-input.md` has the text that the independent readers got.

- Unit: one sentence of the dataset Markdown. A table is one unit.
- `direct`: the record only transcribes the statement. An open term, a reference to another law, or a defect that the record only shows is a flag.
- `choice`: two reasonable readings give different records, and the record must select one. Or an error in the source forces a selection between two official texts. A reading that the sentence itself makes absurd does not count.
- `no_rule`: the statement is not a norm.
- Each choice also records how it is settled (`source`, `context`, `usage`, `no`) and its weight (`high`, `low`).

### The record form

`annotations.py` holds one record for each statement and one entry for each issue. `build.py` checks them and joins each record to its statement.

- A record has a `kind`: `scope`, `definition`, `rule`, `sanction`, `power`, `delegation`, `reference`, `schedule`, `repeal`, `status`, or `meta`.
- A record has an `actor`, an `action`, and an `object`. It has a `modality`: `MUST`, `MUST_NOT`, `MAY`, `RIGHT`, `POWER`, `STATUS`, `PENALTY`, or `NONE`.
- A record has `conditions` and `exceptions`. Each one has a `source`: `act`, `other_law`, or `facts`. An open condition has the flag `open`.
- A record has a `time`, an `effect`, and `links` to other records or to other laws. A schedule keeps its rows in `effect`.
- A record has an `evaluation`: `computable`, `needs_finding`, `other_law`, or `not_evaluable`.
- An issue has a `type`: `ambiguity`, `source_error`, `open_term`, `undefined_term`, `gap`, `defect`, `convention`, or `implicit_actor`.
- An issue with `forces_choice` has two or more `readings`. It also has `selected` (the index of the selected reading), `settled`, and `weight`.
- The class of a statement follows from its record. Kind `meta` gives `no_rule`. A linked issue with `forces_choice` gives `choice`. All other statements give `direct`. `build.py` stops when the class of a statement does not match this rule.
- The four values of `evaluation` mean: `computable` (a program can compute the value from this Act), `needs_finding` (a person must find a fact under an open term), `other_law` (the content comes from another law), and `not_evaluable` (there is no value to compute).

### Verified findings: the count

- The act has 50 statements: 2 in the preamble and 48 in 14 articles.
- Three readers classified the 50 statements. First reader: 38 direct, 10 choice, 2 not a rule. Rater 1: 46 direct, 3 choice, 1 not a rule. Rater 2: 45 direct, 4 choice, 1 not a rule.
- All three readers agree on the 38 statements that need no choice. No rater found a choice or a non-rule among them.
- All three readers see a choice in 3 statements: the tables of Art. 6 (1) items 2.1, 2.2, and 3. The corrigendum NN 44/2003 settles them (`settled: source`). These choices exist only because the dataset has the uncorrected tables.
- Two readers see a choice in Art. 6 (2): the first reader and rater 2. Rater 1 reads the second clause as a sub-group of the first, so it counts no choice. All three select the same reading, but they do not agree on what settles it. The first reader finds nothing in the Act that settles it. Rater 2 says that a convention settles it.
- Only the first reader sees a choice in 6 more statements. All 6 have a low weight. They are:
  - Art. 1 (1) and Art. 3 (1): "uvoze ili proizvode i prodaju" (imported, or produced and sold; or: imported or produced, and sold).
  - Art. 3 (1) item 1: the clause "a izvedeno je iz karoserije osobnog automobila" can qualify only the "kombi-vozilo" design or also the other designs.
  - Art. 3 (1) item 2: "nije bio registriran i korišten" (neither registered nor used; or: not both).
  - Art. 3 (1) item 4: "unutarnje plovidbe" can qualify only "čamac" or also the ship and the yacht.
  - Art. 7 (3): "u skladu s ovim Zakonom" can qualify "plaćen posebni porez" or "izveze".
- The readers do not differ on the readings. They differ on the counting rule. For Art. 1 (1), rater 1 names the same two readings as the first reader and selects the same one. It counts the statement as direct, because the rest of the Act settles the reading.
- The first reader counts a statement as `choice` when the sentence permits two defensible readings and something else selects the reading (another provision, a convention, or an official text). Raters 1 and 2 count only a statement whose reading they cannot settle in that way.
- Rater 1 agrees with the first reader on 42 of 50 classes (kappa 0.44). Rater 2 agrees on 43 of 50 (kappa 0.53). Rater 1 and rater 2 agree on 49 of 50 (kappa 0.88).
- Class "not a rule": all three readers count the sentence that says who adopted the text. Only the first reader also counts the sentence that lists the texts that the consolidated text includes. The two raters count it as a reference record. Both sentences also have a document record, so no statement of this act is outside the record form.
- For the first reader, 3 choices stay open (`settled: no`): Art. 6 (2) with a high weight, and Art. 3 (1) item 1 and Art. 7 (3) with a low weight.
- Of the 50 statements, 13 are computable from this Act alone. 15 need a provision of another law. 14 need a finding under an open term. 8 have nothing to compute (2 document facts, 5 competences of an authority, 1 delegation).
- The flags do not agree between readers. The first reader marks 11 statements with an open term and 20 with a reference to another law. Rater 1 marks 24 and 13. Rater 2 marks 22 and 6. The readers use different words for the same thing. Rater 1 lists "određeni", "ostala motorna vozila", "uvoznik", and "registracija" as open terms, because the Act does not define them. The first reader lists them as an undefined term. Rater 2 lists "dan nastanka carinskoga duga" and "carinska osnovica" as open terms. The first reader lists them as a reference to another law. The classes are stable. The flags need a shared list of terms before anybody counts them.

### Flags that the records hold

These issues do not force a choice. The record shows them.

- Open terms (9):
  - "namijenjeno prvenstveno" and "pojačana prohodnost" (Art. 3 (1) item 1).
  - "prva nabava". The Act does not say whether a purchase before the first registration counts (Art. 3 (1) item 2).
  - "masa". The Act does not say which mass of the vehicle (Art. 3 (1) item 3).
  - "služi razonodi, športu ili rekreaciji" (Art. 3 (1) item 4).
  - "služi za privatne svrhe" (Art. 3 (1) item 5).
  - "tržišna vrijednost" (Art. 5 (2) and Art. 5 (3)).
  - "realno iskazana" and "procjena" (Art. 5 (3)).
  - "služe za gospodarski ribolov" (Art. 6 (3)).
  - "uzajamnost" (Art. 7 (1)).
- Undefined terms (2): "ostala motorna vozila" (Art. 3 defines only "osobni automobil" and "motocikl") and "određeni" (the Act does not say which).
- Gaps (4): a price of 0,00 kuna is in no row (Art. 6 (1) item 1). The Act has no rule to round to a lipa (Art. 6 (1) item 1 and Art. 6 (4)). The fine range is inverted below a base of 2.500,00 kuna (Art. 13 (2)). An aircraft with no seat is in no row (Art. 6 (1) item 3).
- Defects (2): item 1 of the list in Art. 5 (1) holds a full sentence, and item 2 does not parse with the stem of the list. "posebno poreza" in Art. 13 (2) is a typo for "posebnog poreza". The typo does not change the meaning.
- Conventions (3):
  - A list joined by "i" names alternatives or separate classes (Art. 13 (1), Art. 7 (2)). The cumulative reading of Art. 13 (1) would make a late payment alone no offence.
  - A sentence that says what an authority does gives the competence of that authority (Art. 5 (3), Art. 9 (1), Art. 9 (3), Art. 10).
  - The Act does not say how days are counted in a deadline (Art. 8 (3), Art. 9 (2), Art. 9 (3)). Art. 11 sends this question to the General Tax Act.
- An actor that the sentence does not name (1): Art. 5 (2) sentence 2, Art. 9 (3) sentence 1, and Art. 9 (4).

### Verified findings: the text and the dataset

- The dataset Markdown of a table is flat text. The row "8 12 6.000,00" of the vessel table can be read as "up to 8 m: 6.000,00" or as "over 8 m up to 12 m: 6.000,00".
- The NN page of a consolidated act places each table cell after a tab stop. The paragraph style has `tab-stops`, and the text has a `mso-tab-count` span at each cell boundary. `tables.py` reads the cells from them. The page of NN 105/1999 has real HTML tables.
- The vessel table has the rows over 8 up to 12 m, over 12 up to 15 m, and over 15 m. Art. 6 (3) covers vessels up to 8 m. So the table and Art. 6 (3) have no gap and no overlap.
- NN 105/1999 gives the value 50 for the upper bound that is damaged on the page of NN 44/2003. So all 19 rows of the 4 schedules in the records agree with the source. `../../scripts/check_schedules.py` compares them with the cells of NN 136/2002 and NN 44/2003. It reports one difference: the damaged cell.
- The corrigendum labels its two vessel tables "2.1. bez kabine" and "2.2. s kabinom". The file for the independent readers did not have these two labels.
- The dataset has `article_count` 7 for this act. The act has 14 articles. 7 headings are on one line. 7 headings have a line break between "Članak" and the number.
- In at least 1,755 acts of the dataset, `article_count` is lower than the number of headings "Članak N." at the start of a line. 1,752 of them have a heading with a line break. In 371 of them the count is 0. The count is higher than the number of such headings in 5,087 acts; I did not examine the cause.
- 426 of the 1,630 corrigenda have a Markdown link to the page of the corrected act.

### Limits

- One act only. It is a short tax act with 14 articles and no reasons. An act with reasons, with lists of persons, or with a long amendment can give a different count.
- The unit is the sentence. A sentence can hold two statements, as Art. 5 (1) item 1 shows.
- The three readers are language models of the same kind. Their agreement shows that the criteria give a stable result for one kind of reader. It does not show that a lawyer agrees.
- The class "not a rule" has 1 or 2 members here. Both take the form of a document record.
- The count of the first reader was written before the independent readers reported. It was not changed after their report.

### Open questions

- Does the class "not a rule" have more members in an act with reasons, such as a decision (`odluka`)?
- How many statements does an amendment law have, and how many of them are operations on another act?
- Can a model write the records of a new act from the criteria alone? How many records does a reader then have to correct?
- Why is `article_count` higher than the number of headings in 5,087 acts?

### How to run

```bash
cd prototypes/special-tax-nn-136-2002/statements
python3 -I segment.py source/nn-136-2002-act-2196.raw.md ranges.nn-136-2002.json nn-136-2002.units.json
python3 -I build.py nn-136-2002.units.json nn-136-2002.statements.json
python3 -I compare.py nn-136-2002.statements.json ratings/nn-136-2002.rater-1.json ratings/nn-136-2002.rater-2.json
python3 -I ../../scripts/check_schedules.py nn-136-2002.statements.json source/nn-136-2002-act-2196.tables.json source/nn-44-2003-act-573.tables.json
python3 -I ../../scripts/compare_flags.py nn-136-2002.statements.json ratings/nn-136-2002.rater-1.json
```

- `tables.py PAGE.html OUT.json URL` builds the tables file of an act from its NN page. The page is at the European Legislation Identifier (ELI) of the act.
- `../../scripts/rater_input.py UNITS.json ACT.tables.json CORRIGENDUM.tables.json OUT.md` writes the file for an independent rater. On 2026-12-08 its output was the same as `ratings/nn-136-2002.rater-input.md`.
- `check_schedules.py` compares the 19 rows of the 4 schedules in the records with the cells of the source pages. One row differs: the damaged cell of the corrigendum.
- A second run of the three steps on 2026-12-08 gave the same units file and the same statements file.
- A new reader needs only `ratings/nn-136-2002.rater-input.md`. It holds the criteria, the 50 statements with the cells, and the rows of the corrigendum.
- `source/*.raw.md` is the `markdown` column of the row of the act in `texts.parquet`. See "How to run" in the corpus section.

## 2026-12-08: Formalization prototype: one act in Catala and Lean 4

- Purpose: learn what Catala and Lean 4 give for one act of the corpus.
- Method: pick one consolidated act. Write its computable provisions two times: in Catala 1.3.2 and in Lean 4.36.0. Run both. Compare the outputs for the same cases.
- Result: 36 shared cases give the same values in both tools. The prototypes are in `prototypes/special-tax-nn-136-2002/`.

### Sources

- Act: NN 136/2002, act 2196, "Zakon o posebnim porezima na osobne automobile, ostala motorna vozila, plovila i zrakoplove (pročišćeni tekst)", https://narodne-novine.nn.hr/eli/sluzbeni/2002/136/2196
- Corrigendum: NN 44/2003, act 573, https://narodne-novine.nn.hr/eli/sluzbeni/2003/44/573
- Earlier texts: NN 139/1997 act 1976, NN 105/1999 act 1745, NN 55/2000 act 1213, NN 127/2000 act 2361, NN 107/2001 act 1760
- Texts: `texts.parquet` of the full-text dataset. `prototypes/scripts/verify_quotes.py` checks the prose outside the code blocks. The 25 quoted paragraphs of `zakon_posebni_porezi.catala_en` are in the source texts word for word. The other 17 paragraphs are my own notes: 8 in that file and 9 in `defekti_zakona.catala_en`. The script does not check the amounts in the Markdown tables.
- The amounts of the 4 schedules agree with the cells of the source pages (see the level-2 section). The two models give the same values on the shared cases. `prototypes/scripts/compare_outputs.py` makes that comparison from the three logs in `prototypes/special-tax-nn-136-2002/logs/`.
- Outputs of 2026-12-08 in `prototypes/special-tax-nn-136-2002/logs/`: `catala-main.log` (all 9 test scopes), `catala-defects.log` (8 scopes: one prints the printed and the corrected amounts, and 7 stop with an error), `catala-proof.log` (the proof plugin on 12 scopes), `catala-proof-limits.log` (the proof plugin on the small scopes in `proof-limits/`), `lean-main.log` (the cases of the Lean model), and the installation logs.
- Catala 1.3.2 from opam. Lean 4.36.0 with Lake 5.0.0 from elan. No Mathlib.

### Verified findings: the text of the act

- The published consolidated text has wrong amounts in Art. 6 (1) items 2 and 3. It prints the tables of the original Act (NN 139/97).
- The amendment NN 105/99 had set new amounts. The corrigendum NN 44/2003 restores them: vessels without a cabin 18.000,00 and 48.000,00 kuna, vessels with a cabin 60.000,00 and 150.000,00 kuna, aircraft 70.000,00, 140.000,00 and 300.000,00 kuna.
- The aircraft table also changes from "preko 1 do 4" to "od 1 do 4". As printed, an aircraft with 1, 5 or 13 seats is in no row.
- The full-text dataset has the uncorrected text. The NN page of the act shows the same text.
- The corrigendum is a separate act of type "Ostalo". The graph has no link from it to the consolidated act.
- The corrigendum names its target in the first paragraph. It also gives the issue and the date of the target. So a regular expression can find the target.
- Each amending act names its target and the changed provision. Example: "U Zakonu o ... u članku 6. stavku 1. točka 1. mijenja se i glasi". So links from an amendment to an article are also in the text.
- The family of the act has 13 acts from 1994 to 2012: 1994/47/819, 1994/51/904, 1997/139/1976, 1999/105/1745, 2000/55/1213, 2000/127/2361, 2001/107/1760, 2002/136/2196, 2003/44/573, 2004/95/1799, 2009/94/2361, 2010/21/527, 2012/78/1837.
- NN 55/2000 act 1213 has a title that starts with "Odluka o proglašenju". NN 95/2004 act 1799 has "porezima za osobne automobile" in place of "porezima na". A title match must accept both variants.
- The NN source of the corrigendum has a broken `<span` tag in the aircraft table. The dataset text "13pan style='mso-tab-count:...'0 140.000,00" is faithful to the source.

### Verified findings: defects of the act that the models show

- Art. 6 (1) item 1 starts with "preko 0". A price of 0,00 kuna is in no row. The corrigendum does not change this.
- An aircraft with no seat is in no row, also after the corrigendum.
- Art. 13 (2) sets the fine "from 500,00 kuna to 20 % of the base". For a base under 2.500,00 kuna, the upper limit is below the lower limit.
- Art. 6 (2) permits three readings. They disagree only for a vehicle with a large engine.
- Art. 6 (4) sets a rate of 5 % and gives no rule to round to a lipa.
- The Act gives no amount for a vessel up to 8 m that is not taxed by Art. 6 (3). The value 0 is a derivation.

### Interpretive choices in the models

Both models make these choices. A heading or a comment in the file marks each one.

- "Preko" means "strictly over". "Do" includes the bound.
- A vehicle is new for 12 months from the first purchase from a producer or a trader to the import. The Catala model adds 12 months to the date and rounds down (`date round down`).
- For a vehicle sold in Croatia, the base is the sale price without value-added tax (VAT). This is a constraint on the input. For an imported vehicle, the base is the customs base plus the customs duty.
- The latest table is the default. An earlier table applies before the date of application of its amendment, as an exception. An assertion stops the calculation for a date before 1 June 2000, because the base was then the engine power.
- Art. 6 (2): the Catala model uses reading A. The increase of 100 % replaces the increase of 50 % for a vehicle that is not new and has a large engine. A new vehicle with a large engine gets no increase. The Lean model has the three readings A, B, and C, and theorems that show where they disagree.
- A vessel of up to 8 m pays 0,00 kuna when its engine has at most 35 kW, or when it serves for commercial fishing. The Act does not state this. The model derives it from the lists in Art. 6 (1) and Art. 6 (3).
- "Uzajamnost" (reciprocity) in Art. 7 (1) is an input. The Act does not say who determines it.
- For a used vehicle, the declared market value is the base. An estimate of the tax office replaces it. The estimate is an optional input.
- The liability starts on the day of the purchase. The models add 15 days to that date for the report and for the payment. The Act does not say how days are counted. Art. 11 sends this question to the General Tax Act.
- A producer pays 30 days from the delivery (Art. 9 (2)). The models add 30 days in the same way.

### Verified findings: Catala 1.3.2

- The literate file keeps the law text next to the code. The main file has 602 lines: 290 code lines without comments, 68 lines of law text, and 46 lines of tables. The rest is headings, comments, and blank lines.
- Default logic with exceptions fits the text. One scope selects the table by date with an exception and an exception of that exception.
- Money, percent, date, and duration types are built in.
- `catala typecheck` takes 0.03 s to 0.05 s. It reports no gap and no conflict that depends on the input.
- `catala interpret -W` takes 0.09 s to 0.12 s for 9 test scopes. It stops at a gap, a conflict, or a failed assertion. The error shows the file line and the heading of the law.
- `clerk test` runs all `#[test]` scopes. The 9 scopes pass on the interpret, Python, C, and OCaml backends. Java was not tested. The C backend needs the header file `gmp.h`.
- `clerk` is installed with Catala 1.3.2. Run it from a directory inside the repository. Under `/tmp` it loaded an unrelated `.catala_en` file from a sibling directory and stopped with "Conflicting module name Date_en".
- A `clerk` test passes when the scope evaluates without an error. It does not compare values with expected values in this setup.
- The interpreter rounds money to a lipa with no warning: 5 % of 20.001,10 kuna prints `$1,000.06`.
- A `rule` with one `fulfilled` consequence gives `false` when its condition is not true. It gives no error.
- `date`, `minimum`, and `maximum` are keywords. They cannot be variable names.
- `catala html` needs a newer pandoc than the one on this machine. It produced only a table of contents.

### Verified findings: the Catala proof plugin

- The plugin is not on opam. It needs Z3 (about 24 minutes to build here) and a 3-minute build from the package sources.
- `catala proof -s SCOPE` checks one variable of a scope at a time. It prints an example input for each problem.
- It detects a gap in a definition for inputs of type integer, money, boolean, structure, and enumeration. It found the gap at 13 seats and the gap at a price of 0,00 kuna.
- It detects a conditional overlap of two exceptions. It gave the example "is_new: false, large: true" for Art. 6 (2).
- Two exceptions with the same label and no condition give a compile error without the plugin: "Multiple conflicting definitions".
- It does not check an assertion. An assertion that fails at run time gives "No errors found".
- It does not find a gap inside a scope that another scope calls.
- It did not translate two scopes of the prototype that read a structure with an `optional` field through a called scope: "TOption type not supported" and "ErrorOnEmpty unsupported". An `optional` value in a `match` of the same scope causes no problem.
- A duration in months gives "translation to Z3 failed". A definition with a duration in days stops with "int_of_string".
- The exit code is 0 when the plugin finds a problem.

### Verified findings: Lean 4.36.0

- The model has 344 lines: 24 definitions and 30 theorems. A full build from clean took 24 s. A fresh clone of the repository built in 15 s on the same day.
- `simp only`, then `repeat' split`, then `omega` proves the properties of each table. The same pattern of three tactics closes 14 of the 30 theorems. `decide` closes 9 more.
- `#print axioms` shows that 21 theorems use only `propext`, `Classical.choice`, and `Quot.sound`. The other 9 use no axiom.
- Universal results that a test cannot give:
  - the car table is equal to the sum of its marginal rates for every positive price, so it has no jump at a bound;
  - the table of 2002 is the table of December 2000 plus 5 % of the full price;
  - the tax for one price did not decrease when the text changed;
  - the table as printed gives no tax for exactly 1, 5 and 13 seats;
  - the corrigendum changes the vessel tax only over 12 m, and the aircraft tax for 1 seat and for 5 or more seats;
  - the three readings of Art. 6 (2) agree only when the engine is not large;
  - the fine range is inverted for exactly the bases under 2.500,00 kuna.
- The kernel rejected a false claim: "readings A and C disagree only for a vehicle that is not new". The correct claim is "for every vehicle with a large engine".
- My first model had the vessel amounts 10 times too large. All proofs passed, because the theorems used the same wrong constants. A run of the program and a comparison with Catala found the error. A constructor `kuna` for the amounts fixed it.
- Lean core has no type for money, date, or duration. The model uses integers in 1/100 lipa, decimeters, and day numbers. A check with the `datetime` module of Python confirmed the 4 day numbers.

### Verified findings: size of the target set

- Method: title and text tests over all 96,855 acts of the full-text dataset. A "schedule" means at least 6 amounts in kuna within 600 characters. The numbers are rough lower bounds. They omit schedules in percent or in points, and they can count a budget table as a schedule.
- `prototypes/scripts/size_targets2.py` gives the counts by group. `prototypes/scripts/size_targets.py` gives the counts with a wider test of the title. The two scripts use different title tests, so their counts of laws differ a little. A second run of both scripts on 2026-12-08 gave the same counts.
- 63 % of the acts are decisions (`odluka`, 37,545) and rulings (`rješenje`, 23,454).
- The laws by title are 2,698 amendment laws, 1,750 other laws, and 207 consolidated texts.
- Acts with a schedule: 331 laws, 28 consolidated texts, 221 rulebooks (`pravilnik`), 51 government regulations (`uredba`), 53 orders (`naredba`). 268 amendment laws also contain a schedule.
- The dataset has 1,630 corrigenda (title starts with "Ispravak"), about 44 a year. 229 correct a law, 407 correct a rulebook, and 4 correct a decision. For 990 corrigenda, the title after "Ispravak" starts with another word.
- 20 corrigenda have "pročišćeni tekst" in the title. 9 of them correct a consolidated law. The other 11 correct a consolidated text of another kind, for example a constitution, a statute, a criminal code, or a collective agreement.
- 147 of the 227 acts with "pročišćen" in the title contain a deadline phrase ("roku od N dana"). The 227 acts are the 207 consolidated texts and the 20 corrigenda of a consolidated text.
- In the dataset text of a consolidated act, a table can be plain text. In the amending acts, the same tables are Markdown tables or code blocks. A test for Markdown tables alone finds only 16 laws.
- The decisions (`odluka`) include 833 acts with a schedule. Nobody examined what they contain.
- `prototypes/scripts/find_family.py TEXTS.parquet "posebnim porez"` lists 11 acts of the family of the test act, from 1997 to 2012. The two acts of 1994 have other titles: "Uredba o posebnom porezu na uvoz automobila" (1994/47/819) and "Zakon o posebnom porezu na uvoz automobila" (1994/51/904). The needle does not find them.

### How to run

- The Catala installation of the session is in `/tmp/nn-poc` (1.2 GB). It is temporary and needs no administrator access. The next subsection shows how to build it again.
- Lean 4.36.0 is on this machine through elan. `elan` installs it in `~/.elan`. Add `~/.elan/bin` to `PATH` when `lake` is not found.

```bash
export POC=/tmp/nn-poc OPAMROOT=/tmp/nn-poc/opam
eval "$(opam env --switch=poc --set-switch)"
export CATALA_STDLIB=$POC/catala-stdlib CATALA_PLUGINS=$POC/catala-plugins
cd prototypes/special-tax-nn-136-2002/catala
catala typecheck zakon_posebni_porezi.catala_en
catala interpret -W zakon_posebni_porezi.catala_en
catala interpret -W -s GapAircraft5 defekti_zakona.catala_en
clerk test --build-dir /tmp/nn-clerk-build --backend interpret zakon_posebni_porezi.catala_en
catala proof -s AircraftTaxAsPrinted defekti_zakona.catala_en
bash ../proof-limits/run.sh
cd ../lean && lake build && lake exe main
```

- `clerk` creates a `_build/` directory at the root of the Git repository. `--build-dir` puts it elsewhere. `.gitignore` does not list `_build/`.
- A second run on 2026-12-08, also from a fresh clone of commit `ebe6644`, gave the same output as the files in `prototypes/special-tax-nn-136-2002/logs/`. The 9 test scopes pass on the interpret, Python, OCaml, and C backends.
- `catala-proof-limits.log` is newer than the other logs. `proof-limits/run.sh` generates it.
- `proof-limits/limits.catala_en` includes the main Catala file. Each small scope holds one known defect. The log shows whether the proof plugin reports each defect. The last part of the log shows the result of the interpreter for the same scopes.
- From the root of the repository, `uv run python3 -I prototypes/scripts/verify_quotes.py TEXTS.parquet CATALA_FILE...` checks the law text of the Catala files against the dataset. The script reads the Parquet file, so it needs the Python environment of the project.
- From the same directory, `python3 -I prototypes/scripts/compare_outputs.py CATALA_MAIN.log CATALA_DEFECTS.log LEAN_MAIN.log` compares the outputs of the two models.

### How to install Catala 1.3.2 without administrator access

These are the commands of 2026-12-08, in order. The machine had opam 2.1.5, OCaml 4.14.1, `gcc`, `make`, and `g++`, and no administrator access. `POC` is a directory with write access. I ran each step once. On the same day I ran step 4 and the plugin directory of step 6 again in a new directory, with the same output.

1. Make an opam root and a switch. The switch uses the OCaml compiler of the system.

   ```bash
   export POC=/tmp/nn-poc OPAMYES=1 OPAMCOLOR=never OPAMROOT=/tmp/nn-poc/opam
   mkdir -p "$POC/logs" "$POC/debs" "$POC/sysroot"
   opam init --bare --disable-sandboxing --no-setup
   opam repo add default https://opam.ocaml.org
   opam switch create poc ocaml-system
   eval "$(opam env --switch=poc --set-switch)"
   ```

2. Get the header file of the GMP library (GNU Multiple Precision). `opam install catala` stops before it installs a package, because the system package `libgmp-dev` is missing. `apt-get download` needs no administrator access. In the extracted package, the link `libgmp.so` points to a file that is not there. The linker then uses the static library `libgmp.a`, and the build of `zarith` fails. So point the link to the shared library of the system.

   ```bash
   cd "$POC/debs" && apt-get download libgmp-dev && dpkg -x libgmp-dev_*.deb "$POC/sysroot"
   ln -sfn /usr/lib/x86_64-linux-gnu/libgmp.so.10 "$POC/sysroot/usr/lib/x86_64-linux-gnu/libgmp.so"
   export CPATH="$POC/sysroot/usr/include/x86_64-linux-gnu:$POC/sysroot/usr/include"
   export LIBRARY_PATH="$POC/sysroot/usr/lib/x86_64-linux-gnu"
   export CPPFLAGS="-I$POC/sysroot/usr/include/x86_64-linux-gnu" LDFLAGS="-L$POC/sysroot/usr/lib/x86_64-linux-gnu"
   ```

3. Install Catala. `--assume-depexts` skips the check of the system packages.

   ```bash
   opam install -y -j 8 catala --assume-depexts
   ```

4. Compile the standard library. The opam package has the sources of its plugins, but not the compiled files. Without them, `catala interpret` stops with "Compiled OCaml object ... not found". `clerk test` builds the standard library in its build directory. Point `CATALA_STDLIB` there.

   ```bash
   cd prototypes/special-tax-nn-136-2002/catala
   clerk test --build-dir "$POC/clerk-build" --backend interpret zakon_posebni_porezi.catala_en
   export CATALA_STDLIB=$POC/clerk-build/libcatala
   ```

   In the session, I compiled the five plugins by hand into a copy of `lib/catala/runtime`. The output was the same.

   ```bash
   cp -r "$OPAMROOT/poc/lib/catala/runtime" "$POC/catala-stdlib"
   cd "$POC/catala-stdlib/ocaml" && rm -f catala_runtime.cmi dates_calc.cmi
   for pair in "date Date" "money Money" "decimal Decimal" "list List" "period Period"; do set -- $pair
     ocamlfind ocamlopt -package catala.runtime_ocaml,catala.dates_calc,zarith -c ${1}_internal.mli
     ocamlfind ocamlopt -shared -package catala.runtime_ocaml,catala.dates_calc,zarith -o ${2}_internal.cmxs ${1}_internal.ml
   done
   export CATALA_STDLIB=$POC/catala-stdlib
   ```

   Use `interpret -W`. With the hand-compiled plugins, `catala interpret` without `-W` stopped at `List_en.cmxs`.

5. Install Z3 for the proof plugin. The build took about 24 minutes here. The machine has 11 GB of memory, so I used 3 jobs.

   ```bash
   OPAMJOBS=3 opam install -y z3
   ```

6. Build the proof plugin. It is not on opam. The build from the package sources took about 3 minutes. Then make a plugin directory with the plugins of the package and the new file.

   ```bash
   SRC="$OPAMROOT/poc/.opam-switch/sources/catala.1.3.2"
   cd "$SRC" && CATALA_VERSION=1.3.2 dune build -p catala-proof -j 3 @install
   mkdir -p "$POC/catala-plugins"
   for f in "$OPAMROOT/poc/lib/catala/plugins"/*; do ln -sfn "$f" "$POC/catala-plugins/$(basename "$f")"; done
   ln -sfn "$SRC/_build/default/compiler/plugins/proof.cmxs" "$POC/catala-plugins/proof.cmxs"
   export CATALA_PLUGINS=$POC/catala-plugins
   ```

### Open questions

- How many computable provisions do the tests above miss? The counts are lower bounds for schedules of amounts in kuna only.
- What are the 833 decisions with a schedule of amounts? Not examined.
- Did a later amendment correct the inverted fine range of Art. 13 (2)? A search result suggests changes in NN 94/2009. Not verified.
- Which act repealed this Act? The regular expression found none.
- Can `clerk test` compare values with expected values? Not tested.
- Does the proof plugin work on an act with many scopes? It stopped at `optional` values and durations in months here.

## 2026-12-08: Corpus composition and formalization options

- Purpose: answer whether to formalize law texts in Lean 4 or in Catala.
- Method: tabulate the NN yearly index for four years. Read the schema and two row groups of the full-text dataset. Check the state of Catala and of Lean 4 for law.

### Sources

- NN yearly index: `https://narodne-novine.nn.hr/get_index_file.aspx?year=<year>&type=csv` (tab-separated CSV, UTF-8 with BOM)
- NN act page: `https://narodne-novine.nn.hr/eli/sluzbeni/1995/1/1/hrv/html`
- `https://huggingface.co/datasets/nibzard/narodne-novine-full-text-markdown` (`texts.parquet`, 330 MB, generated 2026-03-31). SHA-256 of the file that the scripts read on 2026-12-08: `7ab4c0f2d72b7ca44aa07d1ecdea4ef9985fa4370d704db44af64fd131eac4fc`
- `https://api.github.com/repos/CatalaLang/catala` and its `releases` endpoint
- `https://legal-lean.aguilar-pelaez.co.uk/paper.html`

### Verified findings: corpus composition (Službeni list only)

| Year | Acts | Laws | Amendment laws by title | Zakon + uredba + pravilnik + naredba |
| --- | --- | --- | --- | --- |
| 1995 | 1,785 | 63 | 20 | 369 (20.7%) |
| 2005 | 3,029 | 83 | 50 | 712 (23.5%) |
| 2015 | 2,652 | 114 | 72 | 885 (33.4%) |
| 2025 | 2,404 | 102 | 63 | 581 (24.2%) |

- In 2025, `odluka` and `rješenje` make up 66.7% of acts. The sampled titles are appointments, dismissals, agency decisions, and court decisions. They are not law texts.
- The count of amendment laws is a lower bound. The title test does not match the plural form "o dopunama".

### Verified findings: unused columns in the yearly index

- The index has 8 columns. The crawler reads 6. It skips "Podvrsta dokumenta ..." and "Cjeloviti dokument/izmjene/dopune/ukinut".
- The second column gives the legal function of the act: `cjeloviti akt`, `izmjene`, `izmjene i dopune`, `dopune`, `ukidanje`, `ispravak`, and combinations.
- `ukidanje` most likely means that the act repeals earlier acts. One check: NN 1/1995 act 1 has this flag, and its Article 87 lists three repealed acts. Only one act was checked.
- In 2025 the flag marks 387 acts as amendments or supplements. The title test finds 358 of them. The title test also finds 22 amendments to individual decisions, which the flag does not mark.
- The title test misses plural forms such as "Zakon o dopunama Zakona ...". The regex at `src/nn_ingest/domain/heuristics.py:30` accepts the singular "o dopuni" only. A run of `infer_amendment_hint` on two such titles returned `None`.

### Verified findings: full-text dataset

- `texts.parquet` has 96,855 rows and 98 row groups. It was generated on 2026-03-31. So the database held about 97,000 acts then. The count in `AGENTS.md` (74,965) and the count in the OpenAPI example (91,501) are both stale.
- The code that produces this dataset is not in this repository. `metadata.json` names `build/hf-text-dataset` as its base snapshot.
- The text column is `markdown`. Other columns are `source_kind`, `extraction_method`, `character_count`, and `article_count`. There is no document type column.
- In the two row groups read (1,553 acts), article markers are plain lines such as "Članak 4". None of the 8,781 markers is a Markdown heading.
- The samples start with site navigation. The 1990 sample ends with a metadata table and the terms of use.
- Tables of the act survive, but not always as tables. In the amending acts of the family of the test act, they are Markdown tables or code blocks. In the consolidated act, a table is flat text (see the level-2 section).

### Verified findings: tools

- Catala: release 1.3.2 was published on 2026-11-16. The repository had a push on 2026-12-08.
- LegalLean: a single-author Lean 4 paper with code. Its page states nine provisions, formalized manually, and 44 theorems.

### How to run

The scripts in `prototypes/scripts/` read the Parquet file of the dataset. Put the downloaded file in its own directory, outside the repository. They need the Python environment of the project. Run them from the root of the repository.

```bash
mkdir -p /tmp/nn-fulltext
curl -L -o /tmp/nn-fulltext/texts.parquet https://huggingface.co/datasets/nibzard/narodne-novine-full-text-markdown/resolve/main/texts.parquet
P=/tmp/nn-fulltext/texts.parquet
uv run python3 -I prototypes/scripts/dataset_checks.py $P
uv run python3 -I prototypes/scripts/size_targets.py $P
uv run python3 -I prototypes/scripts/size_targets2.py $P
uv run python3 -I prototypes/scripts/find_family.py $P "posebnim porez"
```

- A second run of the four scripts on 2026-12-08 gave the counts in this file and in the section about the size of the target set.
- `show_eli.py TEXTS.parquet YEAR ISSUE ACT [YEAR ISSUE ACT ...]` prints the ELI, the title, and the date of acts. Act numbers are strings, for example `2000 13 156a`.
- `show_acts.py TEXTS.parquet KEYWORD BEFORE AFTER YEAR ISSUE ACT [...]` prints the text around a keyword in selected acts of 1994 to 2003.
- `html_tables.py PAGE.htm` prints the cells of the HTML tables of an NN page. The page of NN 105/1999 has real HTML tables.
- To get the Markdown of one act, read the `markdown` column of its row. `year` and `issue_number` are numbers, and `act_number` is a string.
- 6 acts have a sign other than a digit in the number: `156a` (2000/13), `902a`, `902b`, `903a`, and `903b` (2000/40), and `1771/1` (1993/118). A script that compares an act number with a number stops at these acts.

### Open questions

- What share of acts has computable provisions? Metadata cannot show this. A classifier over the texts can.
- Do the 150 acts without an HTML embodiment exist only as PDF? The `README.md` of the dataset lists them separately from the 157 failures.
- Where is the extraction code for the full-text dataset?
- Does the `ukidanje` flag always mean "this act repeals"? Only one act was checked.

## 2026-12-08: First full read

- Purpose: understand the project before any change.
- Method: read all source and docs. Run the tests and the Worker typecheck.

### Sources

- `AGENTS.md`, `README.md`, `docs/api-serving-spec.md`, `docs/deploy-api.md`, `docs/network-science-product-strategy.md`
- `src/nn_ingest/`, `apps/api-worker/`, `scripts/`, `tests/`
- Commands: `uv run pytest`, `corepack pnpm run api:typecheck`, `wrangler deploy --dry-run`

### Verified findings: current state

- `data/` is absent in this checkout. The snapshot that `AGENTS.md` describes is not here. Query and publish commands need a crawl or a restored database.
- `uv run pytest`: 15 tests pass. One test fetches a live NN page, so the suite needs network access (`tests/test_preamble_citations.py:117`).
- `corepack pnpm run api:typecheck` passes. `wrangler deploy --dry-run` bundles the Worker to 31.38 KiB.
- pnpm 10 skips the build scripts of `esbuild`, `workerd`, and `sharp` at install. Bundling works without them.
- `src/nn_ingest/analysis/preamble_citations.py` is a prototype. No CLI command or service imports it.

### Verified findings: doc drift

- "First Good Next Steps" in `AGENTS.md` is stale. The publish logic and `apps/api-worker/` exist.
- The Worker has no `/lineage` or `/amendment-chain` endpoint. `handleActDetail` accepts only the act path (`apps/api-worker/src/index.ts:924`). The two queries exist only in the CLI (`src/nn_ingest/cli.py:117`, `src/nn_ingest/cli.py:142`).
- Act counts differ. `AGENTS.md` and `docs/api-serving-spec.md:17` say 74,965. The OpenAPI example says 91,501 (`apps/api-worker/src/index.ts:106`).

### Verified findings: behavior

- Each release clears and reloads D1. The seed starts with `DELETE FROM` for each table (`src/nn_ingest/infrastructure/api_snapshot.py:73`). There is no atomic swap.
- The R2 sync starts one Wrangler process for each file (`apps/api-worker/scripts/sync-r2-files.mjs:286`). Use `--offset` and `--limit` for large syncs.
- List endpoints always return `next_cursor: null` (`apps/api-worker/src/index.ts:702`, `apps/api-worker/src/index.ts:920`). Clients cannot page past the first 100 rows.
- `issuers` and `document_types` exist in D1 (`apps/api-worker/migrations/0001_initial.sql:80`, `apps/api-worker/migrations/0001_initial.sql:86`). The seed never writes them. Subject `label` is always `null` (`src/nn_ingest/infrastructure/api_snapshot.py:509`).
- A crawl builds a new catalog for each act (`src/nn_ingest/application/services.py:137`). For years before 2015, each act then downloads the yearly CSV again (`src/nn_ingest/infrastructure/nn_legacy.py:160`). This finding comes from code reading. No crawl was measured.
- The API and Hugging Face exporters give the same subject different `scheme` and `slug` values (`src/nn_ingest/infrastructure/api_snapshot.py:527`, `src/nn_ingest/infrastructure/hf_snapshot.py:423`).

### Open questions

- Which act count is current: 74,965 or 91,501? Answered later the same day: both are stale. See the section above.
- Where is the local snapshot (`data/nn.sqlite3`) stored?
- Does `wrangler dev` run with the skipped `workerd` build script? It was not tested.
