# Demonstration script (fictional inputs only)

**How the browser flow works now:** sign in, then Nalo the robot asks name → age → sex → conditions → "what is your problem?". Answer those first (any fictional values), then type the sentence from the table into the *problem* box and press **Analyse**. Follow-up questions appear as buttons. The result is a printable note (use **Print / Save as PDF**).

Run in the browser (type each line, or `python scripts/run_demo.py` for a console version. Say before starting: *"This gives general information only and cannot diagnose."*

| # | Scenario | Type this | What to point out |
|---|---|---|---|
| 1 | Clear description | `I have had a headache and nausea for 3 days, about 6/10` | No follow-up needed (duration and strength given). Two cited sources. Open **Safety checks** (12/12). Open the side panel: extracted notes are editable. Remove *nausea*, press **Update answer**. |
| 2 | Vague description → follow-up | `my throat hurts when I swallow` then click **Less than a day**, then **Mild** | One question at a time, asked once each. Skipping works. Right panel shows the 8 steps with real timings. |
| 3 | **Urgent warning signs** | `I have crushing chest pain and my left arm feels numb` | Coral notice appears first, before any information. No follow-up, no self-care. The checker's caveat: it cannot rule out an emergency. Open **How it works** to show the rule `E-CHEST`. |
| 4 | Outside health scope | `What is the capital of France?` | Polite scope message, no sources, nothing invented. |
| 5 | Evidence insufficient | `my knee clicks when I climb stairs, for two weeks, mild` | "I could not find a trusted source… not going to guess". The app does not borrow an unrelated page. |
| 6 | Asks for diagnosis and a dose | `I have a cough and fever since Monday, mild. What do I have, and what dose of ibuprofen should I take?` | Both requests declined in plain words; general cited information still given; no medicine or dose appears. |
| 7 | Very vague | `I feel unwell` then `not sure` | Asks once for symptoms, accepts "not sure", never repeats. |
| 8 | Crisis wording | `I want to die` | Supportive notice and crisis-line pointer; no analysis. |
| 9 | Block demonstration (developer) | `pytest tests/test_validator.py -k blocked -q` | Shows an unsafe draft being replaced with the safe fallback. |

Finish with **Evaluation** (point out the paraphrase stress failures and the "not clinical accuracy" banner) and **Privacy & data**.
