from django.urls import path

from .views import (
    AttendanceView, AttendanceWeekView, BimElementDetailView, BimElementListView, BimEvidenceFileView, BimFileView,
    BimInspectionView, BimView, BudgetView, CostRatesView, ExpenseDetailView,
    ExpenseListView, FloorActionView, FloorListView, FloorProgressView, MaterialDetailView, MaterialListView,
    MaterialMovementsView, MaterialOrdersView, MovementDetailView, OrderActionView, OrderListView, OverviewView, PayrollCloseView, PayrollMonthView, PayrollPaymentsView,
    RateView, SupplierActiveView, SupplierDetailView, SupplierListView, WorkerActiveView, WorkerDetailView, WorkerListView, WorkerSalaryView,
)

# Mounted at /api/ (config/urls.py).
urlpatterns = [
    path("sites/<int:pk>/floors/", FloorListView.as_view(), name="site-floors"),
    path("sites/<int:pk>/floors/<int:number>/", FloorProgressView.as_view(), name="site-floor-progress"),
    path("sites/<int:pk>/floors/<int:number>/<str:action>/", FloorActionView.as_view(), name="site-floor-action"),
    path("sites/<int:pk>/attendance/", AttendanceView.as_view(), name="site-attendance"),
    path("sites/<int:pk>/attendance/week/", AttendanceWeekView.as_view(), name="site-attendance-week"),
    path("sites/<int:pk>/materials/", MaterialListView.as_view(), name="site-materials"),
    path("sites/<int:pk>/materials/<int:material_id>/", MaterialDetailView.as_view(), name="site-material"),
    path("sites/<int:pk>/materials/<int:material_id>/movements/", MaterialMovementsView.as_view(),
         name="site-material-movements"),
    path("sites/<int:pk>/movements/<int:movement_id>/", MovementDetailView.as_view(), name="site-movement"),
    path("sites/<int:pk>/materials/<int:material_id>/orders/", MaterialOrdersView.as_view(),
         name="site-material-orders"),
    path("sites/<int:pk>/orders/", OrderListView.as_view(), name="site-orders"),
    path("sites/<int:pk>/orders/<int:order_id>/<str:action>/", OrderActionView.as_view(), name="site-order-action"),
    path("sites/<int:pk>/overview/", OverviewView.as_view(), name="site-overview"),
    path("sites/<int:pk>/cost-rates/", CostRatesView.as_view(), name="site-cost-rates"),
    path("sites/<int:pk>/bim/", BimView.as_view(), name="site-bim"),
    path("sites/<int:pk>/bim/file/", BimFileView.as_view(), name="site-bim-file"),
    path("sites/<int:pk>/bim/elements/", BimElementListView.as_view(), name="site-bim-elements"),
    path("sites/<int:pk>/bim/elements/<str:global_id>/", BimElementDetailView.as_view(), name="site-bim-element"),
    path("sites/<int:pk>/bim/inspections/", BimInspectionView.as_view(), name="site-bim-inspections"),
    path("sites/<int:pk>/bim/evidence/<int:evidence_id>/", BimEvidenceFileView.as_view(), name="site-bim-evidence"),
    path("sites/<int:pk>/budget/", BudgetView.as_view(), name="site-budget"),
    path("sites/<int:pk>/expenses/", ExpenseListView.as_view(), name="site-expenses"),
    path("sites/<int:pk>/expenses/<int:expense_id>/", ExpenseDetailView.as_view(), name="site-expense"),
    path("workers/", WorkerListView.as_view(), name="workers"),
    path("workers/<int:worker_id>/", WorkerDetailView.as_view(), name="worker-detail"),
    path("workers/<int:worker_id>/salary/", WorkerSalaryView.as_view(), name="worker-salary"),   # before <action>
    path("workers/<int:worker_id>/<str:action>/", WorkerActiveView.as_view(), name="worker-active"),
    path("suppliers/", SupplierListView.as_view(), name="suppliers"),
    path("suppliers/<int:supplier_id>/", SupplierDetailView.as_view(), name="supplier-detail"),
    path("suppliers/<int:supplier_id>/<str:action>/", SupplierActiveView.as_view(), name="supplier-active"),
    path("payroll/lines/<int:line_id>/payments/", PayrollPaymentsView.as_view(), name="payroll-payments"),
    path("payroll/<str:month>/", PayrollMonthView.as_view(), name="payroll-month"),
    path("payroll/<str:month>/close/", PayrollCloseView.as_view(), name="payroll-close"),
    path("rates/<str:month>/", RateView.as_view(), name="rate-month"),
]
