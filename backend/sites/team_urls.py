"""The company owner's team API (phase 18): /api/team/..."""
from django.urls import path

from .views import TeamActionView, TeamListView, TeamMemberView

urlpatterns = [
    path("", TeamListView.as_view(), name="team"),
    path("<int:member_id>/", TeamMemberView.as_view(), name="team-member"),
    path("<int:member_id>/<str:action>/", TeamActionView.as_view(), name="team-member-action"),
]
