from django.urls import path
from . import views

# URL configuration mapping
urlpatterns = [
    # Public site routes
    path('', views.home, name='home'),
    path('categories/', views.categories, name='categories'),
    path('guidelines/', views.guidelines, name='guidelines'),
    path('selfcheck/', views.selfcheck, name='selfcheck'),
    path('casestudies/', views.casestudies, name='casestudies'),
    path('timeline/', views.timeline, name='timeline'),
    path('search/', views.search, name='search'),
    path('selfcheck/compliance/', views.generate_compliance_checklist, name='generate_compliance_checklist'),
    path('selfcheck/compliance/report/<int:result_id>/', views.compliance_report_pdf, name='compliance_report_pdf'),
    path('report-violation/', views.submit_report, name='submit_report'),
    path('resolved-reports/', views.public_resolved_reports, name='public_resolved_reports'),
    # Authentication and user accounts
    path('admin-login/', views.admin_login, name='admin_login'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('login/', views.unified_login, name='unified_login'),
    path('signup/', views.signup_view, name='signup'),
    # Role-based dashboard endpoints
    path('dashboard/user/', views.user_dashboard, name='user_dashboard'),
    path('dashboard/producer/', views.producer_dashboard, name='producer_dashboard'),
    path('dashboard/actor/', views.actor_dashboard, name='actor_dashboard'),
    path('dashboard/script/<int:script_id>/feedback/', views.script_feedback, name='script_feedback'),
    path('dashboard/script/<int:script_id>/status/<str:status>/', views.update_script_status, name='update_script_status'),
    path('dashboard/script/<int:script_id>/download/', views.download_script, name='download_script'),
    path('dashboard/script-call/create/', views.create_script_call, name='create_script_call'),
    path('dashboard/script/<int:script_id>/mark_read/', views.mark_script_read, name='mark_script_read'),
    path('dashboard/script/<int:script_id>/mark_interest/', views.mark_interest, name='mark_interest'),
    path('dashboard/script/<int:script_id>/request_meeting/', views.request_meeting, name='request_meeting'),
    path('dashboard/action/<int:action_id>/respond/<str:response_type>/', views.respond_meeting, name='respond_meeting'),
    path('dashboard/script/<int:script_id>/reply/', views.reply_to_message_user, name='reply_to_message_user'),
    # Narration meetings management
    path('dashboard/meetings/', views.my_meetings, name='my_meetings'),
    path('dashboard/meetings/<int:meeting_id>/accept/', views.accept_meeting, name='accept_meeting'),
    path('dashboard/meetings/<int:meeting_id>/reject/', views.reject_meeting, name='reject_meeting'),
    path('dashboard/meetings/<int:meeting_id>/cancel/', views.cancel_meeting, name='cancel_meeting'),
    path('dashboard/meetings/<int:meeting_id>/edit/', views.edit_meeting, name='edit_meeting'),

    # ADMIN USER MANAGEMENT
    path('dashboard/users/', views.manage_users, name='manage_users'),
    path('dashboard/users/<int:user_id>/update/', views.update_user_credentials, name='update_user_credentials'),
    path('dashboard/users/<int:user_id>/delete/', views.delete_user, name='delete_user'),

    # DASHBOARD MODULES (IMPORTANT CHANGE)
    path('dashboard/categories/', views.manage_categories, name='manage_categories'),
    path('dashboard/categories/add/', views.add_category, name='add_category'),
    path('dashboard/categories/edit/<int:id>/', views.edit_category, name='edit_category'),
    path('dashboard/categories/delete/<int:id>/', views.delete_category, name='delete_category'),
    path('dashboard/guidelines/', views.manage_guidelines, name='manage_guidelines'),
    path('dashboard/guidelines/add/', views.add_guideline, name='add_guideline'),
    path('dashboard/guidelines/edit/<int:id>/', views.edit_guideline, name='edit_guideline'),
    path('dashboard/guidelines/delete/<int:id>/', views.delete_guideline, name='delete_guideline'),
    path(
        'dashboard/cases/',
        views.manage_case_studies,
        name='manage_case_studies'
    ),

    path(
        'dashboard/cases/add/',
        views.add_case,
        name='add_case'
    ),

    path(
        'dashboard/cases/edit/<int:id>/',
        views.edit_case,
        name='edit_case'
    ),

    path(
        'dashboard/cases/delete/<int:id>/',
        views.delete_case,
        name='delete_case'
    ),

    path('dashboard/search-logs/', views.search_logs, name='search_logs'),
    path('dashboard/reports/', views.manage_reports, name='manage_reports'),
    path('dashboard/reports/<int:id>/', views.review_report, name='review_report'),
    path('dashboard/reports/pdf/', views.report_digest_pdf, name='report_digest_pdf'),

    # REPORT VIOLATION WORKFLOW REMOVED
    path('dashboard/analytics/', views.admin_analytics, name='admin_analytics'),
    path('dashboard/analytics/pdf/', views.analytics_report_pdf, name='analytics_report_pdf'),
]

