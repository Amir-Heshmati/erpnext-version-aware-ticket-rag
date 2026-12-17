"""Require corroborating wording when rescuing Persian timestamp-order defects."""

import re


PERSIAN_TIE = re.compile(r"(?:زمان|ساعت|تاریخ)(?:\s+ثبت)?\s+(?:یکسان|مشترک|برابر)|هم[‌ -]?زمان")
PERSIAN_ORDER = re.compile(r"قدیمی[‌ -]?تر|ثبت[‌ ]های\s+قبلی|زودتر|دیرتر|ترتیب|بازپردازش")
FIX_TIE = re.compile(r"same (?:posting )?(?:timestamp|time)|identical (?:posting )?timestamps?", re.I)
FIX_ORDER = re.compile(r"creat(?:ed|ion)\s+(?:after|before)|creation order", re.I)


def supports_timestamp_order(row, question, resolution):
    return (
        row["language"] == "fa"
        and row["stage"] == "general_relevance"
        and row["action"]
        and row["cosine"] >= 0.55
        and row["fix_cosine"] >= 0.45
        and row["fix_gap"] >= 0.075
        and bool(PERSIAN_TIE.search(question) and PERSIAN_ORDER.search(question)
                 and FIX_TIE.search(resolution) and FIX_ORDER.search(resolution))
    )
