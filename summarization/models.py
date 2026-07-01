"""
机器学习摘要模型 — 仅使用传统ML方法 (不使用深度学习)
包括: TF-IDF, TextRank, 基于特征的SVM分类器
"""
import numpy as np
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
try:
    from .preprocess import clean_text, split_sentences, tokenize, extract_sentence_features
except ImportError:
    from preprocess import clean_text, split_sentences, tokenize, extract_sentence_features


# ============================================================
# 1. TF-IDF 提取式摘要
# ============================================================
def tfidf_summarize(article, num_sentences=3):
    """基于 TF-IDF 句子重要性打分的提取式摘要"""
    sentences = split_sentences(article)
    if len(sentences) <= num_sentences:
        return ' '.join(sentences)

    try:
        vectorizer = TfidfVectorizer(tokenizer=tokenize, max_features=5000, ngram_range=(1, 2))
        tfidf_matrix = vectorizer.fit_transform(sentences)
    except Exception:
        vectorizer = TfidfVectorizer(max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(sentences)

    sentence_scores = np.array(tfidf_matrix.sum(axis=1)).flatten()
    # 按重要性排序取 top-k 句
    top_indices = np.argsort(sentence_scores)[-num_sentences:]
    top_indices = sorted(top_indices)

    return ' '.join([sentences[i] for i in top_indices])


# ============================================================
# 2. TextRank 图排序摘要
# ============================================================
def textrank_summarize(article, num_sentences=3, damping=0.85, max_iter=100):
    """TextRank 图算法进行句子排序，选择最重要的句子"""
    sentences = split_sentences(article)
    if len(sentences) <= num_sentences:
        return ' '.join(sentences)

    n = len(sentences)
    if n == 0:
        return ''

    try:
        vectorizer = TfidfVectorizer(tokenizer=tokenize, max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(sentences)
    except Exception:
        vectorizer = TfidfVectorizer(max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(sentences)

    sim_matrix = cosine_similarity(tfidf_matrix, tfidf_matrix)

    # 构建邻接矩阵 (忽略自连接)
    adjacency = np.zeros_like(sim_matrix)
    threshold = np.mean(sim_matrix) + 0.5 * np.std(sim_matrix)
    for i in range(n):
        for j in range(n):
            if i != j and sim_matrix[i][j] > threshold:
                adjacency[i][j] = sim_matrix[i][j]

    # 归一化
    row_sums = adjacency.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1
    adjacency = adjacency / row_sums

    # PageRank 迭代
    scores = np.ones(n) / n
    for _ in range(max_iter):
        prev = scores.copy()
        scores = (1 - damping) / n + damping * adjacency.T.dot(scores)
        if np.abs(scores - prev).sum() < 1e-6:
            break

    top_indices = np.argsort(scores)[-num_sentences:]
    top_indices = sorted(top_indices)
    return ' '.join([sentences[i] for i in top_indices])


# ============================================================
# 3. 基于特征的 ML 分类器 (SVM / Random Forest)
# ============================================================
class FeatureBasedSummarizer:
    """使用传统ML分类器预测句子是否应包含在摘要中"""

    def __init__(self, classifier='svm'):
        if classifier == 'svm':
            self.clf = SVC(kernel='rbf', C=10, gamma='scale', probability=True, random_state=42)
        else:
            self.clf = RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42)
        self.scaler = StandardScaler()

    def _build_training_data(self, articles, summaries, max_samples=5000):
        """构建训练数据: 对每篇文章的每个句子提取特征并标注"""
        X_list, y_list = [], []
        for idx in range(min(len(articles), max_samples)):
            article = clean_text(articles[idx])
            summary = clean_text(summaries[idx])

            sentences = split_sentences(article)
            summary_sents = split_sentences(summary)
            n = len(sentences)
            if n == 0:
                continue

            # 对每个句子计算与摘要句子的ROUGE-L相似度作为标签
            for i, sent in enumerate(sentences):
                try:
                    vec = TfidfVectorizer(tokenizer=tokenize, max_features=5000)
                    vec.fit([sent])
                    tfidf_vec = vec.transform([sent])
                except Exception:
                    tfidf_vec = np.zeros((1, 1))

                features = extract_sentence_features(sent, i, n, tfidf_vec, 0)

                # 标签: 该句子是否与任一摘要句子高度相似
                max_sim = 0
                for ss in summary_sents:
                    sim = self._sentence_similarity(sent, ss)
                    max_sim = max(max_sim, sim)

                X_list.append(features)
                y_list.append(1 if max_sim > 0.3 else 0)

            if (idx + 1) % 500 == 0:
                print(f"  Processed {idx+1}/{min(len(articles), max_samples)} articles...")

        return np.array(X_list), np.array(y_list)

    def _sentence_similarity(self, s1, s2):
        """计算两个句子的余弦相似度"""
        try:
            vectorizer = TfidfVectorizer(tokenizer=tokenize)
            tfidf = vectorizer.fit_transform([s1, s2])
            return cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
        except Exception:
            w1 = set(tokenize(s1))
            w2 = set(tokenize(s2))
            if not w1 or not w2:
                return 0.0
            return len(w1 & w2) / len(w1 | w2)

    def fit(self, articles, summaries, max_train=5000):
        """训练分类器"""
        print(f"Building training data from {min(len(articles), max_train)} articles...")
        X, y = self._build_training_data(articles, summaries, max_train)

        # 平衡数据集
        pos_count = sum(y)
        neg_count = len(y) - pos_count
        print(f"  Positive samples: {pos_count}, Negative: {neg_count}")

        X = self.scaler.fit_transform(X)
        self.clf.fit(X, y)
        print("  Training complete!")

    def predict_sentences(self, article, num_sentences=3):
        """预测哪些句子应包含在摘要中，返回按置信度排序的前N句"""
        sentences = split_sentences(clean_text(article))
        n = len(sentences)
        if n <= num_sentences:
            return ' '.join(sentences)

        X_pred = []
        for i, sent in enumerate(sentences):
            try:
                vec = TfidfVectorizer(tokenizer=tokenize, max_features=5000)
                vec.fit([sent])
                tfidf_vec = vec.transform([sent])
            except Exception:
                tfidf_vec = np.zeros((1, 1))
            features = extract_sentence_features(sent, i, n, tfidf_vec, 0)
            X_pred.append(features)

        X_pred = self.scaler.transform(np.array(X_pred))
        probs = self.clf.predict_proba(X_pred)[:, 1]  # 取正类概率

        top_indices = np.argsort(probs)[-num_sentences:]
        top_indices = sorted(top_indices)
        return ' '.join([sentences[i] for i in top_indices])


# ============================================================
# 4. 集成模型
# ============================================================
class EnsembleSummarizer:
    """集成 TF-IDF + TextRank + 位置特征的摘要模型"""

    def summarize(self, article, num_sentences=3):
        sentences = split_sentences(clean_text(article))
        if len(sentences) <= num_sentences:
            return ' '.join(sentences)

        n = len(sentences)

        # 1. TF-IDF 打分
        try:
            vec = TfidfVectorizer(tokenizer=tokenize, max_features=5000, ngram_range=(1, 2))
            tfidf = vec.fit_transform(sentences)
            tfidf_scores = np.array(tfidf.sum(axis=1)).flatten()
        except Exception:
            tfidf_scores = np.ones(n)

        # 2. 文本相似度 (基于 TextRank 思想)
        try:
            vec2 = TfidfVectorizer(tokenizer=tokenize, max_features=3000)
            tfidf2 = vec2.fit_transform(sentences)
            sim = cosine_similarity(tfidf2, tfidf2)
            sim_scores = sim.sum(axis=1)
        except Exception:
            sim_scores = np.ones(n)

        # 3. 位置特征 (首句、末句通常更重要)
        pos_scores = np.zeros(n)
        for i in range(n):
            pos = i / n
            pos_scores[i] = 2.0 if i == 0 else (1.5 if i < 3 else (1.2 if i == n - 1 else 1.0))

        # 归一化
        for scores in [tfidf_scores, sim_scores, pos_scores]:
            if scores.max() > scores.min():
                scores[:] = (scores - scores.min()) / (scores.max() - scores.min())

        # 加权融合
        final_scores = 0.35 * tfidf_scores + 0.35 * sim_scores + 0.3 * pos_scores

        top_indices = np.argsort(final_scores)[-num_sentences:]
        top_indices = sorted(top_indices)
        return ' '.join([sentences[i] for i in top_indices])
