from django.urls import path

from .api import accounts as acct
from .api import automation_views, company_views, core_views, interview_views, prep_views, screens
from .api import views as v
from .api.views import route

urlpatterns = [
    path("auth/register", route(public=True, POST=v.register)),
    path("auth/login", route(public=True, POST=v.login)),
    path("me/password", route(POST=acct.change_password)),
    path("me/export", route(GET=acct.export_data)),
    path("me", route(DELETE=acct.delete_account)),
    path("me/profile", route(GET=v.get_profile, PUT=v.set_profile)),
    path("me/resume", route(POST=v.upload_resume)),
    path("me/resumes", route(GET=v.list_resumes)),
    path("me/platforms", route(GET=v.platform_status)),
    path("me/platforms/<str:platform>", route(DELETE=v.disconnect)),
    path("me/platforms/<str:platform>/connect", route(POST=v.connect)),
    path("me/platforms/<str:platform>/session", route(DELETE=v.delete_saved_session)),
    path("me/input/<str:key>", route(POST=v.provide_input)),
    path("me/notifications", route(GET=v.notifications)),
    path("me/answers", route(GET=v.list_answers)),
    path("me/answers/<int:answer_id>", route(PUT=v.edit_answer, DELETE=v.delete_answer)),
    path("me/applications", route(GET=v.list_apps, POST=v.create_application)),
    path("me/applications/<int:app_id>", route(PATCH=v.edit_application)),
    path("me/applications/<int:app_id>/prepare", route(POST=v.prepare)),
    path("me/applications/<int:app_id>/questions", route(GET=v.pending_questions)),
    path("me/applications/<int:app_id>/answers", route(POST=v.submit_answers)),
    path("me/applications/<int:app_id>/review", route(GET=v.review)),
    path("me/applications/<int:app_id>/decision", route(POST=v.decision)),
    path("me/applications/<int:app_id>/submit", route(POST=v.submit)),
    path("me/search/preferences", route(GET=v.get_preferences, PUT=v.set_preferences)),
    path("me/search/links", route(GET=v.get_search_links)),
    path("me/stats", route(GET=v.my_stats)),
    path("me/jobs", route(GET=v.list_matches)),
    path("me/jobs/search", route(POST=v.search_jobs)),
    path("me/jobs/<int:match_id>/status", route(POST=v.set_match_status)),
    path("me/jobs/<int:match_id>/cover-letter", route(POST=v.make_cover_letter)),
    path("me/jobs/<int:match_id>/resume-tips", route(GET=v.get_resume_tips)),
    path("healthz", v.health),
    *core_views.urlpatterns,
    *interview_views.urlpatterns,
    *company_views.urlpatterns,
    *automation_views.urlpatterns,
    *prep_views.urlpatterns,
    *screens.urlpatterns,
]
