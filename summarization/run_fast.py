"""
快速评估脚本 — 仅 TF-IDF + TextRank + Ensemble
(跳过SVM/RF以避免长时间训练)
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from datasets import load_dataset
from sklearn.model_selection import train_test_split
from rouge_score import rouge_scorer

from summarization.models import tfidf_summarize, textrank_summarize, EnsembleSummarizer
from summarization.preprocess import clean_text

print("Loading CNN/DailyMail dataset...")
train_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split='train[:2000]')
test_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split='test[:300]')

articles = [x['article'] for x in train_data]
summaries = [x['highlights'] for x in train_data]
test_articles = [x['article'] for x in test_data]
test_references = [x['highlights'] for x in test_data]

print(f"Train: {len(articles)}, Test: {len(test_articles)}")

tr_a, val_a, tr_s, val_s = train_test_split(articles, summaries, test_size=0.3, random_state=42)
print(f"Train: {len(tr_a)}, Val: {len(val_a)}")

scorer = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)

def evaluate(name, summarizer_func, samples=150):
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
        except:
            scores.append(0.0)
        if (i + 1) % 30 == 0:
            print(f"  [{i+1}/{n}] Avg: {np.mean(scores):.4f}")
    elapsed = time.time() - start
    avg = np.mean(scores)
    print(f"  ROUGE-L: {avg:.4f} | Time: {elapsed:.1f}s")
    return avg

results = {}

# 1. TF-IDF
results['TF-IDF'] = evaluate('TF-IDF',
    lambda x: tfidf_summarize(clean_text(x), num_sentences=3), 150)

# 2. TextRank
results['TextRank'] = evaluate('TextRank',
    lambda x: textrank_summarize(clean_text(x), num_sentences=3), 150)

# 3. Ensemble
ensemble = EnsembleSummarizer()
results['Ensemble'] = evaluate('Ensemble',
    lambda x: ensemble.summarize(x, num_sentences=3), 150)

# 打印结果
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

# 保存
output = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.txt')
with open(output, 'w', encoding='utf-8') as f:
    f.write("新闻摘要自动生成 — 模型评估结果\n")
    f.write("="*50 + "\n")
    f.write(f"数据集: CNN/DailyMail\n")
    f.write(f"训练集: {len(tr_a)} | 验证集: {len(val_a)} | 测试集: {len(test_articles)}\n\n")
    f.write("模型 ROUGE-L 对比:\n")
    for name, score in results.items():
        f.write(f"  {name}: {score:.4f}\n")
    f.write(f"\n最佳模型: {best_name} (ROUGE-L: {best_score:.4f})\n")
print(f"\nSaved to: {output}")

# 生成测试集预测
print(f"\nGenerating predictions for {len(test_articles)} test samples...")
final_func = lambda x: ensemble.summarize(x, num_sentences=3)

predictions = []
for i in range(len(test_articles)):
    try:
        summary = final_func(test_articles[i])
    except:
        summary = ''
    predictions.append({'id': i, 'summary': summary})
    if (i + 1) % 50 == 0:
        print(f"  [{i+1}/{len(test_articles)}]")

import pandas as pd
sub_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'submission.csv')
os.makedirs(os.path.dirname(sub_path), exist_ok=True)
pd.DataFrame(predictions).to_csv(sub_path, index=False, encoding='utf-8')
print(f"Submission saved to: {sub_path}")
print("DONE!")
