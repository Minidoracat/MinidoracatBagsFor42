# Minidoracat Bags

S.T.A.R.S. 與保護傘主題的 7 款戰術背包，能升級成強化版，並接手 Bag Upgrade Plus 存檔裡的舊背包

本 MOD 是以 Capcom《惡靈古堡》為題材的非官方二次創作，與 Capcom 無關，也未經 Capcom 授權。

Project Zomboid Build 42 MOD。

## 功能

- 兩條產品線：S.T.A.R.S.（深藍尼龍）與保護傘（橄欖卡其），7 款都有自製模型與圖示，兩種外觀數值相同
- 7 款背包：腰掛工具包、醫療腰包、彈藥背帶、信差側背包、日行背包、遠征框架背包、偵察胸掛
- 專用收納：醫療腰包只收急救類物品；彈藥背帶只收散裝子彈與霰彈（不收盒裝）並加快裝填；偵察胸掛不收單件重量超過 1.3 的物品
- 取得：警察局出 S.T.A.R.S.，軍事與醫療地點出保護傘；警察、軍人、醫護殭屍死亡時也可能掉落；也能用縫紉配方製作
- 升級：原版背包（80 種）與本 MOD 背包都能用縫紉升三階（縫紉 2／3／4 級），最高階升滿到容量 49、負重減輕 100，中間各階平均分配；最高階與升滿的值是沙盒選項
- 強化版：第一次升級就換成強化版，自重 0.1、跑速與戰鬥速度不減、水袋背包最多 5 公升，內容物與玩家取的名字都保留。原版背包依形狀併成 22 種，每種有 S.T.A.R.S. 與保護傘兩款（共 44 款；起始數值取同組最高，主題照背包的分類與顏色），改回原版時換回原本那一款；本 MOD 的背包各有自己的強化版。有改回原版、換主題（針＋縫線 1）、0.1.0 已升級背包換成強化版、強化版床單斜背包直接製作的配方
- 第二個側背包位置：強化版側背包背在另一側，可以和一般側背包同時背
- 腰包換穿：腰掛工具包、醫療腰包可以換穿前後（含強化版）；升級過的腰包換穿後保留升級
- 背包掛點：強化版的軍用背包、行李袋、登山包、大登山包、日行背包、遠征框架背包多了快捷列掛點，可以掛工具、水瓶、玩偶、雨傘、鋸子與手電筒；玩偶扣環上下各一個，泰迪熊、橡皮鴨也能掛；滑鼠停在這幾款強化版上，說明會寫出來
- 穿戴裝滿的背包：地上或屍體上的背包太重、放不進物品欄時，右鍵選「穿戴（連同內容物）」直接穿上，不用先取消收藏
- 接手 Bag Upgrade Plus（主版、Realistic 版、CloudBag 與舊分支）：舊存檔裡的背包照樣讀得到（預設只能取出），可以改裝成同款的強化版（直接是最高階，裡面的東西不用拿出來）

完整說明（數值、取得地點、配方、強化版、沙盒選項、已知限制）見 Steam 指南：繁中 https://steamcommunity.com/sharedfiles/filedetails/?id=3827498698 、英文 https://steamcommunity.com/sharedfiles/filedetails/?id=3827498713 （稿源 [`STEAM_GUIDE.md`](STEAM_GUIDE.md)、[`STEAM_GUIDE_EN.md`](STEAM_GUIDE_EN.md)）。

## 從 Bag Upgrade Plus 換裝

1. 備份存檔。
2. 同一次重啟：停用所有 Bag Upgrade Plus（`BagUpgradePlusUpdated`、`BagUpgradePlusRealistic`、`BagUpgradePlus`、`CloudBag`），啟用 `MinidoracatBagsFor42`。兩者不要同時開（console 會出現 `WARNING: another Bag Upgrade Plus is loaded`）。
3. 不要先拿掉 Bag Upgrade Plus 開服再補裝本 MOD：那段期間被讀進遊戲的舊背包會連同內容物被刪除，換上本 MOD 也找不回來。

Bag Upgrade Plus EFT 相容版（3781184534）不支援。完整步驟見 Steam 指南的「伺服器換裝」章。

## 安裝

- Steam Workshop：https://steamcommunity.com/sharedfiles/filedetails/?id=3827497087
- 手動安裝：把 `MOD/MinidoracatBagsFor42/Contents/mods/MinidoracatBagsFor42` 複製到 `%USERPROFILE%\Zomboid\mods\` 並將資料夾改名為 `MinidoracatBagsFor42`

## 開發

- `link_workshop.bat`：手動同步、唯讀狀態與歸檔卸載；MOD 以實體副本放入 `Zomboid\Workshop\` 與 `Zomboid\mods\`，不使用目錄連結
- `PZ_Test.bat`：暗色點選視窗，啟動前增量同步目前 MOD 與家族依賴；首次預設 no-Steam，之後記住各專案的選擇。需要換檔但遊戲仍在執行時拒絕同步與新啟動，不停止既有遊戲；完整驗證與資料邊界見 `../pz-family-docs/tools.md`
- `Publish_Workshop.bat`：發布到 Steam Workshop（需 Steam 用戶端已登入；可選擇只更新內容／封面／簡介；首發仍走遊戲內上傳器）

## 版本

版本號格式：`{PZ 版本}-{mod 版本}`（例 `42.21.0-0.1.0`），詳見 [CHANGELOG.md](CHANGELOG.md)。

## 作者

Minidoracat — [Discord](https://discord.gg/Gur2V67) | [Twitch](https://www.twitch.tv/minidoracat)
