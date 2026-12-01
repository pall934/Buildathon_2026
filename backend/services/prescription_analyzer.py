
import re


DOSAGE_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:mcg|mg|ml|g|iu))\b",
    re.IGNORECASE
)

FREQUENCY_PATTERN = re.compile(
    r"\b(?:once daily|twice daily|thrice daily|"
    r"once a day|twice a day|three times a day|"
    r"morning|afternoon|evening|night|"
    r"OD|BD|BID|TDS|TID|QID|HS|SOS|PRN)\b"
    r"|\b\d\s*-\s*\d\s*-\s*\d\b",
    re.IGNORECASE
)

DURATION_PATTERN = re.compile(
    r"\b(\d+\s*(?:days?|weeks?|months?))\b",
    re.IGNORECASE
)

FORM_PATTERN = re.compile(
    r"^(?:tab(?:let)?s?|cap(?:sule)?s?|"
    r"syrup|inj(?:ection)?|cream|ointment|drops)"
    r"\.?\s+",
    re.IGNORECASE
)


def analyze_prescription(text):

    medicines = []

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        line = re.sub(
            r"^\s*\d+[.)]\s*", "", line
        )

        dosage_match = DOSAGE_PATTERN.search(line)

        if not dosage_match:
            continue

        name = line[:dosage_match.start()].strip()

        name = FORM_PATTERN.sub("", name)

        name = name.strip(" :-.,|")

        if not name or len(name) > 100:
            continue

        if not re.search(r"[A-Za-z]", name):
            continue

        if re.search(
            r"\b(?:patient|doctor|weight|age|"
            r"reference|laboratory|report|glucose)\b",
            name,
            re.IGNORECASE
        ):
            continue

        frequency_match = FREQUENCY_PATTERN.search(line)

        duration_match = DURATION_PATTERN.search(line)

        medicines.append({
            "name": name,
            "dosage": dosage_match.group(1),
            "frequency": (
                frequency_match.group(0)
                if frequency_match else ""
            ),
            "duration": (
                duration_match.group(1)
                if duration_match else ""
            ),
            "instructions": line,
            "verified": False
        })

    return medicines
