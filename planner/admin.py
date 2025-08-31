from django.contrib import admin
from .models import (
    RawIngest, Trainset, JobCard, FitnessCertificate, 
    BrandingContract, MileageRecord, CleaningSlot, StablingPosition, PipelineRun
)

@admin.register(Trainset)
class TrainsetAdmin(admin.ModelAdmin):
    list_display = ['train_id', 'model_type', 'commissioned_date', 'created_at']
    search_fields = ['train_id']

@admin.register(JobCard)
class JobCardAdmin(admin.ModelAdmin):
    list_display = ['job_id', 'train', 'open', 'priority', 'created_at']
    list_filter = ['open', 'priority']
    search_fields = ['job_id', 'train__train_id']

@admin.register(FitnessCertificate)
class FitnessCertificateAdmin(admin.ModelAdmin):
    list_display = ['certificate_id', 'train', 'department', 'valid_from', 'valid_until']
    list_filter = ['department']
    search_fields = ['certificate_id', 'train__train_id']

@admin.register(BrandingContract)
class BrandingContractAdmin(admin.ModelAdmin):
    list_display = ['contract_id', 'train', 'advertiser', 'required_hours', 'achieved_hours', 'priority']
    list_filter = ['priority']
    search_fields = ['contract_id', 'train__train_id', 'advertiser']

@admin.register(MileageRecord)
class MileageRecordAdmin(admin.ModelAdmin):
    list_display = ['train', 'date', 'km', 'service_hours']
    list_filter = ['date']
    search_fields = ['train__train_id']

@admin.register(CleaningSlot)
class CleaningSlotAdmin(admin.ModelAdmin):
    list_display = ['train', 'date', 'slot_time', 'available', 'cleaning_type', 'bay_number']
    list_filter = ['available', 'cleaning_type', 'date']
    search_fields = ['train__train_id']

@admin.register(StablingPosition)
class StablingPositionAdmin(admin.ModelAdmin):
    list_display = ['train', 'bay_number', 'distance_m', 'last_updated']
    search_fields = ['train__train_id']

@admin.register(PipelineRun)
class PipelineRunAdmin(admin.ModelAdmin):
    list_display = ['run_at', 'notes']
    readonly_fields = ['run_at', 'parameters', 'result']

@admin.register(RawIngest)
class RawIngestAdmin(admin.ModelAdmin):
    list_display = ['source', 'filename', 'uploaded_at']
    list_filter = ['source', 'uploaded_at']
    readonly_fields = ['uploaded_at']
