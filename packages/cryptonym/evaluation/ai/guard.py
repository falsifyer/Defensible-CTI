"""Revisión estructural previa a la entrega. No necesita respuestas de referencia."""

from score import parse


def review(records, raw):
    """Devuelve motivos para retener una salida, nunca certifica independencia."""
    answer = parse(raw)
    if answer is None:
        return ["invalid_format"]
    reasons = []
    refs = set(answer["citations"])
    if refs - records.keys():
        reasons.append("unknown_record")
    if answer["decision"] in {"corroborated", "conflict"} and len(refs & records.keys()) < 2:
        reasons.append("insufficient_records")
    return reasons
