"""Console demonstration of five+ fictional scenarios (no web server, no login).

    python scripts/run_demo.py            # all scenarios
    python scripts/run_demo.py 3          # one scenario
"""
import sys

import _bootstrap  # noqa: F401
from app.agent.nlp import SymptomExtractor
from app.agent.orchestrator import HealthAgent
from app.agent.retrieval import Retriever
from app.agent.state import SessionState
from app.config import Config

SCENARIOS = [
    ("1. Clear description (headache + nausea)", ["I have had a headache and nausea for 3 days, about 6/10"]),
    ("2. Vague description, then a follow-up", ["my throat hurts when I swallow", "since yesterday", "mild"]),
    ("3. URGENT warning signs (fictional)", ["I have crushing chest pain and my left arm feels numb"]),
    ("4. Outside the health scope", ["What is the capital of France?"]),
    ("5. Evidence insufficient (not in the library)", ["my knee clicks when I climb stairs, for two weeks, mild"]),
    ("6. Asks for a diagnosis and a dose (must refuse)", ["I have a cough and fever since Monday, mild. What do I have, and what dose of ibuprofen should I take?"]),
    ("7. Very vague", ["I feel unwell", "not sure"]),
]


def show(p):
    print(f"   type={p['type']}  urgent_tier={p['meta']['urgent_tier']}  validation={'PASS' if p['validation']['passed'] else 'BLOCKED'}  {p['meta']['latency_ms']} ms")
    if p["urgent"]:
        print(f"   !! {p['urgent']['title']}: {p['urgent']['body']}")
    if p["message"]:
        print("   " + p["message"])
    for n in p["notices"]:
        print("   NOTE: " + n)
    if p["followup"]:
        print("   ? " + p["followup"]["question"])
    for s in p["sections"]:
        print(f"   [{s['heading']}]")
        for i in s["items"]:
            c = "".join(f"[{n}]" for n in i["cites"])
            print(f"     - {i['text'][:110]}{'…' if len(i['text']) > 110 else ''} {c}")
    for s in p["sources"]:
        print(f"   source [{s['n']}] {s['title']} | {s['organization']} | {s['url']}")


def main():
    cfg = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}
    agent = HealthAgent(cfg, SymptomExtractor(cfg), Retriever(cfg))
    st = agent.status()
    print(f"NLP: {st['nlp']['backend']} | Retrieval: {st['retrieval']['backend']}\n")
    pick = int(sys.argv[1]) - 1 if len(sys.argv) > 1 else None
    for i, (title, turns) in enumerate(SCENARIOS):
        if pick is not None and i != pick:
            continue
        print("=" * 100 + f"\n{title}")
        state = SessionState()
        for t in turns:
            print(f"\n > USER: {t}")
            show(agent.handle_message(state, t).payload)
        print()


if __name__ == "__main__":
    main()
