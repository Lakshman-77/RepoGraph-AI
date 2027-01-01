"""Optional on-device prose. Only the graph engine creates source links."""
from functools import lru_cache
from pathlib import Path

MODEL = "HuggingFaceTB/SmolLM2-360M-Instruct"
REVISION = "a10cc1512eabd3dde888204e902eca88bddb4951"


@lru_cache(maxsize=1)
def load():
    from transformers import AutoModelForCausalLM, AutoTokenizer
    local = Path(".models/answer")
    if (local / "model.safetensors").is_file():
        source, options = str(local), dict(local_files_only=True)
    else:
        source, options = MODEL, dict(revision=REVISION)
    tokenizer = AutoTokenizer.from_pretrained(source, **options)
    model = AutoModelForCausalLM.from_pretrained(source, use_safetensors=True, **options)
    return tokenizer, model.eval()


def candidates(report):
    """Construct statements only from verified paths, never from model prose."""
    choices = []
    for result in report["results"]:
        chain = result["path"]
        if not chain:
            continue
        names = [edge["caller"] for edge in chain] + [chain[-1]["callee"]]
        text = f"{names[0]} calls {names[-1]}"
        if len(names) > 2:
            text += " through " + " → ".join(names[1:-1])
        else:
            text += " directly"
        choices.append(dict(text=text + ".", sources=[edge["url"] for edge in chain]))
    return choices[:8]


def summarize(query, report, ranked):
    import torch
    choices = candidates(report)
    if not choices:
        return dict(model=None, text="No call path was retrieved to summarize.",
                    sources=report["citations"][:1])
    tokenizer, model = load()
    labels = "ABCDEFGH"[:len(choices)]
    options = "\n".join(f"{label}. {choice['text']}" for label, choice in zip(labels, choices))
    target = next(row for row in ranked if row["name"] == report["target"])
    messages = [
        dict(role="system", content="Select the most relevant verified call path. Reply with one letter."),
        dict(role="user", content=f"Code\n{target['snippet'][:450]}\nQuestion: {query}\n{options}"),
    ]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=4000)
    allowed = [tokenizer.encode(label, add_special_tokens=False)[0] for label in labels]
    with torch.inference_mode():
        logits = model(**inputs, use_cache=False).logits[0, -1, allowed]
    selected = int(logits.argmax())
    return dict(model=MODEL, method="constrained_path_selection", **choices[selected])
