import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from bot import telegram_bot
from bot.engine import DialogueEngine
from bot.llm import FakeLLM
from bot.scenario import load_scenario
from bot.storage import Storage
from bot.telegram_bot import Trainer

TMP_ROOT = Path(__file__).resolve().parent.parent / ".tmp"


@pytest.fixture
def store():
    folder = TMP_ROOT / f"trainer-{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True, exist_ok=True)
    storage = Storage(folder / "test.db")
    yield storage
    storage.close()


def _trainer(storage) -> Trainer:
    return Trainer(DialogueEngine(FakeLLM([])), storage, load_scenario(), with_faces=False)


def test_session_id_is_stored_on_the_session(store):
    trainer = _trainer(store)
    session = trainer.start_session(telegram_id=1)

    assert session.session_id is not None
    trainer.persist(telegram_id=1, session=session)


def test_session_survives_process_restart(store):
    first = _trainer(store)
    session = first.start_session(telegram_id=7)
    session.history.append({"role": "user", "content": "Привет"})
    first.persist(telegram_id=7, session=session)

    # Новый экземпляр - как после перезапуска бота: памяти нет, база есть.
    second = _trainer(store)
    loaded = second.get_session(7)

    assert loaded is not None
    assert loaded.session_id == session.session_id
    assert loaded.history[-1] == {"role": "user", "content": "Привет"}


def test_restart_closes_previous_session(store):
    trainer = _trainer(store)
    trainer.start_session(telegram_id=3)
    trainer.start_session(telegram_id=3)

    user_id = store.ensure_user(3)
    active = store.get_active_session(user_id)
    assert active is not None
    assert active.user_turns == 0

    sessions = store.list_sessions(user_id)
    assert [session.finished for session in sessions] == [True, False]


def test_scenario_can_be_chosen(store):
    trainer = _trainer(store)
    session = trainer.start_session(telegram_id=5, scenario_id="reunion_call/ira")

    assert session.scenario.id == "reunion_call/ira"
    assert session.history[0]["content"] == session.scenario.opening

    # После перезапуска сценарий поднимается из базы, а не из памяти.
    restored = _trainer(store).get_session(5)
    assert restored is not None
    assert restored.scenario.id == "reunion_call/ira"


def test_unknown_scenario_is_rejected(store):
    trainer = _trainer(store)
    with pytest.raises(Exception):
        trainer.start_session(telegram_id=6, scenario_id="нет_такого")


IMPRESSION = "Мне легче было говорить, когда в разговоре появилось место для пауз."
IMPRESSION_DETAIL = "место для пауз"

DEBRIEF = json.dumps(
    {
        "impression": IMPRESSION,
        "impression_detail": IMPRESSION_DETAIL,
        "scores": {
            "noticing": 2,
            "questions": 1,
            "validation": 1,
            "no_rescuing": 2,
            "self_expression": 1,
            "care_offer": 1,
        },
        "summary": "Ты заметил и не стал давить.",
        "strengths": ["Ты назвал её состояние вслух."],
        "growth": ["Меньше вопросов подряд."],
        "moments": [],
        "rewrite": {"original": "Успокойся", "better": "Я рядом."},
        "next_time": "Назвать чувство и замолчать.",
    },
    ensure_ascii=False,
)


class FakeMessage:
    """Минимальный Message: хендлеру нужны text, from_user.id и answer()."""

    def __init__(self, text: str, user_id: int = 1) -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id)
        self.bot = None  # _deliver_debrief передаёт target.bot в отчёт владельцу
        self.sent: list[str] = []

    async def answer(self, text: str, **kwargs) -> None:
        self.sent.append(text)


async def test_start_shows_landing_without_scenario(store, monkeypatch):
    """/start - лендинг бота: интро и меню, сценарий не запускается сам."""
    trainer = Trainer(DialogueEngine(FakeLLM([])), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    message = FakeMessage("/start")
    await telegram_bot.cmd_start(message)

    assert trainer.get_session(1) is None
    assert any("тренажёр" in text.lower() for text in message.sent)
    assert any("Проверка анкеты" in text for text in message.sent)


async def test_restart_without_active_scene_offers_profile_confirmation(store, monkeypatch):
    trainer = _trainer(store)
    store.save_player_details(store.ensure_user(1), "Саша", 32, "male")
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    message = FakeMessage("/restart")
    await telegram_bot.cmd_restart(message)

    assert "Саша, 32" in message.sent[-1]
    assert trainer.player_entries[1].purpose == "menu"
    assert trainer.get_session(1) is None


async def test_restart_does_not_relaunch_a_disabled_scenario(store, monkeypatch):
    trainer = _trainer(store)
    trainer.start_session(telegram_id=1, scenario_id="friday_evening/anya")
    store.save_player_details(store.ensure_user(1), "Саша", 32, "male")
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    await telegram_bot.cmd_restart(FakeMessage("/restart"))

    assert trainer.player_entries[1].purpose == "menu"
    assert trainer.player_entries[1].scenario_id is None


@pytest.mark.parametrize("ends_by_persona", [False, True])
async def test_impression_precedes_automatic_debrief(store, monkeypatch, ends_by_persona):
    reply = "На этом всё. [[конец]]" if ends_by_persona else "Ладно."
    llm = FakeLLM([reply, json.dumps({"trust": 0.5}), DEBRIEF])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    session = trainer.start_session(telegram_id=1)
    session.user_turns = 1 if ends_by_persona else session.scenario.turn_limit - 1
    message = FakeMessage("Я рядом. Пусть у нас будет место для пауз.")

    await telegram_bot.on_text(message)

    assert session.finished is True
    assert session.ended_by_persona is ends_by_persona
    impression = (
        f"Впечатление от разговора · {session.scenario.persona.name}\n"
        f"{IMPRESSION} Пока не знаю, хочется ли продолжить общение."
    )
    assert message.sent[-3] == impression
    debrief = store.last_debrief(store.ensure_user(1))
    assert debrief is not None and debrief.startswith("Разбор психолога")
    assert message.sent[-2] == debrief


async def test_finished_scenario_is_reported_to_owner(store, monkeypatch):
    """Каждый завершённый сценарий уходит владельцу: переписка + разбор."""
    llm = FakeLLM(["Ладно.", json.dumps({"trust": 0.5}), DEBRIEF])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    reports: list[str] = []
    monkeypatch.setattr(
        telegram_bot, "_notify_owner", lambda bot, tr, text: reports.append(text)
    )

    session = trainer.start_session(telegram_id=77)
    session.user_turns = session.scenario.turn_limit - 1
    await telegram_bot.on_text(FakeMessage("Я рядом.", user_id=77))

    assert len(reports) == 1
    assert f"tg 77" in reports[0]
    assert "Переписка:" in reports[0] and "Он: Я рядом." in reports[0]
    assert "Разбор:" in reports[0] and "Итог:" in reports[0]


async def test_owner_report_is_not_sent_without_debrief(store, monkeypatch):
    """Без разбора отчёта нет: провал debrief не дублирует владельцу пустоту."""
    llm = FakeLLM(["Ладно.", json.dumps({"trust": 0.5})])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    reports: list[str] = []
    monkeypatch.setattr(
        telegram_bot, "_notify_owner", lambda bot, tr, text: reports.append(text)
    )

    session = trainer.start_session(telegram_id=1)
    session.user_turns = session.scenario.turn_limit - 1
    await telegram_bot.on_text(FakeMessage("Я рядом."))

    assert reports == []


async def test_finish_does_not_repeat_an_automatic_debrief(store, monkeypatch):
    llm = FakeLLM(["Ладно.", json.dumps({"trust": 0.5}), DEBRIEF])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    session = trainer.start_session(telegram_id=1)
    session.user_turns = session.scenario.turn_limit - 1
    await telegram_bot.on_text(FakeMessage("Я рядом. Пусть у нас будет место для пауз."))

    message = FakeMessage("/finish")
    await telegram_bot.cmd_finish(message)

    assert any("уже" in text.lower() for text in message.sent)
    # Второй разбор не записан и лишний запрос к модели не ушёл.
    assert len(llm.calls) == 3


async def test_debrief_is_not_delivered_twice(store, monkeypatch):
    """Прямой повторный вызов разбора - no-op: ни запроса, ни дубля текста."""
    llm = FakeLLM([DEBRIEF])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    session = trainer.start_session(telegram_id=1)
    session.user_turns = 3
    await telegram_bot.cmd_finish(FakeMessage("/finish"))
    second = FakeMessage("x")
    await telegram_bot._deliver_debrief(second, trainer, 1, session)

    assert len(llm.calls) == 1
    assert second.sent == []


async def test_finish_retries_failed_debrief_without_repeating_impression(store, monkeypatch):
    llm = FakeLLM([DEBRIEF])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)
    session.history.append({"role": "user", "content": "Пусть у нас будет место для пауз."})
    session.user_turns = 1

    class InterruptedMessage(FakeMessage):
        async def answer(self, text, **kwargs):
            if text.startswith("Разбор"):
                raise ConnectionError("send failed")
            await super().answer(text, **kwargs)

    first = InterruptedMessage("/finish")
    with pytest.raises(ConnectionError, match="send failed"):
        await telegram_bot.cmd_finish(first)
    second = FakeMessage("/finish")
    await telegram_bot.cmd_finish(second)

    assert first.sent[-1].endswith(f"{IMPRESSION} Пока не знаю, хочется ли продолжить общение.")
    assert second.sent[0].startswith("Разбор психолога")
    assert all(IMPRESSION not in text for text in second.sent)
    assert len(llm.calls) == 1


@pytest.mark.parametrize("impression", [
    None,
    "Мне показалось, что ты ужасный человек.",
    "Я поняла, что он ужасный человек.",
    "Мне понравилась тема. Потом разговор стал напряжённым. В конце я выдохнула.",
])
async def test_finish_uses_neutral_impression_if_model_output_is_unsuitable(
    store, monkeypatch, impression
):
    payload = json.loads(DEBRIEF)
    payload["impression"] = impression
    trainer = Trainer(
        DialogueEngine(FakeLLM([json.dumps(payload)])), store, load_scenario(), with_faces=False
    )
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)
    session.user_turns = 1
    message = FakeMessage("/finish")

    await telegram_bot.cmd_finish(message)

    assert message.sent[-3].endswith(
        "Мне нужно немного времени, чтобы осмыслить этот разговор. "
        "Пока не знаю, хочется ли продолжить общение."
    )
    assert message.sent[-2].startswith("Разбор психолога")


@pytest.mark.parametrize(
    ("impression", "detail", "satisfaction", "continuation", "expected"),
    [
        (
            "Мне понравилось, как мы разговорились о путешествиях", "путешествия",
            "enjoyed", "eager_call",
            "Мне понравилось, как мы разговорились о путешествиях. С нетерпением жду звонка.",
        ),
        (
            "Было скучно, когда мы опять вернулись к теме дождя.", "теме дождя", "bored", "decline",
            "Было скучно, когда мы опять вернулись к теме дождя. Мне не хочется продолжать общение.",
        ),
        (
            "Мне было скучно, как только ты вернулся к теме дождя.", "дождь", "bored", "decline",
            "Мне было скучно обсуждать тему «дождь». Мне не хочется продолжать общение.",
        ),
        (
            "Мне понравилось обсуждать горные лыжи.", "горные лыжи", "enjoyed", "open",
            "Мне понравился разговор. Мне было бы интересно пообщаться ещё.",
        ),
        (
            "Мне просто понравилась беседа.", "путешествия", "enjoyed", "open",
            "Мне понравилось, когда мы заговорили на тему «путешествия». Мне было бы интересно пообщаться ещё.",
        ),
        (
            "Я разозлилась, когда спорили о разделении счёта.", "разделение счёта", "upset", "firm_decline",
            "Я разозлилась, когда спорили о разделении счёта. Я точно не хочу продолжать общение.",
        ),
        (
            "Мне было неловко возвращаться к разделению счёта.", "разделение счёта", "mixed", "willing_meeting",
            "Мне было неловко возвращаться к разделению счёта. Увидимся, как договорились.",
        ),
    ],
)
async def test_finish_explains_willingness_using_a_detail_from_the_current_conversation(
    store, monkeypatch, impression, detail, satisfaction, continuation, expected
):
    payload = json.loads(DEBRIEF)
    payload.update(
        impression=impression, impression_detail=detail,
        satisfaction=satisfaction, continuation=continuation,
    )
    trainer = Trainer(
        DialogueEngine(FakeLLM([json.dumps(payload)])), store, load_scenario(), with_faces=False
    )
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)
    session.previous = [{"role": "user", "content": "А как насчёт обсудить горные лыжи?"}]
    session.history.extend([
        {"role": "user", "content": "Расскажи о путешествиях."},
        {"role": "assistant", "content": "Мы снова вернулись к теме дождя. Созвонимся завтра?"},
        {"role": "user", "content": "Да, позвоню завтра."},
        {"role": "assistant", "content": "На следующей встрече заранее обсудим разделение счёта."},
    ])
    session.user_turns = 2
    message = FakeMessage("/finish")

    await telegram_bot.cmd_finish(message)

    assert message.sent[-3].splitlines()[-1] == expected
    assert message.sent[-2].startswith("Разбор психолога")


@pytest.mark.parametrize("detail", ["ночные поездки", "горные лыжи", None])
async def test_finish_repairs_the_impression_using_the_current_conversation(
    store, monkeypatch, detail
):
    payload = json.loads(DEBRIEF)
    payload.update(
        impression="Мне понравилось, как ты заговорил про ночные поездки.",
        impression_detail=detail,
        satisfaction="enjoyed",
        continuation="eager_call",
    )
    llm = FakeLLM([
        json.dumps(payload),
        json.dumps({
            "impression": "Мне понравилось, как мы заговорили про ночные поездки.",
            "impression_detail": "ночные поездки",
        }),
    ])
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)
    session.history.append({"role": "user", "content": "Люблю ночные поездки."})
    session.user_turns = 1
    message = FakeMessage("/finish")

    await telegram_bot.cmd_finish(message)

    assert message.sent[-3].splitlines()[-1] == (
        "Мне понравилось, как мы заговорили про ночные поездки. С нетерпением жду звонка."
    )
    assert message.sent[-2].startswith("Разбор психолога")
    assert len(llm.calls) == 2


async def test_crisis_message_closes_session_in_database(store, monkeypatch):
    """После кризисного сообщения сессия закрыта и в памяти, и в базе.

    Иначе следующий текст продолжил бы сцену сразу после сообщения о помощи.
    """
    trainer = Trainer(DialogueEngine(FakeLLM([])), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)

    message = FakeMessage("Я больше не хочу жить")
    await telegram_bot.on_text(message)

    assert session.finished is True
    assert store.get_active_session(store.ensure_user(1)) is None
    assert any("112" in text for text in message.sent)


async def test_rapid_messages_of_one_user_are_serialized(store, monkeypatch):
    """Два быстрых сообщения обрабатываются по порядку, а не вперемешку.

    aiogram запускает апдейты конкурентно (handle_as_tasks=True): без замка
    на пользователя второй ход вклинивается до ответа на первый.
    """
    import asyncio

    class SlowLLM:
        """Первый ответ задерживается: без замка второй закончится раньше."""

        def __init__(self) -> None:
            self.calls = 0

        async def complete(self, messages, *, json_mode=False, temperature=0.8):
            self.calls += 1
            if self.calls == 1:
                await asyncio.sleep(0.05)
            if json_mode:
                return json.dumps({"mood": "спокойно"})
            return "Ладно."

        async def aclose(self) -> None:
            return None

    llm = SlowLLM()
    trainer = Trainer(DialogueEngine(llm), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1)

    await asyncio.gather(
        telegram_bot.on_text(FakeMessage("Первое")),
        telegram_bot.on_text(FakeMessage("Второе")),
    )

    roles = [m["role"] for m in session.history]
    # Строгое чередование после opening: ответы не перемешались.
    assert roles == ["assistant", "user", "assistant", "user", "assistant"]
    assert session.user_turns == 2


async def test_crisis_bio_stops_profile_flow(store, monkeypatch):
    """Кризисная фраза в тексте анкеты останавливает флоу, а не идёт в разбор."""
    trainer = Trainer(DialogueEngine(FakeLLM([])), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    flow = trainer.start_profile_flow(1)
    trainer.save_flow(flow, name="Саша", age=32, phase="bio")

    message = FakeMessage("Живу один, всё надоело, хочу умереть")
    await telegram_bot.on_profile_text(message)

    assert trainer.get_profile_flow(1) is None
    assert any("112" in text for text in message.sent)


class FakeMediaMessage:
    """Медиа-сообщение: фото/голосовое есть, текста нет."""

    def __init__(self, user_id: int = 1) -> None:
        self.from_user = SimpleNamespace(id=user_id)
        self.bot = None
        self.sent: list[str] = []
        self.photo = [SimpleNamespace(file_id="f1")]
        self.media_group_id = None
        self.voice = SimpleNamespace(duration=1)
        self.sticker = None

    async def answer(self, text: str, **kwargs) -> None:
        self.sent.append(text)


async def test_media_in_dialogue_gets_heroine_reply(store, monkeypatch):
    """Фото при живой сцене: героиня в роли жалуется на сеть и просит описать.

    Реплика генерируется в её голосе, ход игрока не списывается, а вложение
    остаётся в стенограмме как «(прислал фотографию)» - разбор увидит.
    """
    reply = "Не грузится ничего, сеть тут отвратительная. Что там? Расскажи словами."
    trainer = Trainer(
        DialogueEngine(FakeLLM([reply, reply])), store, load_scenario(), with_faces=False
    )
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    session = trainer.start_session(telegram_id=1, scenario_id="first_message/vera")
    turns_before = session.user_turns

    photo = FakeMediaMessage()
    await telegram_bot.on_photo(photo)
    assert any("Расскажи словами" in text for text in photo.sent)
    session = trainer.get_session(1)
    assert session.user_turns == turns_before  # медиа - не ход игрока
    assert session.history[-1]["content"] == reply
    assert "(прислал фотографию)" in session.history[-2]["content"]

    voice = FakeMediaMessage()
    await telegram_bot.on_other_media(voice)
    assert any("Что там" in text for text in voice.sent)


async def test_media_fallback_when_llm_fails(store, monkeypatch):
    """Модель молчит - героиня всё же отвечает: шаблон про плохой интернет."""
    trainer = Trainer(DialogueEngine(FakeLLM([])), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    trainer.start_session(telegram_id=1, scenario_id="first_message/vera")

    photo = FakeMediaMessage()
    await telegram_bot.on_photo(photo)
    assert any("не грузится" in text for text in photo.sent)

    session = trainer.get_session(1)
    assert session.history[-2]["content"].startswith("<реплика_игрока>")


async def test_media_without_session_stays_silent(store, monkeypatch):
    """Без сцены и без флоу анкеты медиа по-прежнему игнорируется."""
    trainer = Trainer(DialogueEngine(FakeLLM([])), store, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)

    message = FakeMediaMessage()
    await telegram_bot.on_other_media(message)
    assert message.sent == []
