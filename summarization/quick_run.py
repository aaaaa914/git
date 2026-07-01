"""
快速运行脚本 — 在小数据集上测试所有模型
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from datasets import load_dataset
from sklearn.model_selection import train_test_split
from rouge_score import rouge_scorer

from summarization.models import (
    tfidf_summarize, textrank_summarize,
    FeatureBasedSummarizer, EnsembleSummarizer
)
from summarization.preprocess import clean_text

print("=" * 60)
print("Loading data...")
print("=" * 60)

# 加载数据
train_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split='train[:2000]')
test_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split='test[:200]')

articles = [x['article'] for x in train_data]
summaries = [x['highlights'] for x in train_data]
test_articles = [x['article'] for x in test_data]
test_references = [x['highlights'] for x in test_data]

print(f"Train: {len(articles)}, Test: {len(test_articles)}")

# 划分
tr_a, val_a, tr_s, val_s = train_test_split(articles, summaries, test_size=0.3, random_state=42)
print(f"Train: {len(tr_a)}, Val: {len(val_a)}")

# ROUGE 评估器
scorer = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)

def evaluate(name, summarizer_func, samples=100):
    print(f"\n{'='*50}")
    print(f"Evaluating: {name}")
    print(f"{'='*50}")
    n = min(len(val_a), samples)
    scores = []
    start = time.time()
    for i in range(n):
        try:
            pred = summarizer_func(val_a[i])
            ref = val_s[i]
            s = scorer.score(ref, pred)['rougeL'].fmeasure
            scores.append(s)
        except Exception as e:
            scores.append(0.0)
        if (i + 1) % 25 == 0:
            print(f"  [{i+1}/{n}] Avg ROUGE-L: {np.mean(scores):.4f}")
    elapsed = time.time() - start
    avg = np.mean(scores)
    print(f"  Final: {avg:.4f} | Time: {elapsed:.1f}s")
    return avg

results = {}

# 1. TF-IDF
results['TF-IDF'] = evaluate('TF-IDF',
    lambda x: tfidf_summarize(clean_text(x), num_sentences=3), 100)

# 2. TextRank
results['TextRank'] = evaluate('TextRank',
    lambda x: textrank_summarize(clean_text(x), num_sentences=3), 100)

# 3. Ensemble
ensemble = EnsembleSummarizer()
results['Ensemble'] = evaluate('Ensemble',
    lambda x: ensemble.summarize(x, num_sentences=3), 100)

# 4. SVM
print(f"\n{'='*50}")
print("Training SVM classifier...")
print(f"{'='*50}")
svm = FeatureBasedSummarizer(classifier='svm')
svm.fit(tr_a, tr_s, max_train=800)
results['SVM'] = evaluate('SVM',
    lambda x: svm.predict_sentences(x, num_sentences=3), 100)

# 5. Random Forest
rf = FeatureBasedSummarizer(classifier='rf')
rf.fit(tr_a, tr_s, max_train=800)
results['RandomForest'] = evaluate('Random Forest',
    lambda x: rf.predict_sentences(x, num_sentences=3), 100)

# 输出结果
print(f"\n{'='*60}")
print("FINAL RESULTS (ROUGE-L)")
print(f"{'='*60}")
best_name, best_score = '', -1
for name, score in results.items():
    marker = " <-- BEST" if score > best_score else ""
    if score > best_score:
        best_score = score
        best_name = name
    print(f"  {name:20s}: {score:.4f}{marker}")

print(f"\nBest: {best_name} ({best_score:.4f})")

# 保存结果
output = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.txt')
with open(output, 'w', encoding='utf-8') as f:
    f.write("新闻摘要自动生成 — 模型评估结果\n")
    f.write("=" * 50 + "\n\n")
    f.write(f"数据集: CNN/DailyMail | 训练: {len(tr_a)} | 验证: {len(val_a)}\n\n")
    f.write("ROUGE-L 分数:\n")
    for name, score in results.items():
        f.write(f"  {name}: {score:.4f}\n")
    f.write(f"\n最佳模型: {best_name} ({best_score:.4f})\n")
print(f"\nSaved to: {output}")
print("DONE!")
