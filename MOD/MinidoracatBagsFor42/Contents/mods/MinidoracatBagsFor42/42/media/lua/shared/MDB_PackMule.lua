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
-- 快捷列掛點：它的 Webbing1-5 給原版書包、登山包、軍用背包、簡易背包、框架背包加 WebbingLeft;WebbingRight
-- （NewParams_Mule.lua:613-669，DoParam 整串取代）。強化版只跟沒有本 MOD 額外掛點的形狀，接在強化版原有的掛點後面；
-- 登山包、大登山包、軍用背包的強化版有本 MOD 的掛點，不加（使用者 2026-12-07 照建議）。同一形狀的原版有的被改、
-- 有的沒改時（小型自製框架背包在 Webbing4、小型油布框架背包在 Webbing5）照聯集，強化版不少於任何一款原版。
-- 實例建立時從腳本複製掛點清單、不存檔（Item.java:1844、InventoryItem.java:273），讀檔後的背包都拿到新清單。
MDB = MDB or {}

MDB.PACKMULE_SHAPES = { "Bag_DuffelBag", "Bag_GolfBag", "Bag_RifleCaseCloth", "Bag_SheetSlingBag", "Bag_FishingBasket" }
MDB.PACKMULE_ATTACH_SHAPES = { "Bag_Schoolbag", "Bag_CrudeLeatherBag", "Bag_CraftedFramepack_Small",
    "Bag_CraftedFramepack_Large", "Bag_CraftedFramepack_Large2", "Bag_CraftedFramepack_Large3" }

-- 腳本 Item 沒有讀掛點清單的方法，只有實例有（InventoryItem.java:4047）：建一個實例讀，實例拿的就是腳本那份清單
-- （Item.java:1844）。回 Java ArrayList 或 nil；開世界時每款建一次，不放進世界
local function scriptAttach(ft)
    return instanceItem(ft):getAttachmentsProvided()
end

-- 把掛點清單（Java ArrayList 或 nil）接到 list 後面，略過已有的
local function addAttach(list, seen, provided)
    if not provided then return end
    for i = 0, provided:size() - 1 do
        local t = provided:get(i)
        if not seen[t] then
            seen[t] = true
            list[#list + 1] = t
        end
    end
end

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
    for _, shape in ipairs(MDB.PACKMULE_ATTACH_SHAPES) do
        -- 代表款先接，順序照它（快捷列照這個順序排欄位）；同形狀其他款多出來的接在後面
        local union, useen = {}, {}
        addAttach(union, useen, scriptAttach("Base." .. shape))
        for ft, src in pairs(MDB.THEME_SOURCES) do
            if src.shape == shape then addAttach(union, useen, scriptAttach(ft)) end
        end
        local added
        for _, theme in ipairs(MDB.THEMES) do
            local s = sm:getItem(MDB.themedId(shape, theme))
            local list, seen = {}, {}
            addAttach(list, seen, scriptAttach(MDB.themedId(shape, theme)))
            local n = #list
            for _, t in ipairs(union) do
                if not seen[t] then
                    seen[t] = true
                    list[#list + 1] = t
                end
            end
            if #list > n then
                s:DoParam("AttachmentsProvided = " .. table.concat(list, ";"))   -- 整串取代（Item.java:2415-2416）
                added = table.concat(list, ";")
            end
        end
        if added then print("[MinidoracatBagsFor42] reinforced " .. shape .. " attachments follow vanilla: " .. added) end
    end
end

Events.OnLoadedMapZones.Add(MDB.followPackMule)
