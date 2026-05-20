"""
Steam 游戏受欢迎程度预测 — 最终版
- 训练集: SteamGames 71K (mexwell/steamgames) — 丰富特征
- 测试集: Steam Top 1495 Games (patelris) — 外部跨数据集
- 目标: 预测 recommendations (log变换回归)
"""
import os, pickle, warnings
warnings.filterwarnings('ignore')

import torch, torch.nn as nn, torch.optim as optim
from torch.utils.data import Dataset, DataLoader
import kagglehub, pandas as pd, numpy as np
import matplotlib
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error

matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
BASE = os.path.dirname(__file__)
print(f"Device: {device}")

# ======================== 1. 加载训练数据 ========================
print("\n" + "="*55)
print("Part 1: Load & Feature Engineering (mexwell/steamgames 71K)")
print("="*55)

tr_path = kagglehub.dataset_download("mexwell/steamgames")
df = pd.read_csv(f"{tr_path}/games.csv", low_memory=False)
print(f"Raw: {len(df)} samples")

# 只保留 recommendations > 0 的样本
df = df[df['Recommendations'] > 0].copy()
print(f"Filtered (>0 rec): {len(df)} samples")

# ======================== 2. 特征工程 ========================
y_raw = df['Recommendations'].values.astype(np.float32)
y_log = np.log1p(y_raw)

feat_list = []
feat_names = []

def add_feat(name, arr):
    feat_list.append(arr.astype(np.float32))
    feat_names.append(name)

# --- 数值特征 (10个) ---
add_feat('log_price',       np.log1p(df['Price'].fillna(0).values))
add_feat('log_peak_ccu',    np.log1p(df['Peak CCU'].fillna(0).values))
add_feat('metacritic',      df['Metacritic score'].fillna(0).values / 100.0)
add_feat('log_achievements',np.log1p(df['Achievements'].fillna(0).values))
add_feat('log_dlc',         np.log1p(df['DLC count'].fillna(0).values))
add_feat('log_playtime',    np.log1p(df['Average playtime forever'].fillna(0).values))
add_feat('required_age',    np.clip(df['Required age'].fillna(0).values, 0, 18) / 18.0)
add_feat('platform_win',    df['Windows'].fillna(False).astype(float).values)
add_feat('platform_mac',    df['Mac'].fillna(False).astype(float).values)
add_feat('platform_linux',  df['Linux'].fillna(False).astype(float).values)

# --- Genres one-hot (top 25) ---
def tag_counts(series, sep=','):
    counts = {}
    for v in series.dropna():
        for t in str(v).split(sep):
            t = t.strip()
            if t: counts[t] = counts.get(t, 0) + 1
    return [k for k, _ in sorted(counts.items(), key=lambda x: -x[1])]

top_genres = tag_counts(df['Genres'])[:25]
for g in top_genres:
    key = g.replace(' ', '_').replace("'", "")
    add_feat(f'genre_{key}',
             df['Genres'].fillna('').apply(lambda x: 1.0 if g in str(x) else 0.0).values)

# --- Categories one-hot (top 25) ---
top_cats = tag_counts(df['Categories'])[:25]
for c in top_cats:
    key = c.replace(' ', '_').replace("'", "")[:30]
    add_feat(f'cat_{key}',
             df['Categories'].fillna('').apply(lambda x: 1.0 if c in str(x) else 0.0).values)

X_all = np.column_stack(feat_list)
print(f"Features: {X_all.shape[1]} (10 numeric + {len(top_genres)} genres + {len(top_cats)} categories)")

# 标准化
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_all)

# 划分
X_tr, X_val, y_tr, y_val = train_test_split(X_scaled, y_log, test_size=0.15, random_state=42)
print(f"Train: {len(X_tr)} | Val: {len(X_val)}")

# ======================== 3. 模型定义 ========================
INPUT_DIM = X_all.shape[1]

class SteamNet(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.35),
            nn.Linear(256, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(64, 32), nn.ReLU(), nn.Dropout(0.1),
            nn.Linear(32, 1),
        )
    def forward(self, x): return self.net(x)

class GD(Dataset):
    def __init__(self, X, y): self.X, self.y = torch.FloatTensor(X), torch.FloatTensor(y)
    def __len__(self): return len(self.y)
    def __getitem__(self, i): return self.X[i], self.y[i]

tr_ld = DataLoader(GD(X_tr, y_tr), batch_size=512, shuffle=True)
vl_ld = DataLoader(GD(X_val, y_val), batch_size=512, shuffle=False)

model = SteamNet(INPUT_DIM).to(device)
criterion = nn.HuberLoss(delta=0.5)
opt = optim.AdamW(model.parameters(), lr=0.002, weight_decay=1e-4)
sched = optim.lr_scheduler.ReduceLROnPlateau(opt, patience=15, factor=0.4, min_lr=1e-5)

print(f"Params: {sum(p.numel() for p in model.parameters()):,}")

# ======================== 4. 训练 ========================
print("\n" + "="*55)
print("Part 2: Training")
print("="*55)

def train_ep(m, l, c, o, d):
    m.train(); t=0.0
    for x,y in l: x,y=x.to(d),y.to(d); o.zero_grad(); ls=c(m(x).squeeze(),y); ls.backward(); o.step(); t+=ls.item()
    return t/len(l)

@torch.no_grad()
def eval_ep(m, l, c, d):
    m.eval(); t=0.0
    for x,y in l: x,y=x.to(d),y.to(d); t+=c(m(x).squeeze(),y).item()
    return t/len(l)

EP = 200
tl, vl = [], []
best = float('inf')

for ep in range(EP):
    tr_l = train_ep(model, tr_ld, criterion, opt, device)
    vl_l = eval_ep(model, vl_ld, criterion, device)
    sched.step(vl_l)
    tl.append(tr_l); vl.append(vl_l)
    if vl_l < best: best = vl_l; best_sd = {k:v.cpu().clone() for k,v in model.state_dict().items()}
    if (ep+1)%25==0:
        print(f"  E{ep+1:3d}/{EP} | Tr:{tr_l:.4f} Vl:{vl_l:.4f} | LR:{opt.param_groups[0]['lr']:.6f}")

model.load_state_dict(best_sd)
print(f"\nBest Val Loss: {best:.4f}")

# 保存模型 + scaler + 特征名
torch.save(model.state_dict(), os.path.join(BASE, 'steam_model.pth'))
with open(os.path.join(BASE, 'scaler.pkl'), 'wb') as f:
    pickle.dump((scaler, feat_names, top_genres, top_cats), f)
print("Saved: steam_model.pth + scaler.pkl")

# ======================== 5. 验证集评估 (同分布) ========================
print("\n" + "="*55)
print("Part 3: Validation (same-distribution)")
print("="*55)

model.eval()
with torch.no_grad():
    vp_log = model(torch.FloatTensor(X_val).to(device)).squeeze().cpu().numpy()
vp = np.expm1(vp_log); vt = np.expm1(y_val)

vr2 = r2_score(vt, vp); vmae = mean_absolute_error(vt, vp); vrmse = np.sqrt(mean_squared_error(vt, vp))
print(f"  R2={vr2:.4f}  MAE={vmae:.0f}  RMSE={vrmse:.0f}")

# ======================== 6. 外部测试集 (跨数据集) ========================
print("\n" + "="*55)
print("Part 4: External Test (patelris/steam-top-1495)")
print("="*55)

ext_path = kagglehub.dataset_download("patelris/steam-top-1495-games-dataset")
df_ext = pd.read_csv(f"{ext_path}/steam_top_games_2026.csv")
df_ext = df_ext[df_ext['recommendations'] > 0].copy()
print(f"External samples: {len(df_ext)}")

# 构建外部特征 (对齐训练特征名)
ext_f = []

# 数值特征(列名映射)
ext_f.append(np.log1p(df_ext['price_usd'].fillna(0).values).astype(np.float32))
ext_f.append(np.log1p(df_ext['peak_ccu'].fillna(0).values).astype(np.float32))
ext_f.append((df_ext['metacritic_score'].fillna(0).values / 100.0).astype(np.float32))
ext_f.append(np.log1p(df_ext['achievements'].fillna(0).values).astype(np.float32))
ext_f.append(np.log1p(df_ext['dlc_count'].fillna(0).values).astype(np.float32))
ext_f.append(np.log1p(df_ext['avg_playtime_forever'].fillna(0).values).astype(np.float32))
ext_f.append((np.clip(df_ext['required_age'].fillna(0).values, 0, 18) / 18.0).astype(np.float32))
ext_f.append(df_ext['platforms_win'].fillna(False).astype(float).values.astype(np.float32))
ext_f.append(df_ext['platforms_mac'].fillna(False).astype(float).values.astype(np.float32))
ext_f.append(df_ext['platforms_linux'].fillna(False).astype(float).values.astype(np.float32))

# Genres (外部数据集用分号)
for g in top_genres:
    ext_f.append(df_ext['genres'].fillna('').apply(
        lambda x, g=g: 1.0 if g.lower() in str(x).lower() else 0.0).values.astype(np.float32))

# Categories
for c in top_cats:
    ext_f.append(df_ext['categories'].fillna('').apply(
        lambda x, c=c: 1.0 if c.lower() in str(x).lower() else 0.0).values.astype(np.float32))

X_ext = np.column_stack(ext_f)
X_ext_s = scaler.transform(X_ext)
y_ext_raw = df_ext['recommendations'].values.astype(np.float32)

with torch.no_grad():
    ep_log = model(torch.FloatTensor(X_ext_s).to(device)).squeeze().cpu().numpy()
ep = np.expm1(ep_log); et = y_ext_raw

er2 = r2_score(et, ep); emae = mean_absolute_error(et, ep); ermse = np.sqrt(mean_squared_error(et, ep))
mask_e = et < 500000
er2f = r2_score(et[mask_e], ep[mask_e]); emaef = mean_absolute_error(et[mask_e], ep[mask_e])

print(f"  Full:   R2={er2:.4f}  MAE={emae:.0f}  RMSE={ermse:.0f}")
print(f"  Filter: R2={er2f:.4f}  MAE={emaef:.0f}")

# ======================== 7. 可视化报告 ========================
print("\n" + "="*55)
print("Part 5: 生成可视化报告")
print("="*55)

fig, ax = plt.subplots(2, 3, figsize=(20, 12))
fig.suptitle('Steam 游戏受欢迎程度预测 — 最终模型报告', fontsize=16, fontweight='bold')

# 1: 训练损失曲线
a = ax[0,0]
a.plot(tl, color='#2196F3', alpha=0.7, lw=1, label='训练损失')
a.plot(vl, color='#FF5722', alpha=0.9, lw=1.5, label='验证损失')
bep = np.argmin(vl)
a.axvline(bep, color='green', ls='--', alpha=0.5, label=f'最佳轮次 (第{bep+1}轮)')
a.set(xlabel='训练轮次', ylabel='Huber 损失', title='训练损失曲线')
a.legend(); a.grid(alpha=0.3)

# 2: 验证集预测 vs 真实值
a = ax[0,1]
a.scatter(vt, vp, alpha=0.4, s=12, c='#2196F3', ec='none')
mx = max(vt.max(), vp.max())
a.plot([0, mx], [0, mx], 'r--', lw=2, label='完美预测线')
a.set(xlabel='真实推荐数', ylabel='预测推荐数',
      title=f'验证集 (R$^2$={vr2:.3f}, MAE={vmae:.0f})')
a.legend(); a.grid(alpha=0.3)

# 3: 外部测试集预测 vs 真实值
a = ax[0,2]
n = min(800, len(et)); idx = np.random.choice(len(et), n, replace=False)
a.scatter(et[idx], ep[idx], alpha=0.5, s=15, c='#FF5722', ec='none')
mxe = max(et[idx].max(), ep[idx].max())
a.plot([0, mxe], [0, mxe], 'r--', lw=2, label='完美预测线')
a.set(xlabel='真实推荐数', ylabel='预测推荐数',
      title=f'外部测试集 — Steam Top 1495 (R$^2$={er2:.3f})')
a.legend(); a.grid(alpha=0.3)

# 4: 残差分布
a = ax[1,0]
rv = vp - vt; re = ep[mask_e] - et[mask_e]
a.hist(np.clip(rv, -50000, 50000), bins=60, alpha=0.6, color='#2196F3',
       label=f'验证集 (标准差={rv.std():.0f})')
a.hist(np.clip(re, -50000, 50000), bins=60, alpha=0.6, color='#FF5722',
       label=f'外部集 (标准差={re.std():.0f})')
a.axvline(0, color='black', ls='--', lw=1.5)
a.set(xlabel='残差 (预测值 - 真实值)', ylabel='频数', title='残差分布对比')
a.legend(); a.grid(alpha=0.3, axis='y')

# 5: 按推荐量级分组的 R²
a = ax[1,1]
bins = [0, 100, 500, 2000, 10000, 1000000]
labs = ['0-100', '100-500', '500-2千', '2千-1万', '1万+']

def grp_r2(true, pred, bins, labs):
    b = pd.cut(true, bins=bins, labels=labs)
    return [r2_score(true[b==lb], pred[b==lb]) if (b==lb).sum()>5 else np.nan for lb in labs]

vr2s = grp_r2(vt, vp, bins, labs)
er2s = grp_r2(et[mask_e], ep[mask_e], bins, labs)

x = np.arange(len(labs)); w = 0.35
a.bar(x-w/2, vr2s, w, label='验证集 R$^2$', color='#2196F3', alpha=0.85)
a.bar(x+w/2, er2s, w, label='外部集 R$^2$', color='#FF5722', alpha=0.85)
a.set(xlabel='推荐数范围', ylabel='R$^2$ 分数', title='不同推荐量级下的 R$^2$ 对比')
a.set_xticks(x); a.set_xticklabels(labs)
a.legend(); a.grid(alpha=0.3, axis='y'); a.axhline(0, color='black', lw=0.8)

# 6: 综合总结表
a = ax[1,2]; a.axis('off')
summary = f"""
{'='*40}
          最终模型报告
{'='*40}

训练数据:
  mexwell/steamgames (共71K)
  使用: {len(df):,} 款游戏 (推荐>0)
  特征: 共 {INPUT_DIM} 个
    - 10 个数值特征 (价格, 最高在线,
      媒体评分, 成就数, DLC数,
      游玩时长, 年龄限制, 3个平台)
    - {len(top_genres)} 个游戏类型独热编码
    - {len(top_cats)} 个分类标签独热编码

验证集 (同分布, 15%):
  R$^2$  = {vr2:>12.4f}
  MAE  = {vmae:>12.0f}
  RMSE = {vrmse:>12.0f}

外部测试集 (跨数据集):
  Steam Top 1495 Games
  样本数 = {len(df_ext):>12,}
  R$^2$  = {er2:>12.4f}
  MAE  = {emae:>12.0f}

模型架构:
  [{INPUT_DIM}]->256->128->64->32->[1]
  批量归一化 + ReLU + Dropout
  HuberLoss + AdamW + 学习率调度

目标变量: log1p(推荐数)

关键预测特征:
  最高同时在线、媒体评分、
  成就数、游玩时长、价格
{'='*40}
"""
a.text(0.04, 0.95, summary, transform=a.transAxes, fontsize=7.5, va='top',
       fontfamily='monospace', bbox=dict(boxstyle='round', fc='#FFF9C4', alpha=0.9))

plt.tight_layout()
rp = os.path.join(BASE, 'model_report.png')
plt.savefig(rp, dpi=150, bbox_inches='tight')
plt.close()
print(f"Report saved: {rp}")

print("\n" + "="*55)
print("ALL DONE — Model trained and evaluated!")
print("="*55)
