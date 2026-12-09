# Learnings

Notes for `nn-ingest`. Add one dated section for each work session. Put the newest section first.

## 2026-12-09, fifth session: Experiment A, the replay of the first chain of the Labour Act

- Request of the user: "start". With this word the user agreed to experiment A of the fourth session. The task: apply the two corrigenda, the four amendments, and the corrigendum of an amendment to the Act of 1995 (NN 38/1995). Then compare the result with the official consolidated text (NN 137/2004). The user set four conditions: the work is automatic, a coding agent does it on its own, the code keeps the original text, and the code gives the text back.
- Result: the replay gives the consolidated text word for word: 257 articles and 40,422 words. The replay needs 375 records from the seven amending texts. It also needs 246 records of an editorial pass. The consolidated text is the source of that pass.
- Limit of the result: a record codes a change of text. It does not code the meaning of a statement. Experiment B is the test of the meaning.

### Method

1. Extract the nine texts of the chain from the full-text dataset (`extract.py`).
2. Read the official page of each act and change it to text. Use the page to tell a defect of the dataset from a defect of the official text.
3. Write the model of an act (`actmodel.py`), the record files with checks of provenance (`records.py`), and the engine that applies records (`engine.py`).
4. Write a compiler (`compile.py`). It changes the regular instructions of an amending text into records. Correct its drafts by hand.
5. Compare the result with the consolidated text (`compare.py`): each article, then the whole text as words. Change the code until no difference stays. This is the loop: compile, replay, compare, correct.
6. Write the editorial pass (`editorial.py`). It reads the difference between the literal replay and the consolidated text. It writes two record files from that difference.
7. Write `attribute.py`. It follows each word of the result to the record that wrote it. It gives each editorial record a class and a kind.

### Verified findings

#### The replay is exact in three stages

| Stage | Records | Articles | Equal to the official text |
| --- | --- | --- | --- |
| 1. The base act and the seven amending texts | 375 | 251 | 135 |
| 2. Stage 1 and the structure of the editorial pass | +27 | 257 | 159 |
| 3. Stage 2 and the words of the editorial pass | +219 | 257 | 257 |

- At stage 1, 8 articles differ only in the numbers of their references. 108 articles differ in other ways.
- The comparison at stage 3 covers the preamble, the headings, the punctuation, the direction of the quote marks, and the glyph of the dash. The whole text has 0 spans that differ.
- The checks of provenance report 0 errors. The engine reports 0 errors.
- The result of stage 1 is the literal replay. It comes from the official acts alone. The result of stage 3 comes also from the consolidated text, because that text is the source of the records of stage 3. So the equality of stage 3 is partly true by construction.

#### A record is one change of the text

The record file keeps the instruction of the amending text as the source of each record:

```
| U članku 3. stavku 1. iza otvorene zagrade dodaju se riječi: [q1].
3.1 after "(" : +q1
```

- `3.1` is paragraph 1 of Article 3 of the Act of 1995. `+q1` is the first quoted span of the own article of the amending text.
- The seven amending texts need 375 records in 178 blocks. A block is one own article of an amending text. The files hold 333 lines of instructions.

| Amending text | Blocks | Records | Target articles |
| --- | --- | --- | --- |
| NN 54/1995, corrigendum | 1 | 25 | 21 |
| NN 65/1995, corrigendum | 1 | 1 | 1 |
| NN 17/2001 | 77 | 162 | 73 |
| NN 82/2001 | 4 | 3 | 2 |
| NN 114/2003 | 86 | 166 | 80 |
| NN 142/2003, corrigendum of an amendment | 1 | 10 | 6 |
| NN 30/2004 | 8 | 8 | 5, and the whole act |

- The replay needs 15 operations: `replace` 98, `delete` 47, `after` 45, `=` 43, `insert_para_after` 41, `renumber` 39, `insert_item_after` 15, `insert_article_after` 13, `end` 10, `approx` 9, `inflect` 7, `insert_dash_after` 4, `relabel` 2, `before` 1, `give_headings` 1.
- `=` gives a new text to an article, a paragraph, or an item. `approx` replaces a text that the amending text quotes inexactly. `inflect` replaces a word in each grammatical form.
- The fourth session gave lower bounds for the target articles: 41 and 47 for the two large amendments. The replay gives 73 and 80.
- 16 blocks have the flag `nothing`: entry into force, the authority to issue a consolidated text, and transitional provisions. The 41 parts of instructions that no record covers are all in these blocks. So no instruction is lost.
- 7 lines have the flag `skip` with a reason: 4 for the new order of items with a dash (they have no number), 1 for a paragraph without the quoted word, and 2 in the corrigendum.

#### What the checks of provenance guarantee

- A record uses a quoted span only when a line of the instruction above it has that span.
- Each literal of a record is in the text of its instruction or in a quoted span of that instruction.
- A sign that a record puts in or takes out is named in its instruction. I added this check in this session. It found three records with a comma that no instruction names. The instruction says "the period is deleted and the words are added". The official text has no comma at these three places.
- Each word of an instruction belongs to a line that a record covers, or to a block with the flag `skip`, `manual`, or `nothing`.
- Two blocks have the flag `manual`. The corrigendum NN 54/1995 uses other sentence forms. The global substitution of NN 17/2001 needs a table of word forms.

#### The compiler writes most amending records, and a person completes them

- The instructions are regular. About 30 phrase patterns read almost all of them.
- The compiler drafts 325 records in 177 blocks. 306 draft records stay as drafted. 134 of the 162 blocks with records are identical to the draft.
- The compiler cannot read 27 own articles of the four amendments. 16 of them change no article of the Labour Act. I wrote the records of the other 11 blocks by hand.
- I wrote 50 records by hand: 25 for NN 54/1995, 10 for NN 142/2003, 11 for NN 114/2003, 3 for NN 30/2004, and 1 for NN 17/2001. I corrected 19 draft records.
- So the compiler alone gives 306 of the 375 amending records (82%). The irregular forms are the corrigenda, the global substitutions, and an instruction with more than one action.

#### The sources have defects

- Quote marks: the seven amending files hold 10 repairs of a quote that opens where it must close or a quote that never closes. 9 defects are on the official pages too. 1 defect is in the dataset only (NN 54/1995: "i" stands where the opening quote must be).
- The base act in the dataset: the heading of chapter III has the form of a topic heading. One repair corrects it.
- Inexact quotations: 9 instructions quote the Act in other words. One example: NN 17/2001 quotes "malodobnog radnika" where the Act has "malodobnoga zaposlenika". The operation `approx` applies them to the nearest text. The similarity is from 0.80 to 0.99.
- An instruction without a target: own Article 53 of NN 17/2001 changes a word in Article 146 paragraph 3. The official page of 1995 has no such word there. The consolidated text shows no trace of the change. The record file has a line `skip`.
- A global substitution needs a table of forms: "zaposlenik" becomes "radnik" in each case, "zaposlena žena" becomes "radnica", and the participle "zaposlen" stays.
- NN 114/2003 prints the reference "članak 200.i" in own Article 228.a (item 44 of its list of offences). It means Article 220.i of the Act. The consolidated text prints the right article, number 239.
- The corrigendum NN 54/1995 prints "točta - zatez" for Article 166 paragraph 2. I read it as "točka-zarez", a semicolon. NN 114/2003 replaces the paragraph in 2003, so the consolidated text does not show the reading.

#### The official page of the base act has corrections without a mark

- The corrigendum NN 54/1995 corrects errors of the Act of 1995. Three examples: "ugovorm" becomes "ugovorom" (Article 39 paragraph 5), "mjesca" becomes "mjeseca" (Article 116 paragraph 1), and "s glasni" becomes "suglasni" (Article 130 paragraph 2).
- The official page of NN 38/1995 does not have these wrong forms. The engine reports six records of the corrigendum with the note `ALREADY`. A seventh change (Article 145 paragraph 1) has the same form: the base text already has the correct word.
- So the page of the base act is not the print of 1995. It has corrections, or the corrigendum corrects errors of a different printing. I saw no PDF of 1995, so I cannot choose between the two.

#### The editorial pass has 27 records of structure and 219 records of words

- Structure: a new preamble and signature; the deletion of the article on entry into force (base Article 245); new numbers of the articles, of the references, and of the sections; 9 headings; 7 new articles (251 to 257) from the transitional provisions of NN 114/2003, with a new last chapter; the en dash as the label of an item; 3 paragraphs without a number.
- Words: 116 records change words of the base act. 98 records change words that an amendment wrote. 5 records come from the renumbering of the references.
- Kinds: form 49 (a sign or a space), ending 45, typo 44, style 9 ("sa" becomes "s"), reference 4, agreement 21, word 26, insert 13, delete 8. 172 of the 219 records differ in form only.
- Evidence: for 155 of the 219 records, the new words are on no other official page of the nine acts. For 28 records, the page of another act has the new words with context.
- Changes of the base act: typos (Article 21 paragraph 2 "mlada" becomes "mlađa"; Article 28 paragraph 3 "sprječava" becomes "spriječava"), endings ("-og" becomes "-oga"), punctuation, and 12 changes of words. One example is Article 243 paragraph 5: "županijskom uredu" becomes "uredu državne uprave u županiji".
- Changes of text of amendments: typos of the amending texts ("osiugranje", "sinidkatima"), case in headings ("Naknada Štete" becomes "Naknada štete"), and grammar. 19 records change "stavak" to "stavci". NN 114/2003 prints "(članak 120. stavak 3. i 4.)". The consolidated text prints "(članak 127. stavci 3. i 4.)".
- Three final periods are absent from the quotes of the instructions: Article 2 paragraph 6, Article 11 paragraph 1, and Article 227 paragraph 1.
- The editor moved an insertion. NN 114/2003 says: after the word "ugovora" add "te popis poslodavaca koje obvezuje ugovor". The literal replay puts the words after "ili promjenu kolektivnog ugovora". The consolidated text puts them after "kolektivni ugovor".

#### The official text does not have 9 changes that the amending texts demand

| Place | The amending text demands | The official text prints | Note |
| --- | --- | --- | --- |
| Article 48 paragraph 1 | reference 47 | 39 | Article 39 of 1995 has the new number 47. |
| Article 51 paragraph 1 | reference 48 | 40 | Article 40 of 1995 has the new number 48. |
| Article 66 paragraph 4 | "zaposlena žena" (NN 82/2001) | "radnica" | The editor applied the substitution of NN 17/2001 to the new text. |
| Article 127 paragraph 2 | "radnicima" (NN 17/2001) | "zaposlenicima" | The word of the base act stays. |
| Article 152 paragraph 4 | "zaposleničkim" (NN 17/2001) | "radničkim" | The word of the base act stays. |
| Article 152 paragraph 4 | "pet" for "tri" (NN 114/2003) | "tri" | The current text on zakon.hr has "pet dana". |
| Article 153 paragraph 1 item 2 | "nije izabran" (NN 54/1995) | "nisu izabrani" | The current text on zakon.hr has "nije izabran". |
| Article 248 item 33 | "rodiljnog" (NN 30/2004) | "porodnog" | The word of the base act stays. |
| Article 248 item 33 | "rodiljnoga" (NN 30/2004) | "porodnoga" | The word of the base act stays. |

#### The official consolidated text has at least 18 errors

Each error is on the official page of NN 137/2004, and not only in the dataset.

- Typos that the editor made. The correct form is on the page of the base act or of the amending act:
  - Article 2 paragraph 2 and Article 23 paragraph 6: "stavaka 1." for "stavka 1.".
  - Article 120 paragraph 4: "ispatiti" for "isplatiti".
  - Article 144 paragraph 3: "Odbredba" for "Odredba".
  - Article 147 paragraph 2: "rezultata izbor" for "rezultata izbora".
  - Article 188 paragraph 2: "na smije" for "ne smije".
  - Article 203 paragraph 1: "kolektivo" for "kolektivno".
  - Article 231 paragraph 2: "tekstsu" for "tekstu".
  - Article 174 paragraph 2: "opoziv" for "opoziva". The current text on zakon.hr has "opoziva".
  - Article 245 paragraph 4: "poslodavaca" for "poslodavca".
  - The preamble: "64/95." for "65/95.". Article 251 of the same page prints "65/95.".
- Wrong references:
  - Article 48 paragraph 1: "člankom 39. ovoga Zakona". The correct number is 47.
  - Article 51 paragraph 1: "člankom 40. ovoga Zakona". The correct number is 48.
  - Article 248 items 9 and 10: "(članak 25. stavak 4.)" and "(članak 25. stavak 6.)". Article 25 is on other matter and has four paragraphs. The correct number is 24.
- Case errors in three headings: "OpĆe odredbe o udrugama", "Radna knjiŽica", and "i duŽnosnicima".
- The literal replay is correct in each of these places. The editorial pass of words copies each error, because the consolidated text is its source.

#### Each word of the result has one origin

- NN 38/1995: 23,885 words (59.1%). NN 114/2003: 10,422 (25.8%). NN 17/2001: 3,703 (9.2%).
- The structure of the editorial pass: 2,108 words (5.2%), almost all in Articles 251 to 257. The words of the editorial pass: 234 (0.6%).
- NN 30/2004: 44 words. NN 82/2001: 14. NN 54/1995: 7. NN 142/2003: 5. Total: 40,422.

#### Two acts outside the chain touch the Labour Act and change no text of the replay

- NN 102/1998, act 1409 (Zakon o mirovinskom osiguranju), Article 192: an exception to Article 103 paragraph 1 item 4 of the Labour Act. It changes no text.
- NN 123/2003, act 1744, Article 58: Article 86 of the Labour Act stops being valid. NN 114/2003 deletes the same article.
- NN 30/2004 lists both acts in its instruction for the whole act. The preamble of the consolidated text lists neither. Article 251 of the consolidated text lists both.

#### The exact comparison found errors in my own code

- The engine counted the deletion of one article as applied, but it changed nothing. The engine now reports a record that changes nothing as an error.
- The engine made one line of each quoted new text before it read the structure. A heading glued to its text was not seen.
- A wrong stem in the inflection of NN 30/2004 gave "rodilji" 18 times.
- The parser added a part of a paragraph two times. At first I thought that the dataset had the defect. The official page was clean.
- I put a comma in three records where the instruction names no comma. The check of provenance for signs now prevents this.
- Lesson: when the replay differs from the official text, check the code before a source is blamed.

### Limits

- The amending records are not a product of the compiler alone. I wrote 50 records and corrected 19.
- The base text is the text of the official page, which has corrections without a mark.
- I read the official pages in HTML only. The site gives no PDF for the issue of 2004: the address `https://narodne-novine.nn.hr/eli/sluzbeni/2004/137/pdf` returns 404. So "the official text" means the HTML page in this section.
- One chain only: 40,422 words. The chains of 2009 and 2014 have no consolidated text in the dataset. I did not replay them.
- The editorial pass needs the consolidated text as its source. The program does not derive the editorial records from rules of language.
- The class and the kind of an editorial record come from rules on word forms. I examined each record of the classes "unapplied" and "editorial" by hand, and samples of the other classes.
- I did not measure the time of the session.

### What this means for "law as code"

1. The text of a consolidated act is a deterministic function of a base text and 621 records. The replay gives the text back exactly. So code can hold the text of a law and give the original text back.
2. The official consolidated text is not a function of the official amending acts alone. The editor added 246 changes. 155 of the 219 changes of words have no witness on any other official page. So "the text of the law" has two sources, and a system must keep them apart.
3. The consolidated text has at least 18 errors, and it lacks 9 changes that the amending texts demand. The literal replay is correct in each of these places. So a replay is also a review of a consolidated text.
4. The instructions of the amendments are regular. A compiler with about 30 phrase patterns wrote 82% of the amending records. A person wrote the rest: corrigenda, global substitutions, and instructions with more than one action.
5. The records code changes of text. They do not code the meaning of a statement. The thesis "each statement is code" needs experiment B.

### Recommendation

1. Keep three layers apart in a corpus of law as code: the base text, the amending records (source: the instruction), and the editorial records (source: the consolidated text). Keep the origin of each word.
2. Use the replay as a check of each consolidated text. It reports the errors of the editor and the changes that the editor did not apply.
3. Teach the compiler the forms that it cannot read: the corrigenda, the global substitution with a table of forms, and an instruction with more than one action. Then measure the compiler on a sample of amending acts from the dataset before more record files are written by hand.
4. Start experiment B (the topic "Otkaz") only after the user agrees. The replay gives it an exact text and the origin of each word.

### Open questions

- Does the print edition of NN 38/1995 differ from the official page? The page has the corrected forms of seven changes of the corrigendum. A PDF of 1995 can answer this.
- Which reading of "točta - zatez" in NN 54/1995 is correct? The paragraph is replaced in 2003, so the consolidated text cannot answer.
- Why does the official text not have the nine changes above? Two of them are corrected in the current text. The other seven need a reader of the law.
- Can a program derive the 27 records of structure from rules alone? They look regular: renumbering, a new chapter, and the dash.
- Can a program derive more changes of words from rules of form? 172 of the 219 records differ in form only.
- How much time does a coding agent need for such a replay? I did not measure it.
- How many instructions does the compiler read on a random sample of amending acts? I measured one chain only.

### Where the evidence of the fifth session is

- `prototypes/labour-act-replay/` (new, not committed): the modules, `replay/*.replay`, `source/*.md`, `build/replayed.txt`, `build/replay-report.txt`, `build/editorial-report.txt`.
- Commands, run in that directory:
  - `python3 replay.py` applies all the record files and writes the comparison.
  - `python3 replay.py 1995-54 1995-65 2001-17 2001-82 2003-114 2003-142 2004-30` gives the literal replay of stage 1.
  - `python3 compile.py source/nn-17-2001-act-309.amendment.md amendment OUT.replay` drafts a record file.
  - `python3 editorial.py` writes the two files of the editorial pass. Run it again after a change of the engine or of an amending record file.
  - `python3 -I attribute.py /tmp/nn-poc/replay-scratch/pages build/editorial-report.txt` writes the classes and the evidence.
- Scratch (not in the repository): `/tmp/nn-poc/replay-scratch/` holds the text of the nine official pages (`pages/`), the drafts of the compiler (`compile-again/`), and the tools (`find.py`, `ctx.py`, `why.py`, `draftcmp.py`).
- Sources: the nine ELI pages of the chain and `https://www.zakon.hr/z/307/zakon-o-radu`. The research note is `/notes/2026-12-09-law-as-code-experiment-a-replay.md`.

## 2026-12-09, fourth session: Feasibility, missing forms, and the first target

- Request of the user: a set of questions after the prototype. Is it feasible to code each statement of a law? Are Catala and Lean 4 sufficient? Which forms are missing? Is a new language necessary? Can the code give the original text back? Which small target comes first (labour law with its corrigenda and amendments)? Can a coding agent do the work in a loop, without a person?
- This session is research. I changed no model. I built no model of the Labour Act. I gave a recommendation, and the user did not agree to a plan.

### Method

1. Run `l4 render` and `l4 nlg` on the L4 model of the third session. Read the output.
2. Find the Labour Act family in the full-text dataset (`/tmp/nn-poc/fulltext/texts.parquet`). Count its acts and the articles that each amendment changes.
3. Write `prototypes/scripts/trace_constants.py`. It finds the text source of each numeric constant of the L4 model.
4. Run that script on the model and on the 306 changed models of the mutation test.
5. Open one page of the official site (the Act of 2014). Check the identifiers of 11 more acts with a request for the headers.

### Verified findings

#### The renderer of L4 works in English only

- `l4 render cijeli_zakon.l4 --format text` writes a document of 449 lines in English. The document has 14 sections. Its only Croatian words are the 13 section headings ("Članak 1." to "Članak 14."). I wrote them as names of sections in the code.
- The comment blocks with the Croatian quotations do not appear in the document.
- `l4 render cijeli_zakon.l4 --format akn --lang hr` prints `no renderings in "hr"; document labelled "en" instead`. It writes English text in Akoma Ntoso XML (`FRBRuri value="/akn/doc/eng@"`).
- `l4 nlg cijeli_zakon.l4` writes 177 lines. Each line gives a directive and its inputs, for example `` `is a car` with `TRUE` and 9 ``.
- So L4 cannot give back the Croatian text of an act. A line "Source:" in the document comes from the `@ref` line that I wrote.

#### The Labour Act family has 17 acts in the dataset, with about 1.22 million characters

The family has three chains. A new act starts each chain.

| Chain | Base act | Characters | Article headings | Corrigenda | Amendments | Consolidated text |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | NN 38/1995, act 758 | 175,584 | 244 | NN 54/1995, NN 65/1995, and NN 142/2003 (of an amendment) | NN 17/2001, NN 82/2001, NN 114/2003, NN 30/2004 | NN 137/2004, act 2415: 204,715 characters, 257 article headings |
| 2 | NN 149/2009, act 3635 | 282,652 | 301 | none | NN 61/2011, NN 73/2013 | none |
| 3 | NN 93/2014, act 1872 | 228,117 | 235 | none | NN 127/2017, NN 98/2019, NN 151/2022 | none |

- The base act of 1995 has the title "Odluka o donošenju Zakona o radu". Its title does not start with "Zakon o radu". A search by title alone does not find it.
- The 17th act is a decision of the Constitutional Court, NN 46/2023, act 788. It decides not to give an authentic interpretation of Article 77 (1) of the Labour Act.
- The identifiers of all 12 acts that I checked resolve on the official site (HTTP 302).

#### The amendments use a small set of operations, but the address has many forms

Operations that I read in the texts:

- "mijenja se i glasi": an article, a paragraph, or an item gets a new text.
- "dodaje se": a new article, a paragraph, or an item is added after a unit.
- "briše se": a unit is deleted.
- "riječi: »…« zamjenjuju se riječima: »…«": words are replaced by words.
- "Naslov iznad članka 21. mijenja se i glasi": the heading above an article is changed.
- "Dosadašnji stavci 4., 5. i 6. postaju stavci 3., 4. i 5." (NN 127/2017): the paragraphs are renumbered.

Forms of the address that I read:

- "U članku 41. stavak 5. mijenja se i glasi:" (NN 127/2017)
- "Članak 151. mijenja se i glasi:" (NN 127/2017)
- "U Zakonu o radu (…) u članku 14. stavku 6. riječi: …" (NN 98/2019)
- "U članku 88. stavci 1. i 2. mijenjaju se i glase:" (NN 151/2022)
- "U članku 150. stavku 3. na kraju točke 10. briše se točka i dodaje se točka 11. koja glasi:" (NN 151/2022)
- "U članku 122. iza stavka 7. dodaje se stavak 8. koji glasi:" (NN 151/2022)

A corrigendum has the same shape with smaller units. Examples from NN 54/1995: `U članku 39. stavku 2. umjesto riječi "dvadešet četiri" treba stajati riječ: "dvadesetčetri"` and `U članku 56. stavku 2. iza riječi: "osim" treba brisati zarez`.

Examples of a changed rule:

- NN 151/2022 adds paragraph 8 to Article 122. A worker who is 65 years old and has 15 years of pension service does not get a notice period under paragraph 1.
- NN 151/2022 changes Article 126 in full. The new text gives no severance pay to a worker who has 65 years and 15 years of pension service.
- So a model of the Act of 2014 alone gives a wrong answer today.

How I counted the target articles:

- I wrote five versions of a script. The first four gave wrong counts. The causes:
  - The title of the base act of 1995 starts with "Odluka".
  - Several acts share one (year, issue). A selection needs the act number too.
  - The nominative is "članak" and the dative is "članku". The instruction also uses the lowercase "u članku".
  - A quoted text opens with "»" and closes with "«". The same text also has a quote in a quote.
  - New text cites other articles ("iz članka 34. stavka 1. ovoga Zakona").
- The fifth version (`/tmp/nn-poc/l4-scratch/labour_targets5.py`) uses a strict rule. An address is "u članku N." or "članak N." followed by a unit or an operation word. Its count is a lower bound. I did not count the articles by hand.

| Amendment | Characters | Target articles (lower bound) | Insertion after article |
| --- | --- | --- | --- |
| NN 17/2001, act 309 | 35,643 | 41 | 7, 12, 83, 158, 182, 242 |
| NN 82/2001, act 1405 | 3,650 | 2 | none |
| NN 114/2003, act 1574 | 69,506 | 47 | 2, 12, 22, 187, 220, 228 |
| NN 30/2004, act 825 | 4,444 | 2 | none |
| NN 61/2011, act 1353 | 10,044 | 6 | none |
| NN 73/2013, act 1455 | 29,667 | 21 | 180, 189, 291 |
| NN 127/2017, act 2877 | 8,634 | 5 | none |
| NN 98/2019, act 1940 | 3,377 | 10 | none |
| NN 151/2022, act 2343 | 149,911 | 53 | 17, 18, 19, 60, 68, 87, 90 |

- The corrigendum NN 54/1995 has 19 instructions. Each one is in a different article. The corrigendum NN 65/1995 has 1 instruction, in Article 181. My script finds no address in NN 142/2003.
- So the three amendments of the Act of 2014 touch at least 61 of its 235 articles. The four amendments of the Act of 1995 touch at least 89 articles. The base act of 1995 has 244 article headings.
- The consolidated text NN 137/2004 says that it covers the corrigenda NN 54/1995 and NN 64/1995. The dataset has the second corrigendum as NN 65/1995. I do not know which is correct.

#### Modal words are frequent in the Act of 2014

- The counts are approximate. They come from a search for a text in each of 1,719 paragraphs.
- A duty is in 295 paragraphs. A power or a permission is in 325. A prohibition is in 70. A deadline is in 113.
- A word of judgment ("opravdan", "u skladu s", "smatra") is in 183 paragraphs. A delegation to a rulebook, a regulation, or a collective agreement is in 138. A fine is in 15. "Povoljniji" (more favorable) is in 17. Writing is in 74.
- Article 9 (3) of the Act of 2014: if a contract, a rulebook, an agreement, a collective agreement, or a law regulates a right in different ways, the right most favorable to the worker applies. The Article makes an exception when a law says otherwise.

#### A script can trace each constant of the model to a text

- `trace_constants.py` reads each numeric constant of the model. It looks for the number as text in the statement of its block, then in another part of the Act, then in an act that the block cites with `@ref`, then in the issues given on the command line. The exit code is 1 when the constant is in none of them.
- The L4 model has 67 distinct constants. 38 are in the statement of their block. 11 are in another part of the Act. 16 are in the two amending acts of 2000 that the model cites.
- 2 constants are in none: `18_000` and `48_000` in the block `art6.p3.i2`. They come from the corrigendum NN 44/2003. The block names that corrigendum in a comment only.
- With `2003/44` on the command line, all 67 constants have a source, and the exit code is 0.
- On the 306 changed models of the mutation test, the check reports 162 changes. In these, the new number is in no text.
- With a stricter rule, the check reports 204 changes and does not report 102. The stricter rule is: the number must be in the statement of the block or in an act that the block cites. The changes that it does not report are small numbers and rates that also appear in other tables. Examples: `15%` changed to `16%`, and `15` changed to `16`.
- For comparison, `l4 check` sees 0 of the 306 changes. The test cases and the grid see 304. 2 changes are equivalent.
- The check needs no test case. It runs in 5 seconds on 306 models. It does not replace the test cases and the grid.

#### What is not shown

- I wrote the models and the expected values. No independent reader compared the code with the Act. The rate of reading errors is unknown.
- No model of an amendment or of a corrigendum exists. The operations above come from a reading of the texts.
- The local SQLite snapshot is not on this machine. `uv run nn-ingest status` shows 0 acts. So the counts come from the full-text dataset.

### Recommendation

1. Make the typed record the source. A record has a closed set of kinds and modalities. It has a source span for each field. It has a field for each interpretive choice.
2. Write compilers from the record to Catala and to L4 for the parts that compute. Do not design a new language. Use Lean 4 last, for the operations on records.
3. Make the Labour Act family the first target, in two experiments:
   - Experiment A (replay): apply the two corrigenda and the four amendments to the Act of 1995. Compare the result with the official consolidated text NN 137/2004. The check is exact. It does not depend on the writer.
   - Experiment B (reading): code the topic "Otkaz" (Articles 114 to 126 of the Act of 2014, about 10,850 characters), with the changes of NN 151/2022. An independent reader compares a rendering with the Croatian text.
4. Use a loop with a score for these measures: coverage of the statements, valid records, test cases, the grid, the constants check, and the replay. Keep the test cases and their expected values fixed. Keep one check independent of the writer.

### Open questions

- How many addresses does the strict rule miss? Only a count by hand or the replay of experiment A can tell.
- Is the second corrigendum of the Act of 1995 NN 64/1995 or NN 65/1995?
- Does a consolidated text of the Act of 2014 exist on the official site? The dataset has none.
- How much time does a coding agent need for experiment A? I did not measure it.
- Which forms does a record need for the Labour Act? Candidates from the reading: a period that stops and starts (Article 121), a floor that no source may cross and a limit that four sources may change (Article 126), a rule "the right most favorable to the worker applies" (Article 9 (3)), and a power with its limits (Article 151).

### Where the evidence of the fourth session is

- `prototypes/scripts/trace_constants.py` (new). Run it from the root of the repository: `P=prototypes/special-tax-nn-136-2002; uv run python3 -I prototypes/scripts/trace_constants.py $P/whole-act/cijeli_zakon.l4 $P/statements/nn-136-2002.statements.json $P/statements/source/nn-136-2002-act-2196.raw.md /tmp/nn-poc/fulltext/texts.parquet 2003/44`
- Rendered documents: `/tmp/nn-poc/l4-scratch/recheck/nlg/` (`render.txt` with 449 lines, `nlg.txt` with 177 lines, `act.akn`).
- Scripts for the Labour Act family in `/tmp/nn-poc/l4-scratch/`: `labour_graph.py`, `labour_look.py`, `labour_family.py`, `labour_articles.py`, `labour_titles_of_articles.py`, `labour_targets.py` (the first rule; it undercounts), `labour_targets2.py` to `labour_targets4.py` (wrong counts), `labour_targets5.py` (the strict rule), `labour_ctx.py`, `labour_debug.py`, `labour_amend_article.py`, `show_act.py`.
- Outputs: `/tmp/nn-poc/l4-scratch/targets5b.txt`, `ctx.txt`, `chain-check.txt`, `amend-2019-98-head.txt`.
- Constants check on the 306 changed models: `/tmp/nn-poc/l4-scratch/prov_all.py`.
- Research note: `/notes/2026-12-09-law-as-code-feasibility-and-first-target.md`.

## 2026-12-09, third session: The whole act runs in L4

- Request of the user: "run l4". It came after my offer to download the L4 program for Linux and to run the L4 file.
- Result: the L4 file holds each of the 50 statements. It passes `l4 check`. It gives the same value as the Catala model on 113 test cases and on 635 points of a grid of inputs.
- This section corrects three statements of the second session. See "Correction of the second session".

### The program

- The project `legalese/l4-ide` publishes the release `l4-ide-build-113`, "L4 VSCode Extension & Tools (Build 113)". The page shows commit 96cbcca and the date 2026-12-03. [Release]
- The file `l4-vscode-linux-x64-1.6.113.vsix` has 41,152,828 bytes. It is a zip archive. The program is `extension/bin/linux-x64/l4` in it.
- `l4 --version` gives `1.6.113 (main, 96cbcca, 2026-12-02)`. The license of the extension is Apache-2.0.
- `l4 --help` lists 14 commands: `run`, `check`, `format`, `ast`, `batch`, `trace`, `state-graph`, `render`, `deploy`, `redeploy`, `undeploy`, `deployments`, `install`, and `nlg`. There is no command for a proof. The command `batch` evaluates a function on many input rows. The command `nlg` writes a module as prose.
- In the third session I used `--version`, `--help`, `check`, and `run`. The fourth session also used `render` and `nlg`. The commands `deploy`, `redeploy`, `undeploy`, `deployments`, and `install` concern a cloud service, Legalese Cloud. I did not run them.
- The release also has a decision service (`jl4-service-linux-x64`), a module of WebAssembly (`jl4-core.wasm`), and a file for a coding agent (`writing-l4-rules.skill`). I read the file for the agent as a reference. I did not run the service, and I did not install the file.
- The program is in `/tmp/nn-poc/l4-dl/`. It is not on the `PATH`. The scripts take its path from the environment variable `L4_BIN`.
- The release page gives no checksum for the `.vsix` file. I ran the program without a check of its file.

### Method, in five steps

1. Download the program. Run `l4 check` on the L4 file of the second session.
2. Complete that file. Each statement gets a block of comments with its id and its quotation, and code after the block.
3. Put the test cases of the Catala model in the L4 file. Add the expected values to `check_log.py`, in its mode `--l4`.
4. Write a grid of inputs for the two models (`sweep_gen.py`). Compare the values.
5. Change each numeric constant of the L4 model by one unit. Tell which check sees the change.

### What the first L4 file was

- The second session says that `whole-act/cijeli_zakon.l4` "holds the same statements in L4". That was wrong. The file had 244 lines and 23 definitions. It held a selection of the statements. It had the id of no statement and 4 directives of a test.
- `l4 check` on that file reports 7 errors of the parser, `parse/unexpected-GIVEN`. So the file did not pass the check of the program. I wrote it from the reference without the program.
- The file of this session has 86 definitions and all 50 statements.

### Results

1. `l4 check` reports no diagnostic for the 6 L4 files.
2. `l4 run cijeli_zakon.l4` has exit code 0. It has 177 evaluations. The 111 test cases of the Catala model give the expected value.
3. `l4 run uredba_ministra.l4` has exit code 0. Its 2 test cases of the Catala model give the expected value. `l4 run sam_zakon.l4` has exit code 1, as expected.
4. The L4 files have 72 results with no counterpart in the Catala model: 12 values, 9 results of a refusal, 29 traces of rules, 3 errors that the Act alone must give, and 19 evaluations of the facts of L4. All 72 give the expected value.
5. The grid has 635 points. Catala and L4 give the same value on each one.
6. `verify_quotes.py --coverage` confirms that the L4 file holds the 50 statements. Each statement has its id and its quotation in a block of comments, and code follows the block. All 50 quotations are in the source.
7. The Catala model has 2 more test cases than in the second session: `TestIncrease.used_large_car_of_a_mission` and `TestVesselTax.thirteen_m_cabin`. It now has 111 test cases in 24 test scopes. The proofs pass on 43 scopes.
8. A second run of `run-l4.sh` gives the same log. The run takes about 6 seconds.

### What L4 1.6.113 does and Catala 1.3.2 does not do

Each item has a result in `logs/l4-whole-act.log`.

- A rule names a party and a modality. A duty is `PARTY Buyer MUST `report tax liability``. A permission is `MAY`. A prohibition is `MUST NOT`.
- A deadline is `WITHIN 15`. The duty is open through day 15. The breach comes on day 16.
- A consequence of a breach is a second rule in `LEST ( … )`. When the producer does not pay, the rule of the fine starts.
- A refusal has a reason: `REFUSE "…"`. The directive `#ASSERT REFUSED … BECAUSE "…"` tests the reason.
- An assumed value is `ASSUME`. The Act holds the regulation of the minister as an assumed value.
- There are types for text: `GIVETH A STRING`, `GIVETH A LIST OF STRING`, and `GIVETH A DATE`. So the preamble is a constant of a type for text. Catala 1.3.2 has no type for text.
- A citation is `@ref NN 136/2002, Art. 9 (1)`.
- A trace of events is `#TRACE rule AT Day (Date …) WITH PARTY … DOES … AT Day (Date …)`. The result is `FULFILLED`, `DEONTIC BREACHED: BREACH BY … BECAUSE "…"`, or the rule that stays open.

### What Catala 1.3.2 does and L4 1.6.113 does not do

- Default logic with labels and exceptions. Catala reports a conflict when two exceptions apply together. In an L4 `BRANCH`, the first branch that holds gives the value, and L4 reports nothing. The grid found a defect in the Catala model for this difference. See "The defect that the grid found".
- A proof that each input has a value. L4 1.6.113 has no command for a proof.
- A file that adds a rule to a scope of another file. In L4, a file that imports the Act cannot add a rule to a function of the Act. It also cannot give a value to an assumed name of the Act. So the rules that need the regulation take it as an input. `uredba_ministra.l4` passes its regulation to them.
- A type for money with a rounding. The L4 model uses `NUMBER` and does not round. L4 has a library `currency`. I did not read it.
- An error for a date that does not exist. Catala reports it and stops. L4 1.6.113 accepts the date and changes it to another date.

### Traps of L4 1.6.113

`whole-act/l4-facts.l4` holds the evidence for `NOT`, for the numbers, and for the dates. `run-l4.sh` runs that file.

- `NOT` applies to the whole expression to its right, to the end of the chain. `NOT 5 AT MOST 8 AND FALSE` gives `TRUE`. `NOT (5 AT MOST 8) AND FALSE` also gives `TRUE`. `(NOT 5 AT MOST 8) AND FALSE` gives `FALSE`. This gave 4 wrong values in my first run. The model now uses parentheses around `NOT` and its operand, or a `BRANCH`.
- The numbers of L4 are exact fractions. `0.1 PLUS 0.2` gives `0.3`. `1 / 3 EQUALS 0.3333333333333333` gives `FALSE`. The product of two numbers of 20 digits is exact. The log shows a number with at most 17 significant digits. So a test must not compare the digits of a fraction.
- A date that does not exist is not an error. `l4 check` reports nothing, and L4 changes the date. `Date 29 2 2001` gives `DATE OF 1, 3, 2001`. `Date 31 4 2001` gives 1 May 2001. `Date 0 1 2001` gives 31 December 2000. `Date 1 0 2001` reads as 1 January 2001. Catala reports such a date as an error: "There is an error in this date, it does not correspond to a correct calendar day." The mutation test found this trap. See "The mutation test".
- In a trace of a rule with a consequence, the first event after the deadline does not count for the consequence. The same event counts when the trace waits first. So the traces of `uredba_ministra.l4` wait (`WAITUNTIL`) before the event that pays the fine.
- An assumed value that a function needs gives the error `eval/non-exhaustive-patterns`. The message is "The value `the regulation on the prescribed way` reached a CONSIDER that has no branch for it." The message advises a `WHEN` branch. That advice does not fit an assumed value. The exit code is 1.
- A `#EVAL` that refuses gives the Warning `eval/refused`, and the exit code is 0. A log with a refusal passes unless a script compares the values.
- `WAITUNTIL (Day (Date …))` needs both parentheses.
- The lint `lint/and-or-same-indentation` gives a Warning when `AND` and `OR` are at the same indentation level in one expression. The message asks for indentation to show the precedence.

### The defect that the grid found in the Catala model

- Scope `RoadVehicleTax`. Art. 6 (2) increases the tax by 50% for a vehicle that is not new. The increase is 100% when the engine is large. Art. 7 (1) exempts a vehicle of a mission from the tax.
- In the first form, the exemption was an exception to the table amount only. For a used vehicle of a mission, two exceptions gave a value for `tax`: the increase and the exemption. Catala stopped with "conflict between multiple valid consequences for assigning the same variable". No shared test case had this input.
- L4 gave an answer for the same input with no remark. The exemption was the first branch of the `BRANCH` in the L4 model. The order that I wrote decided the result.
- The correction: an internal variable `tax_with_increase` holds the amount with the increase. The exemption is the one exception to it. A rule of Catala 1.3.2 can be an exception to one label only, so the exemption needs that variable.
- The test case `TestIncrease.used_large_car_of_a_mission` is in the two models now. Art. 7 (1) gives 0,00 kuna for it.
- The grid also found a row with no test case: a vessel of 12 to 15 m with a cabin. The corrigendum NN 44/2003 gives 60.000,00 kuna. The case `thirteen_m_cabin` is in the two models now.

### The grid of inputs

- `sweep_gen.py` writes the same input for the two models: `sweep.catala_en` and `sweep.l4`. The grid has each row and each limit of the four tables. It has the day before, the day of, and the day after each limit of a date. It has the combinations of the facts that the functions read.
- `sweep_compare.py` compares the values. L4 does not round, and Catala rounds money to a lipa. So the script rounds the value of L4 to two decimals.
- Result: 635 of 635 points give the same value. SweepCars 187, SweepVessels 200, SweepAircraft 8, SweepVehicles 48, SweepUsed 120, and SweepNew 72.
- The displacement is an `integer` in the Catala model. So the grid has no fractional displacement. The L4 model uses `NUMBER` for each number.

### The mutation test

- A mutation test changes one constant of the model. It then looks for a check that reports the change. The script is `whole-act/mutate.py`.
- The L4 model has 153 numeric constants in its code. The count has no test case, no `@ref` line, and no text.
- The script changes each constant by one unit, up and then down. A unit is 1, 0.01 for a decimal, or one percentage point. So the test has 306 changes. For each change, the script runs `run-l4.sh` and the grid.
- Results of the 306 changes:
  - `l4 check` reports no diagnostic for any change. The check tests types and names. It does not test values.
  - A test case or a trace sees 150 changes. The shared test cases see 133 of them. The results that only L4 has see 17 of them.
  - Only the grid sees 154 changes. They are amounts and limits of rows where no test case has its input. One example is the limit of 200.000,00 kuna in the table of December 2000.
  - No check sees 2 changes: the month of a date limit from 1 to 0. L4 reads month 0 as January, so the change gives the same date. This is the trap of the invalid date. It is not a hole in the tests.
- Of the 153 constants, 71 give a different result in a test in the two directions. The other 82 need the grid for at least one direction.
- The first run of the test had one direction only. It found 11 changes with no check. My script had two defects. It did not count the results that only L4 has. It did not run the file with the regulation. After the correction, the traces of the report and of the buyer see the change of their deadline. For the other changes, I added tests:
  - 6 traces of the duty of the producer: the payment on the last day, the payment one day late, and a fine at each limit of the range and one kuna outside it.
  - 5 assertions of a refusal: a date before the first table, and a base of 0 in the three car tables and in the table of the aircraft.
  - 16 points of the grid at the limits of the dates.
- A small run before that found a row with no test case: a vessel of 12 to 15 m with a cabin. See "The defect that the grid found".
- Lesson: the test cases of the second session see about half of the constants. The grid sees the rest. A test of a law in code needs both: cases with a value from the Act, and a grid on each limit.
- The full run took 15 minutes with three processes in parallel. The results of that run are in `/tmp/nn-poc/l4-scratch/mut-final.json`, not in the repository.

### Correction of the second session

- "`whole-act/cijeli_zakon.l4` holds the same statements in L4. The file is written from the reference and was not run." The first sentence was wrong. The file held a selection of the statements, and it had 7 errors of the parser. The third session wrote the file again and ran it.
- "Only Catala ran." This was true on that date. L4 1.6.113 runs now.
- The table "Comparison with the other tools" says for L4: "No form found. A power is a `MAY` rule". The L4 model of the third session has that rule, and a function `regulation is within the power`. It refuses a regulation with another maker or another subject. But I wrote the link between the two. No form of L4 makes the link. So point 4 of "What the comparison shows" is still true.
- "L4 did not run. The L4 project publishes a program for Linux, and I did not download it." This was true on that date.
- The second session counts 109 test cases. The count is 111 now.

### Limits of this session

- I wrote the two models and the expected values. No lawyer reviewed them. The grid shows that two models agree. It does not show that they agree with the Act. The test cases show that for their inputs.
- The two models are not independent. I wrote the L4 model after the Catala model, from the same reading of the Act.
- The result holds for one act with 50 statements and for L4 1.6.113. A later build can change a trap.
- In the third session I did not test the commands `format`, `trace`, `state-graph`, `render`, `batch`, and `nlg`. The fourth session tested `render` and `nlg`; see "The renderer of L4 works in English only" in that section. I did not test `format`, `trace`, `state-graph`, and `batch`. I did not read the libraries of L4.
- In an L4 `BRANCH`, the order of the branches decides. I saw no report of a conflict in this build. I did not read whether L4 has a form for that.
- The mutation test changes one constant at a time. It does not change an operator, a name, or the order of two branches. I did not run it on the Catala model.

### Open questions

- Does the result hold for an act with reasons, with long lists of persons, or for an amendment law?
- Can a test or a proof in L4 show that two branches of a `BRANCH` hold together?
- Which form can hold the link between a power and the rules that it authorizes, so that a compiler can check the limits of the power?
- How many functions does an LLM (large language model) write correctly on a new act, with no correction by a person?
- Does a soft hyphen in a word change a relation kind in `src/nn_ingest/analysis/preamble_citations.py`?

### Sources of the third session

Read on 2026-12-09:

- L4, release `l4-ide-build-113`: https://github.com/legalese/l4-ide/releases/tag/l4-ide-build-113
- L4, repository: https://github.com/legalese/l4-ide
- L4, file `writing-l4-rules.skill` in that release.
- The pages of the L4 reference that the second session lists.
- Corrigendum NN 44/2003, act 573, read in the full-text dataset: https://narodne-novine.nn.hr/eli/sluzbeni/2003/44/573

### Where the evidence of the third session is

All paths are in `prototypes/special-tax-nn-136-2002/`.

| Topic | Path |
| --- | --- |
| The whole act in L4, with its test cases | `whole-act/cijeli_zakon.l4` |
| Two other laws as stubs for L4 | `whole-act/GeneralTaxActStub.l4`, `whole-act/CustomsActStub.l4` |
| A file that stands for a regulation, with the traces of the rules | `whole-act/uredba_ministra.l4` |
| The Act alone: the error for the assumed regulation | `whole-act/sam_zakon.l4` |
| The facts of L4 that the model depends on | `whole-act/l4-facts.l4` |
| Script and log of the L4 test | `whole-act/run-l4.sh`, `logs/l4-whole-act.log` |
| The grid of inputs and its log | `whole-act/sweep_gen.py`, `whole-act/sweep_compare.py`, `whole-act/run-sweep.sh`, `logs/sweep.log` |
| Script that turns the output of L4 into lines for the log | `whole-act/l4_report.py` |
| Script that compares the logs with the expected values | `whole-act/check_log.py` (`--l4` for the log of L4) |
| The mutation test of the L4 model | `whole-act/mutate.py` |

How to run the test of L4, from the root of the repository:

1. Set `L4_BIN` to the path of the program: `export L4_BIN=/path/to/l4`.
2. Run `bash prototypes/special-tax-nn-136-2002/whole-act/run-l4.sh > prototypes/special-tax-nn-136-2002/logs/l4-whole-act.log`.
3. Run `python3 -I prototypes/special-tax-nn-136-2002/whole-act/check_log.py --l4 prototypes/special-tax-nn-136-2002/logs/l4-whole-act.log`.
4. For the grid, activate the environment of Catala first. Then run `bash prototypes/special-tax-nn-136-2002/whole-act/run-sweep.sh > prototypes/special-tax-nn-136-2002/logs/sweep.log`.
5. For the coverage, add `prototypes/special-tax-nn-136-2002/whole-act/cijeli_zakon.l4` at the end of the command of `verify_quotes.py --coverage`.
6. For the mutation test, run `python3 -I prototypes/special-tax-nn-136-2002/whole-act/mutate.py NEW_DIRECTORY --all`. `NEW_DIRECTORY` must not exist. Give a list of numbers instead of `--all` to run a part.

- `check_log.py --l4` needs no package. It stops with exit code 1 when a value differs from the expected value or when the log has a result with no expected value.
- `run.sh` of the Catala test needs the file `catala` on the `PATH`. The step 3 above works from any directory.

## 2026-12-08 and 2026-12-09, second session: The whole act as code, and the tools that exist

- Questions of the user, in my words:
  - Can we codify the whole text, and not only the numbers?
  - Is there a gap, so that no programming language can hold a law?
- Method, in four steps:
  1. Write the provisions that the first model left out as functions in Catala 1.3.2.
  2. Count the statements that the two Catala files hold. Write a function for each statement that has none.
  3. List each statement that has no form in the language.
  4. Compare the result with L4, LegalRuleML, Akoma Ntoso, OpenFisca, and Blawx. Read the primary source of each tool.
- Only Catala ran. The other tools were read in their documentation and in their schemas on 2026-12-08 and 2026-12-09. L4 1.6.113 ran in the third session.
- Two scripts check the result:
  - `prototypes/scripts/verify_quotes.py` checks the text. Each paragraph that a Catala file quotes is in the Act. Each statement of the Act is in a quoted paragraph. Or a quoted paragraph is in the lines of the statement. The second check is the option `--coverage`.
  - `whole-act/check_log.py` checks the values. The test scopes only print their values. The script compares the log with the expected values. The expected values come from the Act. The script reports each of five changes that I made in copies of the log.
- The script does not read the Catala models. So a wrong constant in a model does not pass. One limit stays: I wrote the models and the expected values. No lawyer reviewed them.
- A second run of `whole-act/run.sh` on 2026-12-09 gave the same log. The run takes 6.5 seconds.
- This section corrects conclusion 5 of the first session and the third limit of the third level. See "Correction" below.

### Results

1. The two Catala files hold each of the 50 statements of the test act. `verify_quotes.py --coverage` confirms this by an exact match. 45 statements are functions. 3 statements are constants. 2 statements describe an input. See "Coverage of the 50 statements".
2. The interpreter gives the expected value on 109 test cases in 24 test scopes. `check_log.py` confirms this. The main model has 46 cases in 9 scopes. The whole-act file has 63 cases in 15 scopes. With a file that stands for a regulation, 3 more cases give the expected value. The third session added 2 cases to the main model. The count is 111 of 111.
3. The statements differ in the origin of their inputs. They do not differ in "computable" or "not computable":
   - The Act gives the value: the tables, the rates, and the deadlines.
   - The case gives the value: the dates, the seats, and the price.
   - A person or another law gives the value. Examples are the finding that a value is not realistic, a reciprocity, and the content of a regulation. For these inputs, the Act gives no function. The program needs the value as an input.
4. The first session called 8 statements "not evaluable". 5 of them are functions now: `Collects` (2 statements), `Supervises` (2 statements), and `MayAdoptRegulation`. The other 3 are the constants.
5. The first model already held three of the four example records of the article as functions: `MissionExemption`, `UsedVehicleTax`, and `UsedTradeDeadlines`.

### Correction of the first session

- Conclusion 5 said "Only 13 of the 50 records give a value that a program can compute". That count used one meaning of "compute": each input has a value from this Act. With the inputs of the case and of a person, each statement is a function. The whole act is one program, and part of its inputs come from people.
- The third limit of the third level said that code can hold a power but cannot perform it. That is also too narrow. The power of Art. 5 (3) is the function `BaseByEstimate`. The actor is an input. The function uses the estimate only in one case. The actor is the Tax Administration, and the authority found the value not realistic.
- The first draft of this section said that each of the 50 statements is a function. A count by hand showed that the two files held 32 statements as functions. I then wrote the functions for 13 more statements. They are the scope of the Act, the definitions, the taxpayers, and the refund. They are also the day of the liability for a production and the payment deadline of a producer. The counts in "Results" come from the script.
- The checker found 2 errors in the preamble that I typed from memory: "Hrvatskog sabora" and "»Narodnim novinama«". I did not see them by eye. This is a second lesson of the session. A check of the text against the source is necessary, even for a quotation.
- The same lesson holds for values. At first I compared the printed values with the expected values by eye. `check_log.py` does this now.

### Coverage of the 50 statements

| Form | Count | Statements | Where |
| --- | --- | --- | --- |
| Function | 45 | See the table below | A scope in one of the two Catala files |
| Constant | 3 | The preamble (2 statements), Art. 2 | `SourcesOfTheText`, `MakerOfTheText`, `RevenueOfTheTaxes` |
| Meaning or source of an input | 2 | Art. 3 (1) item 2, sentence 2; Art. 5 (2), sentence 2 | No scope. The first sentence says what `ever_registered` means. The second sentence says where the value of `declared_market_value` comes from |

| Statements | Scope that holds them |
| --- | --- |
| Art. 1 (1), Art. 3 (1) | `TaxedOnImportOrProduction` |
| Art. 1 (2) and (3), Art. 3 (2) | `TaxedOnUsedTrade`, `UsedVehicleTax` |
| Art. 3 (1), items 1, 3, 4, and 5 | `IsCar`, `IsMotorcycle`, `IsVessel`, `IsAircraft` |
| Art. 3 (1), item 2 | `NewVehicle` |
| Art. 4 (1) and (2) | `Taxpayers` |
| Art. 5 (1) and (2) | `RoadTaxBase`, `VesselTax`, `AircraftTax`, `UsedVehicleTax` |
| Art. 5 (3) | `BaseByEstimate` |
| Art. 6 (1) to (4) | `CarTaxAtDate`, `RoadVehicleTax`, `VesselTax`, `AircraftTax`, `UsedVehicleTax` |
| Art. 7 (1), (2), and (3) | `MissionExemption`, `UsedVehicleTax`, `RefundRight` |
| Art. 8 (1), (2), and (3) | `ProductionLiabilityDate`, `UsedTradeDeadlines`, `MustReport` |
| Art. 9 (1) to (4) | `Collects`, `MayCollect`, `ProductionDeadlines`, `UsedTradeDeadlines`, `MayRegister` |
| Art. 10 (1) and (2) | `Supervises` |
| Art. 11 (1) and (2) | `ApplicableLaw`, `AnswerDeadline` |
| Art. 12 | `MayAdoptRegulation` |
| Art. 13 (1) and (2) | `ProducerOffence`, `ProducerFine`, `UsedTradeOffence`, `UsedTradeFineInRange` |
| Art. 14 | `InForce` |

- The command needs the path of `texts.parquet`:
  `uv run python3 -I prototypes/scripts/verify_quotes.py --coverage prototypes/special-tax-nn-136-2002/statements/nn-136-2002.statements.json prototypes/special-tax-nn-136-2002/statements/source/nn-136-2002-act-2196.raw.md TEXTS.parquet prototypes/special-tax-nn-136-2002/catala/zakon_posebni_porezi.catala_en prototypes/special-tax-nn-136-2002/whole-act/cijeli_zakon.catala_en`
- The script reports `text` when the statement is in a quoted paragraph. It reports `lines` when a quoted paragraph is in the lines of the statement.
- A definition is a function with a finding as an input. `IsCar` takes "namijenjeno prvenstveno za prijevoz putnika" as an input of type boolean. The Act gives no test for the purpose of a vehicle.
- A statement of scope is a function of the facts of the case. `TaxedOnImportOrProduction` returns true for an import, with or without a sale. That is one reading of "se uvoze ili proizvode i prodaju". Art. 8 (1) supports it.
- Art. 13 (2) gives a fine from 500,00 kuna to 20% of the base. When the base is small, the range is empty. `UsedTradeFineInRange` shows this: a fine of 500,00 kuna on a base of 1,000,00 kuna is not in the range. The Act does not say which amount applies then.

### Statements with no form in Catala 1.3.2

Each line has evidence in `logs/catala-whole-act.log`.

- The actor. A duty is an output of type boolean, and the name of the output says "must": `MustReport.must`. The types do not show that a scope binds a party.
- The modality. The language has `definition`, `rule`, `label`, `exception`, `assertion`, and the output type `condition`. It has no obligation, permission, or prohibition.
- The authority that gives an input. `UsedVehicleTax` accepts an estimate from any actor. `BaseByEstimate` adds the actor by convention only.
- The authorization to add rules. Art. 12 lets the minister adopt regulations. Any file that includes the Act can add a rule to a scope of the Act. `uredba_ministra.catala_en` adds a rule and does not refer to `MayAdoptRegulation`.
- A sentence without an actor. Art. 9 (4) says that registration cannot be done, and it names no office. `MayRegister` has no party.
- The status "in force". The language has no attribute for it. `InForce` compares two dates, and the entry date is an input.
- A reference to another law. `Include:` needs the other law as a Catala file. `drugi_zakoni_stub.catala_en` holds two stubs with placeholder values.
- A fine with a range. The range is two outputs, and the amount is an input. A court sets the amount.
- An empty range of a fine. Art. 13 (2) gives a range that is empty when the base is small. The language has no form for a defect of the Act. `UsedTradeFineInRange` returns `not fulfilled` for each amount in that case.
- Who pays. Art. 4 says who the taxpayer is. The language has no form for a status. `Taxpayers` returns two parties, by convention.
- A definition of a word. Art. 3 defines "a car" by its purpose. The language has no form for a finding. `IsCar` takes the purpose as an input of type boolean.
- Text. Catala 1.3.2 has no type for text. `MakerOfTheText` holds the basis and the maker as values of enumerations. The word `date` is a keyword, so a variable cannot have that name.

### What the test shows for a delegated detail

- Art. 13 (1) says "ne uplati na propisani način", in English "in the prescribed way". The Act does not prescribe the way, so `PrescribedWayOfPayment` has no rule.
- `catala typecheck` reports "declared but never defined; did you forget something?". The run stops with "no applicable rule to define this variable in this situation". The `proof` plugin reports "This variable might return an empty error".
- `uredba_ministra.catala_en` includes the Act and adds a rule to that scope. The typecheck then reports no warning, and the run gives a value.
- The power of Art. 5 (3) needs an estimate. The assertion `not power_applies or estimate_given` stops the run when the estimate is absent. The `proof` plugin does not check the assertion.

### New limit of the proof plugin

- The plugin does not translate a rule or an exception whose condition reads an internal variable. It prints "[Z3 encoding] ErrorOnEmpty unsupported".
- The plugin does not translate an assertion that reads an internal variable. It prints "[Z3 encoding] TDefault type not supported".
- A rule or an assertion that reads an input or an output causes no problem. A `match` on an enumeration causes no problem.
- The file `whole-act/plugin-limits/internal_variable.catala_en` has 14 small scopes, one form in each. Ten pass and four stop.
- Of the 28 scopes of the whole-act file, the plugin finds no error in 22. It stops on 5: `BaseByEstimate`, `RefundRight`, `MayAdoptRegulation`, `ProducerOffence`, and `UsedTradeOffence`. In each of the 5, a rule, an exception, or an assertion reads an internal variable. It finds the gap in `PrescribedWayOfPayment`.

### Comparison with the other tools

| Tool | Engine | Actor with a duty, a permission, or a prohibition | Power or delegation | Time | Link to another law |
| --- | --- | --- | --- | --- | --- |
| Catala 1.3.2 | Yes | No. The author uses a convention | No | Dates and durations. No status "in force" | `Include:` of a Catala file |
| L4 | Yes | Yes: `PARTY`, `MUST`, `MAY`, `SHANT`, `WITHIN`, `LEST` | No form found. A power is a `MAY` rule. In the third session, the model has also a function for the limits of the power, with a link that I wrote | A relative deadline on a line of numbers. A `DATE` type for functions | `IMPORT` of an L4 file. `@ref` cites the text |
| LegalRuleML 1.0 | No standard engine | Yes: `Obligation`, `Permission`, `Prohibition`, `Bearer` | No `Power` element. `Authority` is metadata | `TemporalCharacteristics` | `Reference` to a `LegalSource` |
| Akoma Ntoso 1.0 and 2.0 | No | No. `role` marks a text fragment | No form found | Amendments, events, force, efficacy | `documentRef` |
| OpenFisca | Yes | No. An entity is the subject of a calculation | No form found | A value for each date. A reform adds or replaces variables | A package extends another package |
| Blawx | Yes, on s(CASP) | Not found in the pages read | Not found | Dates and events | Sections of one document |
| SPINdle and Spindle-Rust | Yes, a reasoner for defeasible logic | A modality: `must`, `may`, `forbidden`. The actor is an argument of the literal | Not read | Not read | Not read |
| Lean 4 | Yes | None given. The author defines each form | Same | Same | Same |

- L4: "Regulative rules say what a party must, may or must not do, by when, and what follows if they do or do not." The same page says "Deadlines are relative. There is no absolute date". The time of an event is a `NUMBER`. The pages read have no form for a power, a delegation, or a repeal.
- L4 has `ASSUME`. The glossary says: "Declares a name with a type but no definition". That is a form for a value that a person gives. L4 also has a type `STRING` and a list type.
- The standard libraries of L4 include `legal-persons`, `jurisdiction`, and `llm`. I read the list and the page on `jurisdiction`. That page is about ISO 3166 country codes, not about a legal power.
- `whole-act/cijeli_zakon.l4` holds the same statements in L4. The file is written from the reference and was not run. No L4 program is installed here. The third session corrected this: that file held a selection of the statements and had 7 errors of the parser. The third session wrote the file again and ran it.
- LegalRuleML 1.0 is an OASIS Standard of 30 August 2021. Two definitions in the specification are:
  - "Bearer: a role in a Deontic Specification to which the Deontic Specification is primarily directed."
  - "Authority is a person or organization with the power to create, endorse, or enforce Legal Norms."
  - The word "delegat" does not occur in the specification. One paper reports an extension of a reasoner for defeasible logic, SPINdle. No engine is part of the standard.
- Akoma Ntoso 1.0 is an OASIS Standard of 29 August 2018. The committee announced version 2.0 Part 2 as a standard in October 2026. The two schema files have elements for `amendment`, `textualMod`, `force`, `efficacy`, `documentRef`, `role`, and `docAuthority`. They have no element for a modality. The word "power" occurs only in a comment on the attribute `empoweredBy` of a role.
- OpenFisca: "In this method, the reform can add or replace variables and call modify_parameters to modify the parameters of the legislation."
- Blawx: the README says "a reasoner based on SWI-Prolog and s(CASP)". It says "It is intended for educational and experimental purposes."
- Spindle-Rust, guide "Modal Operators (Deontic Logic)": "Use modal operators to describe what someone must, may, or must not do." The operators are `must`, `may`, and `forbidden`. The guide says: "An obligation does not automatically create a may conclusion." The examples are small. No statute is in the guide.
- PROLEG, a paper of 2020: "The civil code reasoning system by PROLEG has now around 2500 rules and exceptions which covers the most part of contract laws." A rule has the form h ⇐ b1, …, bn. An exception defeats a rule. That is also the form of Catala. I read the first two pages of the paper.

### What the comparison shows

1. No tool has an engine and a form for each statement.
2. Catala has the computation: default rules with exceptions, types for money and dates, and a proof plugin. L4 has the forms that Catala lacks: the actor, the modality, the deadline, and the consequence of a breach.
3. The two standards have forms for a link to the text of another law. An engine needs the other law as code.
4. One statement has no form in the pages read: the link between a power and the rules that it authorizes. Art. 12 says that the minister may adopt regulations on the application of the Act. The standards can name the authority of a document: `Authority` in LegalRuleML and `docAuthority` in Akoma Ntoso. They have no form for the limits of a power. No tool with an engine connects the statement of Art. 12 with the file of the regulation. So no compiler can check the actor and the subject of the rules in that file.

### Government programmes and research

A research task collected these sources. I read each source of the first list before I used its quotation.

Sources that I read:

- Canada, Public Sector Experimentation Team, "Rules as Code in Canada. Summary of Experiments and Lessons Learned", February 2024. The team wrote rules in OpenFisca from 2019 to 2022. The report says:
  - "it was very difficult to capture the whole meaning of a law using imperative programming languages like OpenFisca; this forced the programmers to make difficult decisions on whether to encode less than the whole rule, or to do a lot more work to capture its whole meaning."
  - "writing rules into code helped reveal gaps, loopholes, and ambiguities that may go unnoticed when reading and writing the natural language on its own."
- OECD, James Mohun and Alex Roberts, "Cracking the code: Rulemaking for humans and machines", 2020. OECD is the Organisation for Economic Co-operation and Development. The paper is Working Paper on Public Governance No. 42. RaC is Rules as Code. The paper says:
  - "there is ostensibly no single, end-to-end solution that has the desired or required functionality for RaC efforts."
  - "it is likely that a combination of tools may be required in the interim."
- PROLEG: Wachara Fungwacharakorn, Kanae Tsushima, and Ken Satoh, "On the Legal Revision in PROLEG program", 2020. The venue is the conference of the Japanese Society for Artificial Intelligence. The paper says: "The civil code reasoning system by PROLEG has now around 2500 rules and exceptions which covers the most part of contract laws."
  - I read the first two pages of the paper.
- New Zealand, Service Innovation Lab, page "Better Rules and Legislation as Code". The page says: "With ACC and MBIE we explored the entitlement clauses in the Accident Compensation Act to see where discretion is applied". It says that two sections "were encoded into Open Fisca".
- Jersey, the legislative drafting office, page "What is Rules as Code?". The page says: "a provision giving discretion (or calling for human evaluation) is just another input point like any other". It also says: "The most obvious cases of discretion are where the legislation says something like "The Minister may…"".
- L4 documentation, page "How L4 Approaches Law". The page says: "The evaluation at run-time of decision elements to binary truth values is dependent on human input."
- United Kingdom, Financial Conduct Authority (FCA), page on a TechSprint. The page says: "machine readable and machine executable regulatory reporting was proven using only a small subset of reporting rules within both the FCA and PRA handbook".
- Spindle-Rust, guide "Modal Operators (Deontic Logic)". The guide says: "Use modal operators to describe what someone must, may, or must not do."

Sources that a research task read and I did not read:

- Jersey, report R.24/2026. The task reports "a first go at an L4 version of the whole of the Charities (Jersey) Law 2014". The site answered HTTP 403 to each of my requests.
- The British Nationality Act in Prolog, 1986. The task reports that the paper is behind a login. I did not open it.
- L4, a paper of 2023 on the executable semantics. The task reports that the paper is on one model loan agreement.
- Law&Order, a paper of 2026. The task reports that the paper is on tax forms.
- A review of normative multi-agent systems. The page is behind a browser check.
- Think7, a brief of 2025. The quotation of the task was not in the HTML that I received.

What these sources show:

1. The problem of this session is known. A team of the government of Canada wrote the same problem in 2024. Our test gives one answer for one act: 45 of the 50 statements are functions in a language for law. An LLM (large language model) wrote the functions in two sessions. A script and the interpreter checked them.
2. A large statute in code exists. PROLEG holds most of Japanese contract law as about 2,500 rules and exceptions. That is a system for questions with an answer of yes or no, not a calculator.
3. Two sources agree with our test on an input from a person. Jersey calls a discretion "just another input point". L4 says that the evaluation depends on human input.
4. No source that I read shows a statute with duties, actors, powers, and amendments as code together. The paper of the OECD says that a combination of tools is the present practice.

### What was not verified

- The result holds for one act of 50 statements and for the pages read. It does not hold for the corpus or for a tool that I did not read.
- L4 did not run. The L4 project publishes a program for Linux, and I did not download it. The third session downloaded the program and ran L4 1.6.113.
- Blawx: only the README and the list of the documentation pages.
- OpenFisca: four pages of the documentation.
- Akoma Ntoso 2.0: only the schema file of Part 2. The documentation site has no Part 1 of version 2.0.
- Lexon: only the README and one grammar file of the compiler 0.3.
- SPINdle and Spindle-Rust: one guide page.
- PROLEG: the first two pages of one paper.

### Side finding: soft hyphens in the dataset

- 19,994 of the 96,855 acts contain a soft hyphen (U+00AD) inside a word. The count of soft hyphens is 349,438.
- The most frequent joined words are "temelju" (8,770), "obavlja" (6,337), and "hrvatske" (3,502). A search for the whole word does not find these acts.
- `prototypes/scripts/verify_quotes.py` now removes the soft hyphen and the whitespace after it. Before the change, the paragraph of Art. 9 (1) was not found.
- Open: `src/nn_ingest/analysis/preamble_citations.py` reads the HTML pages of NN. I did not test whether a soft hyphen in "temelju" changes the relation kind.

### Sources of the second session

- L4, regulative rules: https://legalese.com/l4/reference/regulative.md
- L4, party and modal: https://legalese.com/l4/reference/regulative/PARTY.md
- L4, deadlines and consequences: https://legalese.com/l4/reference/regulative/consequences.md
- L4, events: https://legalese.com/l4/reference/regulative/EVENT.md
- L4, syntax: https://legalese.com/l4/reference/syntax.md
- L4, repository: https://github.com/legalese/l4-ide
- LegalRuleML Core Specification Version 1.0: https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/legalruleml-core-spec-v1.0.html
- Reasoning with LegalRuleML, a paper: https://arxiv.org/html/1711.06128v2
- Akoma Ntoso 1.0, schema: https://docs.oasis-open.org/legaldocml/akn-core/v1.0/os/part2-specs/schemas/akomantoso30.xsd
- Akoma Ntoso 2.0 Part 2, schema: https://docs.oasis-open.org/legaldocml/akn-core/v2.0/os/part2-specs/schemas/akomantoso30.xsd
- Akoma Ntoso committee: https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=legaldocml
- OpenFisca, reforms: https://openfisca.org/doc/openfisca-python-api/reforms.html
- OpenFisca, parameters: https://openfisca.org/doc/coding-the-legislation/legislation_parameters.html
- Blawx repository: https://github.com/Blawx/blawx
- Catala, syntax reference: https://github.com/CatalaLang/catala/blob/master/doc/syntax/syntax_en.catala_en
- Lexon compiler: https://github.com/lexonian/lexon
- L4, types: https://legalese.com/l4/reference/types.md
- L4, IF: https://legalese.com/l4/reference/IF.md
- L4, glossary: https://legalese.com/l4/reference/GLOSSARY.md
- L4, libraries: https://legalese.com/l4/reference/libraries.md
- L4, approach to law: https://l4-documentation.readthedocs.io/en/latest/docs/returning-L4-and-law.html
- Canada, Rules as Code in Canada, 2024: https://oecd-opsi.org/wp-content/uploads/2024/04/Rules-as-Code-in-Canada.pdf
- OECD, Cracking the Code, 2020: https://oecd-opsi.org/wp-content/uploads/2022/03/rac-wp.pdf
- PROLEG, paper of 2020: https://www.jstage.jst.go.jp/article/pjsai/JSAI2020/0/JSAI2020_3G5ES104/_pdf
- New Zealand, Better Rules and Legislation as Code: https://serviceinnovationlab.github.io/projects/legislation-as-code
- Jersey, What is Rules as Code?: https://crlp-jerseyldo.github.io/about/rulesascode
- Jersey, report R.24/2026, not read: https://www.statesassembly.je/publications/assembly-reports/2026/r-24-2026
- FCA, TechSprint on machine executable reporting: https://www.fca.org.uk/techsprints/model-driven-machine-executable-regulatory-reporting
- Spindle-Rust, modal operators: https://spindle-rust.anuna.io/guides/modal

### Where the evidence of the second session is

All paths are in `prototypes/special-tax-nn-136-2002/`, except the script.

| Topic | Path |
| --- | --- |
| The whole act as code in Catala | `whole-act/cijeli_zakon.catala_en` |
| Stubs of the two other laws | `whole-act/drugi_zakoni_stub.catala_en` |
| A file that stands for a regulation | `whole-act/uredba_ministra.catala_en` |
| The same statements in L4, not run in this session | `whole-act/cijeli_zakon.l4`. The third session wrote the file again and ran it |
| Small scopes for the limit of the proof plugin | `whole-act/plugin-limits/internal_variable.catala_en` |
| Script and log of the test | `whole-act/run.sh`, `logs/catala-whole-act.log` |
| Script that compares the log with the expected values | `whole-act/check_log.py` |
| The 50 statements of the Act | `statements/nn-136-2002.statements.json` |
| Check of the quotations and of the coverage | `prototypes/scripts/verify_quotes.py` |

How to run the test of the whole act, from the root of the repository:

1. Activate the environment of Catala. See "How to run" in the section of the first prototype.
2. Run `bash prototypes/special-tax-nn-136-2002/whole-act/run.sh > prototypes/special-tax-nn-136-2002/logs/catala-whole-act.log`.
3. Run `python3 -I prototypes/special-tax-nn-136-2002/whole-act/check_log.py prototypes/special-tax-nn-136-2002/logs/catala-whole-act.log`.
4. Run the command of `verify_quotes.py --coverage` above.

- `run.sh` writes the typecheck, the test scopes, three runs of one scope, and the `proof` plugin on 43 scopes.
- `check_log.py` needs no package. It stops with exit code 1 when the log differs from the expected result. It also reports a test case or a proof that has no expected value.
- The expected values are in `check_log.py`, with the article that gives each one.

## 2026-12-08: Conclusions of the session

- Question: does it make sense to formalize the law texts of the corpus in Lean 4 or in Catala? Can each statement of a law become code?
- Method: read the project. Measure the corpus. Write one act of Narodne novine (NN) in Catala and in Lean 4. Write a typed record for each statement of the same act. Let two independent readers classify the statements again.
- The other sections of this date hold the evidence. The table "Where the evidence is" is at the end of this section.

### Conclusions

1. Catala fits the computable part of a law. Lean 4 fits a proof of one property of a model. Neither tool is the first step for `nn-ingest`. "All law texts" is not a useful target. The second session corrected the first sentence. Each statement of the test act is computable, and Catala holds it as a function with inputs. See "Correction of the first session" above.
2. A check proves that the formal model agrees with itself. It does not prove that the model agrees with the Croatian text. A person or a large language model (LLM) must read each provision.
3. The benefit for `nn-ingest` today is better links and versions, not proofs. The consolidated text of the test act has wrong amounts, and the graph does not link the corrigendum that corrects them.
4. Each statement of the test act takes the form of a typed record, with numbers or without. This holds for one act of 50 statements. Nobody has measured the corpus.
5. A record is not code that runs. A program can compute 13 of the 50 records from this Act and its corrigendum alone. The other records need an input from the case, a person, or another law. The second session wrote 45 of the 50 statements as functions. It wrote 3 as constants, and 2 describe an input. See "Coverage of the 50 statements" above.
6. The number of statements that need an interpretive choice depends on the reader: 3 to 10 of 50. The readers agree on the readings. They differ on the counting rule.
7. Formalization is a good way to read a few acts with care. It is not a pipeline for the whole corpus. About 630 acts with a law title contain a schedule of amounts. These are 331 laws, 28 consolidated texts, and 268 amendment laws. With the regulations, rulebooks, and orders, the count is 952. Both counts are rough lower bounds.

### Three levels of code

| Level | What the code holds | It works for | In the test act |
| --- | --- | --- | --- |
| Structure | Each article, paragraph, and item is an object. Each amendment is an operation on another object. | Every act | Not built. The text of each amendment names the target and the provision. |
| Meaning | Each statement is a typed rule: who must or may do what, when, under which conditions, and with which exceptions. | Most statements. One act tested. | 50 of 50 |
| Execution | A rule is a function that returns an answer. | Each statement. Some inputs come from a person or from another law. | 13 of 50 with inputs from this Act alone. 45 of 50 as functions, in the second session |

### Four limits of the third level

- A rule needs facts that only a person can determine. "Is the declared value realistic?" and "does reciprocity exist?" were inputs in the Catala model.
- An open term forces a choice. Art. 6 (2) has three readings. The code shows which cases depend on the choice. It cannot select one.
- A power needs a person to act. "The tax office sets the base by estimate" is a function with the actor as an input (`BaseByEstimate`, second session). The authority gives the estimate as an input.
- The law in force is not one immutable text. It is the sum of many texts at one date. The consolidated text of the test act is wrong, and the earlier texts show it.

Code makes interpretation explicit and testable. It does not make interpretation automatic. A page of a laboratory of the government of New Zealand gives two names. It uses "Better Rules" for this idea, and "Rules as Code" for the code. The second session verified the page. See "Government programmes and research" above. I did not verify the origin of Catala in a source. The main tradeoff is cost against coverage. The first two levels can cover the whole corpus. The third level covers a small part, and each choice in it needs a review.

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
- Of the 50 statements, 13 are computable from this Act alone. 15 need a provision of another law. 14 need a finding under an open term. 8 have nothing to compute (2 document facts, 4 competences of an authority, 1 status of Art. 2, and 1 delegation).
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
- It did not translate two scopes of the prototype, for two different causes. `RoadVehicleTax.tax` stops with "TOption type not supported". Its input is a structure with a field of type `optional`. `RoadVehicleTaxSiblingExceptions.tax` stops with "ErrorOnEmpty unsupported". One of its rules reads an internal variable. The second session found this second cause. See "New limit of the proof plugin" above. An `optional` value in a `match` of the same scope causes no problem.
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
