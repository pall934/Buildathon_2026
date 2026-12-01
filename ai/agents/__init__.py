
from ai.agents import (
    healthcare_agent,
    report_agent,
    prescription_agent,
    symptom_agent,
    summary_agent
)


AGENTS = {
    "healthcare": healthcare_agent,
    "report": report_agent,
    "prescription": prescription_agent,
    "symptom": symptom_agent,
    "summary": summary_agent
}


def get_agent(name):

    return AGENTS.get(name)
