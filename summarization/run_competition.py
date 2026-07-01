"""
使用比赛数据集训练和预测
数据格式: train_dataset.csv (id\tarticle\thighlights)
         test_dataset.csv (id\tarticle)
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from rouge_score import rouge_scorer

from summarization.models import tfidf_summarize, textrank_summarize, EnsembleSummarizer
from summarization.preprocess import clean_text

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN_PATH = os.path.join(BASE_DIR, 'train_dataset.csv')
TEST_PATH = os.path.join(BASE_DIR, 'test_dataset.csv')
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 60)
print("Loading competition data...")
print("=" * 60)

# 加载训练数据 (tab-separated: id, article, highlights)
train_df = pd.read_csv(TRAIN_PATH, sep='\t', header=None,
                       names=['id', 'article', 'highlights'],
                       on_bad_lines='skip', engine='python')
print(f"Train data: {len(train_df)} samples")
print(f"Columns: {train_df.columns.tolist()}")

# 加载测试数据 (tab-separated: id, article)
test_df = pd.read_csv(TEST_PATH, sep='\t', header=None,
                      names=['id', 'article'],
                      on_bad_lines='skip', engine='python')
print(f"Test data: {len(test_df)} samples")
print(f"Columns: {test_df.columns.tolist()}")

# 提取数据
train_articles = train_df['article'].astype(str).tolist()
train_highlights = train_df['highlights'].astype(str).tolist()
test_ids = test_df['id'].tolist()
test_articles = test_df['article'].astype(str).tolist()

# 划分训练/验证集
tr_a, val_a, tr_s, val_s = train_test_split(
    train_articles, train_highlights, test_size=0.2, random_state=42
)
print(f"\nTrain: {len(tr_a)}, Validation: {len(val_a)}")

# ROUGE 评估
scorer = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)

def evaluate(name, summarizer_func, samples=200):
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
        except Exception:
            scores.append(0.0)
        if (i + 1) % 50 == 0 and scores:
            print(f"  [{i+1}/{n}] Avg: {np.mean(scores):.4f}")
    elapsed = time.time() - start
    avg = np.mean(scores) if scores else 0.0
    print(f"  ROUGE-L: {avg:.4f} | Time: {elapsed:.1f}s ({elapsed/n:.2f}s/sample)")
    return avg

results = {}

# 1. TF-IDF
results['TF-IDF'] = evaluate('TF-IDF',
    lambda x: tfidf_summarize(clean_text(x), num_sentences=3), 200)

# 2. TextRank
results['TextRank'] = evaluate('TextRank',
    lambda x: textrank_summarize(clean_text(x), num_sentences=3), 200)

# 3. Ensemble
ensemble = EnsembleSummarizer()
results['Ensemble'] = evaluate('Ensemble',
    lambda x: ensemble.summarize(x, num_sentences=3), 200)

# 输出对比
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

print(f"\nBest model: {best_name} (ROUGE-L: {best_score:.4f})")

# 用最佳模型生成测试集预测
print(f"\n{'='*60}")
print(f"Generating predictions for {len(test_articles)} test samples...")
print(f"{'='*60}")

if best_name == 'TF-IDF':
    final_func = lambda x: tfidf_summarize(clean_text(x), num_sentences=3)
elif best_name == 'TextRank':
    final_func = lambda x: textrank_summarize(clean_text(x), num_sentences=3)
else:
    final_func = lambda x: ensemble.summarize(x, num_sentences=3)

predictions = []
for i in range(len(test_articles)):
    try:
        summary = final_func(test_articles[i])
    except Exception:
        summary = ''
    predictions.append({'id': test_ids[i], 'summary': summary})
    if (i + 1) % 100 == 0:
        print(f"  [{i+1}/{len(test_articles)}]")

# 保存提交文件
sub_path = os.path.join(OUTPUT_DIR, 'submission_final.csv')
pd.DataFrame(predictions).to_csv(sub_path, index=False, encoding='utf-8')
print(f"\nSubmission saved to: {sub_path}")
print(f"Total predictions: {len(predictions)}")

# 保存结果日志
log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results_competition.txt')
with open(log_path, 'w', encoding='utf-8') as f:
    f.write("新闻摘要自动生成 — 比赛数据集评估结果\n")
    f.write("=" * 50 + "\n")
    f.write(f"训练集: {len(train_articles)} | 验证集: {len(val_a)} | 测试集: {len(test_articles)}\n\n")
    f.write("模型 ROUGE-L 对比:\n")
    for name, score in results.items():
        f.write(f"  {name}: {score:.4f}\n")
    f.write(f"\n最佳模型: {best_name} (ROUGE-L: {best_score:.4f})\n")
print(f"Results log saved to: {log_path}")
print("\nDONE!")
