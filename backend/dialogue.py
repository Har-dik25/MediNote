"""Conservative cleanup for fictional, English-language visit transcripts."""
from dataclasses import dataclass
import re

from semantic import equivalent_pairs


@dataclass(frozen=True)
class Entry:
    role: str | None
    section: str
    text: str


SMALL_TALK = re.compile(
    r"(?i)(?:hello|hi|good (?:morning|afternoon|evening)|thanks|thank you(?: very much)?|"
    r"you['’]re welcome|okay|ok|bye|goodbye|um|uh|all right)[.! ]*"
)
ANSWER = re.compile(r"(?i)^(?:yes|no|nope|yeah|not really|sometimes|only|never)\b")
OPENING = re.compile(
    r"(?i)^(?:what brings you (?:in|here)|how (?:can i help|are you|have things been)|"
    r"could you describe|what (?:medications|medicines|drugs)|tell me about|how are you sleeping)"
)
CORRECTION = re.compile(r"^(?:sorry[, ]+|actually[, ]+)?(?:i meant|i mean|correction|to clarify)\b", re.I)
# Collapse a corrected regimen only for a single, directly linked, complete dose + frequency.
REGIMEN = r"\d+(?:\.\d+)?\s*(?:mcg|mg|g|ml)\s+(?:(?:once|twice|three times)\s+(?:a day|daily)|daily|nightly)"
TAKING = re.compile(r"i (?:take|am taking) ([a-z][a-z-]+) (" + REGIMEN + r")[.]?", re.I)
REVISED = re.compile(r"(?:sorry[, ]+|actually[, ]+)?i meant (" + REGIMEN +
                      r")(?:,? not ((?:once|twice|three times) daily))?[.]?", re.I)


def _cap(text):
    return text[:1].upper() + text[1:]


def _question_answer(question, reply):
    """Keep the question with the reply if a safe short rendering isn't available."""
    simple = re.fullmatch(r"(?i)(?:any|do you have(?: any)?) ([\w -]+)\?", question)
    bare = reply.rstrip(".!").casefold()
    if simple and not re.search(r"\b(?:no|not|never|family|history|without)\b", simple[1], re.I):
        subject = simple[1]
        if bare in {"no", "nope"}:
            return f"No {subject}."
        if bare in {"yes", "yeah"} and not re.search(r"\b(?:and|or)\b", subject, re.I):
            return _cap(subject) + " reported."
        if re.match(r"^yes,\s", reply, re.I):
            return _cap(subject) + " — " + reply
    if re.match(r"(?i)^how long\b", question) and re.match(r"(?i)^(?:for |since |\d)", reply):
        return "Duration — " + re.sub(r"^for ", "", reply, flags=re.I)
    if re.match(r"(?i)^have you fainted\?$", question) and bare == "no":
        return "No fainting reported."
    if ANSWER.match(reply) and (bare in {"yes", "no", "nope", "yeah", "not really", "never", "sometimes"}
                                or re.match(r"(?i)^(?:yes|no)[, ]", reply)):
        if re.match(r"(?i)^no (?!thank|i\b)", reply) and len(reply.split()) > 1:
            return reply
        return f"Asked “{question}” — {reply}"
    # A fragment often needs the question for context. A full answer stands alone.
    if not OPENING.match(question) and (len(reply.split()) <= 4 or re.match(
            r"(?i)^(?:\d|since |for |after |before |when |while |during |about |every )", reply)) and not re.match(
            r"(?i)^(?:no |i |my |i['’]|there |it )", reply):
        return f"Asked “{question}” — {reply}"
    return reply


def _key(text):
    # Preserve internal punctuation (including decimals, minus signs and units).
    return " ".join(text.casefold().replace("’", "'").split()).rstrip(".!")


def _fact(text):
    """Allow a small set of ordered equivalences. Never use a bag of words or similarity alone."""
    value = _key(text)
    for pattern, replacement in (
        (r"\b(?:mom|mum)\b", "mother"), (r"\bdad\b", "father"),
        (r"\btwo times\b", "twice"), (r"\bone time\b", "once"),
        (r"\beach (morning|night|evening|day|week)\b", r"every \1"),
        (r"\b(?:go over|review)\b", "review"), (r"\bquit smoking\b", "stopped smoking"),
        (r"\b(once|twice|three times) (?:a day|every day)\b", r"\1 daily"),
        (r"^i (?:get|have) (a |an )?", "i have "),
        (r"^i[' ]ve had ", "i have had "),
        (r"^i am allergic to (.+)$", r"allergy to \1"),
        (r"^i have (?:an? )?(.+) allergy$", r"allergy to \1"),
    ):
        value = re.sub(pattern, replacement, value)
    repeated = re.fullmatch(r"(every (?:morning|night|evening|day|week)),? (i (?:get|have) .+)", value)
    if repeated:
        return _fact(repeated[2] + " " + repeated[1])
    return value


def _deduplicate(rows):
    """Search a short window. Intervening references to the same fact can change its meaning."""
    candidates = {}
    keys = [_key(r.text) for r in rows]
    facts = [_fact(r.text) for r in rows]
    words = [set(re.findall(r"\w+", fact)) for fact in facts]
    for i, row in enumerate(rows):
        for j in range(i - 1, max(-1, i - 5), -1):
            before = rows[j]
            if (row.role, row.section) != (before.role, before.section):
                break
            if facts[i] == facts[j]:
                candidates[i] = j
                break
            # Do not collapse a returning symptom, repeated measurement, or change of state.
            if (words[i] & words[j]) - {"a", "i", "the", "my", "have", "your", "is", "and"}:
                break
            if re.search(r"\d|\b(again|then|now|repeat|later|earlier|resolved|returned|since)\b",
                         facts[i] + " " + facts[j]):
                break
    pairs = [(rows[j].text, rows[i].text) for i, j in candidates.items()
             if keys[i] != keys[j] and max(len(rows[i].text), len(rows[j].text)) < 240]
    confirmed = equivalent_pairs(pairs)
    removed = {i for i, j in candidates.items()
               if keys[i] == keys[j] or (rows[j].text, rows[i].text) in confirmed}
    return [row for i, row in enumerate(rows) if i not in removed]


def _render(entry):
    role, section, text = entry.role, entry.section, entry.text
    if role == "Patient":
        ongoing = re.fullmatch(r"(?i)i(?: have had|['’]ve had) (?:a|an) (.+ (?:for|since) .+)", text)
        if ongoing:
            return _cap(ongoing[1])
        if re.match(r"(?i)^i (?:have|get) (?:a|an) ", text):
            return _cap(re.sub(r"(?i)^i (?:have|get) (?:a|an) ", "", text))
        if re.match(r"(?i)^i am allergic to ", text):
            return text.replace("I am allergic to ", "Patient is allergic to ", 1)
        return text
    if role == "Doctor" and section == "assessment" and re.match(r"(?i)^i suspect (?:a|an) ", text):
        return re.sub(r"(?i)^i suspect (?:a|an) ", "Suspected ", text)
    if role == "Doctor" and section == "objective":
        return _cap(re.sub(r"^your ", "", text, flags=re.I))
    if role == "Doctor" and section == "plan":
        return _cap(re.sub(r"^we discussed ", "Discussed ", text, flags=re.I))
    if role and role != "Doctor":
        return f"{role}: {text}"
    return text


def organize(parts, headings):
    pending = None
    rows = []
    unanswered = 0
    review = []
    for role, section, line in parts:
        if SMALL_TALK.fullmatch(line):
            continue
        linked_question = pending
        if pending:
            if role == "Patient" and not line.endswith("?"):
                line = _question_answer(pending, line)
            elif not OPENING.match(pending):
                unanswered += 1
            pending = None
        if role and role != "Patient" and line.endswith("?"):
            pending = line
            continue
        if role == "Patient" and CORRECTION.match(line):
            previous = TAKING.fullmatch(rows[-1].text) if not linked_question and rows and rows[-1].role == role else None
            revised = REVISED.fullmatch(line)
            if previous and revised and (not revised[2] or previous[2].lower().endswith(revised[2].lower())):
                rows.pop()
                line = f"{_cap(previous[1])} {revised[1]} (patient correction)."
                review.append("The patient corrected a medication dose or schedule. Verify it against the transcript.")
            else:
                review.append("The patient made a correction. Check the original and corrected wording.")
        rows.append(Entry(role, section, line))
    if pending and not OPENING.match(pending):
        unanswered += 1
    if unanswered:
        review.append(f"Unanswered questions omitted from the note — {unanswered}. Check the transcript.")
    kept = _deduplicate(rows)
    fields = {k: [] for k in headings}
    for row in kept:
        fields[row.section].append(_render(row))
    return ({k: "\n".join(lines) or "Not documented" for k, lines in fields.items()},
            len(rows) - len(kept), list(dict.fromkeys(review)))
