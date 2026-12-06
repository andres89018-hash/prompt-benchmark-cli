"""Offline 6-dimension prompt auditor and version diff engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
import re
import unicodedata
from typing import List


def _strip_accents(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def _normalize(text: str) -> str:
    return _strip_accents(text).lower()


def estimate_tokens(text: str) -> int:
    """Estimate token count offline (~4 chars per token / ~1.3 tokens per word)."""
    words = len(text.split())
    char_est = math.ceil(len(text) / 4) if text.strip() else 0
    word_est = math.ceil(words * 1.3)
    return max(1, round((char_est + word_est) / 2)) if text.strip() else 0


@dataclass
class DimensionCheck:
    key: str
    label: str
    passed: bool
    weight: int
    advice: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PromptAudit:
    source_name: str
    keyword: str
    quality_score: int
    estimated_tokens: int
    dimensions: List[DimensionCheck] = field(default_factory=list)
    vague_words: List[str] = field(default_factory=list)
    improvements: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source_name": self.source_name,
            "keyword": self.keyword,
            "quality_score": self.quality_score,
            "estimated_tokens": self.estimated_tokens,
            "dimensions_passed": sum(1 for d in self.dimensions if d.passed),
            "dimensions_total": len(self.dimensions),
            "dimensions": [d.to_dict() for d in self.dimensions],
            "vague_words": list(self.vague_words),
            "improvements": list(self.improvements),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)


@dataclass
class PromptDiff:
    v1_name: str
    v2_name: str
    v1_score: int
    v2_score: int
    score_delta: int
    v1_tokens: int
    v2_tokens: int
    tokens_delta: int
    dimensions_gained: List[str] = field(default_factory=list)
    dimensions_lost: List[str] = field(default_factory=list)
    vague_words_delta: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)


_DIMENSION_SPECS = [
    {
        "key": "role_context",
        "label": "Rol / Contexto",
        "weight": 15,
        "patterns": [
            re.compile(r"\b(?:eres\s+un|actua\s+como|rol\b|contexto\b|you\s+are\s+a|act\s+as|role:|context:)"),
        ],
        "advice": "Define explícitamente el rol del modelo y el contexto de uso (ej. 'Eres un ingeniero backend senior...').",
    },
    {
        "key": "concrete_goal",
        "label": "Objetivo concreto",
        "weight": 20,
        "patterns": [
            re.compile(
                r"\b(?:objetivo\b|tarea\b|reescribe\b|genera\b|extrae\b|clasifica\b|audita\b|resume\b|traduce\b|analiza\b|goal:|task:|rewrite\b|extract\b|classify\b|summarize\b|audit\b)"
            ),
        ],
        "advice": "Especifica una acción única y verificable (ej. 'Extrae X y clasifica Y' en vez de 'ayúdame con...').",
    },
    {
        "key": "output_format",
        "label": "Formato de salida",
        "weight": 20,
        "patterns": [
            re.compile(
                r"\b(?:formato\s+de\s+salida|devuelve\s+(?:unicamente|solo)?|json\b|markdown\b|tabla\b|csv\b|yaml\b|secciones?\b|output\s+format|return\s+only|schema\b)"
            ),
        ],
        "advice": "Declara el formato exacto de respuesta (JSON, tabla, Markdown con secciones fijas, límite de palabras).",
    },
    {
        "key": "constraints_limits",
        "label": "Restricciones / Límites",
        "weight": 15,
        "patterns": [
            re.compile(
                r"\b(?:restriccion\w*|limite\w*|maximo\b|minimo\b|prohibido\b|no\s+uses\b|no\s+modifiques\b|no\s+incluyas\b|constraints?\b|do\s+not\b|must\s+not\b|never\b|max\s+\d+)"
            ),
        ],
        "advice": "Agrega límites explícitos (longitud máxima, qué NO hacer, tono o reglas de alcance).",
    },
    {
        "key": "examples_few_shot",
        "label": "Ejemplos / Few-shot",
        "weight": 15,
        "patterns": [
            re.compile(r"\b(?:ejemplo\w*|few[-\s]?shot|entrada:|salida:|input:|output:|example\w*)"),
        ],
        "advice": "Incluye al menos 1 ejemplo concreto de Entrada -> Salida (few-shot) para alinear estilo y estructura.",
    },
    {
        "key": "anti_hallucination",
        "label": "Regla anti-alucinación",
        "weight": 15,
        "patterns": [
            re.compile(
                r"(?:no\s+(?:lo\s+)?inventes|anti[-\s]?alucinacion|si\s+falta\s+un\s+dato|no\s+disponible|di\s+que\s+no\s+sabes|do\s+not\s+(?:invent|fabricate|hallucinate)|if\s+(?:you\s+don't\s+know|information\s+is\s+missing)|cite\s+sources)"
            ),
        ],
        "advice": "Añade una regla anti-alucinación: indica qué responder cuando falten datos ('NO inventes; responde No disponible').",
    },
]

_VAGUE_WORDS = [
    "bueno", "bonito", "interesante", "cosas", "algo", "etc", "mejorar",
    "profesional", "genial", "excelente", "nice", "good", "better", "stuff",
    "things", "awesome",
]


def audit_prompt(text: str, source_name: str = "prompt.md") -> PromptAudit:
    """Audit a prompt across 6 dimensions and detect vague/ambiguous wording."""
    norm = _normalize(text)
    tokens = estimate_tokens(text)

    dimensions: List[DimensionCheck] = []
    score = 0
    improvements: List[str] = []

    for spec in _DIMENSION_SPECS:
        passed = any(p.search(norm) for p in spec["patterns"])
        if passed:
            score += int(spec["weight"])
        else:
            improvements.append(f"[{spec['label']}] {spec['advice']}")
        dimensions.append(
            DimensionCheck(
                key=str(spec["key"]),
                label=str(spec["label"]),
                passed=passed,
                weight=int(spec["weight"]),
                advice=str(spec["advice"]),
            )
        )

    vague_found: List[str] = []
    for word in _VAGUE_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", norm):
            vague_found.append(word)

    # Penalty for vague words (up to -15 pts)
    penalty = min(15, len(vague_found) * 3)
    quality_score = max(0, min(100, score - penalty))

    if vague_found:
        improvements.append(
            f"[Claridad] Reemplaza palabras vagas ({', '.join(vague_found)}) por criterios medibles."
        )

    return PromptAudit(
        source_name=source_name,
        keyword="PROMPT",
        quality_score=quality_score,
        estimated_tokens=tokens,
        dimensions=dimensions,
        vague_words=vague_found,
        improvements=improvements,
    )


def diff_prompts(
    v1_text: str,
    v2_text: str,
    v1_name: str = "v1.md",
    v2_name: str = "v2.md",
) -> PromptDiff:
    """Compare two versions of a prompt and report score, token, and dimension deltas."""
    a1 = audit_prompt(v1_text, source_name=v1_name)
    a2 = audit_prompt(v2_text, source_name=v2_name)

    d1 = {d.key: d for d in a1.dimensions}
    d2 = {d.key: d for d in a2.dimensions}

    gained = [d2[k].label for k in d2 if d2[k].passed and not d1[k].passed]
    lost = [d1[k].label for k in d1 if d1[k].passed and not d2[k].passed]

    return PromptDiff(
        v1_name=v1_name,
        v2_name=v2_name,
        v1_score=a1.quality_score,
        v2_score=a2.quality_score,
        score_delta=a2.quality_score - a1.quality_score,
        v1_tokens=a1.estimated_tokens,
        v2_tokens=a2.estimated_tokens,
        tokens_delta=a2.estimated_tokens - a1.estimated_tokens,
        dimensions_gained=gained,
        dimensions_lost=lost,
        vague_words_delta=len(a2.vague_words) - len(a1.vague_words),
    )


def format_audit_report(audit: PromptAudit) -> str:
    passed_count = sum(1 for d in audit.dimensions if d.passed)
    lines: List[str] = [
        f"# Auditoría de Prompt ({audit.keyword})",
        f"Archivo: {audit.source_name}",
        (
            f"Quality Score: {audit.quality_score}/100 | "
            f"Dimensiones: {passed_count}/{len(audit.dimensions)} | "
            f"Tokens est.: ~{audit.estimated_tokens}"
        ),
        "",
        "## Dimensiones evaluadas",
    ]
    for d in audit.dimensions:
        mark = "OK" if d.passed else "FALTA"
        lines.append(f"  [{mark}] {d.label} ({d.weight} pts)")

    lines.append("")
    lines.append(
        f"## Palabras vagas detectadas ({len(audit.vague_words)}): "
        f"{', '.join(audit.vague_words) if audit.vague_words else 'Ninguna'}"
    )
    lines.append("")
    lines.append("## Mejoras accionables")
    if audit.improvements:
        for imp in audit.improvements:
            lines.append(f"  - {imp}")
    else:
        lines.append("  - Prompt sólido en las 6 dimensiones clave.")

    return "\n".join(lines) + "\n"


def format_diff_report(diff: PromptDiff) -> str:
    sign_score = "+" if diff.score_delta >= 0 else ""
    sign_tok = "+" if diff.tokens_delta >= 0 else ""
    lines: List[str] = [
        "# Comparación de Prompts (pbench diff)",
        f"v1: {diff.v1_name} ({diff.v1_score}/100, ~{diff.v1_tokens} tokens)",
        f"v2: {diff.v2_name} ({diff.v2_score}/100, ~{diff.v2_tokens} tokens)",
        f"Delta Score: {sign_score}{diff.score_delta} pts | Delta Tokens: {sign_tok}{diff.tokens_delta}",
        "",
        f"Dimensiones ganadas ({len(diff.dimensions_gained)}): {', '.join(diff.dimensions_gained) if diff.dimensions_gained else 'Ninguna'}",
        f"Dimensiones perdidas ({len(diff.dimensions_lost)}): {', '.join(diff.dimensions_lost) if diff.dimensions_lost else 'Ninguna'}",
    ]
    return "\n".join(lines) + "\n"
