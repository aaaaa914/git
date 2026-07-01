"""
文本预处理模块 — 用于新闻摘要任务
"""
import re
import nltk
import numpy as np
from nltk.tokenize import sent_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

def ensure_nltk():
    for resource in ['punkt', 'punkt_tab', 'stopwords', 'wordnet', 'omw-1.4']:
        try:
            nltk.data.find(f'tokenizers/{resource}')
        except LookupError:
            try:
                nltk.download(resource, quiet=True)
            except Exception:
                pass

ensure_nltk()

_stop_words = None
_lemmatizer = None

def get_stopwords():
    global _stop_words
    if _stop_words is None:
        _stop_words = set(stopwords.words('english'))
    return _stop_words

def get_lemmatizer():
    global _lemmatizer
    if _lemmatizer is None:
        _lemmatizer = WordNetLemmatizer()
    return _lemmatizer


def clean_text(text):
    """清洗文本：去除多余空白、特殊字符"""
    text = text.lower()
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\[[^\]]*\]', '', text)  # 移除方括号引用
    text = re.sub(r'\([^)]*\)', '', text)   # 移除括号内容
    text = re.sub(r'[^a-z0-9\s\.\?!,;\'\"]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def split_sentences(text):
    """将文本分割为句子列表"""
    sentences = sent_tokenize(text)
    # 过滤过短的句子 (少于5个单词)
    sentences = [s.strip() for s in sentences if len(s.split()) >= 5]
    return sentences


def tokenize(text):
    """分词并去除停用词"""
    words = re.findall(r'[a-z0-9]+', text.lower())
    sw = get_stopwords()
    lemm = get_lemmatizer()
    return [lemm.lemmatize(w) for w in words if w not in sw and len(w) > 1]


def sentence_tfidf_matrix(sentences):
    """构建句子的 TF-IDF 矩阵"""
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(
        tokenizer=tokenize,
        max_features=5000,
        ngram_range=(1, 2),
    )
    try:
        tfidf_matrix = vectorizer.fit_transform(sentences)
    except Exception:
        vectorizer = TfidfVectorizer(max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(sentences)
    return tfidf_matrix, vectorizer


def extract_sentence_features(sentence, position, total_sentences, tfidf_vector, vocab_size):
    """提取单句子的特征向量"""
    features = []

    # 位置特征
    features.append(position / max(total_sentences, 1))
    features.append(1.0 if position == 0 else 0.0)  # 是否第一句
    features.append(1.0 if position < 3 else 0.0)   # 是否前三句

    # 长度特征
    words = sentence.split()
    features.append(len(words))
    features.append(len(sentence))

    # TF-IDF 相关特征
    if hasattr(tfidf_vector, 'toarray'):
        tfidf_arr = tfidf_vector.toarray() if hasattr(tfidf_vector, 'toarray') else np.array(tfidf_vector)
    else:
        tfidf_arr = np.array(tfidf_vector)
    tfidf_sum = np.sum(tfidf_arr)
    tfidf_mean = np.mean(tfidf_arr) if tfidf_arr.size > 0 else 0
    tfidf_max = np.max(tfidf_arr) if tfidf_arr.size > 0 else 0
    features.append(tfidf_sum)
    features.append(tfidf_mean)
    features.append(tfidf_max)

    # 特殊字符特征
    features.append(1.0 if any(c.isdigit() for c in sentence) else 0.0)
    features.append(1.0 if '?' in sentence else 0.0)
    features.append(len(re.findall(r'[A-Z][a-z]+', sentence)))  # 专有名词数量

    return np.array(features, dtype=np.float32)
