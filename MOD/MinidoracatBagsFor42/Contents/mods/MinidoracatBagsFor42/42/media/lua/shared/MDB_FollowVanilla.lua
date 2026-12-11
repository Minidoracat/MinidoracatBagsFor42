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

-- 同穿換擺法（使用者 2026-12-11 定案）：MDB.COWORN_ALT（gen_reinforced.py 照 scripts/coworn_alt_map.json 產生）的形狀，
-- 和觸發形狀能同時穿時（B42PackMule 把它移到別的位置），登記引擎原生的替代模型規則：同時穿著觸發位置的物品，
-- 強化版就畫 XML 的 m_AltMaleModel／m_AltFemaleModel（PopTemplateManager.java:172-183、:237-256）。每個客戶端畫的時候自己判斷，
-- 遠端玩家照收到的穿著重畫（SyncClothingPacket.java:220-227），不用同步。沒有別的 MOD 時強化版沒寫 BodyLocation，什麼都不登記。
-- 引擎比的是兩件物品腳本的 BodyLocation，原版背包只寫 CanBeEquipped（Bag_ALICEpack），所以觸發位置上沒寫的物品補成同值
-- （getAllItemsForBodyLocation 也收只寫 CanBeEquipped 的，LuaManager.java:11686-11707）；容器的穿脫、選單、殭屍穿衣、網路與存檔
-- 都走 CanBeEquipped 或兩欄同值（逐條查過，見知識庫 reinforced.md「同穿換擺法」）。
-- 位置上別的物品 XML 寫了空的 alt 標籤會讀成 ""（PZXmlUtil.parse 實測），觸發時整件畫不出來（PopTemplateManager.java:73-79）：
-- 有這種物品就不登記那條，印一行警告。只寫 CanBeEquipped 的，位置是這次要登記、會補 BodyLocation 的規則的觸發位置（fills）時
-- 也算：它可能被那條規則補成這個位置，看走訪順序（pairs 不固定）；沒人補的位置，引擎比腳本 BodyLocation（nil）就不會對它換。
-- 規則重複登記不會多一條（BodyLocation.java:41-48），可以重複呼叫。
local function blankAlt(sm, loc, fills)
    for _, ft in ipairs(getAllItemsForBodyLocation(locId(loc))) do
        local s = sm:getItem(ft)
        local bl = s and s:getBodyLocation()
        local here = bl and locId(bl) == locId(loc) or s and not bl and fills[locId(loc)]
        local ci = here and s:getClothingItemAsset()
        if ci and (ci:getAltMaleModel() == "" or ci:getAltFemaleModel() == "") then return ft end
    end
end

local filledBy = {}   -- 補過 BodyLocation 的物品全名 → 補的位置：本來只寫 CanBeEquipped，之後的呼叫不能把這個值當成形狀被別的 MOD 移到那裡

-- 規則是位置對位置，引擎分不出同一位置上的是哪一件：同一位置上的每個形狀都要有觸發落在那裡才登記（PackMule 的 Satchel1＋Satchel2
-- 把斜背包和布製槍箱都移到 mule:sling，NewParams_Mule.lua:35-65），不然一個形狀的觸發會讓另一個換成替代模型、懸在沒穿的背包旁邊
local function cowornAlt(sm)
    local group, shapes = BodyLocations.getGroup("Human"), {}
    for shape, c in pairs(MDB.COWORN_ALT) do   -- 形狀 → 它的位置與觸發位置（都在群組裡、觸發和自己不同位置）
        local ft = MDB.themedId(shape, MDB.THEMES[1])
        local loc = sm:getItem(ft):getBodyLocation()
        if loc and filledBy[ft] == locId(loc) then loc = nil end
        if loc and group:getLocation(loc) then
            local t = {}
            for _, trigger in ipairs(c.when) do
                local tloc = instanceItem(MDB.themedId(trigger, MDB.THEMES[1])):canBeEquipped()
                if tloc and locId(tloc) ~= locId(loc) and group:getLocation(tloc) then t[locId(tloc)] = tloc end
            end
            shapes[shape] = { loc = loc, t = t }
        end
    end
    -- 先挑出這次要登記的（同位置的形狀都有這個觸發、還沒登記過），fills 只收這些規則會補 BodyLocation 的觸發位置
    local todo, fills = {}, {}
    for shape, s in pairs(shapes) do
        local loc = s.loc
        for id, tloc in pairs(s.t) do
            local other
            for o, so in pairs(shapes) do
                if locId(so.loc) == locId(loc) and not so.t[id] then other = o end
            end
            if other then
                print("[MinidoracatBagsFor42] coworn " .. shape .. ": not while wearing " .. id .. ", " .. other .. " shares "
                    .. locId(loc) .. " without that trigger")
            elseif not group:isAltModel(tloc, loc) then
                todo[#todo + 1] = { shape = shape, loc = loc, id = id, tloc = tloc }
                fills[id] = true
            end
        end
    end
    for _, r in ipairs(todo) do
        if not group:isAltModel(r.tloc, r.loc) then   -- 同位置兩個形狀有同一個觸發：第二條已登記
            local blank = blankAlt(sm, r.loc, fills)
            if blank then
                print("[MinidoracatBagsFor42] WARN coworn " .. r.shape .. ": " .. blank .. " has an empty alt model at " .. locId(r.loc)
                    .. ", not registered")
            else
                local filled = 0
                for _, ft in ipairs(getAllItemsForBodyLocation(r.id)) do
                    local si = sm:getItem(ft)
                    if si and not si:getBodyLocation() then
                        si:DoParam("BodyLocation = " .. r.id)
                        filledBy[ft], filled = r.id, filled + 1
                    end
                end
                group:setAltModel(r.tloc, r.loc)
                print("[MinidoracatBagsFor42] coworn " .. r.shape .. ": alt model at " .. locId(r.loc) .. " while wearing " .. r.id
                    .. ", BodyLocation filled on " .. filled .. " items")
            end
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
    cowornAlt(sm)
end

-- 開世界：先跟一次（PackMule、專用伺服器上的 Customizable Containers 這時已經改好），再把同一個函式接到兩個事件的最後面。
-- 離開世界時事件、腳本、Lua 整個重載（IngameState.java:969、:980、:1000、:1069），接上去的不會留到下一個世界
function MDB.onLoadedMapZones()
    MDB.followVanilla()
    Events.OnSpawnRegionsLoaded.Add(MDB.followVanilla)
    Events.OnLoad.Add(MDB.followVanilla)
end

Events.OnLoadedMapZones.Add(MDB.onLoadedMapZones)
