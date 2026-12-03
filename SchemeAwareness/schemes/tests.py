from django.test import TestCase
from django.urls import reverse

from .models import Scheme


class SchemePlatformTests(TestCase):
    def setUp(self):
        self.scheme = Scheme.objects.create(
            name='Test Farmer Support',
            category='farmer',
            description='Verified test description',
            eligibility='Adult farmers',
            benefits='Test benefit',
            required_documents='Identity document',
            application_process='Use the official source',
            official_link='https://www.india.gov.in/',
            verification_status='verified',
        )

    def test_home_supports_four_languages(self):
        for language in ('te', 'en', 'hi', 'kn'):
            response = self.client.get(reverse('home'), {'lang': language})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Test Farmer Support')

    def test_database_search_matches_category_and_scheme_fields(self):
        response = self.client.get(reverse('home'), {'q': 'farmer', 'lang': 'en'})
        self.assertContains(response, 'Test Farmer Support')

    def test_assistant_returns_database_fallback_without_api_key(self):
        response = self.client.post(
            reverse('assistant'),
            data={'question': 'What schemes are available for farmers?', 'language': 'en'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn('Test Farmer Support', payload['answer'])
        self.assertFalse(payload['ai_used'])

    def test_assistant_prioritizes_scheme_acronym_over_category_text(self):
        Scheme.objects.create(
            name='PMMVY Test Scheme',
            category='women',
            search_keywords='PMMVY, PM Matru Vandana Yojana',
            description='Maternal benefit',
            eligibility='Pregnant women',
            benefits='Maternity benefit',
            required_documents='Identity documents',
            application_process='Apply through the official source',
        )
        response = self.client.post(
            reverse('assistant'),
            data={'question': 'Who can apply for PMMVY scheme?', 'language': 'en'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn('PMMVY Test Scheme', payload['answer'])

    def test_assistant_rejects_greeting_as_out_of_context(self):
        response = self.client.post(
            reverse('assistant'),
            data={'question': 'hi how are you?', 'language': 'en'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload['out_of_context'])
        self.assertEqual(payload['schemes'], [])
        self.assertIn('does not appear', payload['answer'])

