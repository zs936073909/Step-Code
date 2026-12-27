import logging
import re

RULES = [
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+/=]{3,}"), r"\1***REDACTED***"),
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/\s@]+:)[^@\s/]+(@)"), r"\1***REDACTED***\2"),
    (re.compile(r"(?i)((?:password|token|secret(?:_key)?|api_?key|access_token)[\"']?\s*[:=]\s*[\"']?)[^&,\s\"'}\]]+"), r"\1***REDACTED***"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "1**********"),
]


def redact_text(text):
    s = str(text)
    for rx, repl in RULES:
        s = rx.sub(repl, s)
    return s


class RedactSecretsFilter(logging.Filter):
    def filter(self, record):
        try:
            msg = record.getMessage()
            record.msg = redact_text(msg)
            record.args = ()
        except Exception:
            record.msg = "***REDACT_FAILED***"
            record.args = ()
        return True
