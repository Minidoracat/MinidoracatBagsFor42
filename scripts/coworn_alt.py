# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy"]
# ///
"""同穿替代模型（alt model）產生器：開了 B42PackMule、強化版同時和背包穿戴時，由引擎原生
m_AltMaleModel／m_AltFemaleModel 切換成避讓擺法，避免背包與行李袋／槍箱／球袋／斜背包互穿。

用法（repo 根目錄）：
    uv run scripts/coworn_alt.py             寫入 8 個 MOD 的 _Low.X 與 scripts/coworn_alt_map.json
    uv run scripts/coworn_alt.py --check     重建到暫存資料夾並逐位元組比對（遊戲更新後重跑）

來源：scripts/theme_shapes.json 中 SPECS 內 4 種形狀的代表款（representative）物品腳本的
ClothingItem 原版 XML（m_MaleModel／m_FemaleModel），依 gen_reinforced.py 的路徑規則解析成磁碟上的
真實 .X 檔，輸出 MDB_<來源主幹>_Low.X（檔名主幹照磁碟真實大小寫，例 M_Duffelbag → MDB_M_Duffelbag_Low.X）。

做法（2026-12-11 使用者定案）：
- 純依骨頭權重分離包身與背帶（不使用 y 高度門檻）：點焊連通塊內所有頂點 Bip01_BackPack >= 0.99 為剛體包身塊。
  - keep_strap = False（行李袋 DD、槍箱 RC、球袋 GC）：刪除含非 BackPack 骨頭的背帶塊，只留純 Bip01_BackPack = 1.0
    包身；以 SVD 主軸建立右手正交基底（det = +1）對齊到目標方向、等比縮放、旋轉並置中，不改 UV 與面序。
  - keep_strap = True（斜背包 SB，包身與背帶屬單一封閉連通塊）：保留全部網格與權重，依每點 Bip01_BackPack 權重
    平滑混合原座標與剛體變換座標，並將過渡段頂點推離身體。
- 刪掉背帶的三款補上帶子，看起來綁在背包上（SPECS 的 straps，使用者在審核頁選定）：行李袋 DS4 三點快掛（提把、
  兩端 D 環各一條直帶）、槍箱 RS1／球袋 GS1 側邊兩條壓縮帶（繞包身外側，兩股收進背包）。帶子與扣件借包身貼圖上
  現成的織帶／扣件 UV 區塊，全綁 Bip01_BackPack = 1；包身頂點與面排在合併網格最前面。
- 行李袋另將網格空間剛體變換換算至 Bip01_BackPack 骨頭空間（行向量、列優先：p' = s · R · p + t），
  寫入 scripts/coworn_alt_map.json 的 attach 欄位，並用替代模型純包身頂點逐點自我驗證（誤差 < 1e-4）。

檢查（讀回產出的 .X，任一項超標就 sys.exit）：
  1. 面朝外比例 >= 0.95、UV 與面數／頂點數正確、det(R) = +1。
  2. 同性別 12 款背包（綁定姿勢）互穿 crossings 只算包身面：DD／RC／GC 為 0；SB（Bip01_BackPack >= 0.99 的面）
     男 <= 54、女 <= 29。帶子頭（端面 4 角＋中心）要埋進同性別 12 款背包，以及 when 裡其他形狀的原版代表模型
     （RC 的原版行李袋）>= 3 mm：背包拆成連通塊，兩個射線方向都判在裡面才算。
  3. DD 另檢查原版右側 4 款側背包、本 MOD 4 款鏡像側背包（scripts/satchel_mirror_map.json）、漁具籃、3 款後腰包
     （綁定姿勢與 Bob_Idle t=0 取大）：包身皆 0；帶子對側背包男 <= 24、女 <= 30，對漁具籃與後腰包 0。
     原版 6 款床捲（睡袋捲／帳篷捲 AABB 在 Bob_Idle t=0）和包身、帶子皆不重疊（兩者分開算包圍盒）。
  4. 手腳穿進包裡（Bob_Idle／Bob_Walk／Bob_Run 共 24 格，左右兩側手臂與腿部）：DD／RC／GC 整件（含帶子）為 0；
     SB 男 <= 6.0% / 14.0 mm、女為 0。
  （註：背包側邊掛件 FBX 如水壺／雨傘／背後長槍，以及背包下緣玩偶 Plushie2 與三件同穿已於設計期離線完整驗證；
    帶子對這些掛件、對斜背包替代模型的交錯是設計期量測、列為已知限制。本工具不依賴 Blender／FBX，故不在這裡重驗。）

輸出：
- MOD/.../42/media/models_X/Skinned/BackPacks/MDB_<來源主幹>_Low.X（4 形狀 × 男女共 8 檔）
- scripts/coworn_alt_map.json（供 scripts/gen_reinforced.py 寫入強化版 XML 與 MDB_Upgrade.lua）
"""
import json
import math
import os
import re
import shutil
import sys
import tempfile

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "blender", "bags"))
import gen_reinforced as gr  # noqa: E402
import xio  # noqa: E402

MAP = os.path.join(HERE, "coworn_alt_map.json")
MIRROR_MAP = os.path.join(HERE, "satchel_mirror_map.json")
OUT_DIR = r"media\models_X\Skinned\BackPacks"
BP_BONE = "Bip01_BackPack"
BP_THRESH = 0.99

# 2026-12-11 使用者定案之 4 種形狀替代模型設定（DD 男版已微調 target_center 清零 ExpeditionPack 互穿）
SPECS = {
    "Bag_DuffelBag": {
        "when": ["Bag_ALICEpack"],
        "keep_strap": False,
        "attach": True,
        "transform": {
            "mode": "align",
            "scale": 0.75,
            "axis0_hint": [1.0, 0.0, 0.0],
            "axis2_hint": [0.0, 0.0, 1.0],
            "target_axis0": [1.0, 0.0, 0.0],
            "target_axis2": [0.0, 0.0, 1.0],
            "rot_xyz_deg": [35.0, 0.0, 0.0],
            "target_center": [0.0, 0.561, 0.312],
        },
        "transform_F": {
            "target_center": [0.0, 0.580, 0.312],
        },
        "max_bp_cross": {"M": 0, "F": 0},
        "max_limb": {"M": (0.0, 0.0), "F": (0.0, 0.0)},
        "check_hip_and_bedroll": True,
        # 帶子收點是背包裡的點（模型空間、綁定姿勢，和 target_center 同座標系）；側背包上限見檔頭檢查 3
        "straps": {
            "kind": "hang3",
            "uv_web": (0.032, 0.400, 0.070, 0.920), "uv_metal": (0.166, 0.832, 0.208, 0.896), "uv_plastic": (0.016, 0.016, 0.082, 0.110),
            "ends": {"M": {"mid": [0.0, 0.680, 0.150], "side": [0.032, 0.676, 0.142]},
                     "F": {"mid": [0.0, 0.678, 0.130], "side": [0.032, 0.674, 0.122]}},
            "max_satchel_cross": {"M": 24, "F": 30},
        },
    },
    "Bag_RifleCaseCloth": {
        "when": ["Bag_ALICEpack", "Bag_DuffelBag"],
        "keep_strap": False,
        "attach": False,
        "transform": {
            "mode": "align",
            "scale": 0.95,
            "axis0_hint": [0.0, 1.0, 0.0],
            "axis2_hint": [0.0, 0.0, 1.0],
            "target_axis0": [0.0, 1.0, 0.0],
            "target_axis2": [0.0, 0.0, 1.0],
            "rot_xyz_deg": [0.0, 84.0, 0.0],
            "target_center": [0.165, 0.675, 0.242],
        },
        "transform_F": {
            "target_center": [0.161, 0.681, 0.230],
        },
        "max_bp_cross": {"M": 0, "F": 0},
        "max_limb": {"M": (0.0, 0.0), "F": (0.0, 0.0)},
        # bands：每條（包身上的帶高 y，背包裡的收點）；uv 一律 (u0, v0, u1, v1)
        "straps": {
            "kind": "bands", "half_w": 0.011, "half_t": 0.0025, "buckle_dir": (0.70, 0.71), "along_u": False,
            "uv_web": (0.778, 0.080, 0.828, 0.920), "uv_buckle": (0.618, 0.196, 0.682, 0.244),
            "bands": {"M": [(0.784, [0.032, 0.670, 0.144]), (0.600, [0.035, 0.633, 0.145])],
                      "F": [(0.776, [0.030, 0.655, 0.130]), (0.602, [0.035, 0.627, 0.134])]},
        },
    },
    "Bag_GolfBag": {
        "when": ["Bag_ALICEpack"],
        "keep_strap": False,
        "attach": False,
        "transform": {
            "mode": "align",
            "scale": 0.85,
            "axis0_hint": [-0.9, 0.5, 0.0],
            "axis2_hint": [0.0, 0.0, 1.0],
            "target_axis0": [0.0, 1.0, 0.0],
            "target_axis2": [0.0, 0.0, 1.0],
            "rot_xyz_deg": [0.0, 48.0, 0.0],
            "target_center": [0.198, 0.695, 0.250],
        },
        "transform_F": {
            "target_center": [0.193, 0.701, 0.238],
        },
        "max_bp_cross": {"M": 0, "F": 0},
        "max_limb": {"M": (0.0, 0.0), "F": (0.0, 0.0)},
        "straps": {
            "kind": "bands", "half_w": 0.012, "half_t": 0.0028, "buckle_dir": (0.35, 0.94), "along_u": True,
            "uv_web": (0.080, 0.725, 0.750, 0.775), "uv_buckle": (0.830, 0.105, 0.935, 0.235),
            "bands": {"M": [(0.768, [0.035, 0.735, 0.145]), (0.604, [0.035, 0.635, 0.145])],
                      "F": [(0.764, [0.030, 0.725, 0.126]), (0.608, [0.032, 0.630, 0.132])]},
        },
    },
    "Bag_SheetSlingBag": {
        "when": ["Bag_ALICEpack", "Bag_Satchel"],
        "keep_strap": True,
        "attach": False,
        "transform": {
            "mode": "delta",
            "scale": 0.85,
            "rot_xyz_deg": [0.0, -12.0, 0.0],
            "translate": [-0.038, -0.056, 0.030],
            "push_transition": True,
        },
        "max_bp_cross": {"M": 54, "F": 29},
        "max_limb": {"M": (6.0, 14.0), "F": (0.0, 0.0)},
    },
}

# 12 款代表背包（與設計期 eval_candidates.py 的 BACKPACKS 相同）
BACKPACKS = [
    ("Schoolbag", r"media\models_X\Skinned\BackPacks\M_SchoolBag.x", r"media\models_X\Skinned\BackPacks\F_SchoolBag.x"),
    ("ALICEpack", r"media\models_X\Skinned\BackPacks\M_ALICE_Pack.x", r"media\models_X\Skinned\BackPacks\F_ALICE_Pack.x"),
    ("DayPack", r"media\models_X\Skinned\BackPacks\MDB_DayPack_M.X", r"media\models_X\Skinned\BackPacks\MDB_DayPack_F.X"),
    ("NormalHikingBag", r"media\models_X\Skinned\BackPacks\M_HikingBag.x", r"media\models_X\Skinned\BackPacks\F_HikingBag.x"),
    ("BigHikingBag", r"media\models_X\Skinned\BackPacks\M_BigHikingBag.x", r"media\models_X\Skinned\BackPacks\F_BigHikingBag.x"),
    ("ExpeditionPack", r"media\models_X\Skinned\BackPacks\MDB_ExpeditionPack_M.X", r"media\models_X\Skinned\BackPacks\MDB_ExpeditionPack_F.X"),
    ("HydrationBackpack", r"media\models_X\Skinned\BackPacks\M_HydrationBackpack.x", r"media\models_X\Skinned\BackPacks\F_HydrationBackpack.x"),
    ("CraftedFramepack_Large", r"media\models_X\Skinned\BackPacks\M_CraftedFramepack_Lrg.x", r"media\models_X\Skinned\BackPacks\F_CraftedFramepack_Lrg.x"),
    ("CraftedFramepack_Large2", r"media\models_X\Skinned\BackPacks\M_CraftedFramepack_Lrg2.x", r"media\models_X\Skinned\BackPacks\F_CraftedFramepack_Lrg2.x"),
    ("CraftedFramepack_Large3", r"media\models_X\Skinned\BackPacks\M_CraftedFramepack_Lrg3.x", r"media\models_X\Skinned\BackPacks\F_CraftedFramepack_Lrg3.x"),
    ("CraftedFramepack_Small", r"media\models_X\Skinned\BackPacks\M_CraftedFramepack_Small.x", r"media\models_X\Skinned\BackPacks\F_CraftedFramepack_Small.x"),
    ("CrudeLeatherBag", r"media\models_X\Skinned\BackPacks\M_CrudeLeatherBag.x", r"media\models_X\Skinned\BackPacks\F_CrudeLeatherBag.x"),
]

# 3 款後腰包（DD 避讓檢查用）
BACK_POUCHES = [
    ("FannyPackBack", r"media\models_X\Skinned\BackPacks\M_FannyPactBack.x", r"media\models_X\Skinned\BackPacks\F_FannyPactBack.x"),
    ("MedicHipPouch", r"media\models_X\Skinned\BackPacks\MDB_MedicHipPouch_M.X", r"media\models_X\Skinned\BackPacks\MDB_MedicHipPouch_F.X"),
    ("ToolBeltPouchBack", r"media\models_X\Skinned\BackPacks\MDB_ToolBeltPouchBack_M.X", r"media\models_X\Skinned\BackPacks\MDB_ToolBeltPouchBack_F.X"),
]

# 漁具籃（DD 腰間避讓檢查用）
FISHING_BASKET = ("FishingBasket", r"media\models_X\Skinned\BackPacks\M_FishingBasket.x", r"media\models_X\Skinned\BackPacks\F_FishingBasket.x")

# 手腳穿模檢查格（涵蓋 satchel_mirror.ANIM_TICKS 與 Run 最往後抬腿 200/1800，共 24 格）
ANIM_TICKS = {
    "Idle": (0, 1600),
    "Walk": (0, 320, 640, 800, 960, 1280, 1600, 1920, 2240, 2400, 2560, 2880),
    "Run": (0, 200, 400, 800, 1200, 1600, 1800, 2000, 2400, 2800),
}
LIMBS = {"arm": ("UpperArm", "Forearm", "Hand", "Finger0", "Finger1"), "leg": ("Thigh", "Calf")}


def _exact_path(path):
    """在磁碟上取真實檔名大小寫（Windows 預設不分大小寫，輸出檔名主幹須照原版檔名大小寫）。"""
    d = os.path.dirname(path)
    want = os.path.basename(path).lower()
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.lower() == want:
                return os.path.join(d, fn)
    return path


def resolve_model(xml_model):
    """XML 模型路徑 → 磁碟實際檔案（規則同 gen_reinforced.model_file_exists：MOD 先、原版後，可省略副檔名）。"""
    p = xml_model.replace("\\", "/")
    roots = [os.path.dirname(gr.MEDIA), os.path.dirname(gr.PZ)] if p.lower().startswith("media/") else \
        [os.path.join(gr.MEDIA, "models_X"), os.path.join(gr.PZ, "models_X")]
    for r in roots:
        for ext in ("", ".X", ".x"):
            cand = os.path.join(r, p) + ext
            if os.path.isfile(cand):
                return _exact_path(cand)
    sys.exit(f"找不到模型：{xml_model}")


def stem(path):
    return os.path.splitext(os.path.basename(path.replace("\\", "/")))[0]


def sex_of_model(path):
    """從側背包對照檔的模型路徑判斷性別（M 或 F）。"""
    s = stem(path)
    if s.startswith("M_") or "_M_" in s or s.endswith("_M"):
        return "M"
    if s.startswith("F_") or "_F_" in s or s.endswith("_F"):
        return "F"
    sys.exit(f"無法從檔名判斷性別：{path}")


def welded_parts(V, F, tol=1e-4):
    """面相連＋位置重合（UV 縫拆開的點）合成連通塊，回每個頂點的塊編號。"""
    p = np.arange(len(V))

    def find(a):
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    for a, b in [(f[0], f[1]) for f in F] + [(f[1], f[2]) for f in F] + list(cKDTree(V).query_pairs(tol)):
        ra, rb = find(a), find(b)
        if ra != rb:
            p[ra] = rb
    return np.array([find(i) for i in range(len(V))])


def skin_dist(V, body):
    """每個頂點到身體網格最近 3 點的有號距離最大者（同 verify_x.skin_dist）。"""
    nn = cKDTree(body["V"]).query(V, k=3)[1]
    return np.einsum("ikj,ikj->ik", V[:, None] - body["V"][nn], body["N"][nn]).max(1)


def push_out(V, body, target):
    """離身體比 target 近的點，沿最近身體頂點法線推到 target（同 satchel_mirror.push_out）。"""
    moved = np.zeros(len(V), bool)
    for _ in range(3):
        nn = cKDTree(body["V"]).query(V, k=3)[1]
        s = np.einsum("ikj,ikj->ik", V[:, None] - body["V"][nn], body["N"][nn])
        lack = np.maximum(target - s.max(1), 0) * (np.linalg.norm(V[:, None] - body["V"][nn], axis=2).min(1) < 0.05)
        V += body["N"][nn[np.arange(len(V)), s.argmax(1)]] * lack[:, None]
        moved |= lack > 0
    return int(moved.sum())


def faces_out(V, N, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    return float((np.einsum("ij,ij->i", fn, N[F].sum(1)) > 0).mean())


def crossings_count(VA, FA, VB, FB):
    """兩網格互穿邊數（AABB 稀疏預篩 + Möller–Trumbore，與 satchel_mirror.crossings 等價）。"""
    if not len(FA) or not len(FB):
        return 0
    loA, hiA = VA.min(0), VA.max(0)
    loB, hiB = VB.min(0), VB.max(0)
    lo = np.maximum(loA, loB) - 1e-4
    hi = np.minimum(hiA, hiB) + 1e-4
    if (lo > hi).any():
        return 0
    TA, TB = VA[FA], VB[FB]
    mA = ((TA.max(1) >= lo) & (TA.min(1) <= hi)).all(1)
    mB = ((TB.max(1) >= lo) & (TB.min(1) <= hi)).all(1)
    if not mA.any() or not mB.any():
        return 0
    FA_s, FB_s = FA[mA], FB[mB]

    total = 0
    for (V1, F1), (V2, F2) in (((VA, FA_s), (VB, FB_s)), ((VB, FB_s), (VA, FA_s))):
        E = np.unique(np.sort(np.r_[F1[:, [0, 1]], F1[:, [1, 2]], F1[:, [2, 0]]], 1), axis=0)
        P0, P1 = V1[E[:, 0]], V1[E[:, 1]]
        e_lo, e_hi = np.minimum(P0, P1), np.maximum(P0, P1)
        T = V2[F2]
        t_lo, t_hi = T.min(1), T.max(1)
        ov = (
            (e_lo[:, None, 0] <= t_hi[None, :, 0]) & (e_hi[:, None, 0] >= t_lo[None, :, 0])
            & (e_lo[:, None, 1] <= t_hi[None, :, 1]) & (e_hi[:, None, 1] >= t_lo[None, :, 1])
            & (e_lo[:, None, 2] <= t_hi[None, :, 2]) & (e_hi[:, None, 2] >= t_lo[None, :, 2])
        )
        ei, tj = np.nonzero(ov)
        if not len(ei):
            continue
        p0 = P0[ei]
        d = P1[ei] - p0
        t0 = T[tj, 0]
        e1 = T[tj, 1] - t0
        e2 = T[tj, 2] - t0
        h = np.cross(d, e2)
        a = np.einsum("ij,ij->i", h, e1)
        ok = np.abs(a) > 1e-12
        if not ok.any():
            continue
        inv_a = 1.0 / np.where(ok, a, 1.0)
        s = p0 - t0
        u = inv_a * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        v = inv_a * np.einsum("ij,ij->i", q, d)
        t = inv_a * np.einsum("ij,ij->i", q, e2)
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)
        total += int(hit.sum())
    return total


def read_anim(path):
    """原版動畫 .X → (骨架 [(骨名, 父骨名)], {骨名: {"R"|"S"|"T": (tick, 值)}})。"""
    t = open(path, encoding="latin-1").read()
    a = re.search(r"\nAnimationSet \w+", t).start()
    frames = [(m[2], len(m[1])) for m in re.finditer(r"\n( *)Frame (\w+)", t[:a])]
    bones = [(b, next((frames[j][0] for j in range(i - 1, -1, -1) if frames[j][1] < d), None)) for i, (b, d) in enumerate(frames)]
    keys = {}
    for m in re.finditer(r"Animation\s*\{\s*\{\s*(\w+)\s*\}((?:\s*AnimationKey \w \{[^}]*\})+)", t[a:]):
        keys[m[1]] = {}
        for k in re.finditer(r"AnimationKey (\w) \{([^}]*)\}", m[2]):
            n = np.array(re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", k[2]), float)
            arr = n[2:].reshape(int(n[1]), -1)
            v = arr[:, 2:]
            if k[1] == "R":
                for i in range(1, len(v)):
                    v[i] *= np.sign(v[i] @ v[i - 1]) or 1
            keys[m[1]][k[1]] = (arr[:, 0], v)
    return bones, keys


def pose(anim, tick):
    """{骨名: 世界矩陣（列向量，與 SkinWeights 反綁定矩陣同空間）}。"""
    bones, keys = anim
    G = {}
    for b, parent in bones:
        L = np.eye(4)
        if b in keys:
            (tR, R), (tS, Sc), (tT, T) = (keys[b][c] for c in "RST")
            q, s, p = (np.array([np.interp(tick, tk, v[:, i]) for i in range(v.shape[1])]) for tk, v in ((tR, R), (tS, Sc), (tT, T)))
            w, x, y, z = q / np.linalg.norm(q)
            L[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * s[:, None]
            L[3, :3] = p
        G[b] = L @ G[parent] if parent else L
    return G


def skin(V, W, ibm, G):
    # 有權重的骨頭動作裡沒有（遊戲更新改名、拿掉）時不能跳過：頂點會掉到原點，穿模檢查量不到
    missing = sorted(b for b, (idx, w) in W.items() if b not in G and (w > 0).any())
    if missing:
        sys.exit(f"動作骨架缺少有權重的骨頭 {missing}")
    Vh = np.c_[V, np.ones(len(V))]
    out, ws = np.zeros((len(V), 3)), np.zeros(len(V))
    for b, (idx, w) in W.items():
        if b not in G:
            continue
        out[idx] += w[:, None] * (Vh[idx] @ ibm[b] @ G[b])[:, :3]
        ws[idx] += w
    return out / np.maximum(ws, 1e-9)[:, None]


def surface(V, F, spacing):
    T = V[F]
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
    fi = np.repeat(np.arange(len(F)), np.maximum(1, np.ceil(area / spacing ** 2).astype(int)))
    r = np.random.default_rng(0).random((len(fi), 2))
    r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
    return fi, r


def at(V, F, fi, r):
    T = V[F[fi]]
    return T[:, 0] + r[:, :1] * (T[:, 1] - T[:, 0]) + r[:, 1:] * (T[:, 2] - T[:, 0])


def inside(P, V, F, d=(0.0123, 0.9997, 0.0217)):
    d = np.asarray(d, float) / np.linalg.norm(d)
    T0, e1, e2 = V[F[:, 0]], V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    h = np.cross(d, e2)
    a = np.einsum("ij,ij->i", e1, h)
    f = 1 / np.where(np.abs(a) > 1e-12, a, np.inf)
    s = P[:, None] - T0[None]
    q = np.cross(s, e1[None])
    u, v, t = f * np.einsum("pfj,fj->pf", s, h), f * (q @ d), f * np.einsum("pfj,fj->pf", q, e2)
    return ((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)).sum(1) % 2 == 1


def limb_points(body, poses, side):
    W, ibm = xio.weights_of(body["sw"]), {b: v[2] for b, v in body["sw"].items()}
    out = {}
    for limb, names in LIMBS.items():
        w = np.zeros(len(body["V"]))
        for n in names:
            if f"Bip01_{side}_{n}" in W:
                idx, ww = W[f"Bip01_{side}_{n}"]
                w[idx] += ww
        F = body["F"][(w > 0.5)[body["F"]].all(1)]
        if not len(F):   # 骨名對不上就沒有取樣點，「沒量到」不能當成零穿模
            sys.exit(f"身體網格找不到 {side} 側 {limb} 的面（骨頭 {names}）")
        fi, r = surface(body["V"], F, 0.003)
        for act, Gs in poses.items():
            out[limb, act] = [at(skin(body["V"], W, ibm, G), F, fi, r) for G in Gs]
    return out


def limb_check(V, F, W, ibm, poses, limbs):
    """回傳 {(limb, act): (max_pct, max_mm)}；傳入完整網格（包身、帶子、扣件各自封閉，SB 整塊亦封閉）。"""
    fb, rb = surface(V, F, 0.002)
    out = {}
    for (limb, act), pts in limbs.items():
        pct = mm = 0.0
        for G, S in zip(poses[act], pts):
            P = skin(V, W, ibm, G)
            used = P[np.unique(F)]
            near = ((S > used.min(0) - 0.01) & (S < used.max(0) + 0.01)).all(1)
            ins = np.zeros(len(S), bool)
            ins[near] = inside(S[near], P, F)
            if ins.any():
                pct = max(pct, 100 * ins.mean())
                mm = max(mm, 1000 * cKDTree(at(P, F, fb, rb)).query(S[ins])[0].max())
        out[limb, act] = (round(float(pct), 1), round(float(mm), 1))
    return out


def rot_xyz_mat(rx_deg, ry_deg, rz_deg):
    """3×3 右手旋轉矩陣 R = Rz @ Ry @ Rx（作用於列向量 v @ R.T，或行向量 R @ v）。"""
    rx, ry, rz = map(math.radians, (rx_deg, ry_deg, rz_deg))
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]])
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]])
    Rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]])
    return Rz @ Ry @ Rx


def orthonormal_frame(a0, a2):
    """由主方向 a0 與副方向 a2 建立確定性右手正交基底 B = [e0 | e1 | e2]（det = +1）。"""
    e0 = np.asarray(a0, dtype=float)
    e0 = e0 / np.linalg.norm(e0)
    a2 = np.asarray(a2, dtype=float)
    e2 = a2 - (a2 @ e0) * e0
    if np.linalg.norm(e2) < 1e-8:
        sys.exit(f"a0={a0} 與 a2={a2} 幾乎平行，無法建立正交基底")
    e2 = e2 / np.linalg.norm(e2)
    e1 = np.cross(e2, e0)
    e1 = e1 / np.linalg.norm(e1)
    B = np.column_stack([e0, e1, e2])
    if abs(np.linalg.det(B) - 1.0) >= 1e-6:
        sys.exit(f"正交基底行列式錯誤：det={np.linalg.det(B)}")
    return B


def separate_by_weights(X):
    """純依骨頭權重分離包身與背帶（不使用 y 高度門檻）。"""
    V, F, sw = X["V"], X["F"], X["sw"]
    W = xio.weights_of(sw)
    bp_w = np.zeros(len(V), dtype=float)
    if BP_BONE in W:
        idx, w = W[BP_BONE]
        bp_w[idx] = w
    parts = welded_parts(V, F)
    rigid_parts = [c for c in np.unique(parts) if bp_w[parts == c].min() >= BP_THRESH]
    rigid_mask = np.isin(parts, rigid_parts)
    return bp_w, parts, rigid_mask


def compute_rigid_transform(Vb, tf):
    """計算包身剛體變換 (R, scale, pivot, trans)：v' = ((v - pivot) * scale) @ R.T + pivot + trans。"""
    mode = tf.get("mode", "align")
    scale = float(tf.get("scale", 1.0))
    rx, ry, rz = tf.get("rot_xyz_deg", [0.0, 0.0, 0.0])

    if mode == "delta":
        pivot = 0.5 * (Vb.min(0) + Vb.max(0))
        R = rot_xyz_mat(rx, ry, rz)
        trans = np.asarray(tf.get("translate", [0.0, 0.0, 0.0]), dtype=float)
        return R, scale, pivot, trans

    if mode == "align":
        c_mean = Vb.mean(0)
        _, _, Vt = np.linalg.svd(Vb - c_mean, full_matrices=False)
        ax0 = Vt[0].copy()
        hint0 = np.asarray(tf.get("axis0_hint", [1.0, 0.0, 0.0]), dtype=float)
        if float(ax0 @ hint0) < 0.0:
            ax0 = -ax0
        hint2 = np.asarray(tf.get("axis2_hint", [0.0, 0.0, 1.0]), dtype=float)
        B_local = orthonormal_frame(ax0, hint2)

        t0 = np.asarray(tf.get("target_axis0", [1.0, 0.0, 0.0]), dtype=float)
        t2 = np.asarray(tf.get("target_axis2", [0.0, 0.0, 1.0]), dtype=float)
        B_target = orthonormal_frame(t0, t2)

        R_euler = rot_xyz_mat(rx, ry, rz)
        R = R_euler @ B_target @ B_local.T
        if abs(np.linalg.det(R) - 1.0) >= 1e-6:
            sys.exit(f"旋轉矩陣行列式不是 +1：det(R)={np.linalg.det(R)}")

        V_tmp = ((Vb - c_mean) * scale) @ R.T
        aabb_c = 0.5 * (V_tmp.min(0) + V_tmp.max(0))
        target_c = np.asarray(tf["target_center"], dtype=float)
        trans = (target_c - aabb_c) - c_mean
        return R, scale, c_mean, trans

    sys.exit(f"不支援的 transform mode：{mode}")


def transform_mesh(X, tf, keep_strap=False, body_mesh=None):
    """套用骨頭權重分離與剛體變換，回傳 (V2, N2, UV2, F2, W2, rigid_params, used_v)。"""
    V, N, UV, F, sw = X["V"], X["N"], X["UV"], X["F"], X["sw"]
    bp_w, _, rigid_mask = separate_by_weights(X)
    W_orig = xio.weights_of(sw)

    body_ref_mask = rigid_mask if rigid_mask.any() else (bp_w >= BP_THRESH)
    if not body_ref_mask.any():
        sys.exit(f"{X.get('name', '?')}: 找不到任何 {BP_BONE} >= {BP_THRESH} 的包身頂點")

    R, scale, pivot, trans = compute_rigid_transform(V[body_ref_mask], tf)
    V_rigid = ((V - pivot) * scale) @ R.T + pivot + trans
    N_rigid = N @ R.T
    N_rigid = N_rigid / np.maximum(np.linalg.norm(N_rigid, axis=1, keepdims=True), 1e-12)

    if not keep_strap:
        if not rigid_mask.any():
            sys.exit(f"{X.get('name', '?')}: 整件都是單一混合連通塊，無法 keep_strap=False")
        face_keep = rigid_mask[F].all(axis=1)
        F_sub = F[face_keep]
        used_v = np.unique(F_sub)
        remap = np.full(len(V), -1, dtype=int)
        remap[used_v] = np.arange(len(used_v), dtype=int)
        V2, N2, UV2, F2 = V_rigid[used_v], N_rigid[used_v], UV[used_v], remap[F_sub]
        W2 = {BP_BONE: (np.arange(len(used_v), dtype=int), np.ones(len(used_v), dtype=float))}
        return V2, N2, UV2, F2, W2, (R, scale, pivot, trans), used_v

    k = np.clip(bp_w, 0.0, 1.0)
    V2 = (1.0 - k)[:, None] * V + k[:, None] * V_rigid
    N2 = (1.0 - k)[:, None] * N + k[:, None] * N_rigid
    N2 = N2 / np.maximum(np.linalg.norm(N2, axis=1, keepdims=True), 1e-12)
    if tf.get("push_transition", True) and body_mesh is not None:
        trans_m = (k > 0.0) & (k < BP_THRESH)
        if trans_m.any():
            target_d = float(skin_dist(V[trans_m], body_mesh).min())
            Pt = V2[trans_m].copy()
            push_out(Pt, body_mesh, target_d)
            V2[trans_m] = Pt
    W2 = {b: (idx.copy(), w.copy()) for b, (idx, w) in W_orig.items()}
    return V2, N2, UV.copy(), F.copy(), W2, (R, scale, pivot, trans), np.arange(len(V), dtype=int)


def _rnd6(x):
    v = round(float(x), 6)
    return 0.0 if v == 0.0 else v


def compute_attach_transform(X_src, Y_dst, rigid_params, used_v):
    """將網格空間剛體變換換算到 Bip01_BackPack 骨頭空間（行向量、列優先：p' = s · R · p + t），並以讀回網格自驗。"""
    R_w, scale, pivot, trans = rigid_params
    ibm = X_src["sw"][BP_BONE][2]
    A = ibm[:3, :3]
    b = ibm[3, :3]
    # L_row = V_row @ A + b => 行向量 p = A.T @ v + b
    d_w = pivot + trans - scale * (R_w @ pivot)
    A_T = A.T
    A_T_inv = np.linalg.inv(A_T)
    R_bone = A_T @ R_w @ A_T_inv
    t_bone = A_T @ d_w + b - scale * (R_bone @ b)

    ortho_err = float(np.abs(R_bone @ R_bone.T - np.eye(3)).max())
    det_r = float(np.linalg.det(R_bone))
    if ortho_err >= 1e-6 or abs(det_r - 1.0) >= 1e-6:
        sys.exit(f"{Y_dst['name']}: attach 旋轉矩陣不正交或 det != +1（ortho_err={ortho_err:.2e}, det={det_r:.6f}）")

    s_out = _rnd6(scale)
    r_out = [[_rnd6(v) for v in row] for row in R_bone]
    t_out = [_rnd6(v) for v in t_bone]

    # 自我驗證：純包身頂點換到骨頭空間後套 (s, R, t)，要等於讀回替代模型換到骨頭空間的座標（誤差 < 1e-4）
    V_src_body = X_src["V"][used_v]
    L_src = (np.c_[V_src_body, np.ones(len(V_src_body))] @ ibm)[:, :3]
    R_mat = np.asarray(r_out, dtype=float)
    t_vec = np.asarray(t_out, dtype=float)
    L_pred = s_out * (L_src @ R_mat.T) + t_vec
    L_dst = (np.c_[Y_dst["V"][:len(used_v)], np.ones(len(used_v))] @ Y_dst["sw"][BP_BONE][2])[:, :3]   # 帶子接在包身後面，不比
    max_err = float(np.linalg.norm(L_pred - L_dst, axis=1).max())
    if max_err >= 1e-4:
        sys.exit(f"{Y_dst['name']}: attach 骨頭空間自我驗證失敗，最大誤差 {max_err:.6f} >= 1e-4")
    return {"s": s_out, "r": r_out, "t": t_out}, max_err


def _unit(v):
    return v / np.linalg.norm(v)


def _quad(acc, P, uv, hint):
    """加一個四邊形（4 個頂點共用面法線），繞序照 hint 朝外。acc = (V, N, UV, F) 四個 list。"""
    n = np.cross(P[2] - P[0], P[3] - P[1])
    if n @ hint < 0:
        P, uv, n = P[::-1], uv[::-1], -n
    b = len(acc[0])
    acc[0].extend(P)
    acc[1].extend([_unit(n)] * 4)
    acc[2].extend(uv)
    acc[3].extend([[b, b + 1, b + 2], [b, b + 2, b + 3]])


def strap_box(acc, c, ax, size, uv):
    """扣件：中心 c、三軸 ax（3 個單位向量）、邊長 size 的方盒，每面貼整個 uv 區塊。"""
    u0, v0, u1, v1 = uv
    uvq = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
    h = np.asarray(size, float) / 2
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        for s in (1, -1):
            o = c + s * h[k] * ax[k]
            _quad(acc, [o + a * h[i] * ax[i] + b * h[j] * ax[j] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], uvq, s * ax[k])


def strap_sweep(acc, path, wdir, hw, ht, uv, along_u=False):
    """織帶：沿 path 掃出矩形截面（寬 2·hw 沿 wdir、厚 2·ht），兩端封口；回兩端封口各 4 個頂點在 acc 裡的索引。"""
    path = np.asarray(path, float)
    M = len(path)
    seg = np.diff(path, axis=0)
    L = np.linalg.norm(seg, axis=1)
    d = seg / L[:, None]
    s = np.r_[0.0, np.cumsum(L)] / L.sum()
    C, Ts, Us, Bs = np.zeros((M, 4, 3)), [], [], []
    for i in range(M):
        T = d[0] if i == 0 else d[-1] if i == M - 1 else _unit(d[i - 1] + d[i])
        U = wdir - (wdir @ T) * T
        if np.linalg.norm(U) < 1e-6:
            sys.exit("帶子寬度方向和走向平行")
        U = _unit(U)
        B = np.cross(T, U)
        C[i] = [path[i] - hw * U + ht * B, path[i] + hw * U + ht * B, path[i] + hw * U - ht * B, path[i] - hw * U - ht * B]
        Ts.append(T), Us.append(U), Bs.append(B)
    u0, v0, u1, v1 = uv

    def uv_at(t, w):
        return (u0 + t * (u1 - u0), v0 + w * (v1 - v0)) if along_u else (u0 + w * (u1 - u0), v0 + t * (v1 - v0))

    for i in range(M - 1):
        for a, b, hint in ((0, 1, Bs[i] + Bs[i + 1]), (1, 2, Us[i] + Us[i + 1]), (2, 3, -Bs[i] - Bs[i + 1]), (3, 0, -Us[i] - Us[i + 1])):
            _quad(acc, [C[i, a], C[i + 1, a], C[i + 1, b], C[i, b]],
                  [uv_at(s[i], 0.1), uv_at(s[i + 1], 0.1), uv_at(s[i + 1], 0.9), uv_at(s[i], 0.9)], hint)
    mid = [uv_at(0.5, 0.5)] * 4
    ends = []
    for k, sign in ((0, -1), (-1, 1)):
        ends.append(np.arange(len(acc[0]), len(acc[0]) + 4))
        _quad(acc, list(C[k]), mid, sign * Ts[k])
    return ends


def hull2d(P):
    """2D 凸包（Andrew monotone chain）：逆時針、從 x 最小的點起，共線點丟掉。不用 qhull：它不保證起點，起點會改變後面的抽點。"""
    P = np.unique(np.round(P, 9), axis=0)

    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return np.array(half(P) + half(P[::-1]))


def band(acc, V, F, y, anchor, st):
    """壓縮帶：包身在高度 y 的水平截面凸包外擴成環，從錨點看過去兩個切點之間繞外側的那段弧，兩端各拉一股收進錨點；外側加一個插扣。
    回兩股端頭的頂點索引。"""
    hw, ht = st["half_w"], st["half_t"]
    T = V[F]
    pts = []
    for i in range(3):
        p0, p1 = T[:, i], T[:, (i + 1) % 3]
        d0, d1 = p0[:, 1] - y, p1[:, 1] - y
        m = (d0 * d1 <= 0) & (np.abs(d1 - d0) > 1e-9)
        pts.append((p0[m] + (-d0[m] / (d1[m] - d0[m]))[:, None] * (p1[m] - p0[m]))[:, [0, 2]])
    pts = np.vstack(pts)
    if len(pts) < 6:
        sys.exit(f"帶高 y={y} 切不到包身")
    poly = []                                  # 凸包上相距不到 2 mm 的點併掉，外擴時才不會擠出尖刺
    for p in hull2d(pts):
        if not poly or np.linalg.norm(p - poly[-1]) > 2e-3:
            poly.append(p)
    if np.linalg.norm(poly[0] - poly[-1]) <= 2e-3:
        poly.pop()
    ring = []
    n = len(poly)
    for k in range(n):
        e1, e2 = poly[k] - poly[k - 1], poly[(k + 1) % n] - poly[k]
        n1, n2 = _unit(np.array([e1[1], -e1[0]])), _unit(np.array([e2[1], -e2[0]]))
        b = _unit(n1 + n2)
        off = ht + 0.0025
        ring.append(poly[k] + b * min(off / max(0.5, b @ n1), off * 1.35))   # 尖角限幅
    ring = np.array(ring)
    anc = np.asarray(anchor, float)
    ctr = ring.mean(0)
    base = _unit(ctr - anc[[0, 2]])
    perp = np.array([-base[1], base[0]])
    ang = np.arctan2((ring - anc[[0, 2]]) @ perp, (ring - anc[[0, 2]]) @ base)
    i0, i1 = int(np.argmin(ang)), int(np.argmax(ang))
    fwd = [(i0 + k) % n for k in range((i1 - i0) % n + 1)]
    bwd = [(i0 - k) % n for k in range((i0 - i1) % n + 1)]
    far = lambda idx: np.linalg.norm(ring[idx] - anc[[0, 2]], axis=1).mean()
    arc = ring[fwd if far(fwd) >= far(bwd) else bwd]
    arc3 = np.c_[arc[:, 0], np.full(len(arc), y), arc[:, 1]]
    perp3 = np.array([perp[0], 0.0, perp[1]])
    ps, pe = anc - 0.003 * perp3, anc + 0.003 * perp3        # 兩股在錨點錯開，不疊面
    path = [ps, ps * 0.55 + arc3[0] * 0.45, ps * 0.15 + arc3[0] * 0.85, *arc3, pe * 0.15 + arc3[-1] * 0.85, pe * 0.55 + arc3[-1] * 0.45, pe]
    keep = [path[0]]
    for p in path[1:]:
        if np.linalg.norm(p - keep[-1]) > 2.5e-3:
            keep.append(p)
    ends = strap_sweep(acc, keep, np.array([0.0, 1.0, 0.0]), hw, ht, st["uv_web"], st["along_u"])
    bi = int(np.argmax((arc - ctr) @ _unit(np.asarray(st["buckle_dir"], float))))
    t = _unit(arc3[min(len(arc3) - 1, bi + 1)] - arc3[max(0, bi - 1)])
    up = np.array([0.0, 1.0, 0.0])
    nrm = np.cross(t, up)
    if nrm[[0, 2]] @ (arc[bi] - ctr) < 0:
        nrm = -nrm
    strap_box(acc, arc3[bi] + nrm * ht * 0.45, (t, up, nrm), (0.028, hw * 2.2, ht * 2.25), st["uv_buckle"])
    return ends


def duffel_hardware(X, rigid_params):
    """行李袋包身上現成的小五金（變換後質心，照 x 排）：右 D 環、提把護套、左 D 環。"""
    R, scale, pivot, trans = rigid_params
    _, parts, rigid = separate_by_weights(X)
    V = ((X["V"] - pivot) * scale) @ R.T + pivot + trans
    small = [V[parts == c] for c in np.unique(parts) if rigid[parts == c].all() and np.ptp(V[parts == c], axis=0).max() < 0.05]
    if len(small) != 3:
        sys.exit(f"行李袋包身上的小五金（最長邊 < 5 cm 的剛體塊）不是 3 個：{len(small)}")
    dr, mid, dl = sorted((v.mean(0) for v in small), key=lambda p: p[0])
    if abs(mid[0]) > 0.01 or abs(dl[0] + dr[0]) > 0.01 or dl[0] < 0.05:
        sys.exit(f"行李袋小五金的位置不是「中間提把、兩端 D 環」：{dr.round(3)} {mid.round(3)} {dl.round(3)}")
    return dr, mid, dl


def hang3(acc, hardware, st, sex):
    """行李袋三點快掛：提把一條、兩端 D 環各一條直帶，收進背包裡的 st["ends"]。回三條帶遠端的頂點索引。"""
    dr, mid, dl = hardware
    e = st["ends"][sex]
    web, metal, plastic = st["uv_web"], st["uv_metal"], st["uv_plastic"]

    def strap(p0, p3, up, hw, ht):
        t = _unit(p3 - p0)
        n = _unit(up - (up @ t) * t)            # 帶面朝後上方
        return t, n, np.cross(n, t), strap_sweep(acc, [p0, p3], np.cross(n, t), hw, ht, web)[1]

    ends = []
    p0, p3 = mid + [0.0, 0.002, 0.0], np.asarray(e["mid"], float)
    t, n, b, end = strap(p0, p3, np.array([0.0, 0.55, 0.84]), 0.010, 0.0021)
    ends.append(end)
    c = p0 + 0.16 * (p3 - p0)                   # 提把上方的快拆插扣：主殼＋插栓
    strap_box(acc, c - 0.12 * 0.026 * t, (t, b, n), (0.76 * 0.026, 0.024, 0.0090), metal)
    strap_box(acc, c + 0.28 * 0.026 * t, (t, b, n), (0.48 * 0.026, 0.88 * 0.024, 0.80 * 0.0090), plastic)
    for sgn, d in ((1.0, dl), (-1.0, dr)):
        p0 = d - [sgn * 0.016, 0.0, 0.0]        # 起點收在 D 環內緣，閃開包端的玩偶掛點
        p3 = np.array([sgn * e["side"][0], e["side"][1], e["side"][2]])
        t, n, b, end = strap(p0, p3, np.array([sgn * 0.25, 0.55, 0.80]), 0.008, 0.0019)
        ends.append(end)
        strap_box(acc, p0 + 0.008 * t, (t, b, n), (0.018, 0.018, 0.0075), metal)            # 掛鉤
        strap_box(acc, p0 + 0.28 * (p3 - p0), (t, b, n), (0.018, 0.020, 0.0075), plastic)   # 日字扣
    return ends


def build_straps(X, Vb, Fb, rigid_params, st, sex):
    """回 (V, N, UV, F, ends)：帶子與扣件的網格（索引從 0 起），ends 是要藏進背包的端頭（每個 4 個頂點索引）。"""
    acc = ([], [], [], [])
    if st["kind"] == "hang3":
        ends = hang3(acc, duffel_hardware(X, rigid_params), st, sex)
    else:
        ends = [e for y, anchor in st["bands"][sex] for e in band(acc, Vb, Fb, y, anchor, st)]
    # UV 先取到 .X 存的 6 位小數，讀回才和寫入的逐位元相同（讀回檢查 UV 用 array_equal）
    return np.array(acc[0]), np.array(acc[1]), np.round(np.array(acc[2]), 6), np.array(acc[3]), ends


RAY2 = (0.9991, 0.0311, 0.0271)   # 帶子頭檢查的第二個射線方向：兩個方向都判在裡面才算（背包有開邊，單一方向會漏）
STRAP_MIN_DEPTH = 0.003


def host_of(B):
    """背包拆成焊接連通塊（框架包的木架和布袋重疊，整個網格算奇偶會把重疊處判成外面）＋表面取樣樹。"""
    parts = welded_parts(B["V"], B["F"])
    comps = [Fs for Fs in (B["F"][(parts == c)[B["F"]].all(1)] for c in np.unique(parts)) if len(Fs) >= 4]
    fi, r = surface(B["V"], B["F"], 0.002)
    return B["V"], comps, cKDTree(at(B["V"], B["F"], fi, r))


def end_depth(P, host):
    """端頭 5 點（4 角＋中心）埋進 host 的最小深度（公尺）；有任何一點不在裡面回負的離表面距離。"""
    V, comps, tree = host
    ins = np.zeros(len(P), bool)
    for Fs in comps:
        ins |= inside(P, V, Fs) & inside(P, V, Fs, RAY2)
    d = tree.query(P)[0]
    return float(d.min()) if ins.all() else -float(d[~ins].max())


def _att_mat(off, rot):
    def R(axis, a):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m = np.eye(4)
        i, j = [(1, 2), (2, 0), (0, 1)][axis]
        m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
        return m
    t = np.eye(4)
    t[:3, 3] = off
    return t @ R(0, rot[0]) @ R(1, rot[1]) @ R(2, rot[2])


def bedroll_boxes(G_idle):
    """原版 6 款床捲（睡袋捲／帳篷捲 × bottom／big／alice）在 Bob_Idle t=0 的世界 AABB。"""
    M_bp = G_idle[BP_BONE].T
    bed_base = M_bp @ _att_mat((0.05, 0.0, -0.2), (0.0, 0.0, 90.0))
    specs = {
        "SleepingBag_bottom": (_att_mat((0.0, -0.02, 0.013), (0.0, 90.0, 0.0)), (-0.0497, 0.0, -0.1112), (0.0497, 0.0993, 0.1112)),
        "SleepingBag_big": (_att_mat((0.0, -0.031, -0.011), (0.0, 90.0, 0.0)), (-0.0497, 0.0, -0.1112), (0.0497, 0.0993, 0.1112)),
        "SleepingBag_alice": (_att_mat((0.0, -0.037, 0.026), (0.0, 90.0, 0.0)), (-0.0497, 0.0, -0.1112), (0.0497, 0.0993, 0.1112)),
        "TentRoll_bottom": (_att_mat((0.0, 0.0, 0.0292), (0.0, 0.0, 0.0)), (-0.1753, 0.0001, -0.0405), (0.1753, 0.0791, 0.0405)),
        "TentRoll_big": (_att_mat((0.0, -0.0153, -0.0102), (0.0, 0.0, 0.0)), (-0.1753, 0.0001, -0.0405), (0.1753, 0.0791, 0.0405)),
        "TentRoll_alice": (_att_mat((0.0, -0.0073, 0.038), (0.0, 0.0, 0.0)), (-0.1753, 0.0001, -0.0405), (0.1753, 0.0791, 0.0405)),
    }
    out = {}
    for k, (Ms, lo, hi) in specs.items():
        M = bed_base @ Ms
        corners = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        C = (M @ corners.T).T[:, :3]
        out[k] = (C.min(0), C.max(0))
    return out


def shape_sources():
    """從 theme_shapes.json 取 SPECS 內 4 種形狀的代表款原版 XML 男女模型字串與磁碟路徑。"""
    shapes = {s["key"]: s for s in json.loads(gr.read(gr.SHAPES))["shapes"]}
    blocks = gr.item_blocks()
    out = {}
    for key in sorted(SPECS):
        if key not in shapes:
            sys.exit(f"theme_shapes.json 找不到形狀 {key}")
        for w in SPECS[key]["when"]:
            if w not in shapes:
                sys.exit(f"{key}: when 裡的形狀 {w} 不在 theme_shapes.json")
        rep = shapes[key]["representative"]
        ci = gr.top_fields(blocks[rep])["ClothingItem"]
        _, xml = gr.source_xml(rep, ci)
        models_mf = gr.clothing_models(xml)
        if not models_mf:
            sys.exit(f"{key}: 代表款 {ci}.xml 的 clothingItem 底下不是剛好一個 m_MaleModel、一個 m_FemaleModel")
        mm, fm = models_mf
        out[key] = {"M": (mm, resolve_model(mm)), "F": (fm, resolve_model(fm))}
    return out


def build(media_root):
    """在 media_root 寫出 8 個替代模型並執行全部檢查，回傳 (對照表 dict, 檢查數值 dict)。"""
    srcs = shape_sources()
    bodies = {
        "M": xio.read_x(os.path.join(gr.PZ, "models_X", "Skinned", "MaleBody.x")),
        "F": xio.read_x(os.path.join(gr.PZ, "models_X", "Skinned", "FemaleBody.x")),
    }
    anims = {a: read_anim(os.path.join(gr.PZ, "anims_X", "Bob", f"Bob_{a}.x")) for a in ANIM_TICKS}
    poses = {a: [pose(anims[a], t) for t in ticks] for a, ticks in ANIM_TICKS.items()}
    G_idle = poses["Idle"][0]
    limbs = {(sex, side): limb_points(bodies[sex], poses, side) for sex in ("M", "F") for side in ("L", "R")}

    # 預載 12 款背包（綁定姿勢）
    packs = {}
    for bp_name, ms, fs in BACKPACKS:
        packs[(bp_name, "M")] = xio.read_x(resolve_model(ms))
        packs[(bp_name, "F")] = xio.read_x(resolve_model(fs))
    # 帶子頭要藏進的模型：12 款背包，加上有帶子的形狀 when 裡其他形狀的原版代表模型（Bag_ALICEpack 就是 12 款背包那組）
    hosts = {k: host_of(B) for k, B in packs.items()}
    for w in sorted({w for s in SPECS.values() if s.get("straps") for w in s["when"] if w != "Bag_ALICEpack"}):
        if w not in srcs:
            sys.exit(f"when 裡的形狀 {w} 沒有原版代表模型可查帶子頭（只有 SPECS 的形狀有）")
        for sex in ("M", "F"):
            hosts[(w, sex)] = host_of(xio.read_x(srcs[w][sex][1]))

    # 預載 DD 專用檢查對象：原版右側側背包、鏡像左側側背包（取自 satchel_mirror_map.json）、漁具籃、後腰包、床捲
    mirror_map = json.loads(gr.read(MIRROR_MAP))
    hip_meshes = {"M": [], "F": []}
    for src_m, mir_m in sorted(mirror_map.items()):
        s_src = sex_of_model(src_m)
        s_mir = sex_of_model(mir_m)
        hip_meshes[s_src].append((f"right:{stem(src_m)}", xio.read_x(resolve_model(src_m))))
        hip_meshes[s_mir].append((f"mirror:{stem(mir_m)}", xio.read_x(resolve_model(mir_m))))
    for sex, sp in (("M", FISHING_BASKET[1]), ("F", FISHING_BASKET[2])):
        hip_meshes[sex].append((FISHING_BASKET[0], xio.read_x(resolve_model(sp))))
    pouch_meshes = {"M": [], "F": []}
    for pname, ms, fs in BACK_POUCHES:
        pouch_meshes["M"].append((pname, xio.read_x(resolve_model(ms))))
        pouch_meshes["F"].append((pname, xio.read_x(resolve_model(fs))))
    beds = bedroll_boxes(G_idle)

    mapping, info = {}, {}
    for key in sorted(SPECS):
        spec = SPECS[key]
        keep_strap = spec["keep_strap"]
        entry = {"when": list(spec["when"]), "models": {}}
        if spec.get("attach"):
            entry["attach"] = {}

        for sex in ("M", "F"):
            xml_str, src_path = srcs[key][sex]
            X = xio.read_x(src_path)
            if len(X["N"]) != len(X["V"]) or not (X["NF"] == X["F"]).all():
                sys.exit(f"{src_path}: 法線不是逐頂點")

            tf = dict(spec["transform"])
            if f"transform_{sex}" in spec:
                tf.update(spec[f"transform_{sex}"])

            V2, N2, UV2, F2, W2, rigid_params, used_v = transform_mesh(
                X, tf, keep_strap=keep_strap, body_mesh=bodies[sex] if keep_strap else None
            )
            nv_body, nf_body, strap_ends = len(V2), len(F2), []
            if spec.get("straps"):
                try:   # 帶子幾何裡的 sys.exit 沒寫是哪個模型
                    Vs, Ns, UVs, Fs, ends = build_straps(X, V2, F2, rigid_params, spec["straps"], sex)
                except SystemExit as e:
                    sys.exit(f"{stem(src_path)}: {e}")
                V2, N2, UV2, F2 = np.vstack([V2, Vs]), np.vstack([N2, Ns]), np.vstack([UV2, UVs]), np.vstack([F2, Fs + nv_body])
                W2 = {BP_BONE: (np.arange(len(V2)), np.ones(len(V2)))}
                strap_ends = [e + nv_body for e in ends]
            out_name = f"MDB_{stem(src_path)}_Low.X"
            dst = os.path.join(media_root, "models_X", "Skinned", "BackPacks", out_name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            xio.write_skinned_x(src_path, dst, V2, N2, UV2, F2, W2, name=stem(dst))

            # 讀回驗證
            Y = xio.read_x(dst)
            if len(Y["V"]) != len(V2) or len(Y["F"]) != len(F2):
                sys.exit(f"{out_name}: 讀回頂點／面數不符")
            if not np.array_equal(Y["UV"], UV2):
                sys.exit(f"{out_name}: 讀回 UV 不符")

            fo = faces_out(Y["V"], Y["N"], Y["F"])
            if fo < 0.95:
                sys.exit(f"{out_name}: 面朝外比例過低 {fo:.4f} < 0.95")

            YW = xio.weights_of(Y["sw"])
            Yibm = {b: v[2] for b, v in Y["sw"].items()}
            if keep_strap:
                bp_w = np.zeros(len(Y["V"]), dtype=float)
                if BP_BONE in YW:
                    idx, w = YW[BP_BONE]
                    bp_w[idx] = w
                F_check = Y["F"][(bp_w >= BP_THRESH)[Y["F"]].all(axis=1)]
            else:
                F_check = Y["F"][:nf_body]   # 帶子刻意收進背包裡，互穿只算包身

            # 檢查 b：12 款背包（綁定姿勢）
            bp_cross = {}
            for bp_name, _, _ in BACKPACKS:
                B = packs[(bp_name, sex)]
                bp_cross[bp_name] = crossings_count(Y["V"], F_check, B["V"], B["F"])
            bp_max = max(bp_cross.values())
            bp_lim = spec["max_bp_cross"][sex]
            if bp_max > bp_lim:
                worst = {k: v for k, v in bp_cross.items() if v > bp_lim}
                sys.exit(f"{out_name}: 12 款背包互穿超標（max={bp_max} > {bp_lim}：{worst}）")

            # 檢查 b2：帶子頭要埋進同性別 12 款背包與 when 其他形狀的原版代表模型
            strap_depth = None
            if strap_ends:
                depth = {}   # 背包名 → (最淺埋深, 端頭序號)
                for hname in [n for n, _, _ in BACKPACKS] + [w for w in spec["when"] if w != "Bag_ALICEpack"]:
                    depth[hname] = min((end_depth(np.r_[Y["V"][e], Y["V"][e].mean(0)[None]], hosts[(hname, sex)]), i) for i, e in enumerate(strap_ends))
                bad = {k: (round(v * 1000, 1), i) for k, (v, i) in depth.items() if v < STRAP_MIN_DEPTH}
                if bad:
                    sys.exit(f"{out_name}: 帶子頭沒藏進背包（最淺埋深 mm，負值是露出；下限 {STRAP_MIN_DEPTH * 1000:.0f} mm；"
                             f"端頭序號 hang3 是 0 提把、1 左、2 右，bands 是帶序 × 2 ＋ 股）：{bad}")
                worst = min(depth, key=lambda k: depth[k][0])
                strap_depth = (round(depth[worst][0] * 1000, 1), worst)

            # 檢查 c：DD 額外檢查兩側側背包、鏡像側背包、漁具籃、後腰包（綁定姿勢與 Idle 取大）、床捲
            hip_max = pouch_max = bed_hits = strap_sat = None
            if spec.get("check_hip_and_bedroll"):
                P_idle = skin(Y["V"], YW, Yibm, G_idle)
                F_strap = Y["F"][nf_body:]
                sat_lim = spec["straps"]["max_satchel_cross"][sex]
                body_x, strap_x = {}, {}
                for hname, H in hip_meshes[sex] + pouch_meshes[sex]:
                    H_idle = skin(H["V"], xio.weights_of(H["sw"]), {b: v[2] for b, v in H["sw"].items()}, G_idle)
                    body_x[hname], strap_x[hname] = (
                        max(crossings_count(Y["V"], Fs, H["V"], H["F"]), crossings_count(P_idle, Fs, H_idle, H["F"])) for Fs in (F_check, F_strap))
                bad = {k: v for k, v in body_x.items() if v > 0}
                if bad:
                    sys.exit(f"{out_name}: 包身和腰間包／後腰包互穿不是 0（{bad}）")
                # 帶子從行李袋拉進背包，一定經過側背包背帶所在的空間（薄背包時看得到，已知限制）
                bad = {k: v for k, v in strap_x.items() if v > (sat_lim if k.startswith(("right:", "mirror:")) else 0)}
                if bad:
                    sys.exit(f"{out_name}: 帶子和腰間包／後腰包互穿超標（側背包上限 {sat_lim}，其他 0：{bad}）")
                hip_max = max(body_x[n] for n, _ in hip_meshes[sex])
                pouch_max = max(body_x[n] for n, _ in pouch_meshes[sex])
                strap_sat = max(strap_x.values())

                # 包身和帶子分開算包圍盒：整件的盒子會把兩者之間的空檔算進去，6 款床捲全部假重疊
                hit_beds = sorted({bk for P in (P_idle[:nv_body], P_idle[nv_body:]) if len(P) for bk, (blo, bhi) in beds.items()
                                   if (np.minimum(P.max(0), bhi) - np.maximum(P.min(0), blo) > 0).all()})
                bed_hits = len(hit_beds)
                if bed_hits > 0:
                    sys.exit(f"{out_name}: 與原版床捲重疊（{hit_beds}）")

            # 檢查 d：手腳穿進包裡（左右兩側，Idle / Walk / Run 24 格）
            limb_pct = limb_mm = 0.0
            limb_detail = {}
            for side in ("L", "R"):
                lc = limb_check(Y["V"], Y["F"], YW, Yibm, poses, limbs[(sex, side)])
                for (limb, act), (pct, mm) in lc.items():
                    limb_detail[f"{side}_{limb}_{act}"] = (pct, mm)
                    limb_pct = max(limb_pct, pct)
                    limb_mm = max(limb_mm, mm)
            lim_pct, lim_mm = spec["max_limb"][sex]
            if limb_pct > lim_pct or limb_mm > lim_mm:
                sys.exit(f"{out_name}: 手腳穿模超標（{limb_pct:.1f}% / {limb_mm:.1f} mm > 上限 {lim_pct:.1f}% / {lim_mm:.1f} mm）")

            attach_err = None
            if spec.get("attach"):
                att_data, attach_err = compute_attach_transform(X, Y, rigid_params, used_v)
                entry["attach"][sex] = att_data

            entry["models"][xml_str] = f"{OUT_DIR}\\{out_name}"
            rec = dict(
                shape=key, sex=sex, verts=len(Y["V"]), faces=len(Y["F"]),
                faces_out=round(fo, 4), bp_max=bp_max,
                bp_nonzero={k: v for k, v in bp_cross.items() if v > 0},
                limb_max_pct=limb_pct, limb_max_mm=limb_mm,
            )
            if hip_max is not None:
                rec.update(hip_max=hip_max, pouch_max=pouch_max, bedroll_hits=bed_hits)
            if attach_err is not None:
                rec["attach_err"] = round(attach_err, 7)
            if strap_ends:
                rec.update(strap_faces=len(Y["F"]) - nf_body, strap_depth_mm=strap_depth)
            if strap_sat is not None:
                rec["strap_satchel_max"] = strap_sat
            info[out_name] = rec
        mapping[key] = entry
    return mapping, info


def dump(mapping):
    return json.dumps(mapping, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main():
    check = "--check" in sys.argv
    # 一律先在暫存目錄產生並跑完全部檢查，過了才覆蓋正式檔：檢查中途失敗時 MOD/ 和對照檔仍是上次通過的那一組
    tmp = tempfile.mkdtemp()
    try:
        mapping, info = build(tmp)
        for name, rec in sorted(info.items()):
            print(name, rec)
        rels = [os.path.join("models_X", "Skinned", "BackPacks", name) for name in sorted(info)]
        if not check:
            for rel in rels:
                os.makedirs(os.path.dirname(os.path.join(gr.MEDIA, rel)), exist_ok=True)
                shutil.copyfile(os.path.join(tmp, rel), os.path.join(gr.MEDIA, rel))
            with open(MAP, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(dump(mapping))
            print(f"寫入 {len(info)} 個模型與 {os.path.relpath(MAP)}")
            return
        diff = [] if os.path.exists(MAP) and gr.read(MAP) == dump(mapping) else [os.path.relpath(MAP)]
        for rel in rels:
            a, b = os.path.join(gr.MEDIA, rel), os.path.join(tmp, rel)
            if not os.path.exists(a) or open(a, "rb").read() != open(b, "rb").read():
                diff.append(rel)
        if diff:
            print("和重建結果不同（跑 uv run scripts/coworn_alt.py 重建）：\n  " + "\n  ".join(diff))
            sys.exit(1)
        print(f"OK：{len(info)} 個模型與對照檔都和重建結果相同")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
