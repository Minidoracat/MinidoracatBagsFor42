-- 強化版跟著原版代表款「目前」的穿戴位置與快捷列掛點。別的 MOD 用 DoParam 改原版背包，強化版是本 MOD 的物品、它不改，
-- 升級後就失去那個改動（使用者 2026-12-07：B42PackMule；2026-12-09：擴大到所有非側背包形狀，偵察胸掛跟 Base.Bag_ChestRig）。
-- 讀原版被改成什麼，不照抄對方的選項與清單：對方改清單、選項名稱或覆寫順序都自動跟上；沒裝時讀到原值，什麼都不改。已知兩個：
--   B42PackMule（Workshop 3540903327，1.2.0）：OnInitGlobalModData 依沙盒選項把行李袋、高爾夫球袋、布製槍箱、斜背包、漁具籃
--     改穿它的額外位置（NewParams_Mule.lua:35-65、315-385，BodyLocation 與 CanBeEquipped 都設），可以和背包同時背。
--   Customizable Containers（Workshop 2719850086）：OnSpawnRegionsLoaded 與 OnLoad 依沙盒選項（預設開）把原版胸掛、3 款 ALICE 腰帶
--     改穿 ccbodylocation:ccwebbing（CustomizableContainers.lua:127-128、CustomizableSandbox.lua:353-356、:385-390），可以配前後腰包。
-- 時機：開世界的 OnLoadedMapZones 先跟一次（IsoWorld.java:2078，在 OnInitGlobalModData :2022 之後；專用伺服器的
-- OnSpawnRegionsLoaded 更早，GameServer.java:784 → :1538，在 IsoWorld.init :798 之前），這時才把同一個函式接到
-- OnSpawnRegionsLoaded（單機在 IsoWorld.java:2191，晚於 OnLoadedMapZones、早於讀玩家 :2238）與 OnLoad（MP 客戶端的
-- Customizable Containers 只在這裡改，IngameState.java:767）。對方在載入檔案時就登記，本 MOD 開世界才登記，一定排在它後面
-- （同一事件照登記順序跑，每圈重讀清單，Event.java:52-66），和 Mods= 順序無關。
-- 實例建立時才複製 CanBeEquipped（Item.java:1522，不存檔），所以之後建的背包都拿到新位置；
-- 已經穿著的照存檔的位置還原（IsoPlayer.java:1257-1266），脫下再穿才換。
-- 快捷列掛點：PackMule 的 Webbing1-5 給原版書包、登山包、軍用背包、簡易背包、框架背包加 WebbingLeft;WebbingRight
-- （NewParams_Mule.lua:613-669，DoParam 整串取代）。強化版只跟沒有本 MOD 額外掛點的形狀，接在強化版原有的掛點後面；
-- 登山包、大登山包、軍用背包的強化版有本 MOD 的掛點，不加（使用者 2026-12-07 照建議）。同一形狀的原版有的被改、
-- 有的沒改時（小型自製框架背包在 Webbing4、小型油布框架背包在 Webbing5）照聯集，強化版不少於任何一款原版。
-- 實例建立時從腳本複製掛點清單、不存檔（Item.java:1844、InventoryItem.java:273），讀檔後的背包都拿到新清單。
MDB = MDB or {}

MDB.PACKMULE_ATTACH_SHAPES = { "Bag_Schoolbag", "Bag_CrudeLeatherBag", "Bag_CraftedFramepack_Small",
    "Bag_CraftedFramepack_Large", "Bag_CraftedFramepack_Large2", "Bag_CraftedFramepack_Large3" }

-- 沒有原版形狀的本 MOD 物品：偵察胸掛與它的強化版欄位照 Base.Bag_ChestRig，指定跟它（使用者 2026-12-09）
local SCOUT_RIGS = { "MinidoracatBags.ScoutChestRig_Navy", "MinidoracatBags.ScoutChestRig_Olive",
    "MinidoracatBags.ScoutChestRig_Navy_Reinforced", "MinidoracatBags.ScoutChestRig_Olive_Reinforced" }

-- 位置的 ID：小寫「命名空間:路徑」（ItemBodyLocation.java:131-134）；沒寫或沒註冊的位置是 nil（Registry.java:43-45）
local function locId(loc) return loc and tostring(loc) end

-- 穿上時看的位置（ISWearClothing.lua:116-118）。腳本 Item 的 CanBeEquipped 只有欄位、沒有 Lua 讀得到的方法（Item.java:203），
-- 建一個實例讀（InventoryContainer.java:265-266，建立時照腳本複製）；每款建一次，不放進世界
local function wearId(ft) return locId(instanceItem(ft):canBeEquipped()) end

-- 讓 targets 的 CanBeEquipped、BodyLocation 等於 src 目前的值；已經相同就不動，可以重複呼叫。
-- 兩欄分開比：別的 MOD 可以只改一欄，或把兩欄設成不同位置（Customizable Containers 的側背包選項 2，CustomizableSandbox.lua:337）。
-- BodyLocation 實例直接讀腳本（InventoryItem.java:4118-4119），穿戴提示框用它算會換下哪幾件（ISInventoryPaneContextMenu.lua:1690-1696）
local function followWear(sm, label, src, targets)
    local eq, bl = wearId(src), locId(sm:getItem(src):getBodyLocation())
    local changed
    for _, ft in ipairs(targets) do
        local s, cur = sm:getItem(ft), wearId(ft)
        -- 強化側背包穿本 MOD 的第二個側背包位置，不跟原版（使用者裁定）；那個位置沒註冊時讀到 nil（MDB_BodyLocations 會印 ERROR），也不動
        if not cur or cur == MDB.SATCHEL2_ID then return end
        if eq and eq ~= cur then
            s:DoParam("CanBeEquipped = " .. eq)
            changed = true
        end
        if bl and bl ~= locId(s:getBodyLocation()) then
            s:DoParam("BodyLocation = " .. bl)
            changed = true
        end
    end
    if changed then
        print("[MinidoracatBagsFor42] " .. label .. " follows " .. src .. ": " .. tostring(eq) .. ", BodyLocation " .. tostring(bl))
    end
end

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

function MDB.followVanilla()
    local sm = getScriptManager()
    local done = {}
    for _, src in pairs(MDB.THEME_SOURCES) do
        local shape = src.shape
        if not done[shape] then
            done[shape] = true
            local targets = {}
            for i, theme in ipairs(MDB.THEMES) do targets[i] = MDB.themedId(shape, theme) end
            followWear(sm, "reinforced " .. shape, "Base." .. shape, targets)
        end
    end
    followWear(sm, "ScoutChestRig", "Base.Bag_ChestRig", SCOUT_RIGS)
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

-- 開世界：先跟一次（PackMule、專用伺服器上的 Customizable Containers 這時已經改好），再把同一個函式接到兩個事件的最後面。
-- 離開世界時事件、腳本、Lua 整個重載（IngameState.java:969、:980、:1000、:1069），接上去的不會留到下一個世界
function MDB.onLoadedMapZones()
    MDB.followVanilla()
    Events.OnSpawnRegionsLoaded.Add(MDB.followVanilla)
    Events.OnLoad.Add(MDB.followVanilla)
end

Events.OnLoadedMapZones.Add(MDB.onLoadedMapZones)
