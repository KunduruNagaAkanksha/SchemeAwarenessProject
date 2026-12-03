
from django.db import models


class Scheme(models.Model):

    CATEGORY_CHOICES = [
        ('farmer', 'Farmers'),
        ('agri_labour', 'Agricultural Labourers'),
        ('student', 'Students'),
        ('women', 'Women'),
        ('worker', 'Workers'),
        ('business', 'Small Business Owners'),
        ('artisan', 'Artisans'),
        ('senior', 'Senior Citizens'),
        ('fisherman', 'Fisherfolk'),
        ('livestock', 'Livestock and Dairy Farmers'),
        ('unemployed', 'Unemployed People'),
        ('disability', 'Persons with Disabilities'),
        ('other', 'Other'),
    ]

    GOVERNMENT_TYPE_CHOICES = [
        ('central', 'Central Government'),
        ('state', 'State Government'),
        ('joint', 'Central and State Government'),
    ]

    name = models.CharField(max_length=200)
    search_keywords = models.TextField(blank=True)

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES
    )

    description = models.TextField()
    eligibility = models.TextField()
    benefits = models.TextField()
    required_documents = models.TextField()
    application_process = models.TextField()
    detailed_description = models.TextField(blank=True)
    financial_assistance = models.TextField(blank=True)
    offline_application = models.TextField(blank=True)

    official_link = models.URLField(blank=True)
    government_type = models.CharField(max_length=10, choices=GOVERNMENT_TYPE_CHOICES, default='central')
    applicable_state = models.CharField(max_length=100, blank=True, default='')
    detailed_description = models.TextField(blank=True)
    financial_assistance = models.TextField(blank=True)
    offline_application = models.TextField(blank=True)
    official_source_url = models.URLField(blank=True)
    last_verified_date = models.DateField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=[('verified', 'Verified'), ('needs_verification', 'Needs verification')],
        default='needs_verification',
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class SchemeTranslation(models.Model):

    LANGUAGE_CHOICES = [
        ('te', 'Telugu'),
        ('en', 'English'),
        ('hi', 'Hindi'),
        ('kn', 'Kannada'),
    ]

    scheme = models.ForeignKey(
        Scheme,
        on_delete=models.CASCADE,
        related_name='translations'
    )

    language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES
    )

    name = models.CharField(max_length=200)
    search_keywords = models.TextField(blank=True)

    description = models.TextField()
    eligibility = models.TextField()
    benefits = models.TextField()
    required_documents = models.TextField()
    application_process = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['scheme', 'language'],
                name='unique_scheme_language'
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.language})"
