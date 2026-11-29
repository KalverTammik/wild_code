from __future__ import annotations


class ModuleCardFactory:
    """The one place a record card is made: every module list shows the same card."""

    @staticmethod
    def create_item_card(item, module_name=None):
        from ..widgets.RecordCard.record_card import RecordCard

        return RecordCard(item, module_name=module_name)

    @staticmethod
    def create_card(item, lang_manager):
        from ..module_manager import ModuleManager

        module_manager = ModuleManager()
        module_name = module_manager.getActiveModuleName()
        return ModuleCardFactory.create_item_card(
            item,
            module_name=module_name,
        )
