"""Programmatic answer extraction and verification for the Genesis task set."""
import re


def extract_answer(text):
    """Return the text after the last 'Answer:' occurrence, or None if absent."""
    matches = re.findall(r"Answer\s*:\s*(.*)", text)
    if not matches:
        return None
    return matches[-1].strip()


def normalize(ans, task):
    if ans is None:
        return None
    a = ans.strip().strip("*").strip().rstrip(".").strip()
    if task.startswith("math") or task == "code_output":
        a = a.replace(",", "")
        if "=" in a:
            a = a.rsplit("=", 1)[1]
        nums = re.findall(r"-?\d+", a)
        if nums:
            return nums[-1]
        return a.lower()
    if task == "instruction_format":
        return ", ".join(p.strip().lower() for p in a.split(",") if p.strip())
    if task == "logic_ordering":
        # Accept a sentence such as "Ava is the shortest." when it names exactly one person.
        names = re.findall(r"\b[A-Z][a-z]+\b", a)
        if len(set(names)) == 1:
            return names[0].lower()
    return a.lower()


def verify(output_text, reference, task):
    got = normalize(extract_answer(output_text), task)
    ref = normalize(reference, task)
    return {"extracted": got, "reference": ref, "correct": got is not None and got == ref,
            "has_answer_line": extract_answer(output_text) is not None}
