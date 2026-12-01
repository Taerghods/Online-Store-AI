"""
Inventory adjustments are handled transactionally by OrderItem.save/delete.
Do not register pre_delete stock restoration here: it duplicates deletion
logic and can incorrectly restore stock during cascades.
"""
