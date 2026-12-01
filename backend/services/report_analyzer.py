
import re


LAB_PATTERN = re.compile(
    r"^\s*"
    r"([A-Za-z][A-Za-z0-9 ()/%\-]{1,65}?)"
    r"\s*[:|]?\s+"
    r"(\d+(?:\.\d+)?)"
    r"\s+"
    r"([A-Za-zµμ%/0-9^.\-]+)"
    r"\s+"
    r"(\d+(?:\.\d+)?)"
    r"\s*[-–—]\s*"
    r"(\d+(?:\.\d+)?)"
    r"\s*$"
)


def classify_value(value, low, high):

    if low is None or high is None:
        return "Unknown"

    if low > high:
        return "Invalid range"

    if value < low:
        return "Below range"

    if value > high:
        return "Above range"

    return "Within range"


def analyze_report(text):

    results = []

    for line in text.splitlines():

        match = LAB_PATTERN.match(line)

        if not match:
            continue

        name, value, unit, low, high = match.groups()

        value = float(value)
        low = float(low)
        high = float(high)

        results.append({
            "test_name": name.strip(),
            "value": value,
            "unit": unit,
            "reference_low": low,
            "reference_high": high,
            "status": classify_value(
                value, low, high
            ),
            "verified": False
        })

    return results


def compare_reports(old_values, new_values):

    comparison = []

    previous = {}

    for item in old_values:

        if item.verified:

            key = (
                item.test_name.strip().lower(),
                item.unit.strip()
            )

            previous.setdefault(key, []).append(item)

    for current in new_values:

        if not current.verified:
            continue

        key = (
            current.test_name.strip().lower(),
            current.unit.strip()
        )

        matches = previous.get(key, [])

        if len(matches) != 1:
            continue

        old = matches[0]

        difference = round(
            current.value - old.value, 3
        )

        comparison.append({
            "test": current.test_name,
            "unit": current.unit,
            "old_value": old.value,
            "new_value": current.value,
            "difference": difference,
            "old_status": old.status,
            "new_status": current.status
        })

    return comparison
