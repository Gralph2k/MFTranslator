import json
from types import SimpleNamespace

import pytest

from bot import telegram_bot
from bot.engine import DialogueEngine
from bot.heroines import heroine_for
from bot.llm import FakeLLM
from bot.profile_check import consultant_messages, photo_system_prompt
from bot.prompts import persona_system_prompt, rules_text
from bot.scenario import load_scenario
from bot.state import PersonaState
from bot.storage import Storage


def test_player_details_are_saved_separately_from_profile_review(tmp_path):
    path = tmp_path / "bot.db"
    storage = Storage(path)
    player = storage.ensure_user(123)
    storage.save_player_details(player, "Анна", 31, "female")
    check_id = storage.create_profile_check(player)
    storage.update_profile_check(check_id, phase="abandoned")
    storage.close()

    storage = Storage(path)
    details = storage.get_player_details(player)
    assert (details.name, details.age, details.gender) == ("Анна", 31, "female")
    assert storage.last_completed_profile(player) is None
    storage.close()


def test_catalog_and_opening_for_vladimir():
    scenario = load_scenario("first_message/vladimir")
    assert scenario.persona.gender == "male"
    assert heroine_for(scenario.id).scenarios == (
        "first_message/vladimir", "first_call/vladimir", "first_date/vladimir",
    )
    assert len(scenario.greetings) >= 3
    greeting = "Привет! Как прошла твоя велопоездка?"
    session = DialogueEngine(None).start(scenario, opening=greeting)
    assert session.history == [{"role": "assistant", "content": greeting}]
    assert session.user_turns == 0
    assert "Владимир напишет первым" in rules_text(scenario)


@pytest.mark.parametrize("stage, offer", [("first_message", "созвон"), ("first_call", "встречу")])
def test_invitation_requires_window_and_reciprocal_interest(stage, offer):
    scenario = load_scenario(f"{stage}/vladimir")
    warm = PersonaState(mood="тепло", trust=0.7, openness=0.6, energy=0.6)
    cold = PersonaState(mood="прохладно", trust=0.3, openness=0.2, energy=0.6)
    for left in (3, 2):
        prompt = persona_system_prompt(scenario, warm, turns_left=left)
        assert f"предложи {offer}" in prompt
        assert "встречный интерес" in prompt
    for state, left in [(cold, 3), (warm, 4), (warm, 1)]:
        assert f"предложи {offer}" not in persona_system_prompt(scenario, state, turns_left=left)


def test_early_call_invitation_is_allowed_after_a_clear_hint_in_chat_only():
    state = PersonaState(mood="тепло", trust=0.7, openness=0.6, energy=0.6)
    chat = load_scenario("first_message/vladimir")
    call = load_scenario("first_call/vladimir")
    early_chat = persona_system_prompt(chat, state, turns_left=5)

    assert "можешь предложить созвон раньше" in early_chat
    assert "явно подводит к созвону" in early_chat
    assert "самостоятельно не предлагай созвон до окна" in early_chat
    assert "можешь предложить созвон раньше" not in persona_system_prompt(chat, state, turns_left=1)
    assert "можешь предложить созвон раньше" not in persona_system_prompt(call, state, turns_left=5)


def test_vladimir_can_own_follow_up_if_the_meeting_should_wait():
    state = PersonaState(mood="тепло", trust=0.7, openness=0.6, energy=0.6)
    call = load_scenario("first_call/vladimir")
    chat = load_scenario("first_message/vladimir")

    prompt = persona_system_prompt(call, state, turns_left=3)
    assert "сам напишешь после её возвращения" in prompt
    assert "получи её согласие" in prompt
    assert "не проси её сначала написать" in prompt
    assert "сам напишешь после её возвращения" not in persona_system_prompt(chat, state, turns_left=3)
    assert "сам напишешь после её возвращения" not in persona_system_prompt(call, state, turns_left=5)
    assert "договорённость списаться позже" in next(item.what for item in call.rubric if item.id == "next_step")


def test_male_prompt_uses_the_characters_own_relationship_history():
    vladimir = load_scenario("first_date/vladimir")
    nikolay = load_scenario("first_date/nikolay")

    vladimir_prompt = persona_system_prompt(vladimir, PersonaState.from_mapping(vladimir.initial_state))
    nikolay_prompt = persona_system_prompt(nikolay, PersonaState.from_mapping(nikolay.initial_state))

    assert "развёлся пять лет назад" in vladimir_prompt
    assert "Долгих отношений у него ещё не было" in nikolay_prompt
    assert "развод" not in nikolay_prompt


@pytest.mark.parametrize(
    "text, player_signal, invites_to_call, replacement, expected",
    [
        ("Сегодня я свободна, хочу почитать.", "", True,
         "Что тебе нравится читать в такие вечера?", "Что тебе нравится читать в такие вечера?"),
        ("Сегодня я свободна, хочу почитать.", "", False,
         "Что тебе нравится читать в такие вечера?", "Что тебе нравится читать в такие вечера?"),
        ("Сегодня я свободна, хочу почитать.", "", False, "",
         "Мне тоже приятно с тобой переписываться. Расскажи ещё немного."),
        ("У нас только этот вечер. Намёк понял?", "У нас только этот вечер. Намёк понял?", True,
         "", "Может, созвонимся сегодня?"),
    ],
)
async def test_early_invitation_checks_the_actual_hints_before_sending(
    text, player_signal, invites_to_call, replacement, expected,
):
    scenario = load_scenario("first_message/vladimir")
    validation = json.dumps({
        "invites_to_call": invites_to_call,
        "clear_signal": player_signal,
        "replacement": replacement,
    })
    llm = FakeLLM(["Может, созвонимся сегодня?", validation, '{"ended": false}'])
    engine = DialogueEngine(llm)
    session = engine.start(scenario)
    session.user_turns = 4
    assert await engine.reply(session, text) == expected
    assert session.history[-1] == {"role": "assistant", "content": expected}
    assert session.user_turns == 5
    assert "Проверь раннее приглашение" in llm.calls[1]["messages"][0]["content"]


def test_profile_prompts_use_the_players_gender():
    assert "Женщина прислала" in consultant_messages("Анна", 31, "Люблю походы", gender="female")[0]["content"]
    assert "Женщина прислала" in photo_system_prompt(gender="female")


class Message:
    def __init__(self, text="", user_id=12):
        self.text = text
        self.from_user = SimpleNamespace(id=user_id)
        self.sent = []

    async def answer(self, text, reply_markup=None):
        self.sent.append((text, reply_markup))


class Callback:
    def __init__(self, message, data):
        self.message = message
        self.from_user = message.from_user
        self.data = data

    async def answer(self):
        pass


def action(message, text):
    return next(
        button.callback_data for row in message.sent[-1][1].inline_keyboard
        for button in row if button.text == text
    )


@pytest.fixture
def telegram(tmp_path, monkeypatch):
    storage = Storage(tmp_path / "bot.db")
    llm = FakeLLM([])
    trainer = telegram_bot.Trainer(DialogueEngine(llm), storage, load_scenario(), with_faces=False)
    monkeypatch.setattr(telegram_bot, "_trainer_instance", trainer)
    yield trainer
    storage.close()


@pytest.mark.parametrize("gender, scenario", [("male", "first_message/vladimir"), ("female", "first_call/vera")])
async def test_same_gender_refuses_before_start_and_finish_has_nothing_to_review(telegram, gender, scenario):
    player = telegram.storage.ensure_user(12)
    telegram.storage.save_player_details(player, "Саша", 32, gender)
    prior = telegram.start_session(12, "first_message/eva")
    prior.user_turns = 1
    telegram.persist(12, prior)
    message = Message()
    await telegram_bot._begin(message, telegram, 12, scenario)

    assert "я знакомлюсь" in message.sent[0][0].lower()
    assert telegram.get_session(12) is None
    assert telegram.storage.get_session(prior.session_id).finished
    await telegram_bot.cmd_finish(message)
    assert telegram.engine.llm.calls == []


async def test_new_player_completes_details_then_sees_opening(telegram):
    entry = Message()
    await telegram_bot._begin(entry, telegram, 12, "first_message/vladimir")
    assert telegram.get_session(12) is None
    identity = Message("Анна, 31")
    await telegram_bot.on_profile_text(identity)
    await telegram_bot.on_player_details(Callback(identity, action(identity, "Женщина")))

    session = telegram.get_session(12)
    greeting = identity.sent[-1][0]
    assert greeting in session.scenario.greetings
    assert session.user_turns == 0
    assert telegram.storage.get_session(session.session_id).history[0]["content"] == greeting


async def test_legacy_profile_seeds_details_and_personalizes_opening(telegram):
    user_id = telegram.storage.ensure_user(12)
    check = telegram.storage.create_profile_check(user_id)
    telegram.storage.update_profile_check(
        check, name="Анна", age=31, bio="На выходных люблю походы с палаткой.", phase="done", completed=1,
    )
    greeting = "Привет! Где ты чаще выбираешься в походы?"
    telegram.engine.llm = FakeLLM([json.dumps({"detail": "походы с палаткой", "greeting": greeting})])
    message = Message()
    await telegram_bot._begin(message, telegram, 12, "first_message/vladimir")
    assert "Анна, 31" in message.sent[-1][0]
    await telegram_bot.on_player_details(Callback(message, action(message, "Подтвердить")))
    await telegram_bot.on_player_details(Callback(message, action(message, "Женщина")))
    assert message.sent[-1][0] == greeting
    assert telegram.get_session(12).history[0]["content"] == greeting


async def test_restart_shows_edit_option_and_uses_edited_details(telegram):
    player = telegram.storage.ensure_user(12)
    telegram.storage.save_player_details(player, "Анна", 31, "female")
    telegram.start_session(12, "first_message/vladimir")
    message = Message("/restart")
    await telegram_bot.cmd_restart(message)
    await telegram_bot.on_player_details(Callback(message, action(message, "Изменить данные")))
    message.text = "Аня, 32"
    await telegram_bot.on_profile_text(message)
    await telegram_bot.on_player_details(Callback(message, action(message, "Женщина")))
    assert telegram.storage.get_player_details(player).name == "Аня"
    assert telegram.get_session(12).history[0]["content"] in telegram.get_session(12).scenario.greetings


async def test_repeat_profile_review_can_change_details_and_uses_new_gender(telegram):
    player = telegram.storage.ensure_user(12)
    telegram.storage.save_player_details(player, "Саша", 30, "male")
    message = Message("/check")
    await telegram_bot.cmd_check(message)
    await telegram_bot.on_player_details(Callback(message, action(message, "Изменить данные")))
    message.text = "Анна, 31"
    await telegram_bot.on_profile_text(message)
    await telegram_bot.on_player_details(Callback(message, action(message, "Женщина")))
    check = telegram.storage.get_active_profile_check(player)
    assert (check.name, check.age, check.phase) == ("Анна", 31, "bio")
    message.text = "Люблю велосипед и поездки с палаткой."
    await telegram_bot.on_profile_text(message)
    assert "Женщина прислала" in telegram.engine.llm.calls[0]["messages"][0]["content"]


async def test_greeting_falls_back_when_model_invents_detail():
    scenario = load_scenario("first_message/vladimir")
    llm = FakeLLM([json.dumps({"detail": "гольф", "greeting": "Привет! Где играешь в гольф?"})])
    greeting = await DialogueEngine(llm).choose_greeting(scenario, "Люблю поездки с палаткой.")
    assert greeting in scenario.greetings


@pytest.mark.parametrize(
    "before, after, offer",
    [
        ("first_message/vladimir", "first_call/vladimir", "Созвонимся завтра в семь?"),
        ("first_message/nikolay", "first_call/nikolay", "Созвонимся завтра в семь?"),
        ("first_call/nikolay", "first_date/nikolay", "Встретимся завтра в семь?"),
    ],
)
async def test_agreed_transition_is_closed_and_kept_as_previous_dialogue(telegram, before, after, offer):
    telegram.engine.llm = FakeLLM([
        "Договорились, до завтра!\n[[договорились]]",
        '{"trust": 0.7, "openness": 0.55, "ended": true}',
        '{"scores": {}}',
    ])
    player = telegram.storage.ensure_user(12)
    telegram.storage.save_player_details(player, "Анна", 31, "female")
    session = telegram.start_session(12, before, opening="Привет!")
    session.history.append({"role": "assistant", "content": offer})
    reply = await telegram.engine.reply(session, "Да, завтра в семь удобно.")
    assert reply == "Договорились, до завтра!"
    assert session.is_over and not session.ended_by_persona
    telegram.persist(12, session)
    restarted = telegram_bot.Trainer(telegram.engine, telegram.storage, load_scenario(), with_faces=False)
    restored = restarted.get_session(12)
    assert restored is not None and restored.is_over
    debrief = await restarted.engine.debrief(restored)
    restarted.persist(12, restored)
    restarted.storage.save_debrief(restored.session_id, debrief.render(restored.scenario))

    following = restarted.start_session(12, after)
    assert following.previous == session.history
