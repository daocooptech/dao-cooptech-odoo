import logging

from odoo import models
from odoo.http import request

_logger = logging.getLogger(__name__)


class Model(models.AbstractModel):
    _inherit = "base"

    def _get_record_modules(self):
        """Возвращает список модулей, в которых определены текущие записи."""
        xml_items = (
            self.env["ir.model.data"]
            .sudo()
            .search(
                [
                    ("res_id", "in", self.ids),
                    ("model", "=", self._name),
                ]
            )
        )
        return list({item.module for item in xml_items if item.module})

    def _update_field_translations(
        self, field_name, translations, digest=None, source_lang=""
    ):
        """OVERRIDE (Odoo 20): диалог перевода сохраняет через контроллер
        /web/translations/save_translation_for_field прямо сюда, поэтому
        перевод в PO-файл модуля пишем здесь, затем штатная запись в базу.

        Целое значение поля ({lang: "перевод"}) пишется в PO как есть.
        Термы по хэшам (xml_translate, {lang: {hash: перевод}}) в PO не пишем:
        исходной строки нет; ключ "source" передают только свои вызовы."""
        if not (
            request
            and request.session.get("translate")
            and self.env.user._is_system()
        ):
            return super()._update_field_translations(
                field_name, translations, digest=digest, source_lang=source_lang
            )
        modules = self._get_record_modules()
        original_value = modules and self.with_context(lang=None)[field_name]
        if not modules or not original_value:
            _logger.info(
                "PO-файл не обновлён: модуль или исходник поля '%s' не найден (%s %s)",
                field_name,
                self._name,
                self.ids,
            )
            return super()._update_field_translations(
                field_name, translations, digest=digest, source_lang=source_lang
            )

        wizard = self.env["translation.helper.wizard"].sudo()
        for lang, translated_value in translations.items():
            if not translated_value:
                continue
            if isinstance(translated_value, dict):
                if "source" not in translated_value:
                    continue
                source_value = translated_value["source"]
                translated_value_string = next(
                    v for k, v in translated_value.items() if k != "source"
                )
            else:
                source_value = original_value
                translated_value_string = translated_value
            lang_record = self.env["res.lang"]._lang_get(lang)
            iso_code = (lang_record and lang_record.iso_code) or lang.split("_")[0]
            wizard.update_term_translation_in_module(
                modules[0], source_value, translated_value_string, iso_code
            )
            _logger.info(
                "Обновлён перевод '%s' в PO модуля %s [%s]", field_name, modules[0], lang
            )

        return super()._update_field_translations(
            field_name, translations, digest=digest, source_lang=source_lang
        )
