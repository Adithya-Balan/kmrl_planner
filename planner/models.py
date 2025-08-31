# planner/models.py

from django.db import models

class RawIngest(models.Model):
    """Store raw uploaded CSV/text per source for audit."""
    source = models.CharField(max_length=64)  # e.g., 'maximo', 'fitness', 'branding', 'mileage', 'cleaning', 'stabling'
    filename = models.CharField(max_length=128, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    content = models.TextField()   # small prototypes - use file store for big files

class PipelineRun(models.Model):
    run_at = models.DateTimeField(auto_now_add=True)
    parameters = models.JSONField(default=dict)
    result = models.JSONField(default=dict)   # store final ranked list and diagnostics
    notes = models.TextField(blank=True)

# Core models for the 6 data sources

class Trainset(models.Model):
    """Represents a 4-car trainset"""
    train_id = models.CharField(max_length=20, unique=True)
    model_type = models.CharField(max_length=50, default="Standard")
    commissioned_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Train {self.train_id}"

class JobCard(models.Model):
    """Job cards from IBM Maximo - maintenance work orders"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='jobcards')
    job_id = models.CharField(max_length=50, unique=True)
    open = models.BooleanField(default=True)
    priority = models.CharField(max_length=20, choices=[
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'), 
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical')
    ], default='MEDIUM')
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Job {self.job_id} - {self.train.train_id}"

class FitnessCertificate(models.Model):
    """Fitness certificates from different departments"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='fitness')
    department = models.CharField(max_length=50, choices=[
        ('ROLLING_STOCK', 'Rolling Stock'),
        ('SIGNALLING', 'Signalling'),
        ('TELECOM', 'Telecom')
    ])
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    certificate_id = models.CharField(max_length=50)
    issued_by = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Fitness {self.certificate_id} - {self.train.train_id}"

class BrandingContract(models.Model):
    """Branding/advertising contracts requiring exposure hours"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='branding')
    contract_id = models.CharField(max_length=50)
    advertiser = models.CharField(max_length=100)
    required_hours = models.IntegerField(default=0)
    achieved_hours = models.IntegerField(default=0)
    start_date = models.DateField()
    end_date = models.DateField()
    priority = models.IntegerField(default=1)  # 1=highest
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Branding {self.contract_id} - {self.train.train_id}"

class MileageRecord(models.Model):
    """Daily mileage tracking for wear balancing"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='mileages')
    date = models.DateField()
    km = models.FloatField(default=0.0)
    service_hours = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['train', 'date']

    def __str__(self):
        return f"Mileage {self.train.train_id} - {self.date}"

class CleaningSlot(models.Model):
    """Available cleaning slots and assignments"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='cleaning')
    date = models.DateField()
    slot_time = models.TimeField()
    available = models.BooleanField(default=True)
    cleaning_type = models.CharField(max_length=50, choices=[
        ('BASIC', 'Basic'),
        ('DEEP', 'Deep Clean'),
        ('DETAILING', 'Full Detailing')
    ], default='BASIC')
    bay_number = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cleaning {self.train.train_id} - {self.date}"

class StablingPosition(models.Model):
    """Physical bay positions in the depot"""
    train = models.ForeignKey(Trainset, on_delete=models.CASCADE, related_name='stabling')
    bay_number = models.IntegerField()
    distance_m = models.FloatField(default=0.0)  # distance from exit in meters
    last_updated = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"Stabling {self.train.train_id} - Bay {self.bay_number}"
