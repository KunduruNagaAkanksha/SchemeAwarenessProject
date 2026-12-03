
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.db.models import Q
from django.views.decorators.http import require_POST
from .models import Scheme


CATEGORY_TERMS = {
    'farmer': ('farmer', 'farmers', 'రైతు', 'రైతులు', 'किसान', 'ರೈತ'),
    'agri_labour': ('agricultural labour', 'farm labour', 'వ్యవసాయ కూలి', 'कृषि मजदूर', 'ಕೃಷಿ ಕಾರ್ಮಿಕ'),
    'student': ('student', 'students', 'విద్యార్థి', 'विद्यार्थी', 'ವಿದ್ಯಾರ್ಥಿ'),
    'women': ('woman', 'women', 'మహిళ', 'महिला', 'ಮಹಿಳೆ'),
    'worker': ('worker', 'workers', 'కార్మిక', 'श्रमिक', 'ಕಾರ್ಮಿಕ'),
    'business': ('business', 'small business', 'వ్యాపార', 'व्यापार', 'ವ್ಯಾಪಾರ'),
    'artisan': ('artisan', 'artisans', 'కళాకార', 'कारीगर', 'ಕುಶಲಕರ್ಮ'),
    'senior': ('senior', 'elderly', 'వృద్ధ', 'बुजुर्ग', 'ಹಿರಿಯ'),
    'fisherman': ('fisherman', 'fisherfolk', 'మత్స్యకార', 'मछुआरा', 'ಮೀನುಗಾರ'),
    'livestock': ('livestock', 'dairy', 'పశు', 'पशुपालन', 'ಪಶು'),
    'unemployed': ('unemployed', 'నిరుద్యోగ', 'बेरोजगार', 'ನಿರುದ್ಯೋಗ'),
    'disability': ('disability', 'disabled', 'దివ్యాంగ', 'दिव्यांग', 'ವಿಕಲಚೇತನ'),
}


def identify_categories(text):
    normalized = text.casefold()
    return [
        category
        for category, terms in CATEGORY_TERMS.items()
        if any(term.casefold() in normalized for term in terms)
    ]


def is_scheme_question(question):
    normalized = question.casefold().strip()
    if not normalized:
        return False

    scheme_intent_terms = (
        'scheme', 'schemes', 'benefit', 'benefits', 'eligib', 'apply',
        'application', 'document', 'government', 'govt', 'subsidy',
        'pension', 'loan', 'scholarship', 'training', 'assistance',
        'పథక', 'ప్రణాళిక', 'అర్హ', 'దరఖాస్తు', 'పత్ర', 'ప్రయోజన', 'సర్కార్',
        'योजना', 'पात्र', 'आवेदन', 'दस्तावेज', 'लाभ', 'सरकार',
        'ಯೋಜನೆ', 'ಅರ್ಹ', 'ಅರ್ಜ', 'ದಾಖಲೆ', 'ಪ್ರಯೋಜನ', 'ಸರ್ಕಾರ',
    )
    if any(term in normalized for term in scheme_intent_terms):
        return True

    if identify_categories(normalized):
        return True

    for scheme in Scheme.objects.filter(is_active=True):
        if scheme.name.casefold() in normalized:
            return True
        for keyword in scheme.search_keywords.split(','):
            keyword = keyword.strip().casefold()
            if len(keyword) >= 3 and keyword in normalized:
                return True
    return False


def translated_value(scheme, language, field):
    if language != 'te':
        translation = next((item for item in scheme.translations.all() if item.language == language), None)
        if translation:
            value = getattr(translation, field, '')
            if value:
                return value
    return getattr(scheme, field, '')


def get_relevant_schemes(question, category='', limit=5):
    question = question.strip()
    schemes = Scheme.objects.filter(is_active=True).prefetch_related('translations')

    # Exact scheme names and abbreviations must take precedence over category terms.
    normalized_question = question.casefold()
    exact_matches = []
    for scheme in schemes:
        searchable = [
            scheme.name,
            scheme.search_keywords,
            *[
                translation.name + ' ' + translation.search_keywords
                for translation in scheme.translations.all()
            ],
        ]
        searchable_text = ' '.join(searchable).casefold()
        score = 0
        for keyword in scheme.search_keywords.split(','):
            keyword = keyword.strip().casefold()
            if len(keyword) >= 3 and keyword in normalized_question:
                score += max(len(keyword), 10)
        if scheme.name.casefold() in normalized_question:
            score += len(scheme.name)
        if score:
            exact_matches.append((score, scheme))

    if exact_matches:
        exact_matches.sort(key=lambda item: item[0], reverse=True)
        return [scheme for _, scheme in exact_matches[:limit]]

    categories = identify_categories(question)
    if category:
        categories.append(category)
    if categories:
        schemes = schemes.filter(category__in=set(categories))

    if question:
        words = [word for word in question.casefold().split() if len(word) >= 3]
        query = Q()
        for word in words:
            query |= (
                Q(name__icontains=word) |
                Q(search_keywords__icontains=word) |
                Q(description__icontains=word) |
                Q(eligibility__icontains=word) |
                Q(benefits__icontains=word) |
                Q(required_documents__icontains=word) |
                Q(application_process__icontains=word) |
                Q(translations__name__icontains=word) |
                Q(translations__search_keywords__icontains=word) |
                Q(translations__description__icontains=word) |
                Q(translations__eligibility__icontains=word) |
                Q(translations__benefits__icontains=word) |
                Q(translations__required_documents__icontains=word) |
                Q(translations__application_process__icontains=word)
            )
        if query:
            matching = schemes.filter(query).distinct()
            if matching.exists():
                schemes = matching
    return list(schemes[:limit])


def home(request):

    selected_category = request.GET.get('category', '')
    search_query = request.GET.get('q', '').strip()
    search_category = ''

    if search_query:
        category_keywords = {
            'farmer': 'farmer',
            'farmers': 'farmer',
            'agriculture': 'farmer',
            'agricultural': 'agri_labour',
            'student': 'student',
            'students': 'student',
            'women': 'women',
            'woman': 'women',
            'worker': 'worker',
            'workers': 'worker',
            'business': 'business',
            'artisan': 'artisan',
            'artisans': 'artisan',
            'senior': 'senior',
            'elderly': 'senior',
            'fisherman': 'fisherman',
            'fishermen': 'fisherman',
            'fisherfolk': 'fisherman',
            'livestock': 'livestock',
            'dairy': 'livestock',
            'unemployed': 'unemployed',
            'disability': 'disability',
            'disabled': 'disability',
        }

        search_category = category_keywords.get(search_query.casefold(), '')

    selected_language = request.GET.get('lang', 'te')

    if selected_language not in ['te', 'en', 'hi', 'kn']:
        selected_language = 'te'

    schemes = Scheme.objects.filter(
        is_active=True
    ).prefetch_related('translations')

    # Category filtering
    if selected_category in dict(Scheme.CATEGORY_CHOICES):
        schemes = schemes.filter(category=selected_category)

    # Search filtering across all languages
    if search_query:
        matching_categories = identify_categories(search_query)
        matching_categories.extend([
            value for value, label in Scheme.CATEGORY_CHOICES
            if search_query.casefold() in label.casefold()
            or search_query.casefold() in value.casefold()
        ])

        schemes = schemes.filter(
            Q(name__icontains=search_query) |
            Q(search_keywords__icontains=search_query) |
            Q(category__icontains=search_query) |
            Q(category__in=matching_categories) |
            Q(description__icontains=search_query) |
            Q(eligibility__icontains=search_query) |
            Q(benefits__icontains=search_query) |
            Q(required_documents__icontains=search_query) |
            Q(application_process__icontains=search_query) |
            Q(translations__name__icontains=search_query) |
            Q(translations__search_keywords__icontains=search_query) |
            Q(translations__description__icontains=search_query) |
            Q(translations__eligibility__icontains=search_query) |
            Q(translations__benefits__icontains=search_query) |
            Q(translations__required_documents__icontains=search_query) |
            Q(translations__application_process__icontains=search_query)
        ).distinct()

    # Prepare scheme details in the selected language
    for scheme in schemes:
        translation = next((item for item in scheme.translations.all() if item.language == selected_language), None)
        if translation:
            scheme.display_name = translation.name
            scheme.display_description = translation.description
            scheme.display_eligibility = translation.eligibility
            scheme.display_benefits = translation.benefits
            scheme.display_documents = translation.required_documents
            scheme.display_process = translation.application_process
        else:
            if selected_language == 'te':
                scheme.display_name = scheme.name
                scheme.display_description = scheme.description
                scheme.display_eligibility = scheme.eligibility
                scheme.display_benefits = scheme.benefits
                scheme.display_documents = scheme.required_documents
                scheme.display_process = scheme.application_process
            else:
                scheme.display_name = scheme.name
                scheme.display_description = scheme.description
                scheme.display_eligibility = scheme.eligibility
                scheme.display_benefits = scheme.benefits
                scheme.display_documents = scheme.required_documents
                scheme.display_process = scheme.application_process
                scheme.translation_unavailable = True

    context = {
    'schemes': schemes,
    'selected_category': selected_category,
    'search_query': search_query,
    'selected_language': selected_language,
    'search_category': search_category,
}

    return render(request, 'schemes/home.html', context)


@require_POST
def assistant(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid request.'}, status=400)

    question = str(payload.get('question', '')).strip()
    language = str(payload.get('language', 'te'))
    if language not in ('te', 'en', 'hi', 'kn'):
        language = 'te'
    if not question:
        return JsonResponse({'error': 'Please enter a question.'}, status=400)

    if not is_scheme_question(question):
        answer = {
            'te': 'ఇది ప్రభుత్వ పథకం సంబంధిత ప్రశ్నలా అనిపించలేదు. దయచేసి మీ వృత్తి, పథకం పేరు లేదా పథకాల గురించి అడగండి.',
            'en': 'This does not appear to be a government scheme-related question. Please ask about a scheme, occupation, eligibility, benefit, document, or application process.',
            'hi': 'यह सरकारी योजना से संबंधित प्रश्न नहीं लगता। कृपया योजना, व्यवसाय, पात्रता, लाभ, दस्तावेज़ या आवेदन प्रक्रिया के बारे में पूछें।',
            'kn': 'ಇದು ಸರ್ಕಾರಿ ಯೋಜನೆ ಸಂಬಂಧಿತ ಪ್ರಶ್ನೆಯಾಗಿ ತೋರುತ್ತಿಲ್ಲ. ಯೋಜನೆ, ವೃತ್ತಿ, ಅರ್ಹತೆ, ಪ್ರಯೋಜನ, ದಾಖಲೆ ಅಥವಾ ಅರ್ಜಿ ಪ್ರಕ್ರಿಯೆಯ ಬಗ್ಗೆ ಕೇಳಿ.',
        }[language]
        return JsonResponse({
            'answer': answer,
            'recognized_text': question,
            'schemes': [],
            'ai_used': False,
            'out_of_context': True,
        })

    schemes = get_relevant_schemes(question, limit=5)
    context_records = []
    for scheme in schemes:
        context_records.append({
            'name': translated_value(scheme, language, 'name'),
            'description': translated_value(scheme, language, 'description'),
            'eligibility': translated_value(scheme, language, 'eligibility'),
            'benefits': translated_value(scheme, language, 'benefits'),
            'documents': translated_value(scheme, language, 'required_documents'),
            'application': translated_value(scheme, language, 'application_process'),
            'official_link': scheme.official_link or scheme.official_source_url,
            'verification_status': scheme.verification_status,
            'last_verified_date': str(scheme.last_verified_date or ''),
        })

    answer = ''
    ai_error = ''
    if settings.AI_API_KEY and settings.AI_API_URL:
        system_prompt = (
            "Answer only using the provided verified scheme database context. "
            "Do not invent eligibility, benefits, amounts, documents, or links. "
            "If the context is insufficient, say that verification is needed and give official source links. "
            "Respond in the user's selected language."
        )
        api_payload = {
            'model': settings.AI_API_MODEL,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'system', 'content': json.dumps(context_records, ensure_ascii=False)},
                {'role': 'user', 'content': question},
            ],
            'temperature': 0.2,
        }
        api_request = urllib.request.Request(
            settings.AI_API_URL,
            data=json.dumps(api_payload).encode('utf-8'),
            headers={
                'Authorization': 'Bearer ' + settings.AI_API_KEY,
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(api_request, timeout=20) as response:
                api_result = json.loads(response.read().decode('utf-8'))
            answer = api_result.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            ai_error = 'AI service unavailable.'

    if not answer:
        if context_records:
            first = context_records[0]
            labels = {
                'te': ('పథకం', 'అర్హతలు', 'ప్రయోజనాలు', 'కావలసిన పత్రాలు', 'దరఖాస్తు'),
                'en': ('Scheme', 'Eligibility', 'Benefits', 'Required documents', 'Application'),
                'hi': ('योजना', 'पात्रता', 'लाभ', 'आवश्यक दस्तावेज', 'आवेदन'),
                'kn': ('ಯೋಜನೆ', 'ಅರ್ಹತೆ', 'ಪ್ರಯೋಜನಗಳು', 'ಅಗತ್ಯ ದಾಖಲೆಗಳು', 'ಅರ್ಜಿ'),
            }[language]
            answer = '\n'.join([
                f"{labels[0]}: {first['name']}",
                f"{labels[1]}: {first['eligibility'] or 'Not verified in the database.'}",
                f"{labels[2]}: {first['benefits'] or 'Not verified in the database.'}",
                f"{labels[3]}: {first['documents'] or 'Not verified in the database.'}",
                f"{labels[4]}: {first['application'] or 'Not verified in the database.'}",
            ])
        else:
            answer = {
                'te': 'డేటాబేస్‌లో ఈ ప్రశ్నకు తగిన ధృవీకరించిన సమాచారం లేదు. అధికారిక ప్రభుత్వ వనరును చూడండి.',
                'en': 'The database does not contain enough verified information for this question. Please consult an official government source.',
                'hi': 'डेटाबेस में इस प्रश्न के लिए पर्याप्त सत्यापित जानकारी नहीं है। कृपया आधिकारिक सरकारी स्रोत देखें।',
                'kn': 'ಈ ಪ್ರಶ್ನೆಗೆ ಡೇಟಾಬೇಸ್ನಲ್ಲಿ ಸಾಕಷ್ಟು ಪರಿಶೀಲಿತ ಮಾಹಿತಿ ಇಲ್ಲ. ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಮೂಲವನ್ನು ನೋಡಿ.',
            }[language]

    if ai_error:
        answer = answer + ("\n\n" if answer else "") + {
            'te': 'AI సేవ అందుబాటులో లేదు; క్రింది సమాచారం ఉన్న డేటాబేస్ ఆధారంగా ఉంది.',
            'en': 'AI service unavailable; the information below is from the local database.',
            'hi': 'AI सेवा उपलब्ध नहीं है; नीचे दी गई जानकारी स्थानीय डेटाबेस से है।',
            'kn': 'AI ಸೇವೆ ಲಭ್ಯವಿಲ್ಲ; ಕೆಳಗಿನ ಮಾಹಿತಿ ಸ್ಥಳೀಯ ಡೇಟಾಬೇಸ್ನಿಂದ ಬಂದಿದೆ.',
        }[language]

    request.session['assistant_history'] = (
        request.session.get('assistant_history', [])[-7:] +
        [{'question': question, 'answer': answer}]
    )
    return JsonResponse({
        'answer': answer,
        'recognized_text': question,
        'schemes': context_records,
        'ai_used': bool(settings.AI_API_KEY and settings.AI_API_URL and not ai_error),
    })
