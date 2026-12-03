import os
import re
import pandas as pd
from django.conf import settings
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics.pairwise import cosine_similarity

try:
    import nltk
    from nltk.corpus import stopwords
    from nltk.tokenize import word_tokenize
except Exception:
    nltk = None
    stopwords = None
    word_tokenize = None

FALLBACK_STOPWORDS = {
    'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', 'your',
    'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself', 'she',
    'her', 'hers', 'herself', 'it', 'its', 'itself', 'they', 'them', 'their',
    'theirs', 'themselves', 'what', 'which', 'who', 'whom', 'this', 'that',
    'these', 'those', 'am', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'have', 'has', 'had', 'having', 'do', 'does', 'did', 'doing', 'a', 'an',
    'the', 'and', 'but', 'if', 'or', 'because', 'as', 'until', 'while', 'of',
    'at', 'by', 'for', 'with', 'about', 'against', 'between', 'into', 'through',
    'during', 'before', 'after', 'above', 'below', 'to', 'from', 'up', 'down',
    'in', 'out', 'on', 'off', 'over', 'under', 'again', 'further', 'then',
    'once', 'here', 'there', 'when', 'where', 'why', 'how', 'all', 'any',
    'both', 'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor',
    'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'can',
    'will', 'just', 'don', 'should', 'now',
}

KEYWORD_CATEGORIES = {
    'food': [
        'food', 'lunch', 'dinner', 'breakfast', 'brunch', 'snack', 'snacks',
        'coffee', 'tea', 'cafe', 'restaurant', 'pizza', 'burger', 'biryani',
        'zomato', 'swiggy', 'meal', 'bakery', 'cake', 'drink', 'drinks',
        'grocery', 'groceries', 'vegetables', 'fruits', 'milk', 'bread', 'supermarket',
    ],
    'transportation': [
        'uber', 'ola', 'cab', 'taxi', 'auto', 'rickshaw', 'bus', 'train',
        'metro', 'flight', 'fuel', 'petrol', 'diesel', 'gas', 'parking',
        'toll', 'car', 'bike', 'repair', 'commute', 'travel', 'ticket',
    ],
    'shopping': [
        'amazon', 'flipkart', 'myntra', 'shopping', 'clothes', 'shirt', 'shoes',
        'dress', 'jeans', 'mall', 'electronics', 'phone', 'laptop', 'gadget',
        'watch', 'bag', 'gift', 'order', 'store',
    ],
    'utilities': [
        'electricity', 'water', 'internet', 'wifi', 'broadband', 'mobile',
        'recharge', 'bill', 'utility', 'utilities', 'gas bill', 'power', 'phone bill',
    ],
    'housing': [
        'rent', 'mortgage', 'maintenance', 'house', 'apartment', 'flat',
        'furniture', 'plumbing', 'cleaning', 'maid',
    ],
    'entertainment': [
        'movie', 'cinema', 'netflix', 'spotify', 'prime', 'hotstar', 'game',
        'gaming', 'concert', 'party', 'club', 'subscription', 'music',
    ],
    'healthcare': [
        'doctor', 'hospital', 'medicine', 'pharmacy', 'medical', 'clinic',
        'dental', 'dentist', 'health', 'checkup', 'lab', 'test', 'gym', 'fitness',
    ],
    'education': [
        'book', 'books', 'course', 'tuition', 'school', 'college', 'exam',
        'fees', 'udemy', 'coursera', 'stationery', 'pen', 'notebook',
    ],
}

_STOP_WORDS = None
_MODEL_STATE = None


def _get_stopwords():
    global _STOP_WORDS
    if _STOP_WORDS is not None:
        return _STOP_WORDS
    if stopwords is not None:
        try:
            _STOP_WORDS = set(stopwords.words('english'))
            return _STOP_WORDS
        except LookupError:
            pass
    _STOP_WORDS = FALLBACK_STOPWORDS
    return _STOP_WORDS


def preprocess_text(text):
    if not text:
        return ''
    stop_words = _get_stopwords()
    if word_tokenize is not None:
        try:
            tokens = word_tokenize(str(text).lower())
        except LookupError:
            tokens = re.findall(r'[a-z0-9]+', str(text).lower())
    else:
        tokens = re.findall(r'[a-z0-9]+', str(text).lower())
    tokens = [t for t in tokens if t.isalnum() and t not in stop_words]
    return ' '.join(tokens)


def _dataset_path():
    return os.path.join(settings.BASE_DIR, 'dataset.csv')


def _load_or_train_model(force_reload=False):
    global _MODEL_STATE
    if _MODEL_STATE is not None and not force_reload:
        return _MODEL_STATE

    path = _dataset_path()
    data = pd.read_csv(path)
    data['description'] = data['description'].fillna('').astype(str)
    data['category'] = data['category'].fillna('other').astype(str)
    data['clean_description'] = data['description'].apply(preprocess_text)

    vectorizer = TfidfVectorizer()
    X = vectorizer.fit_transform(data['clean_description'])
    clf = RandomForestClassifier(random_state=42)
    clf.fit(X, data['category'])

    _MODEL_STATE = {
        'data': data,
        'vectorizer': vectorizer,
        'X': X,
        'model': clf,
    }
    return _MODEL_STATE


def predict_expense_category(description):
    if not description or not str(description).strip():
        return 'other'

    desc_lower = str(description).lower()
    for category, keywords in KEYWORD_CATEGORIES.items():
        for kw in keywords:
            if re.search(rf'\b{re.escape(kw)}\b', desc_lower):
                return category

    try:
        state = _load_or_train_model()
        cleaned = preprocess_text(description)
        if not cleaned:
            return 'other'
        vec = state['vectorizer'].transform([cleaned])
        similarities = cosine_similarity(vec, state['X'])
        best_idx = similarities.argmax()
        if similarities[0, best_idx] > 0.15:
            predicted = state['model'].predict(state['X'][best_idx])
            return str(predicted[0])
        predicted = state['model'].predict(vec)
        return str(predicted[0])
    except Exception:
        return 'other'


def update_expense_dataset(description, category):
    if not description or not category:
        return False
    path = _dataset_path()
    data = pd.read_csv(path)
    new_row = {
        'description': str(description).strip(),
        'category': str(category).strip().lower(),
        'clean_description': preprocess_text(description),
    }
    data = pd.concat([data, pd.DataFrame([new_row])], ignore_index=True)
    data.to_csv(path, index=False)
    _load_or_train_model(force_reload=True)
    return True
