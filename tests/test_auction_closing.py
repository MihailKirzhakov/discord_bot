"""
Тесты завершения аукциона: ставка из модалки, открытой до конца аукциона,
не должна приниматься после завершения (инцидент 22.12.2026), а ставка,
продлившая таймер, пока таймер ждал блокировку, не должна потеряться.
"""
import asyncio
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bot'))
_DB_DIR = tempfile.mkdtemp(prefix='auc-test-')
os.environ['DATABASE_URL'] = f'sqlite+aiosqlite:///{_DB_DIR}/test.db'
for _name in (
    'TOKEN', 'DEBUG_SERVER_ID', 'APPLICATION_CHANNEL_ID',
    'RCD_APPLICATION_CHANNEL_ID', 'PVE_CHANNEL_ID', 'PVE_APP_CHANNEL_ID',
):
    os.environ[_name] = '0'

from auction import auc_buttons  # noqa: E402

NAME = 'Тестовый аукцион'
AUC_ID = 42


def _reset():
    auc_buttons.final_time.clear()
    auc_buttons.auc_id_by_name.clear()
    auc_buttons.closing_auctions.clear()
    auc_buttons.auc_locks.clear()
    auc_buttons.channel_last_message_dict.clear()


def test_auction_open_only_before_end_and_not_closing():
    _reset()
    auc_buttons.auc_id_by_name[NAME] = AUC_ID
    auc_buttons.final_time[NAME] = datetime.now() + timedelta(minutes=5)
    assert auc_buttons.is_auction_open(NAME, AUC_ID)
    # Модалка от другого аукциона с тем же названием
    assert not auc_buttons.is_auction_open(NAME, AUC_ID + 1)

    auc_buttons.closing_auctions.add(NAME)
    assert not auc_buttons.is_auction_open(NAME, AUC_ID)

    auc_buttons.closing_auctions.clear()
    auc_buttons.final_time[NAME] = datetime.now() - timedelta(seconds=1)
    assert not auc_buttons.is_auction_open(NAME, AUC_ID)

    # После завершения состояние аукциона удалено
    _reset()
    assert not auc_buttons.is_auction_open(NAME, AUC_ID)


def test_timer_respects_extension_made_while_waiting_for_lock(monkeypatch):
    _reset()
    auc_buttons.auc_id_by_name[NAME] = AUC_ID
    auc_buttons.final_time[NAME] = datetime.now() - timedelta(milliseconds=1)
    stops: list[datetime] = []

    async def fake_auto_stop(**kwargs):
        stops.append(datetime.now())
        auc_buttons.final_time.pop(NAME, None)

    monkeypatch.setattr(auc_buttons, 'auto_stop_auc', fake_auto_stop)

    async def scenario():
        lock = auc_buttons.get_auc_lock(NAME)
        await lock.acquire()  # ставка держит блокировку
        timer = asyncio.create_task(
            auc_buttons.check_timer(
                view=None,
                user_mention='',
                name_auc=NAME,
                lot_amount=1,
                final_time=auc_buttons.final_time,
                button_mentions={}
            )
        )
        await asyncio.sleep(0.05)
        assert not stops  # таймер ждёт блокировку
        extended_to = datetime.now() + timedelta(seconds=0.8)
        auc_buttons.final_time[NAME] = extended_to  # ставка продлила аукцион
        lock.release()
        await asyncio.wait_for(timer, timeout=5)
        return extended_to

    extended_to = asyncio.run(scenario())
    assert len(stops) == 1
    assert stops[0] >= extended_to
