import csv
import math
import os
import re
from collections import Counter
from django.conf import settings

try:
    from nltk.corpus import stopwords
    from nltk.tokenize import word_tokenize
except Exception:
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
_INDEX_STATE = None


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


def _load_dataset_index(force_reload=False):
    global _INDEX_STATE
    if _INDEX_STATE is not None and not force_reload:
        return _INDEX_STATE

    rows = []
    df_counts = Counter()
    path = _dataset_path()
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                desc = (row.get('description') or '').strip()
                cat = (row.get('category') or 'other').strip().lower()
                clean = preprocess_text(desc)
                tokens = clean.split()
                rows.append((tokens, cat))
                for tok in set(tokens):
                    df_counts[tok] += 1

    total_docs = max(1, len(rows))
    idf = {tok: math.log((1 + total_docs) / (1 + df)) + 1.0 for tok, df in df_counts.items()}

    doc_vectors = []
    for tokens, cat in rows:
        tf = Counter(tokens)
        vec = {tok: count * idf.get(tok, 1.0) for tok, count in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        doc_vectors.append((vec, norm, cat))

    _INDEX_STATE = {'idf': idf, 'docs': doc_vectors}
    return _INDEX_STATE


def predict_expense_category(description):
    if not description or not str(description).strip():
        return 'other'

    desc_lower = str(description).lower()
    for category, keywords in KEYWORD_CATEGORIES.items():
        for kw in keywords:
            if re.search(rf'\b{re.escape(kw)}\b', desc_lower):
                return category

    try:
        state = _load_dataset_index()
        cleaned = preprocess_text(description)
        if not cleaned:
            return 'other'
        tokens = cleaned.split()
        tf = Counter(tokens)
        q_vec = {tok: count * state['idf'].get(tok, 1.0) for tok, count in tf.items()}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        best_sim = 0.0
        best_cat = 'other'
        for d_vec, d_norm, cat in state['docs']:
            dot = sum(q_vec[t] * d_vec[t] for t in q_vec if t in d_vec)
            sim = dot / (q_norm * d_norm)
            if sim > best_sim:
                best_sim = sim
                best_cat = cat

        return best_cat if best_sim > 0.1 else 'other'
    except Exception:
        return 'other'


def update_expense_dataset(description, category):
    if not description or not category:
        return False
    path = _dataset_path()
    try:
        file_exists = os.path.exists(path)
        with open(path, 'a', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['description', 'category', 'clean_description'])
            if not file_exists:
                writer.writeheader()
            writer.writerow({
                'description': str(description).strip(),
                'category': str(category).strip().lower(),
                'clean_description': preprocess_text(description),
            })
        _load_dataset_index(force_reload=True)
        return True
    except Exception:
        return False
