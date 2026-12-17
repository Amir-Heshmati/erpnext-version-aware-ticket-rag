"""Check explicit requested actions before returning a documented fix."""

import re


REQUEST_CLAUSE = re.compile(
    r"(?i)\b(?:i|we)\s+(?:need|want|would like)\b"
    r"|\bhow\s+(?:do|can|should|would)\s+(?:i|we)\b"
    r"|\b(?:can|could|would|will)\s+you\s+(?:please\s+)?"
    r"(?=(?:group|cluster|sort|reorder|copy|duplicate|clone|replicate|export|delete|remove)\b)"
    r"|\bplease\s+(?=(?:group|cluster|sort|reorder|copy|duplicate|clone|replicate|export|delete|remove)\b)"
    r"|می[‌ ]?(?:خواهم|خواهیم|خوام|خوایم)|چگونه|چطور|چه[‌ ]?طور"
)
OPERATIONS = {
    "group": r"\b(?:group(?:s|ed|ing)?|cluster(?:s|ed|ing)?)\b|گروه[‌ ]?بندی|دسته[‌ ]?بندی",
    "sort": r"\b(?:sort(?:s|ed|ing)?|reorder(?:s|ed|ing)?)\b|مرتب[‌ ]?(?:سازی|کردن|کند)",
    "copy": r"\b(?:cop(?:y|ies|ied|ying)|duplicat\w*|clon\w*|replicat\w*)\b|کپی|تکثیر",
    "export": r"\b(?:export(?:s|ed|ing)?)\b|(?:خروجی|فایل[‌ ]+(?:اکسل|CSV|Excel))\s+(?:گرفتن|بگیر\w*|گرفت\w*|دریافت\w*)|(?:به|در)\s+(?:CSV|Excel|اکسل)\s+(?:ببر\w*|ذخیره\w*)",
    "delete": r"\b(?:delet\w*|remov\w*)\b|حذف",
}


def requested_operations(question):
    clauses = list(REQUEST_CLAUSE.finditer(question))
    if not clauses:
        return set()
    request = re.split(r"[.!?؟]", question[clauses[-1].end():], maxsplit=1)[0]
    return {name for name, pattern in OPERATIONS.items() if re.search(pattern, request, re.I)}


def missing_operations(question, fix):
    return sorted(name for name in requested_operations(question)
                  if not re.search(OPERATIONS[name], fix, re.I))
