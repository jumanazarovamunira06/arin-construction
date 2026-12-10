"""22.1: the activity journal itself — who (name and role as they were), which site, what; entries cannot be changed
or deleted; an author on record cannot be deleted alone, the whole company takes its journal along."""
import pytest
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError

from activity.models import ActivityEntry, ImmutableEntry, changes, record
from test_bim_elements_api import member
from test_bim_rules import make_site

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username="platform_admin", password="Str0ngPass!")


@pytest.fixture
def site(admin):
    return make_site(admin, floors=5)


@pytest.fixture
def owner(site):
    return site.company.user


def test_entry_keeps_who_where_and_what(site, owner):
    foreman = member(site, "foreman", "prorab", [site])
    accountant = member(site, "accountant", "hisobchi")
    a = record(owner, "material.added", "Sement M400 qo'shildi", site=site, details={"unit": "qop"})
    b = record(foreman, "attendance.saved", "12.12.2026 davomati", site=site)
    c = record(accountant, "payroll.payment_added", "To'lov 1 000 000 so'm")      # company level: no site
    assert (a.company, a.site, a.site_name, a.actor_name, a.actor_role) == (site.company, site, site.name,
                                                                          owner.username, "owner")
    assert (b.actor_name, b.actor_role) == ("Prorab Aka", "foreman")
    assert (c.company, c.site, c.site_name, c.actor_role) == (site.company, None, "", "accountant")
    assert a.details == {"unit": "qop"} and list(ActivityEntry.objects.all()) == [c, b, a]   # newest first


def test_name_is_kept_as_it_was(site):
    foreman = member(site, "foreman", "prorab", [site])
    entry = record(foreman, "attendance.saved", "Davomat", site=site)
    foreman.membership.full_name = "Yangi Ism"
    foreman.membership.save()
    entry.refresh_from_db()
    assert entry.actor_name == "Prorab Aka"


def test_only_company_accounts_are_recorded(admin):
    with pytest.raises(ValueError):
        record(admin, "material.added", "x")


def test_an_entry_cannot_be_changed_or_deleted(site, owner):
    entry = record(owner, "material.added", "Sement", site=site)
    entry.summary = "Boshqa"
    with pytest.raises(ImmutableEntry):
        entry.save()
    with pytest.raises(ImmutableEntry):
        entry.delete()
    entry.refresh_from_db()
    assert entry.summary == "Sement"


def test_long_summary_is_cut_and_empty_values_are_refused(site, owner):
    assert len(record(owner, "material.added", "x" * 600, site=site).summary) == 500
    for field in ({"action": ""}, {"summary": ""}, {"actor_role": "admin"}):
        data = {"company": site.company, "actor": owner, "actor_name": "A", "actor_role": "owner",
                "action": "a", "summary": "s", **field}
        with pytest.raises(IntegrityError), transaction.atomic():
            ActivityEntry.objects.create(**data)


def test_an_author_on_record_cannot_be_deleted_alone(site):
    foreman = member(site, "foreman", "prorab", [site])
    record(foreman, "attendance.saved", "Davomat", site=site)
    with pytest.raises(RestrictedError):
        foreman.delete()


def test_the_whole_company_takes_its_journal_along(site, owner):
    record(member(site, "foreman", "prorab", [site]), "attendance.saved", "Davomat", site=site)
    record(owner, "material.added", "Sement", site=site)
    owner.delete()                                       # user -> company -> members, sites, journal
    assert not ActivityEntry.objects.exists()


def test_a_removed_site_keeps_its_history_by_name(site, owner):
    entry = record(owner, "material.added", "Sement", site=site)
    name = site.name
    site.delete()
    entry.refresh_from_db()
    assert entry.site is None and entry.site_name == name


def test_changes_lists_only_what_differs():
    assert changes({"a": 1, "b": "x"}, {"a": 2, "b": "x"}) == {"a": [1, 2]}
    assert changes({"a": 1}, {"a": 1}) == {}
