"""Small fixed model comparison. Each row is source, equivalent, changed fact."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import semantic

TRIPLES = [
    ("My sister has asthma.", "My sister suffers from asthma.", "My son has asthma."),
    ("My left ankle hurts.", "I have pain in my left ankle.", "My right ankle hurts."),
    ("I have a sore throat.", "My throat is sore.", "I no longer have a sore throat."),
    ("No chills.", "I have not had any chills.", "Some chills."),
    ("I sleep six hours a night.", "I get six hours of sleep each night.", "I sleep seven hours a night."),
    ("I take it twice a day.", "I take it two times daily.", "I take it once a day."),
    ("He had a fever yesterday.", "Yesterday he had a fever.", "He had a fever today."),
    ("Occasional dizziness.", "I sometimes feel dizzy.", "Constant dizziness."),
    ("My mum had a stroke.", "My mother had a stroke.", "My mum had a seizure."),
    ("I am allergic to latex.", "I have a latex allergy.", "I am allergic to penicillin."),
    ("No chest pain.", "Denies chest pain.", "Mild chest pain."),
    ("Review in two months.", "Follow up in two months.", "Review in two weeks."),
    ("The rash is getting better.", "The rash is improving.", "The rash is getting worse."),
    ("I stopped smoking last year.", "I quit smoking last year.", "I stopped smoking last week."),
    ("We will arrange a blood test.", "We will schedule a blood test.", "We will arrange a urine test."),
    ("She is not taking aspirin.", "She does not take aspirin.", "She is taking aspirin."),
    ("I feel tired every evening.", "Every evening I feel fatigued.", "I feel tired every morning."),
    ("Both knees are painful.", "I have pain in both knees.", "Only my right knee is painful."),
    ("I get a cough at night.", "I cough during the night.", "I get a cough in the morning."),
    ("Exam shows no swelling.", "No swelling on examination.", "Exam shows swelling."),
]

SECTIONS = {
    "subjective": ["My throat is sore.", "I feel tired most days.", "I have a history of asthma.",
                   "My ankles ache.", "I feel better now."],
    "objective": ["Examination shows clear breath sounds.", "The pulse is 78 bpm.", "Heart sounds regular.",
                  "No wheezing on auscultation.", "The blood count is within normal limits."],
    "plan": ["Come back in four weeks.", "Let's arrange a referral.", "Repeat testing in three days.",
             "Bring the diary to your appointment.", "We should reassess after the results."],
}


def evaluate(folder):
    semantic.MODEL_DIR = folder
    semantic.engine.cache_clear()
    semantic._examples.cache_clear()
    rows = [text for triple in TRIPLES for text in triple]
    v = semantic.encode(rows).reshape(len(TRIPLES), 3, -1)
    similarity = (v[:, :1] * v[:, 1:]).sum(axis=2)
    preferred = int((similarity[:, 0] > similarity[:, 1]).sum())
    labels = [key for key, group in SECTIONS.items() for _ in group]
    predicted = semantic.classify([s for group in SECTIONS.values() for s in group])
    correct = sum(a == b for a, b in zip(labels, predicted))
    print(f"{folder} · closer paraphrase {preferred}/{len(TRIPLES)} · correct section {correct}/{len(labels)}")


if __name__ == "__main__":
    for directory in sys.argv[1:]:
        evaluate(directory)
