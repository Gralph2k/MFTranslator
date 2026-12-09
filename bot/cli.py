"""Локальная игра в терминале: проверка сценария без Telegram."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any

from .config import Settings, load_settings
from .engine import DialogueEngine
from .heroines import story_scenarios
from .llm import DeepSeekLLM, LLM, parse_json_object
from .prompts import backstory_text, profile_text, rules_text
from .safety import CrisisDetected, safety_message
from .scenario import load_scenario

# Строка рубрики в промпте методиста: «- noticing («Заметил состояние», 0..2): ...».
# По ней демо-режим собирает баллы под тот сценарий, который играют, а не под один зашитый.
_RUBRIC_ID = re.compile(r"^- ([a-z_]+) \(«", re.MULTILINE)


@dataclass
class DemoLLM:
    """Демо-режим: заранее заготовленные реплики и разбор, без сети.

    Запрос на разбор узнаём по системному промпту методиста: иначе пришлось бы
    угадывать, сколько ходов сделает пользователь, и очередь разъезжалась.
    """

    replies: list[str]
    debrief: str
    index: int = 0
    calls: list[dict[str, Any]] = field(default_factory=list)

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float = 0.8,
    ) -> str:
        self.calls.append({"messages": messages, "json_mode": json_mode})
        # Маршрутизируем по началу системного промпта, а не по подстроке:
        # в трейтах Евы есть «наблюдательности», и реплика персонажа
        # не должна превращаться в JSON наблюдателя.
        system = messages[0]["content"].lstrip() if messages else ""
        if system.startswith("Ты - методист"):
            ids = _RUBRIC_ID.findall(system)
            return _demo_debrief(ids) if ids else self.debrief
        if system.startswith("Ты - консультант по анкетам"):
            # Демо «Проверки анкеты»: разбор с зелёным и красным флагом.
            return json.dumps(_demo_profile_review(), ensure_ascii=False)
        if system.startswith("Ты - наблюдатель"):
            return json.dumps(
                {
                    "mood": "устала, но тянет к нему",
                    "trust": 0.55,
                    "openness": 0.25,
                    "energy": 0.2,
                    "notes": [],
                    "ended": False,
                },
                ensure_ascii=False,
            )
        reply = self.replies[self.index % len(self.replies)]
        self.index += 1
        return reply

    async def aclose(self) -> None:
        return None


def build_llm(
    provider: str,
    settings: Settings,
    medium: str = "in_person",
    demo_replies: list[str] | None = None,
) -> LLM:
    if provider == "deepseek":
        if not settings.has_llm:
            raise SystemExit(
                "Нет DEEPSEEK_API_KEY. Скопируйте .env.example в .env и впишите ключ, "
                "либо запустите с --provider demo."
            )
        return DeepSeekLLM(
            api_key=settings.deepseek_api_key or "",
            base_url=settings.deepseek_base_url,
            model=settings.deepseek_model,
        )
    replies = list(demo_replies) if demo_replies else _demo_replies(medium)
    return DemoLLM(replies, _demo_debrief())


def _demo_replies(medium: str = "in_person") -> list[str]:
    """Заготовки реплик персонажа: показывают рост открытости."""
    if medium == "chat":
        # Переписка в приложении: та же Вера, но пока только текстом.
        # Смайлики - только на яркой эмоции, не в каждой реплике.
        return [
            "Ну привет. Еду из издательства, злюсь на чужую запятую. А ты чем занят?",
            "Сальса - это не «научиться», это «перестать думать». Ладно, расскажу.",
            "Слушай, давай в четверг после девяти? Только чур без «покажи, что умеешь» 😄",
        ]
    if medium == "call":
        # Созвон: та же Вера голосом - телефонная фактура и тепло под иронией,
        # а не телеграфные «да», «нет», «хорошо».
        return [
            "Алло. О. Ты правда позвонил. Я уже думала, ты из тех, кто пишет «наберу».",
            "Погоди, без «я не такой, как все», ага? Скажи нормально: что предлагаешь?",
            "Суббота... ну, суббота у меня как раз свободна. Только не бар, ладно?",
        ]
    return [
        "Нормально всё. Правда. Ну... почти правда.",
        "Не хочу сейчас об этом. Даже не из-за тебя, просто... не хочу.",
        "Слушай, спасибо. Давай поужинаем, а? Только без вопросов пока.",
    ]


def _demo_debrief(rubric_ids: list[str] | None = None) -> str:
    """Заготовка разбора: баллы - по пунктам того сценария, который играют.

    Без списка пунктов остаётся набор «Пятничного вечера»: так функцию можно
    вызывать в тестах, не поднимая сценарий.
    """
    ids = rubric_ids or [
        "noticing",
        "questions",
        "validation",
        "no_rescuing",
        "self_expression",
        "care_offer",
    ]
    scores = {item: 2 for item in ids}
    if len(ids) > 1:
        scores[ids[1]] = 1
    if ids:
        scores[ids[-1]] = 0

    payload = {
        "impression": "Мне понравилось, что в разговоре было место для пауз.",
        "impression_detail": "место для пауз",
        "satisfaction": "enjoyed",
        "continuation": "open",
        "scores": scores,
        "summary": "Разговор шёл нормально, но ты несколько раз спешил: пауза после "
                   "вопроса сработала бы лучше.",
        "strengths": ["Ты заметил её состояние вслух, а не сделал вид, что всё в порядке."],
        "growth": ["Не задавай два вопроса подряд - после первого сделай паузу."],
        "moments": [{"quote": "Давай без плана, просто поговорим",
                     "why": "Хорошее начало, но дальше ты снова перешёл к расспросам."}],
        "rewrite": {"original": "Расслабься, всё нормально",
                    "better": "Я вижу, что тебе не по себе. Хочешь - расскажешь, "
                              "хочешь - просто посидим."},
        "next_time": "Сначала назвать то, что замечаешь, потом задать один вопрос и замолчать.",
    }
    return json.dumps(payload, ensure_ascii=False)


def _print_profile(scenario) -> None:
    """В терминале карточка текстом: те же подписи, что уйдут с фото."""
    profile = scenario.profile
    if profile is None:
        return

    print(f"  {scenario.persona.name}, {scenario.persona.age}")
    if profile.captions:
        for number, name in enumerate(profile.photos, start=1):
            caption = profile.captions.get(name)
            if caption:
                print(f"  Фото {number}: {caption}")
    else:
        print(profile_text(scenario))


def _demo_profile_review() -> dict[str, Any]:
    """Заготовка разбора анкеты: зелёный и красный флаг, переписанное начало."""
    return {
        "verdict": "Анкета живая, но начало звучит как выговор бывшей.",
        "flags": [
            {
                "type": "red",
                "title": "Негатив в начале",
                "quote": "меркантильные мимо",
                "comment": "Обиженный фильтр читается раньше тебя самого - убери, расскажи, чем живёшь.",
            },
            {
                "type": "green",
                "title": "Конкретика",
                "comment": "Горы и честный текст про работу - есть за что зацепиться вопросом.",
            },
        ],
        "rewrite": {
            "before": "Нормальный парень, меркантильные мимо",
            "after": "Инженер, в выходные - горы: показываю гостям, где лучшая круассанная города",
        },
    }


async def run_check(provider: str) -> int:
    """«Проверка анкеты» в терминале: текстовая фаза, фото - только в боте."""
    from .profile_check import (
        consultant_messages,
        parse_name_age,
        parse_text_review,
        render_text_review,
    )

    settings = load_settings()
    llm = build_llm(provider, settings)

    print("=== Проверка анкеты ===")
    interactive = sys.stdin.isatty()

    def _ask(prompt: str) -> str:
        return input(prompt) if interactive else sys.stdin.readline().rstrip("\n")

    parsed = None
    for _ in range(3):
        raw = _ask("Имя и возраст («Саша, 32»): ")
        parsed = parse_name_age(raw)
        if parsed is not None:
            break
        print("Не понял возраст, попробуй ещё раз.")
    if parsed is None:
        print("Не вышло. Демо заканчивается.")
        return 1
    name, age = parsed

    bio = _ask("Текст анкеты («О себе»): ")
    if not bio.strip():
        print("Пустая анкета - нечего разбирать.")
        return 1

    try:
        raw = await llm.complete(
            consultant_messages(name, age, bio), json_mode=True, temperature=0.3
        )
        # parse_json_object, а не голый json.loads: модель любит обернуть
        # JSON в ```...``` или прицепить фразу до объекта.
        review = parse_text_review(parse_json_object(raw))
    except Exception as exc:
        print(f"[разбор не получился: {exc}]")
        return 1
    finally:
        await llm.aclose()

    print()
    print(render_text_review(review))
    return 0


async def run(provider: str, scenario_name: str) -> int:
    settings = load_settings()
    scenario = load_scenario(scenario_name)
    llm = build_llm(
        provider, settings, scenario.medium, list(scenario.demo_replies)
    )
    engine = DialogueEngine(llm)
    # В созвоне персонаж опирается на канонную переписку: в CLI у игрока нет
    # сохранённой прошлой попытки, как в боте, поэтому берём канон.
    previous = list(scenario.canon_history)
    greeting = await engine.choose_greeting(scenario)
    session = engine.start(scenario, previous, opening=greeting)

    print(f"=== {scenario.title} ===")
    print(rules_text(scenario))
    print()
    print(backstory_text(scenario))
    if scenario.is_call:
        print()
        print(f"[экран звонка: исходящий вызов - {scenario.persona.name}, мобильный]")
    if scenario.is_correspondence:
        print()
        print("Анкета в приложении знакомств:")
        _print_profile(scenario)
    if session.history:
        print(f"\n{session.history[0]['content']}\n")
    else:
        print()

    interactive = sys.stdin.isatty()
    try:
        while not session.is_over:
            try:
                if interactive:
                    line = input("Вы: ")
                else:
                    line = sys.stdin.readline()
                    if not line:
                        break
                    line = line.rstrip("\n")
            except EOFError:
                break

            command = line.strip().lower()
            if command in {"/finish", "/stop", "/exit", "/quit"}:
                break
            if command == "/state":
                print(f"[состояние: {session.state.to_mapping()}]")
                continue
            if not line.strip():
                continue

            try:
                reply = await engine.reply(session, line)
            except CrisisDetected:
                print("\n" + safety_message(settings.safety_resources))
                return 0
            except Exception as exc:  # сеть/модель: показываем и продолжаем
                print(f"[ошибка модели: {exc}]")
                continue

            print(reply)
            print(f"[состояние: {session.state.to_mapping()} | осталось ходов: {session.turns_left}]\n")
    finally:
        await llm.aclose()

    if session.user_turns == 0:
        print("Пока нечего разбирать.")
        return 0

    try:
        debrief = await engine.debrief(session)
    except Exception as exc:
        print(f"[разбор не получился: {exc}]")
        return 1

    print("\n" + "=" * 40)
    print(debrief.render_impression(scenario) + "\n")
    print(debrief.render(scenario))
    return 0


def main(argv: list[str] | None = None) -> int:
    # Консоль Windows по умолчанию не в UTF-8 - иначе русский текст превращается в кашу.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Локальный прогон сценария")
    parser.add_argument("--provider", choices=["demo", "deepseek"], default="demo")
    parser.add_argument("--scenario", default=story_scenarios()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="прогон «Проверки анкеты»: текстовая фаза без Telegram",
    )
    args = parser.parse_args(argv)
    if args.check:
        return asyncio.run(run_check(args.provider))
    return asyncio.run(run(args.provider, args.scenario))


if __name__ == "__main__":
    raise SystemExit(main())
