"""Suggest from the caller's own words whether they are interested.

Plain phrase matching in English, Manglish and Malayalam. It is a first pass for
a person to check, which is why the matched sentence is kept as the reason.
"""

import re
from typing import Dict, List, Tuple

_NOT_INTERESTED = re.compile(
    r"not interested|no interest|don'?t call|do not call|stop calling|no,? thanks|wrong number"
    r"|venda\b|interest ill?a|tha?a?l?paryam illa|vilikkanda|vilikkaruth"
    r"|താ(ൽ|ല്)പ്പര്യമില്ല|വേണ്ട|വിളിക്കരുത്|വിളിക്കണ്ട",
    re.IGNORECASE,
)
_INTERESTED = re.compile(
    r"\binterested\b|i (want|would like|wish) to (join|apply|enrol|enroll|register|book|buy)"
    r"|how (do|can) i (join|apply|enrol|enroll|register|book)|send (me )?(the )?(details|brochure|link)"
    r"|call me (back|tomorrow|later)|tell me more|more (details|information)"
    r"|interest und|tha?a?l?paryam und|(join|apply|register) (cheyy?a|aaka)|details (ayakk|ayach|tharu|venam)"
    r"|താ(ൽ|ല്)പ്പര്യമുണ്ട്|ചേരണം|ചേരാൻ|വിശദാംശങ്ങൾ (അയക്ക|വേണം)|തിരിച്ചു ?വിളിക്ക",
    re.IGNORECASE,
)
_CALLER_ROLES = {"user", "caller", "customer", "human"}


def suggest_lead(turns: List[Dict[str, str]]) -> Tuple[str, str]:
    """Return (lead_status, sentence that decided it). The latest signal wins."""
    for turn in reversed(turns):
        if turn.get("role", "").lower() not in _CALLER_ROLES:
            continue
        text = turn.get("content", "")
        if _NOT_INTERESTED.search(text):
            return "not_interested", text[:300]
        if _INTERESTED.search(text):
            return "interested", text[:300]
    return "", ""
