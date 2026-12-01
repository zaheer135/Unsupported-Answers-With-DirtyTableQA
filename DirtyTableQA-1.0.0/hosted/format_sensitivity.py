"""Secondary terminal-answer sensitivity for outputs outside the strict interface.

Apply only to malformed, nonempty responses. The last nonempty line must be a
standalone integer/abstention or a narrowly phrased final-answer statement.
No arithmetic expressions, intermediate numbers or external judge are used.
"""
import re

TOKEN = r"(UNANSWERABLE|[+-]?[0-9]+)"
LAST = re.compile(r"(?:(?:the\s+)?(?:final\s+)?answer\s*(?:is\s+|:\s*))?" + TOKEN + r"[.]?", re.IGNORECASE | re.ASCII)

def terminal_answer(raw):
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        return None
    line = lines[-1]
    if line.startswith('**') and line.endswith('**') and len(line) > 4:
        line = line[2:-2].strip()
    match = LAST.fullmatch(line)
    if not match:
        return None
    token = match.group(1)
    return token.upper() if token.upper() == 'UNANSWERABLE' else str(int(token))
