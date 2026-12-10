"""Faza 22: the words of the activity journal for the owner's team changes (see management/journal.py for the rest).
A temporary password is never written to the journal."""
from activity.models import changes

MEMBER_ADDED, MEMBER_EDITED, MEMBER_ARCHIVED, MEMBER_RESTORED, MEMBER_PASSWORD_RESET = (
    "team.added", "team.edited", "team.archived", "team.restored", "team.password_reset")


def member_state(member) -> dict:
    return {"full_name": member.full_name, "role": member.get_role_display(),
            "sites": ", ".join(member.sites.order_by("name", "pk").values_list("name", flat=True))}


def member_added(member):
    return (f"Xodim qo'shildi: {member.full_name} ({member.get_role_display()}, login {member.user.username})",
            {"member_id": member.pk, **member_state(member)})


def member_edited(before: dict):
    def describe(member):
        diff = changes(before, member_state(member))
        if not diff:
            return None
        return f"Xodim tahrirlandi: {member.full_name}", {"member_id": member.pk, "changes": diff}
    return describe


def member_active(was_active: bool):
    def describe(member):
        if member.user.is_active == was_active:
            return None
        verb = "arxivdan qaytarildi" if member.user.is_active else "arxivga o'tkazildi"
        return f"Xodim {verb}: {member.full_name}", {"member_id": member.pk}
    return describe


def password_reset(member):
    return f"Xodim paroli tiklandi: {member.full_name}", {"member_id": member.pk}
