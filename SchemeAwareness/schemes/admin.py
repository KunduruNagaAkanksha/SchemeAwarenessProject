
from django.contrib import admin
from .models import Scheme, SchemeTranslation


class SchemeTranslationInline(admin.StackedInline):
    model = SchemeTranslation
    extra = 0


@admin.register(Scheme)
class SchemeAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'category',
        'government_type',
        'verification_status',
        'last_verified_date',
        'is_active',
    )

    list_filter = (
        'category',
        'government_type',
        'verification_status',
        'is_active',
    )

    search_fields = (
        'name',
        'search_keywords',
        'description',
    )

    list_editable = (
        'is_active',
    )

    ordering = ('category', 'name')

    list_per_page = 20

    inlines = [SchemeTranslationInline]


@admin.register(SchemeTranslation)
class SchemeTranslationAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'scheme',
        'language',
    )

    list_filter = (
        'language',
    )

    search_fields = (
        'name',
        'search_keywords',
        'description',
        'scheme__name',
    )

    ordering = ('scheme', 'language')
