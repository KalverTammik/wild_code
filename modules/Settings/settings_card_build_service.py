import time


class SettingsCardBuildService:
    @staticmethod
    def insert_cards_batch(*, pending_names, cards_container, cards_layout, module_cards, create_card, log_error=None):
        created_cards = []
        try:
            cards_container.setUpdatesEnabled(False)
        except RuntimeError as exc:  # the container was already deleted
            if callable(log_error):
                log_error(exc, "settings_cards_disable_updates_failed")

        try:
            for module_name in pending_names:
                try:
                    card = create_card(module_name)
                except Exception as exc:  # building a card builds its module's widgets; one bad card must not
                    # stop the others (the rest of the view, and the focus on the module the user asked for)
                    if callable(log_error):
                        log_error(exc, "settings_card_create_failed")
                    continue
                module_cards[module_name] = card
                insert_at = max(0, cards_layout.count() - 1)
                cards_layout.insertWidget(insert_at, card)
                created_cards.append(card)
        finally:
            try:
                cards_container.setUpdatesEnabled(True)
                cards_container.update()
            except RuntimeError as exc:  # the container was already deleted
                if callable(log_error):
                    log_error(exc, "settings_cards_enable_updates_failed")

        return created_cards

    @staticmethod
    def activate_cards_with_profile(*, created_cards, activate_card, profile_log, log_error=None):
        batch_started = time.monotonic()

        for card in created_cards:
            started = time.monotonic()
            try:
                activate_card(card)
            except Exception as exc:  # card activation boundary (settings, QGIS project, filter loads): one card must not stop the others
                if callable(log_error):
                    log_error(exc, "settings_card_activate_failed")
            elapsed_ms = int((time.monotonic() - started) * 1000)
            profile_log(
                "settings_card_activate_profile",
                {
                    "card": card.module_key,
                    "elapsed_ms": elapsed_ms,
                },
            )

        if created_cards:
            total_ms = int((time.monotonic() - batch_started) * 1000)
            profile_log(
                "settings_card_batch_activate_profile",
                {
                    "count": len(created_cards),
                    "elapsed_ms": total_ms,
                },
            )

    @staticmethod
    def build_missing_cards(*, allowed_modules, module_cards, cards_container, cards_layout, create_card, activate_card, profile_log, log_error=None):
        pending_names = [
            name
            for name in (allowed_modules or [])
            if name and name not in module_cards
        ]

        if not pending_names:
            return []

        created_cards = SettingsCardBuildService.insert_cards_batch(
            pending_names=pending_names,
            cards_container=cards_container,
            cards_layout=cards_layout,
            module_cards=module_cards,
            create_card=create_card,
            log_error=log_error,
        )

        SettingsCardBuildService.activate_cards_with_profile(
            created_cards=created_cards,
            activate_card=activate_card,
            profile_log=profile_log,
            log_error=log_error,
        )

        return created_cards

    @staticmethod
    def dispose_card(*, card, cards_layout, on_pending_changed, log_error):
        if not card:
            return
        try:
            card.on_settings_deactivate()
        except Exception as exc:  # card lifecycle: the card must still be removed
            log_error(exc, "settings_card_deactivate_failed")
        try:
            card.pendingChanged.disconnect(on_pending_changed)
        except (TypeError, RuntimeError) as exc:
            log_error(exc, "settings_card_disconnect_failed")
        try:
            cards_layout.removeWidget(card)
        except RuntimeError as exc:  # the layout or the card was already deleted
            log_error(exc, "settings_card_remove_failed")
        try:
            card.setParent(None)
            card.deleteLater()
        except RuntimeError as exc:  # the card was already deleted
            log_error(exc, "settings_card_delete_failed")
