-- 地上與屍體上的背包：原版「穿戴」會因為物品欄放不下而失敗時，才加「穿戴（連同內容物）」。
-- 動作與伺服器端驗證在 shared/MDB_FloorWear.lua。
MDB = MDB or {}

-- 和原版搬移一樣用 hasRoomFor 判斷（單機 ISInventoryTransferAction.lua:110；MP 客戶端 isItemTransactionConsistent，
-- LuaManager.java:12138-12142、TransactionManager.java:256-270），未穿時重量是自重加全部內容物（InventoryItem.java:3446-3448）
function MDB.needsFloorWear(chr, item)
    return MDB.floorWearSource(item) ~= nil
        and not chr:getInventory():hasRoomFor(chr, item)
end

-- 選單開著時，背包可能已被撿走、屍體也可能被搬走。
local function onWear(chr, bag)
    local source = MDB.floorWearSource(bag)
    if source and luautils.walkAdj(chr, source:getSquare()) then
        ISTimedActionQueue.add(MDB_WearFromFloor:new(chr, bag))
    end
end

function MDB.onFillFloorWearMenu(player, context, items)
    local chr = getSpecificPlayer(player)
    for _, item in ipairs(ISInventoryPane.getActualItems(items)) do
        if MDB.needsFloorWear(chr, item) then
            context:addOption(getText("ContextMenu_MDB_WearWithContents"), chr, onWear, item)
            return
        end
    end
end

Events.OnFillInventoryObjectContextMenu.Add(MDB.onFillFloorWearMenu)
