from django.urls import path
from .views import (
    AIStatsOverviewView,
    AIPersonalitySettingView,
    AIQuickSettingView,
    DailyWisdomQuoteListCreateView,
    DailyWisdomQuoteDeleteView,
    MilestoneDayListCreateView,
    MilestoneDayDeleteView,
    AIControlPanelView,
    AITriggerLogCreateView,
    AIReportListView,
    AIReportDetailView,
    AIReportResolveView,
    AIReportWarnView
)

urlpatterns = [
    path('stats/', AIStatsOverviewView.as_view(), name='ai-stats-overview'),
    path('settings/personality/', AIPersonalitySettingView.as_view(), name='ai-personality-settings'),
    path('settings/quick/', AIQuickSettingView.as_view(), name='ai-quick-settings'),
    path('daily-wisdom/', DailyWisdomQuoteListCreateView.as_view(), name='ai-daily-wisdom-list-create'),
    path('daily-wisdom/<uuid:pk>/', DailyWisdomQuoteDeleteView.as_view(), name='ai-daily-wisdom-delete'),
    path('milestones/', MilestoneDayListCreateView.as_view(), name='ai-milestones-list-create'),
    path('milestones/<uuid:pk>/', MilestoneDayDeleteView.as_view(), name='ai-milestones-delete'),
    path('reports/', AIReportListView.as_view(), name='ai-reports-list'),
    path('reports/<uuid:pk>/', AIReportDetailView.as_view(), name='ai-report-detail'),
    path('reports/<uuid:pk>/resolve/', AIReportResolveView.as_view(), name='ai-report-resolve'),
    path('reports/<uuid:pk>/warn/', AIReportWarnView.as_view(), name='ai-report-warn'),
    path('control-panel/', AIControlPanelView.as_view(), name='ai-control-panel-overview'),
    path('triggers/', AITriggerLogCreateView.as_view(), name='ai-triggers-log'),
]
