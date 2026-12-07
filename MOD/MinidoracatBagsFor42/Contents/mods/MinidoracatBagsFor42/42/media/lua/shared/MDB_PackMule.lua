-- B42PackMule（Workshop 3540903327，1.2.0）相容：它在 OnInitGlobalModData 依沙盒選項把原版行李袋、高爾夫球袋、布製槍箱、
-- 斜背包、漁具籃改穿它的額外位置（NewParams_Mule.lua:35-65、315-385，BodyLocation 與 CanBeEquipped 都設），
-- 可以和背包同時背；強化版是本 MOD 的物品，它不改，升級後就失去那個位置（使用者 2026-12-07 決定強化版要跟）。
-- 讀原版代表款被改成什麼，不照抄它的選項與清單：它改清單、選項名稱或兩個選項的覆寫順序都會自動跟上。
-- 這 5 款原版腳本只寫 CanBeEquipped，讀得到 BodyLocation 就是別的 MOD 改的；腳本的 CanBeEquipped
-- 沒有 Lua 讀得到的 getter，所以讀 BodyLocation（Item.java:1344）。
-- 掛 OnLoadedMapZones：同一個事件裡各 MOD 的處理器照 Mods= 順序跑，本 MOD 常排在 PackMule 前面；這個事件在
-- OnInitGlobalModData 之後（IsoWorld.java:2022 → :2078），伺服器、MP 客戶端、單機都觸發，早於玩家與 chunk 載入。
-- 實例建立時才複製 CanBeEquipped（Item.java:1522，不存檔），所以讀檔時的背包都拿到新位置；
-- 已經穿在背部的照存檔的位置還原（IsoPlayer.java:1257-1266），脫下再穿才換。
MDB = MDB or {}

MDB.PACKMULE_SHAPES = { "Bag_DuffelBag", "Bag_GolfBag", "Bag_RifleCaseCloth", "Bag_SheetSlingBag", "Bag_FishingBasket" }

function MDB.followPackMule()
    local sm = getScriptManager()
    for _, shape in ipairs(MDB.PACKMULE_SHAPES) do
        local loc = sm:getItem("Base." .. shape):getBodyLocation()
        if loc then
            local id = tostring(loc)   -- 命名空間:路徑，小寫（ItemBodyLocation.java:131-134）
            for _, theme in ipairs(MDB.THEMES) do
                local s = sm:getItem(MDB.themedId(shape, theme))
                s:DoParam("BodyLocation = " .. id)
                s:DoParam("CanBeEquipped = " .. id)   -- 穿上時看這個（ISWearClothing.lua:116-118）
            end
            print("[MinidoracatBagsFor42] reinforced " .. shape .. " follows Base." .. shape .. ": " .. id)
        end
    end
end

Events.OnLoadedMapZones.Add(MDB.followPackMule)
