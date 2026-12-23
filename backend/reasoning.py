"""モデルが受け付ける思考レベル（reasoning_effort）をチャットテンプレートから判別する。

使えるレベル名も既定値もモデルごとに違うため、モデル名の対応表は持たず、GGUF 内蔵の
テンプレートを候補ごとに試しにレンダリングして、受理されるか・出力が変わるかで判断する。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from functools import lru_cache

from pathlib import Path

from jinja2 import nodes
from jinja2.exceptions import TemplateError
from jinja2.ext import Extension, loopcontrols
from jinja2.sandbox import ImmutableSandboxedEnvironment

from .gguf_metadata import read_gguf_metadata
from .llama_manager import get_llama_paths

logger = logging.getLogger(__name__)

# 弱い順。UI の表示順にもなる。
_EFFORT_CANDIDATES = ("minimal", "low", "medium", "high", "xhigh", "max")
_BOGUS_EFFORT = "lm-chat-probe"
_PROBE_MESSAGES = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello"},
]


class _GenerationTag(Extension):
    """学習用マーカー {% generation %} を素通しする（標準の jinja2 にはないタグ）。"""

    tags = {"generation"}

    def parse(self, parser):
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(("name:endgeneration",), drop_needle=True)
        return nodes.Scope(body, lineno=lineno)


def _raise_exception(message: str) -> None:
    raise TemplateError(message)


def _compile(template: str):
    # ダウンロードしたモデル由来のテンプレートなので、必ずサンドボックスで評価する
    env = ImmutableSandboxedEnvironment(
        trim_blocks=True, lstrip_blocks=True, extensions=[_GenerationTag, loopcontrols]
    )
    env.filters["tojson"] = lambda value, **kwargs: json.dumps(value, ensure_ascii=False, indent=kwargs.get("indent"))
    env.globals["raise_exception"] = _raise_exception
    # 時刻を固定し、レンダリング結果の比較がぶれないようにする
    env.globals["strftime_now"] = lambda fmt: datetime(2025, 1, 1).strftime(fmt)
    return env.from_string(template)


def _unknown() -> dict:
    return {"efforts": [], "default_effort": None, "can_disable_thinking": True}


@lru_cache(maxsize=256)
def _detect(template: str) -> tuple[tuple[str, ...], str | None, bool]:
    compiled = _compile(template)

    def render(**kwargs) -> str | None:
        try:
            return compiled.render(
                messages=_PROBE_MESSAGES, add_generation_prompt=True, bos_token="", eos_token="", **kwargs
            )
        except Exception:
            return None

    base = render(enable_thinking=True)
    if base is None:
        raise ValueError("template could not be rendered")

    efforts: list[str] = []
    default_effort: str | None = None
    # 未知の値でも出力が変わらないなら、テンプレートは reasoning_effort を見ていない
    bogus = render(enable_thinking=True, reasoning_effort=_BOGUS_EFFORT)
    if bogus != base:
        # 何でも受理するテンプレートでは実在するレベルを判別できないので、一般的な 3 段階に絞る
        candidates = _EFFORT_CANDIDATES if bogus is None else ("low", "medium", "high")
        rendered = {effort: render(enable_thinking=True, reasoning_effort=effort) for effort in candidates}
        accepted = {effort: text for effort, text in rendered.items() if text is not None}
        default_effort = next((e for e in reversed(accepted) if accepted[e] == base), None)
        # 同じ出力になる別名（high → xhigh 等）は強い側の名前だけ残す
        efforts = [
            effort
            for i, effort in enumerate(accepted)
            if accepted[effort] not in list(accepted.values())[i + 1:]
        ]

    disabled = render(enable_thinking=False)
    # レベルを持つのにオフの指定で出力が変わらないモデルは、常に思考する
    can_disable = not efforts or (disabled is not None and disabled != base)
    return tuple(efforts), default_effort, can_disable


def detect_reasoning(template: object) -> dict:
    """{"efforts", "default_effort", "can_disable_thinking"} を返す。判別不能ならオン/オフのみ扱い。"""
    if not isinstance(template, str) or not template:
        return _unknown()
    try:
        efforts, default_effort, can_disable = _detect(template)
    except Exception as exc:
        logger.debug("Failed to detect reasoning efforts: %s", exc)
        return _unknown()
    return {
        "efforts": list(efforts),
        "default_effort": default_effort,
        "can_disable_thinking": can_disable,
    }


@lru_cache(maxsize=16)
def _forced_effort(model_path: str, _mtime: float) -> str | None:
    reasoning = detect_reasoning(read_gguf_metadata(Path(model_path)).get("tokenizer.chat_template"))
    return None if reasoning["can_disable_thinking"] else reasoning["efforts"][0]


def effort_when_disabled() -> str | None:
    """思考オフ時に送るレベル。オフにできないモデル（Muse-Glimmer 等）は最も弱いレベル、他は None。"""
    model_path = get_llama_paths().get("active_model_path", "")
    try:
        return _forced_effort(model_path, Path(model_path).stat().st_mtime) if model_path else None
    except OSError:
        return None
