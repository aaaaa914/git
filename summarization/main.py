"""
新闻摘要自动生成 — 机器学习课程设计主程序
比赛: CCF BDCI 新闻摘要自动生成 (DataFountain #541)
方法: 仅使用传统机器学习模型 (不使用深度学习)
"""
import os
import sys
import time
import csv
import numpy as np
import pandas as pd
from datasets import load_dataset
from sklearn.model_selection import train_test_split
from rouge_score import rouge_scorer

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from summarization.preprocess import clean_text, split_sentences
from summarization.models import (
    tfidf_summarize, textrank_summarize,
    FeatureBasedSummarizer, EnsembleSummarizer
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)


def load_cnn_dailymail(max_train=5000, max_test=500):
    """加载 CNN/DailyMail 数据集"""
    print("Loading CNN/DailyMail dataset from HuggingFace...")

    # 训练集
    train_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split=f'train[:{max_train}]')
    # 验证集 (作为测试集)
    test_data = load_dataset('abisee/cnn_dailymail', '3.0.0', split=f'test[:{max_test}]')

    print(f"Train samples: {len(train_data)}")
    print(f"Test samples: {len(test_data)}")

    return train_data, test_data


def load_competition_data():
    """尝试加载比赛格式的 CSV 数据"""
    train_csv = os.path.join(DATA_DIR, 'train.csv')
    test_csv = os.path.join(DATA_DIR, 'test.csv')

    if os.path.exists(train_csv) and os.path.exists(test_csv):
        print("Loading competition CSV data...")
        train_df = pd.read_csv(train_csv)
        test_df = pd.read_csv(test_csv)
        print(f"Train: {len(train_df)}, Test: {len(test_df)}")
        print(f"Train columns: {train_df.columns.tolist()}")
        return train_df, test_df
    else:
        print("Competition CSV files not found in data/ directory.")
        print("Using CNN/DailyMail dataset from HuggingFace instead.")
        return None, None


def compute_rouge_l(prediction, reference):
    """计算单个样本的 ROUGE-L F1 分数"""
    scorer = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=True)
    scores = scorer.score(reference, prediction)
    return scores['rougeL'].fmeasure


def evaluate_summarizer(summarizer_func, articles, references, name, num_samples=200):
    """评估摘要模型的 ROUGE-L 表现"""
    print(f"\n{'='*60}")
    print(f"Evaluating: {name}")
    print(f"{'='*60}")

    rouge_scores = []
    n = min(len(articles), num_samples)

    start = time.time()
    for i in range(n):
        try:
            article = articles[i]
            reference = references[i]
            prediction = summarizer_func(article)
            score = compute_rouge_l(prediction, reference)
            rouge_scores.append(score)
        except Exception as e:
            print(f"  Error at sample {i}: {e}")
            rouge_scores.append(0.0)

        if (i + 1) % 50 == 0:
            avg = np.mean(rouge_scores) if rouge_scores else 0
            print(f"  [{i+1}/{n}] Average ROUGE-L: {avg:.4f}")

    elapsed = time.time() - start
    avg_rouge = np.mean(rouge_scores) if rouge_scores else 0.0

    print(f"\n  Final ROUGE-L: {avg_rouge:.4f}")
    print(f"  Time: {elapsed:.1f}s ({elapsed/n:.2f}s per sample)")
    return avg_rouge


def generate_submissions(summarizer_func, articles, output_path, ids=None):
    """生成提交文件"""
    print(f"\nGenerating predictions for {len(articles)} samples...")
    results = []
    for i in range(len(articles)):
        try:
            article = articles[i]
            summary = summarizer_func(article)
            sample_id = ids[i] if ids is not None else i
            results.append({'id': sample_id, 'summary': summary})
        except Exception as e:
            print(f"  Error at sample {i}: {e}")
            sample_id = ids[i] if ids is not None else i
            results.append({'id': sample_id, 'summary': ''})

        if (i + 1) % 100 == 0:
            print(f"  [{i+1}/{len(articles)}] processed")

    df = pd.DataFrame(results)
    df.to_csv(output_path, index=False, encoding='utf-8')
    print(f"Saved {len(results)} predictions to {output_path}")
    return df


def main():
    print("=" * 60)
    print("新闻摘要自动生成 — 机器学习模型")
    print("CCF BDCI Competition #541")
    print("=" * 60)

    # ─── 1. 加载数据 ───
    train_df, test_df = load_competition_data()

    if train_df is not None:
        # 使用比赛数据
        article_col = 'article' if 'article' in train_df.columns else train_df.columns[0]
        summary_col = 'highlights' if 'highlights' in train_df.columns else train_df.columns[1]
        train_articles = train_df[article_col].astype(str).tolist()
        train_summaries = train_df[summary_col].astype(str).tolist()
        test_articles = test_df[article_col].astype(str).tolist() if article_col in test_df.columns else test_df.iloc[:, 0].astype(str).tolist()
    else:
        # 使用 CNN/DailyMail
        train_data, test_data = load_cnn_dailymail(max_train=5000, max_test=500)
        train_articles = [x['article'] for x in train_data]
        train_summaries = [x['highlights'] for x in train_data]
        test_articles = [x['article'] for x in test_data]
        test_references = [x['highlights'] for x in test_data]

    print(f"\nTrain articles: {len(train_articles)}")
    print(f"Test articles: {len(test_articles)}")

    # ─── 2. 划分训练/验证集 ───
    tr_a, val_a, tr_s, val_s = train_test_split(
        train_articles, train_summaries, test_size=0.2, random_state=42
    )
    print(f"Train: {len(tr_a)}, Validation: {len(val_a)}")

    # ─── 3. 模型评估 ───
    results = {}

    # 3a. TF-IDF 方法
    results['TF-IDF'] = evaluate_summarizer(
        lambda x: tfidf_summarize(clean_text(x), num_sentences=3),
        val_a, val_s, 'TF-IDF', num_samples=200
    )

    # 3b. TextRank 方法
    results['TextRank'] = evaluate_summarizer(
        lambda x: textrank_summarize(clean_text(x), num_sentences=3),
        val_a, val_s, 'TextRank', num_samples=200
    )

    # 3c. 集成模型 (TF-IDF + TextRank + 位置)
    ensemble = EnsembleSummarizer()
    results['Ensemble'] = evaluate_summarizer(
        lambda x: ensemble.summarize(x, num_sentences=3),
        val_a, val_s, 'Ensemble (TF-IDF+TextRank+Position)', num_samples=200
    )

    # 3d. SVM 分类器方法
    print(f"\n{'='*60}")
    print("Training SVM-based sentence classifier...")
    print(f"{'='*60}")
    svm_summarizer = FeatureBasedSummarizer(classifier='svm')
    svm_summarizer.fit(tr_a, tr_s, max_train=1000)

    results['SVM'] = evaluate_summarizer(
        lambda x: svm_summarizer.predict_sentences(x, num_sentences=3),
        val_a, val_s, 'SVM Classifier', num_samples=200
    )

    # ─── 4. 输出结果对比 ───
    print(f"\n{'='*60}")
    print("Model Comparison (ROUGE-L)")
    print(f"{'='*60}")
    best_model = None
    best_score = -1
    for name, score in results.items():
        marker = " ★" if score > best_score else ""
        print(f"  {name:20s}: {score:.4f}{marker}")
        if score > best_score:
            best_score = score
            best_model = name

    print(f"\nBest model: {best_model} (ROUGE-L: {best_score:.4f})")

    # ─── 5. 生成测试集预测 ───
    print(f"\n{'='*60}")
    print("Generating Final Predictions")
    print(f"{'='*60}")

    # 用最佳模型生成预测
    if best_model == 'TF-IDF':
        final_func = lambda x: tfidf_summarize(clean_text(x), num_sentences=3)
    elif best_model == 'TextRank':
        final_func = lambda x: textrank_summarize(clean_text(x), num_sentences=3)
    elif best_model == 'SVM':
        final_func = lambda x: svm_summarizer.predict_sentences(x, num_sentences=3)
    else:
        final_func = lambda x: ensemble.summarize(x, num_sentences=3)

    submission_path = os.path.join(DATA_DIR, 'submission.csv')
    generate_submissions(final_func, test_articles, submission_path)

    # ─── 6. 保存结果日志 ───
    log_path = os.path.join(BASE_DIR, 'results.txt')
    with open(log_path, 'w', encoding='utf-8') as f:
        f.write("新闻摘要自动生成 — 模型评估结果\n")
        f.write("=" * 50 + "\n")
        f.write(f"数据集: CNN/DailyMail\n")
        f.write(f"训练集: {len(tr_a)} | 验证集: {len(val_a)} | 测试集: {len(test_articles)}\n\n")
        f.write("模型 ROUGE-L 对比:\n")
        for name, score in results.items():
            f.write(f"  {name}: {score:.4f}\n")
        f.write(f"\n最佳模型: {best_model} (ROUGE-L: {best_score:.4f})\n")
    print(f"\nResults saved to {log_path}")

    print(f"\n{'='*60}")
    print("ALL DONE!")
    print(f"{'='*60}")
    return results


if __name__ == '__main__':
    main()
