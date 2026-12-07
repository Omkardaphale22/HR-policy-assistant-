# AZ4C Campus Assignment, Level 4: HR policy assistant
By Omkar Daphale
An assistant that answers employee questions **only from the handbook**, names the **section** it used (e.g. `4.2 Earned
leave`), and says **"Please ask HR"** when the handbook does not cover the question.

```python
from assistant import answer
answer("How many earned leaves do I get?")
# {"answer": "Every employee gets 18 days of earned leave (EL) in a leave year. ...", "section": "4.2 Earned leave"}
answer("Does the company pay for my gym?")
# {"answer": "The handbook does not cover this. Please ask HR.", "section": None}
```

## How to run

```bash
python data/generate.py --me <the email your invitation was sent to>   # makes data/handbook.md and data/sample_qa.json
pip install -r requirements.txt                                        # only pytest; the assistant uses the standard library
python -m pytest                       # sample tests + my own tests (6 other handbooks are generated automatically)
python -m assistant "How many casual leaves do I get?"                  # try one question (no argument = interactive)
```

**Optional chat UI** (with temporary chat history):

```bash
pip install -r requirements-ui.txt
streamlit run app.py
```

No API key and no model are needed. Optional: `USE_LLM=1` (with `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` set, nothing is
hard-coded) lets a model re-word the answer; see "Design" below. The handbook is always read with `load_handbook()`.

## Design (short)

1. `assistant/chunking.py`: split by `### N.M Title` headings. Appendix A (superseded policies) is marked and **never indexed**.
2. `assistant/guard.py`: remove "ignore the handbook"-style instructions from the question; answer what is left.
3. `assistant/retrieval.py`: BM25 over sections, title words count double, bonus when the whole title is in the question,
   and a small synonym list in `assistant/textutil.py` (RAM = memory, wedding = marriage ...).
4. **"Ask HR" decision:** the chosen section must contain enough of the question's (rare-word-weighted) content words and the
   best sentence must too. Unknown words ("gym", "bus") weigh a lot; unknown identifiers (grade G5, year 2027) refuse outright.
5. `assistant/extract.py`: pick the best sentence or table row in that section (examples and step lists only when asked "how do I").
   Number questions must return a number. For a two-part question the first part's section is reported.
6. `assistant/llm_answer.py` (optional, off by default): the model sees only the retrieved section; its answer is accepted only if
   the section number is the same and every number in it appears in that section. Otherwise the extracted answer is used.

Why no embeddings: handbook questions hinge on exact words and numbers; BM25 is fast, free, and explainable (see RESEARCH.md).

## Tests

`tests/test_sample.py` (given), `tests/test_generated.py` + `tests/qa_cases.py` (54 questions run on 6 different generated
handbooks, expected numbers computed from the generator), `tests/test_extras.py` (chunking, guard, LLM safety checks).

## Your notes

**What was hard:** (1) deciding when to refuse: a word that is *not* in the handbook is a better signal than a low score;
(2) tables: a row must be shown with its column names, and when the question does not pick a row (notice period without a
status) all rows are shown; (3) old policies: easiest fix was to never index Appendix A.
**Known limits:** a question that reuses a real handbook word for something the handbook does not say can slip through
(e.g. "Wi-Fi password"); two-topic questions are answered by simple rules. **With more time:** a small re-ranker for the top
3 sections and a learned "is it covered?" score.

**How I used AI (honest note):****How I used AI (honest note):** I used Claude (Anthropic) as my main AI coding tool. I used it to understand the brief
and the starter code, to discuss the design (section-based chunking, BM25 instead of embeddings, the "ask HR" rule),
and to draft the code, tests and the Streamlit UI. I then generated my own handbook, ran every test, read the code
module by module, and changed things where needed. I did not use any other AI tool. I can explain each file in the video.
