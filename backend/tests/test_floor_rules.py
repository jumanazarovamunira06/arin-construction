"""7A.3: floor status changes (start / progress / accept / stop / resume) and their rules."""
import threading
import time

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from accounts.serializers import RegistrationSerializer
from management.models import Floor, FloorStateError
from registration_payload import registration_data
from sites.models import ConstructionSite

pytestmark = pytest.mark.django_db
REASON = "Armatura sertifikati yo'q."


def approved_site():
    serializer = RegistrationSerializer(data=registration_data())
    assert serializer.is_valid(), serializer.errors
    site = serializer.save()
    admin = get_user_model().objects.create_superuser(username="boss", password="Str0ngPass!")
    return ConstructionSite.review(site.id, admin, approve=True)


@pytest.fixture
def site(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return approved_site()


def state(site, number):
    floor = Floor.objects.get(site=site, number=number)
    return floor.status, floor.progress


def finish(site, number):
    """An active floor reaches 100 % and is accepted (acceptance needs 100 %)."""
    Floor.set_progress(site.id, number, 100)
    return Floor.accept(site.id, number)


def accept_up_to(site, last):
    for n in range(1, last + 1):
        Floor.start(site.id, n)
        finish(site, n)


# --- start ---------------------------------------------------------------------------

def test_first_floor_can_start(site):
    floor = Floor.start(site.id, 1)
    assert (floor.status, floor.progress) == ("active", 0) and floor.started_at is not None
    assert state(site, 1) == ("active", 0)


def test_upper_floor_cannot_start_before_the_one_below_is_accepted(site):
    with pytest.raises(FloorStateError) as exc:
        Floor.start(site.id, 2)
    assert str(exc.value) == "Avval 1-qavat qabul qilinishi kerak."
    Floor.start(site.id, 1)
    with pytest.raises(FloorStateError):
        Floor.start(site.id, 2)            # floor 1 is only active, not accepted
    assert state(site, 2) == ("plan", 0)


def test_stopped_floor_blocks_the_floor_above(site):
    Floor.start(site.id, 1)
    Floor.stop(site.id, 1, REASON)
    with pytest.raises(FloorStateError, match="Avval 1-qavat"):
        Floor.start(site.id, 2)


def test_after_acceptance_the_next_floor_can_start_while_others_stay_active(site):
    accept_up_to(site, 1)
    Floor.start(site.id, 2)
    finish(site, 2)
    Floor.start(site.id, 3)
    assert [state(site, n)[0] for n in (1, 2, 3, 4)] == ["done", "done", "active", "plan"]


@pytest.mark.parametrize("setup", ["active", "done"])
def test_started_floor_cannot_start_again(site, setup):
    Floor.start(site.id, 1)
    if setup == "done":
        finish(site, 1)
    with pytest.raises(FloorStateError, match="faqat rejadagi qavatni boshlash mumkin"):
        Floor.start(site.id, 1)


def test_unknown_floor_number_raises_does_not_exist(site):
    with pytest.raises(Floor.DoesNotExist):
        Floor.start(site.id, site.floors + 1)


# --- progress ------------------------------------------------------------------------

def test_progress_can_go_up_and_be_corrected_down(site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 60)
    Floor.set_progress(site.id, 1, 45)
    assert state(site, 1) == ("active", 45)


@pytest.mark.parametrize("value", [-1, 101, 150, 50.5, "50", True, None])
def test_progress_outside_0_100_or_not_an_integer_is_refused(site, value):
    Floor.start(site.id, 1)
    with pytest.raises(ValidationError) as exc:
        Floor.set_progress(site.id, 1, value)
    assert "0 dan 100 gacha" in exc.value.message_dict["progress"][0]
    assert state(site, 1) == ("active", 0)


@pytest.mark.parametrize("setup", ["plan", "stopped", "done"])
def test_progress_changes_only_on_an_active_floor(site, setup):
    if setup != "plan":
        Floor.start(site.id, 1)
        Floor.stop(site.id, 1, REASON) if setup == "stopped" else finish(site, 1)
    with pytest.raises(FloorStateError, match="faqat jarayondagi qavatda"):
        Floor.set_progress(site.id, 1, 10)


# --- accept --------------------------------------------------------------------------

def test_progress_100_keeps_the_floor_active_until_it_is_accepted(site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 100)
    assert state(site, 1) == ("active", 100)
    floor = Floor.accept(site.id, 1)
    assert (floor.status, floor.progress) == ("done", 100) and floor.accepted_at is not None


@pytest.mark.parametrize("progress", [0, 1, 99])
def test_accepting_below_100_percent_is_refused_and_nothing_changes(site, progress):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, progress)
    with pytest.raises(ValidationError) as exc:
        Floor.accept(site.id, 1)
    assert exc.value.message_dict == {"progress": ["Qavatni qabul qilish uchun bajarilish 100% bo'lishi kerak."]}
    floor = Floor.objects.get(site=site, number=1)
    assert (floor.status, floor.progress, floor.accepted_at) == ("active", progress, None)


def test_progress_lowered_from_100_blocks_acceptance_again(site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 100)
    Floor.set_progress(site.id, 1, 90)
    with pytest.raises(ValidationError):
        Floor.accept(site.id, 1)


@pytest.mark.parametrize("setup", ["plan", "stopped", "done"])
def test_only_an_active_floor_can_be_accepted(site, setup):
    if setup != "plan":
        Floor.start(site.id, 1)
        Floor.stop(site.id, 1, REASON) if setup == "stopped" else finish(site, 1)
    with pytest.raises(FloorStateError) as exc:
        Floor.accept(site.id, 1)
    assert "faqat jarayondagi qavatni qabul qilish mumkin" in str(exc.value)


def test_refusal_message_names_the_current_status(site):
    Floor.start(site.id, 1)
    Floor.stop(site.id, 1, REASON)
    with pytest.raises(FloorStateError) as exc:
        Floor.accept(site.id, 1)
    assert str(exc.value) == "1-qavat hozir «To'xtatilgan» holatida: faqat jarayondagi qavatni qabul qilish mumkin."


# --- stop / resume -------------------------------------------------------------------

def test_stop_keeps_progress_and_stores_trimmed_reason(site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 40)
    floor = Floor.stop(site.id, 1, f"  {REASON}  ")
    assert (floor.status, floor.progress, floor.stop_reason) == ("stopped", 40, REASON)


@pytest.mark.parametrize("reason", ["", "    ", "abcd", None, "x" * 1001, 12345, ["Armatura yo'q"]])
def test_stop_needs_a_reason_of_5_to_1000_chars(site, reason):
    Floor.start(site.id, 1)
    with pytest.raises(ValidationError) as exc:
        Floor.stop(site.id, 1, reason)
    assert "sababini yozing" in exc.value.message_dict["reason"][0]
    assert state(site, 1) == ("active", 0)


@pytest.mark.parametrize("setup", ["plan", "stopped", "done"])
def test_only_an_active_floor_can_be_stopped(site, setup):
    if setup != "plan":
        Floor.start(site.id, 1)
        Floor.stop(site.id, 1, REASON) if setup == "stopped" else finish(site, 1)
    with pytest.raises(FloorStateError, match="faqat jarayondagi qavatni to'xtatish mumkin"):
        Floor.stop(site.id, 1, REASON)


def test_resume_returns_to_active_with_progress_and_clears_reason(site):
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 40)
    Floor.stop(site.id, 1, REASON)
    floor = Floor.resume(site.id, 1)
    assert (floor.status, floor.progress, floor.stop_reason) == ("active", 40, "")


@pytest.mark.parametrize("setup", ["plan", "active", "done"])
def test_only_a_stopped_floor_can_be_resumed(site, setup):
    if setup != "plan":
        Floor.start(site.id, 1)
        if setup == "done":
            finish(site, 1)
    with pytest.raises(FloorStateError, match="faqat to'xtatilgan qavatni davom ettirish mumkin"):
        Floor.resume(site.id, 1)


def test_floors_of_another_site_are_not_affected(site):
    Floor.start(site.id, 1)
    assert Floor.objects.exclude(site=site).count() == 0
    assert Floor.objects.filter(site=site, status="plan").count() == site.floors - 1


# --- two requests at the same moment ---------------------------------------------------

@pytest.mark.django_db(transaction=True)  # real commits, so two connections can see each other
def test_concurrent_accept_and_stop_only_first_wins(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    site = approved_site()
    Floor.start(site.id, 1)
    Floor.set_progress(site.id, 1, 100)
    first_has_lock = threading.Barrier(2)
    results = {}

    def accept_first():
        try:
            with transaction.atomic():
                Floor.objects.select_for_update().get(site=site, number=1)   # holds the row lock...
                first_has_lock.wait()
                time.sleep(0.5)                                              # ...while the stop waits
                Floor.accept(site.id, 1)
            results["accept"] = "done"
        finally:
            connection.close()

    def stop_second():
        try:
            first_has_lock.wait()
            Floor.stop(site.id, 1, REASON)
            results["stop"] = "stopped"
        except FloorStateError:
            results["stop"] = "refused"
        finally:
            connection.close()

    threads = [threading.Thread(target=accept_first), threading.Thread(target=stop_second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert results == {"accept": "done", "stop": "refused"}
    assert state(site, 1) == ("done", 100)


# --- 7A.5: the advertised actions match the real rules -------------------------------
# The page shows buttons from Floor.actions(); a mismatch means a button that always fails
# or an allowed action with no button. Every action is tried on every floor and compared.

class _Undo(Exception):
    """Raised to roll back one trial action."""


TRIALS = {
    "start": lambda s, n: Floor.start(s, n),
    "progress": lambda s, n: Floor.set_progress(s, n, 50),
    "accept": lambda s, n: Floor.accept(s, n),
    "stop": lambda s, n: Floor.stop(s, n, REASON),
    "resume": lambda s, n: Floor.resume(s, n),
}


def allowed_in_practice(site, number) -> list[str]:
    allowed = []
    for name, trial in TRIALS.items():
        try:
            with transaction.atomic():
                trial(site.id, number)
                raise _Undo
        except _Undo:
            allowed.append(name)
        except (FloorStateError, ValidationError):   # accepting below 100 % is a ValidationError
            pass
    return allowed


def advertised(site, number) -> list[str]:
    floors = {f.number: f for f in Floor.objects.filter(site=site)}
    done = {n for n, f in floors.items() if f.status == "done"}
    return sorted(floors[number].actions(below_done=number - 1 in done))


def check_floors(site, numbers) -> dict:
    """{number: actions} after asserting the advertised and the real actions agree for each floor."""
    real = {n: sorted(allowed_in_practice(site, n)) for n in numbers}
    assert real == {n: advertised(site, n) for n in numbers}
    return real


def test_advertised_actions_match_the_rules_in_every_state(site):
    # fresh site: only floor 1 can start
    assert check_floors(site, (1, 2)) == {1: ["start"], 2: []}
    # 1 and 2 accepted, 3 active, 4 waits for 3
    accept_up_to(site, 2)
    Floor.start(site.id, 3)
    assert check_floors(site, (1, 2, 3, 4)) == {1: [], 2: [], 3: ["progress", "stop"], 4: []}
    # 3 at 100 %: now it can be accepted
    Floor.set_progress(site.id, 3, 100)
    assert check_floors(site, (3,)) == {3: ["accept", "progress", "stop"]}
    # 3 stopped: only resume; 4 still blocked
    Floor.stop(site.id, 3, REASON)
    assert check_floors(site, (3, 4)) == {3: ["resume"], 4: []}
    # 3 resumed and accepted: 4 can start
    Floor.resume(site.id, 3)
    Floor.accept(site.id, 3)          # still at 100 % after the stop
    assert check_floors(site, (3, 4)) == {3: [], 4: ["start"]}
